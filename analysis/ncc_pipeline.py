#!/usr/bin/env python3
"""
NCC Contracts 2000-2013 - cleaning, executive analytics and static figures.

This is a rebuild of the original DWDM 2019 analysis.  It intentionally keeps
the source CSV untouched, makes every cleaning decision explicit, and writes
auditable outputs to data/, reports/ and reports/figures/.

Run:
    .venv/bin/python analysis/ncc_pipeline.py
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import seaborn as sns

BASE = Path(__file__).resolve().parents[1]
RAW_FILE = BASE / "ncc_consolidated.csv"
DATA_DIR = BASE / "data"
REPORT_DIR = BASE / "reports"
FIG_DIR = REPORT_DIR / "figures"

NAVY = "#0B2545"
TEAL = "#0F7C8C"
GOLD = "#D9A441"
CORAL = "#D95D5D"
SLATE = "#6B7C93"
MINT = "#5FB49C"
LIGHT = "#EAF1F5"

FUNDING_COLORS = {
    "GOJ": "#0F7C8C",
    "Non-GOJ": "#D9A441",
    "Unknown": "#A8B3BD",
}
METHOD_COLORS = {
    "Selective Tender": "#0B2545",
    "Sole Source": "#D95D5D",
    "Open Tender": "#0F7C8C",
    "Direct Contracting": "#D9A441",
    "Limited Tender": "#5FB49C",
    "Local Competitive Bidding": "#7A8FA6",
    "International Competitive Bidding": "#B07AA1",
    "Government-to-Government": "#9C755F",
    "Not specified": "#C9D2DA",
}
COMPETITION_COLORS = {
    "Open competition": "#0F7C8C",
    "Restricted competition": "#D9A441",
    "Direct / sole source": "#D95D5D",
    "Not specified": "#A8B3BD",
}

METHOD_LABELS = {
    "LCB": "Local Competitive Bidding",
    "ICB": "International Competitive Bidding",
    "OT": "Open Tender",
    "ST": "Selective Tender",
    "LT": "Limited Tender",
    "DC": "Direct Contracting",
    "SS": "Sole Source",
    "GG": "Government-to-Government",
}
OPEN_METHODS = {"LCB", "ICB", "OT"}
RESTRICTED_METHODS = {"ST", "LT"}
DIRECT_METHODS = {"DC", "SS", "GG"}

FUND_GROUPS = {
    "GOJ": "Government of Jamaica (GOJ)",
    "PCJ": "Petroleum Corporation of Jamaica (PCJ)",
    "IADB": "Inter-American Development Bank (IDB)",
    "PAJ": "Port Authority of Jamaica (PAJ)",
    "NHT": "National Housing Trust (NHT)",
    "NWC": "National Water Commission (NWC)",
    "HT/NTA": "HEART Trust/NTA",
    "HEART/NTA": "HEART Trust/NTA",
    "PTD": "Post & Telecommunications Department",
    "CDB": "Caribbean Development Bank (CDB)",
    "IBRD": "World Bank (IBRD)",
    "WB": "World Bank (IBRD)",
    "NHF": "National Health Fund (NHF)",
    "UDC": "Urban Development Corporation (UDC)",
    "UHWI": "University Hospital of the West Indies (UHWI)",
    "CHASE": "CHASE Fund",
    "TEF": "Tourism Enhancement Fund (TEF)",
    "BOJ": "Bank of Jamaica (BOJ)",
    "EU": "European Union (EU)",
    "PET-CORP": "Petroleum Corporation of Jamaica (PCJ)",
    "PET-CORP.": "Petroleum Corporation of Jamaica (PCJ)",
    "GLOBAL": "Global Fund",
    "UTECH": "University of Technology (UTECH)",
    "NMIA": "Norman Manley International Airport (NMIA)",
    "RGD": "Registrar General's Department (RGD)",
    "AJ": "Air Jamaica",
    "DBJ": "Development Bank of Jamaica (DBJ)",
    "UAF": "Universal Access Fund (UAF)",
    "HAJ": "Housing Agency of Jamaica (HAJ)",
    "EXIM CHINA": "Export-Import Bank of China",
}

AGENCY_RULES = [
    (r"^UNIVERSITY HOSPITAL OF THE WEST INDIES", "University Hospital of the West Indies (UHWI)"),
    (r"^UNIVERSITY OF THE WEST INDIES|^UWI\b", "University of the West Indies (UWI)"),
    (r"^UNIVERSITY OF TECHNOLOGY", "University of Technology, Jamaica (UTECH)"),
    (r"^MINISTRY OF EDUCATION", "Ministry of Education"),
    (r"^HEALTH CORPORATION", "Health Corporation of Jamaica"),
    (r"^MINISTRY OF HEALTH", "Ministry of Health"),
    (
        r"^(SOUTH EAST|SOUTHERN|WESTERN|NORTH EAST|NORTH-EAST|REGIONAL) REGIONAL HEALTH",
        "Regional Health Authorities",
    ),
    (r"^REGIONAL HEALTH AUTHORIT", "Regional Health Authorities"),
    (r"^NATIONAL WATER COMMISSION", "National Water Commission"),
    (r"^PORT AUTHORITY|^THE PORT AUTHORITY", "Port Authority of Jamaica"),
    (r"^PETROJAM", "Petrojam Limited"),
    (r"^NATIONAL HOUSING TRUST", "National Housing Trust"),
    (r"^JAMAICA SOCIAL INVESTMENT FUND", "Jamaica Social Investment Fund"),
    (r"^URBAN DEVELOPMENT CORPORATION", "Urban Development Corporation (UDC)"),
    (r"^DEVELOPMENT BANK OF JAMAICA", "Development Bank of Jamaica"),
    (r"^NATIONAL ROAD OPERATING", "National Road Operating & Constructing Company (NROC)"),
    (r"^NATIONAL WORKS AGENCY", "National Works Agency"),
    (r"^MINISTRY OF TRANSPORT|^MINISTRY OF WORKS", "Ministry of Transport and Works"),
    (r"^MINISTRY OF LOCAL GOVERNMENT", "Ministry of Local Government"),
    (r"^MINISTRY OF FINANCE", "Ministry of Finance and Planning"),
    (r"^MINISTRY OF AGRICULTURE", "Ministry of Agriculture and Fisheries"),
    (r"^MINISTRY OF NATIONAL SECURITY", "Ministry of National Security"),
    (r"^MINISTRY OF JUSTICE|^MINISTRY OF LEGAL", "Ministry of Justice"),
    (r"^MINISTRY OF LABOUR", "Ministry of Labour and Social Security"),
    (r"^MINISTRY OF TOURISM", "Ministry of Tourism"),
    (r"^MINISTRY OF FOREIGN AFFAIRS", "Ministry of Foreign Affairs and Foreign Trade"),
    (r"^MINISTRY OF INDUSTRY|^MINISTRY OF COMMERCE", "Ministry of Industry, Investment and Commerce"),
    (r"^MINISTRY OF SCIENCE|^MINISTRY OF ENERGY|^MINISTRY OF MINING", "Ministry of Science, Energy and Technology"),
    (r"^MINISTRY OF WATER|^MINISTRY OF HOUSING", "Ministry of Water and Housing"),
    (r"^MINISTRY OF YOUTH|^MINISTRY OF CULTURE|^MINISTRY OF WOMEN", "Ministry of Youth and Culture"),
    (r"^MINISTRY OF PUBLIC SERVICE", "Ministry of Public Service"),
    (r"^MINISTRY OF INFORMATION", "Ministry of Information"),
    (r"^AIR JAMAICA", "Air Jamaica"),
    (r"^NATIONAL HEALTH FUND", "National Health Fund"),
    (r"^HUMAN EMPLOYMENT AND RESOURCE TRAINING|^HEART", "HEART Trust/NTA"),
    (r"^NATIONAL SOLID WASTE", "National Solid Waste Management Authority (NSWMA)"),
    (r"^BANK OF JAMAICA", "Bank of Jamaica"),
    (r"^JAMAICA TOURIST BOARD", "Jamaica Tourist Board"),
    (r"^POST AND TELECOMMUNICATIONS", "Post and Telecommunications Department"),
    (r"^FACTORIES CORPORATION", "Factories Corporation of Jamaica"),
    (r"^HOUSING AGENCY OF JAMAICA", "Housing Agency of Jamaica"),
    (r"^AIRPORT AUTHORITY|^AIRPORTS AUTHORITY", "Airports Authority of Jamaica"),
    (r"^NORMAN MANLEY INTERNATIONAL AIRPORT", "Norman Manley International Airport"),
    (r"^WIGTON WINDFARM", "Wigton Windfarm Limited"),
    (r"^FISCAL SERVICES", "Fiscal Services Limited"),
    (r"^JAMAICA CIVIL AVIATION", "Jamaica Civil Aviation Authority"),
    (r"^OFFICE OF THE PRIME MINISTER|^JAMAICA CRICKET 2007", "Office of the Prime Minister"),
    (r"^OFFICE OF THE CABINET", "Office of the Cabinet"),
]

CONTRACTOR_ALIASES = {
    "BOUYGUES TRAVAUX PUBLICS S A": "Bouygues Travaux Publics",
    "BOUYGUES TRAVAUX PUBLIC": "Bouygues Travaux Publics",
    "BOUYGUES BATIMENT INTERNATIONAL": "Bouygues Bâtiment International",
    "E PIHL AND SON A S": "E. Pihl & Son A.S.",
    "E PIHL AND SONS A S": "E. Pihl & Son A.S.",
    "SURREY PAVING AND AGGREGATE CO LTD": "Surrey Paving & Aggregate Co. Ltd.",
    "SURREY PAVING AND AGGREGATE LIMITED": "Surrey Paving & Aggregate Co. Ltd.",
    "SURREY PAVING AND AGGREGATE COMPANY LIMITED": "Surrey Paving & Aggregate Co. Ltd.",
    "ASHTROM BUILDING SYSTEMS LTD": "Ashtrom Building Systems Ltd.",
    "ASHTROM BUILDING SYSTEMS": "Ashtrom Building Systems Ltd.",
    "ASHTROM BUILDING SYSTEMS LIMITED": "Ashtrom Building Systems Ltd.",
    "ALCAR CONSTRUCTION AND HAULAGE CO LTD": "Alcar Construction & Haulage Co. Ltd.",
    "ALCAR CONSTRUCTION AND HAULAGE COMPANY LIMITED": "Alcar Construction & Haulage Co. Ltd.",
    "CARIB LPG TRADING LTD": "Carib LPG Trading Ltd.",
    "CARIB LPG TRADING LIMITED": "Carib LPG Trading Ltd.",
    "Y P SEATON AND ASSOCIATES COMPANY LTD": "Y.P. Seaton & Associates Co. Ltd.",
    "Y P SEATON AND ASSOCIATES COMPANY LIMITED": "Y.P. Seaton & Associates Co. Ltd.",
    "HDB CONSTRUCTION LIMITED": "HDB Construction Ltd.",
    "H D B CONSTRUCTION LIMITED": "HDB Construction Ltd.",
    "SHANGHAI ZHENHUA PORT MACHINERY COMPANY LIMITED ZPMC": "Shanghai Zhenhua Port Machinery Co. Ltd. (ZPMC)",
    "SHANGHAI ZHENHUA PORT MACHINERY COMPANY LIMITED": "Shanghai Zhenhua Port Machinery Co. Ltd. (ZPMC)",
    "KIER CONSTRUCTION LIMITED": "Kier Construction Ltd.",
    "KEIR CONSTRUCTION LIMITED": "Kier Construction Ltd.",
    "CONSTRUCTION SOLUTIONS LIMITED": "Construction Solutions Ltd.",
    "CONSTRUCTION SOLUTIONS LTD": "Construction Solutions Ltd.",
    "TANKWELD LIMITED": "Tankweld Ltd.",
    "TANKWELD CONSTRUCTION CO LTD": "Tankweld Ltd.",
    "BUILD RITE CONSTRUCTION CO LTD": "Build Rite Construction Co. Ltd.",
    "M AND M JAMAICA LIMITED": "M&M Jamaica Ltd.",
    "M AND M CONSTRUCTION LIMITED": "M&M Jamaica Ltd.",
    "IBM WORLD TRADE CORPORATION": "IBM World Trade Corporation",
    "DELL WORLD TRADE CORPORATION": "Dell World Trade Corporation",
    "TOYOTA JAMAICA LIMITED": "Toyota Jamaica Ltd.",
    "ILLUMINAT JAMAICA LIMITED": "Illuminat (Jamaica) Ltd.",
    "ALLIED PROTECTION LIMITED": "Allied Protection Ltd.",
    "ALLIED INSURANCE BROKERS LIMITED": "Allied Insurance Brokers Ltd.",
    "GUARDSMAN LIMITED": "Guardsman Ltd.",
    "BACCHUS ENGINEERING WORKS LIMITED": "Bacchus Engineering Works Ltd.",
    "D BISASOR AND ASSOCIATES LTD": "D. Bisasor & Associates Ltd.",
    "D BISASOR AND ASSOCIATES LIMITED": "D. Bisasor & Associates Ltd.",
    "FUJITSU TRANSACTION SOLUTIONS JA LIMITED": "Fujitsu Transaction Solutions (JA) Ltd.",
}

ACRONYMS = {
    "IBM", "LPG", "JPS", "NWC", "NHT", "UDC", "UWI", "UTECH", "HEART", "NTA",
    "BP", "EPIC", "ZPMC", "HDB", "SWC", "DBJ", "PAJ", "CHASE", "TEF", "BOJ",
    "EU", "CDB", "IADB", "IBRD", "GOJ", "PCJ", "NHF", "NROC", "M&M", "LLC",
    "PLC", "GMBH", "SAS", "AS", "SA",
}
SMALL_WORDS = {"and", "of", "the", "for", "to", "in", "on", "at", "by"}


# ---------------------------------------------------------------------------
# Cleaning helpers
# ---------------------------------------------------------------------------

def clean_text(value) -> str | None:
    """Collapse whitespace and treat blank/nan sentinels as missing."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    text = str(value).replace("\u00a0", " ")
    text = re.sub(r"\s+", " ", text).strip()
    if text.lower() in {"", "nan", "none", "null"}:
        return None
    return text


def normalise_key(value: str) -> str:
    text = value.upper().replace("&", " AND ")
    text = re.sub(r"[^A-Z0-9 ]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def smart_title(value: str) -> str:
    """A conservative title-case used only when the source is all caps."""
    if not value:
        return "Not disclosed"
    if not value.isupper():
        return value
    words = []
    for word in value.split():
        bare = re.sub(r"[^A-Za-z0-9&.]", "", word)
        if bare.upper() in ACRONYMS:
            words.append(word.upper())
        elif word.lower() in SMALL_WORDS and words:
            words.append(word.lower())
        else:
            words.append(word.capitalize())
    return " ".join(words)


def canonical_agency(value) -> tuple[str, str | None]:
    raw = clean_text(value)
    if raw is None:
        return "Not disclosed", None
    key = normalise_key(raw)
    for pattern, canonical in AGENCY_RULES:
        if re.match(pattern, key):
            return canonical, raw
    return smart_title(raw), raw


def canonical_contractor(value) -> tuple[str, str | None]:
    raw = clean_text(value)
    if raw is None:
        return "Not disclosed", None
    key = normalise_key(raw)
    if key in CONTRACTOR_ALIASES:
        return CONTRACTOR_ALIASES[key], raw
    return smart_title(raw), raw


def normalise_method(value) -> tuple[str, str, str, str | None]:
    raw = clean_text(value)
    if raw is None:
        return "Not specified", "Unknown", "Not specified", None
    code = re.sub(r"[^A-Z]", "", raw.upper())
    if code in METHOD_LABELS:
        label = METHOD_LABELS[code]
    else:
        code = "Unknown"
        label = "Not specified"
    if code in OPEN_METHODS:
        competition = "Open competition"
    elif code in RESTRICTED_METHODS:
        competition = "Restricted competition"
    elif code in DIRECT_METHODS:
        competition = "Direct / sole source"
    else:
        competition = "Not specified"
    return label, code, competition, raw


def funding_label(fund_raw: str | None) -> str:
    if fund_raw is None:
        return "Unknown"
    if re.search(r"\bGOJ\b", fund_raw.upper()):
        return "GOJ"
    return "Non-GOJ"


def fund_group(fund_raw: str | None) -> str:
    if fund_raw is None:
        return "Not disclosed"
    key = normalise_key(fund_raw)
    if re.search(r"\bGOJ\b", key):
        return FUND_GROUPS["GOJ"]
    if key in FUND_GROUPS:
        return FUND_GROUPS[key]
    for code, label in sorted(FUND_GROUPS.items(), key=lambda item: len(item[0]), reverse=True):
        if key == code or key.startswith(code + " ") or key.startswith(code + "/"):
            return label
    return "Other / bilateral"


# ---------------------------------------------------------------------------
# Load and clean
# ---------------------------------------------------------------------------

def load_clean() -> pd.DataFrame:
    df = pd.read_csv(RAW_FILE, encoding="utf-8-sig")
    original_rows = len(df)

    df["date"] = pd.to_datetime(df["Date"], errors="coerce", utc=True).dt.tz_localize(None)
    df = df[df["date"].notna()].copy()

    agencies = df["Government Agency"].map(canonical_agency)
    df["agency"] = [item[0] for item in agencies]
    df["agency_raw"] = [item[1] for item in agencies]

    contractors = df["Contractor"].map(canonical_contractor)
    df["contractor"] = [item[0] for item in contractors]
    df["contractor_raw"] = [item[1] for item in contractors]

    df["fund_raw"] = df["Fund"].map(clean_text)
    df["funding"] = df["fund_raw"].map(funding_label)
    df["fund_group"] = df["fund_raw"].map(fund_group)

    methods = df["Procurement Method"].map(normalise_method)
    df["method"] = [item[0] for item in methods]
    df["method_code"] = [item[1] for item in methods]
    df["competition"] = [item[2] for item in methods]
    df["method_raw"] = [item[3] for item in methods]

    df["currency"] = df["Currency Unit"].map(clean_text).fillna("JMD")
    df["amount_jmd"] = pd.to_numeric(df["Jamaican Equivalent"], errors="coerce").fillna(0.0)
    df["description"] = df["Contract Description"].map(clean_text).fillna("")

    df["year"] = df["date"].dt.year.astype(int)
    df["quarter"] = df["date"].dt.quarter.astype(int)
    df["month"] = df["date"].dt.month.astype(int)
    df["is_zero_value"] = df["amount_jmd"] <= 0
    source_ids = df["ID"].map(lambda value: f"{value:g}" if pd.notna(value) else None)
    fallback_ids = pd.Series([f"row-{index + 1}" for index in range(len(df))], index=df.index)
    df["record_id"] = source_ids.where(source_ids.notna(), fallback_ids)
    df["duplicate_id"] = df["ID"].duplicated(keep=False) & df["ID"].notna()

    df = df.sort_values(["date", "amount_jmd"], ascending=[True, False]).reset_index(drop=True)

    clean_columns = [
        "record_id", "date", "year", "quarter", "month",
        "agency", "agency_raw", "contractor", "contractor_raw",
        "fund_raw", "fund_group", "funding",
        "method", "method_code", "competition", "method_raw",
        "currency", "amount_jmd", "description",
        "is_zero_value", "duplicate_id",
    ]
    clean = df[clean_columns].copy()
    clean.to_csv(DATA_DIR / "ncc_contracts_clean.csv", index=False)

    print(f"Cleaned {len(clean):,} of {original_rows:,} source rows")
    print(f"Coverage: {clean.date.min():%d %b %Y} -> {clean.date.max():%d %b %Y}")
    print(f"Canonical agencies: {clean.agency.nunique():,}; contractors: {clean.contractor.nunique():,}")
    return clean


# ---------------------------------------------------------------------------
# Metrics
# ---------------------------------------------------------------------------

def gini_coefficient(values) -> float:
    x = np.sort(np.asarray(values, dtype=float))
    if len(x) == 0 or x.sum() <= 0:
        return 0.0
    cumulative = np.cumsum(x)
    n = len(x)
    return float((n + 1 - 2 * (cumulative / cumulative[-1]).sum()) / n)


def concentration_metrics(df: pd.DataFrame) -> dict:
    values = np.sort(df["amount_jmd"].to_numpy(dtype=float))[::-1]
    total = float(values.sum())
    result = {"total_value": total, "contracts": int(len(values))}
    for n in (1, 5, 10, 20, 50, 100):
        result[f"top_{n}_share"] = float(values[:n].sum() / total * 100) if total else 0.0
    for pct in (1, 5, 10, 25):
        count = max(1, int(round(len(values) * pct / 100)))
        result[f"top_{pct}pct_share"] = float(values[:count].sum() / total * 100) if total else 0.0
    result["gini"] = gini_coefficient(values)
    return result


def share_of(total: float, value: float) -> float:
    return float(value / total * 100) if total else 0.0


def compute_metrics(df: pd.DataFrame) -> dict:
    total_value = float(df["amount_jmd"].sum())
    positive = df[df["amount_jmd"] > 0]
    n = len(df)

    # Executive summary -----------------------------------------------------
    summary = {
        "contracts": n,
        "total_value_jmd": total_value,
        "total_value_jmd_bn": total_value / 1e9,
        "median_contract_jmd": float(df["amount_jmd"].median()),
        "mean_contract_jmd": float(df["amount_jmd"].mean()),
        "agencies": int(df["agency"].nunique()),
        "contractors": int(df["contractor"].nunique()),
        "min_date": df["date"].min().strftime("%Y-%m-%d"),
        "max_date": df["date"].max().strftime("%Y-%m-%d"),
        "years_covered": int(df["year"].nunique()),
        "zero_value_contracts": int(df["is_zero_value"].sum()),
        "zero_value_pct": share_of(n, df["is_zero_value"].sum()),
        "duplicate_id_contracts": int(df["duplicate_id"].sum()),
        "missing_fund_pct": share_of(n, df["fund_raw"].isna().sum()),
        "missing_method_pct": share_of(n, df["method_raw"].isna().sum()),
        "missing_contractor_pct": share_of(n, df["contractor_raw"].isna().sum()),
        "missing_agency_pct": share_of(n, df["agency_raw"].isna().sum()),
        "known_funding_contracts": int((df["funding"] != "Unknown").sum()),
        "known_funding_pct": share_of(n, (df["funding"] != "Unknown").sum()),
        "positive_value_contracts": int(len(positive)),
    }

    # Funding ---------------------------------------------------------------
    funding = (
        df.groupby("funding")
        .agg(contracts=("amount_jmd", "size"), total=("amount_jmd", "sum"), median=("amount_jmd", "median"))
        .reset_index()
    )
    funding["value_share"] = funding["total"] / total_value * 100
    funding["count_share"] = funding["contracts"] / n * 100
    funding = funding.sort_values("total", ascending=False)

    fund_groups = (
        df.groupby("fund_group")
        .agg(contracts=("amount_jmd", "size"), total=("amount_jmd", "sum"))
        .sort_values("total", ascending=False)
        .reset_index()
    )
    fund_groups["value_share"] = fund_groups["total"] / total_value * 100

    # Agencies --------------------------------------------------------------
    agency = (
        df.groupby("agency")
        .agg(
            contracts=("amount_jmd", "size"),
            total=("amount_jmd", "sum"),
            median=("amount_jmd", "median"),
            mean=("amount_jmd", "mean"),
        )
        .sort_values("total", ascending=False)
    )
    agency["value_share"] = agency["total"] / total_value * 100
    disclosed = df[df["funding"] != "Unknown"]
    goj_value = disclosed[disclosed["funding"] == "GOJ"].groupby("agency")["amount_jmd"].sum()
    disclosed_value = disclosed.groupby("agency")["amount_jmd"].sum()
    agency["goj_share"] = (goj_value / disclosed_value * 100).reindex(agency.index)
    top_contractor = (
        df.groupby(["agency", "contractor"])["amount_jmd"].sum().reset_index()
        .sort_values(["agency", "amount_jmd"], ascending=[True, False])
        .drop_duplicates("agency")
        .set_index("agency")["contractor"]
    )
    agency["top_contractor"] = top_contractor
    agency_out = agency.reset_index()

    # Contractors -----------------------------------------------------------
    contractor = (
        df.groupby("contractor")
        .agg(
            contracts=("amount_jmd", "size"),
            total=("amount_jmd", "sum"),
            median=("amount_jmd", "median"),
            agencies=("agency", "nunique"),
        )
        .sort_values("total", ascending=False)
    )
    contractor["value_share"] = contractor["total"] / total_value * 100
    top_agency = (
        df.groupby(["contractor", "agency"])["amount_jmd"].sum().reset_index()
        .sort_values(["contractor", "amount_jmd"], ascending=[True, False])
        .drop_duplicates("contractor")
        .set_index("contractor")["agency"]
    )
    contractor["top_agency"] = top_agency
    contractor_out = contractor.reset_index()

    contractor_counts = df.groupby("contractor").size()
    bucket_labels = ["1 contract", "2-3 contracts", "4-9 contracts", "10+ contracts"]
    bucket_rows = []
    for label, mask in [
        (bucket_labels[0], contractor_counts == 1),
        (bucket_labels[1], contractor_counts.between(2, 3)),
        (bucket_labels[2], contractor_counts.between(4, 9)),
        (bucket_labels[3], contractor_counts >= 10),
    ]:
        names = contractor_counts[mask].index
        subset = df[df["contractor"].isin(names)]
        bucket_rows.append({
            "bucket": label,
            "contractors": int(len(names)),
            "contracts": int(len(subset)),
            "total": float(subset["amount_jmd"].sum()),
        })
    buckets = pd.DataFrame(bucket_rows)
    buckets["contractor_share"] = buckets["contractors"] / len(contractor_counts) * 100
    buckets["value_share"] = buckets["total"] / total_value * 100
    buckets["contract_share"] = buckets["contracts"] / n * 100

    # Procurement -----------------------------------------------------------
    method = (
        df.groupby("method")
        .agg(
            contracts=("amount_jmd", "size"),
            total=("amount_jmd", "sum"),
            median=("amount_jmd", "median"),
            mean=("amount_jmd", "mean"),
        )
        .sort_values("total", ascending=False)
    )
    method["value_share"] = method["total"] / total_value * 100
    method["count_share"] = method["contracts"] / n * 100
    method["competition"] = (
        df.groupby("method")["competition"].agg(lambda values: values.value_counts().idxmax())
    )
    method_out = method.reset_index()

    competition = (
        df.groupby("competition")
        .agg(contracts=("amount_jmd", "size"), total=("amount_jmd", "sum"))
        .reset_index()
    )
    competition["value_share"] = competition["total"] / total_value * 100
    competition["count_share"] = competition["contracts"] / n * 100

    # Yearly ----------------------------------------------------------------
    yearly = (
        df.groupby("year")
        .agg(
            contracts=("amount_jmd", "size"),
            total=("amount_jmd", "sum"),
            median=("amount_jmd", "median"),
            mean=("amount_jmd", "mean"),
        )
        .reset_index()
    )
    yearly["yoy_value_pct"] = yearly["total"].pct_change() * 100
    yearly["value_share"] = yearly["total"] / total_value * 100
    goj_year = df.assign(is_goj=(df["funding"] == "GOJ")).groupby("year")["is_goj"].mean() * 100
    yearly["goj_value_share"] = goj_year.values

    funding_year = (
        df.pivot_table(index="year", columns="funding", values="amount_jmd", aggfunc="sum", fill_value=0)
        .reindex(columns=["GOJ", "Non-GOJ", "Unknown"], fill_value=0)
        .reset_index()
    )

    top_agency_names = agency_out.head(12)["agency"].tolist()
    agency_year = (
        df[df["agency"].isin(top_agency_names)]
        .pivot_table(index="agency", columns="year", values="amount_jmd", aggfunc="sum", fill_value=0)
        .reindex(top_agency_names)
    )

    method_year = (
        df.pivot_table(index="year", columns="method", values="amount_jmd", aggfunc="sum", fill_value=0)
        .reset_index()
    )
    method_cols = [c for c in method_year.columns if c != "year"]
    method_year["_total"] = method_year[method_cols].sum(axis=1)
    for col in method_cols:
        method_year[col] = method_year[col] / method_year["_total"].replace(0, np.nan) * 100
    method_year = method_year.drop(columns="_total")

    quarterly = (
        df.assign(period=df["date"].dt.to_period("Q").astype(str))
        .groupby("period")
        .agg(contracts=("amount_jmd", "size"), total=("amount_jmd", "sum"))
        .reset_index()
    )

    # Top contracts ---------------------------------------------------------
    top_contracts = df.nlargest(20, "amount_jmd")[
        ["date", "agency", "contractor", "method", "fund_group", "funding", "currency", "amount_jmd", "description"]
    ].copy()
    top_contracts["date"] = top_contracts["date"].dt.strftime("%Y-%m-%d")

    # Data quality ----------------------------------------------------------
    quality = {
        "missing": [
            {"field": "Fund (funder)", "missing": int(df["fund_raw"].isna().sum()), "pct": share_of(n, df["fund_raw"].isna().sum())},
            {"field": "Procurement Method", "missing": int(df["method_raw"].isna().sum()), "pct": share_of(n, df["method_raw"].isna().sum())},
            {"field": "Contractor", "missing": int(df["contractor_raw"].isna().sum()), "pct": share_of(n, df["contractor_raw"].isna().sum())},
            {"field": "Government Agency", "missing": int(df["agency_raw"].isna().sum()), "pct": share_of(n, df["agency_raw"].isna().sum())},
        ],
        "currency": df["currency"].value_counts().rename_axis("currency").reset_index(name="contracts").to_dict("records"),
        "zero_value_contracts": int(df["is_zero_value"].sum()),
        "duplicate_id_contracts": int(df["duplicate_id"].sum()),
    }

    concentration = concentration_metrics(df)

    # Build JSON-friendly records ------------------------------------------
    records = []
    for row in df.itertuples(index=False):
        records.append({
            "id": str(row.record_id),
            "date": row.date.strftime("%Y-%m-%d"),
            "year": int(row.year),
            "quarter": int(row.quarter),
            "month": int(row.month),
            "agency": row.agency,
            "contractor": row.contractor,
            "fund": row.fund_group,
            "funding": row.funding,
            "method": row.method,
            "competition": row.competition,
            "currency": row.currency,
            "amount": float(row.amount_jmd),
            "description": (row.description or "")[:220],
        })

    metrics = {
        "generated_from": RAW_FILE.name,
        "summary": summary,
        "funding": funding.to_dict("records"),
        "fund_groups": fund_groups.head(20).to_dict("records"),
        "agencies": agency_out.head(30).to_dict("records"),
        "contractors": contractor_out.head(30).to_dict("records"),
        "contractor_buckets": buckets.to_dict("records"),
        "methods": method_out.to_dict("records"),
        "competition": competition.to_dict("records"),
        "yearly": yearly.to_dict("records"),
        "funding_year": funding_year.to_dict("records"),
        "agency_year": {
            "agencies": top_agency_names,
            "years": [int(y) for y in agency_year.columns],
            "values": agency_year.to_numpy().tolist(),
        },
        "method_year": method_year.to_dict("records"),
        "quarterly": quarterly.to_dict("records"),
        "top_contracts": top_contracts.to_dict("records"),
        "quality": quality,
        "concentration": concentration,
        "records": records,
    }
    return metrics


# ---------------------------------------------------------------------------
# Model benchmark
# ---------------------------------------------------------------------------

def build_model_results(df: pd.DataFrame) -> dict:
    from sklearn.compose import ColumnTransformer
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_score, recall_score
    from sklearn.model_selection import train_test_split
    from sklearn.neural_network import MLPClassifier
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import OneHotEncoder, StandardScaler
    from sklearn.tree import DecisionTreeClassifier

    data = df[df["funding"].isin(["GOJ", "Non-GOJ"])].copy()
    data["Year"] = data["year"]
    data["Month"] = data["month"]
    data["logAmount"] = np.log1p(data["amount_jmd"].clip(lower=0))
    data["Agency"] = data["agency"]
    data["Contractor"] = data["contractor"]
    data["Method"] = data["method"]
    target = (data["funding"] == "GOJ").astype(int)

    numeric = ["Year", "Month", "logAmount"]
    categorical = ["Method", "Agency", "Contractor"]

    def make_preprocessor(features):
        cats = [c for c in features if c in categorical]
        nums = [c for c in features if c in numeric]
        return ColumnTransformer([
            ("num", StandardScaler(), nums),
            ("cat", OneHotEncoder(handle_unknown="ignore", min_frequency=15), cats),
        ])

    def evaluate(features, estimator):
        X_train, X_test, y_train, y_test = train_test_split(
            data[features], target, test_size=0.30, random_state=42, stratify=target
        )
        pipeline = Pipeline([
            ("prep", make_preprocessor(features)),
            ("model", estimator),
        ])
        pipeline.fit(X_train, y_train)
        prediction = pipeline.predict(X_test)
        return {
            "accuracy": float(accuracy_score(y_test, prediction)),
            "macro_f1": float(f1_score(y_test, prediction, average="macro", zero_division=0)),
            "precision": float(precision_score(y_test, prediction, zero_division=0)),
            "recall": float(recall_score(y_test, prediction, zero_division=0)),
            "confusion": confusion_matrix(y_test, prediction, labels=[0, 1]).tolist(),
            "n_test": int(len(y_test)),
            "pipeline": pipeline,
            "y_test": y_test,
            "prediction": prediction,
        }

    feature_sets = {
        "Date + amount": ["Year", "Month", "logAmount"],
        "+ procurement": ["Year", "Month", "logAmount", "Method"],
        "+ agency": ["Year", "Month", "logAmount", "Method", "Agency"],
        "+ contractor": ["Year", "Month", "logAmount", "Method", "Agency", "Contractor"],
    }
    feature_results = []
    for name, features in feature_sets.items():
        result = evaluate(
            features,
            RandomForestClassifier(n_estimators=300, min_samples_leaf=3, random_state=42, n_jobs=-1),
        )
        feature_results.append({
            "feature_set": name,
            "accuracy": round(result["accuracy"], 4),
            "macro_f1": round(result["macro_f1"], 4),
        })

    all_features = feature_sets["+ contractor"]
    model_specs = {
        "Decision Tree (entropy)": DecisionTreeClassifier(
            criterion="entropy", max_depth=3, random_state=42
        ),
        "Decision Tree (gini)": DecisionTreeClassifier(
            criterion="gini", max_depth=3, random_state=42
        ),
        "Random Forest": RandomForestClassifier(
            n_estimators=300, min_samples_leaf=3, random_state=42, n_jobs=-1
        ),
        "Neural Network (MLP)": MLPClassifier(
            hidden_layer_sizes=(64, 32), max_iter=800, random_state=42, early_stopping=True
        ),
    }
    model_results = []
    best_result = None
    best_name = None
    for name, estimator in model_specs.items():
        result = evaluate(all_features, estimator)
        model_results.append({
            "model": name,
            "accuracy": round(result["accuracy"], 4),
            "macro_f1": round(result["macro_f1"], 4),
            "precision": round(result["precision"], 4),
            "recall": round(result["recall"], 4),
        })
        if best_result is None or result["accuracy"] > best_result["accuracy"]:
            best_result = result
            best_name = name

    # Feature importance for the best tree-based model: use a dedicated RF fit.
    rf_result = evaluate(
        all_features,
        RandomForestClassifier(n_estimators=300, min_samples_leaf=3, random_state=42, n_jobs=-1),
    )
    pipeline = rf_result["pipeline"]
    prep = pipeline.named_steps["prep"]
    names = prep.get_feature_names_out()
    importances = pipeline.named_steps["model"].feature_importances_
    grouped = {}
    for raw_name, importance in zip(names, importances):
        field = raw_name.split("__", 1)[1]
        if field.startswith("Agency_"):
            source = "Agency"
        elif field.startswith("Contractor_"):
            source = "Contractor"
        elif field.startswith("Method_"):
            source = "Procurement method"
        elif field in {"Year", "Month", "logAmount"}:
            source = {"logAmount": "Contract value (log)", "Year": "Year", "Month": "Month"}[field]
        else:
            source = field
        grouped[source] = grouped.get(source, 0.0) + float(importance)
    importance_rows = [
        {"feature": key, "importance": round(value * 100, 2)}
        for key, value in sorted(grouped.items(), key=lambda item: item[1], reverse=True)
    ]

    baseline = float(max(target.mean(), 1 - target.mean()))
    return {
        "target": "GOJ vs Non-GOJ funding (records with a disclosed funder only)",
        "n_known": int(len(data)),
        "n_unknown_excluded": int((df["funding"] == "Unknown").sum()),
        "goj_share": round(float(target.mean()) * 100, 2),
        "baseline_accuracy": round(baseline, 4),
        "test_size_pct": 30,
        "random_state": 42,
        "models": model_results,
        "best_model": best_name,
        "best_confusion": best_result["confusion"],
        "best_accuracy": round(best_result["accuracy"], 4),
        "feature_sets": feature_results,
        "feature_importance": importance_rows,
        "labels": ["Non-GOJ", "GOJ"],
        "notes": [
            "The original notebook filled 2,586 missing Fund values with 'GOJ', which inflated the GOJ class to 67.6%.",
            "This benchmark excludes records with no disclosed funder and uses a stratified, reproducible 70/30 split.",
            "Agency identity is a strong organisational signal; it should not be read as a causal driver of funding.",
        ],
    }


# ---------------------------------------------------------------------------
# Static figures
# ---------------------------------------------------------------------------

def style_axes(ax, grid_axis="y"):
    ax.grid(axis=grid_axis, color="#DDE5EC", linewidth=0.8, alpha=0.9)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("#B8C4CE")


def save_figure(fig, name):
    fig.savefig(FIG_DIR / name, dpi=190, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def make_figures(df: pd.DataFrame, metrics: dict) -> None:
    sns.set_theme(style="whitegrid", font_scale=1.0)
    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "axes.titleweight": "bold",
        "axes.titlesize": 13,
        "axes.labelsize": 10,
        "figure.facecolor": "white",
        "axes.facecolor": "white",
    })

    yearly = pd.DataFrame(metrics["yearly"])
    total = metrics["summary"]["total_value_jmd"]

    # 1. Annual value and volume -------------------------------------------
    fig, ax1 = plt.subplots(figsize=(11.5, 5.4))
    colors = [TEAL if y not in (2000, 2013) else "#A8B3BD" for y in yearly["year"]]
    ax1.bar(yearly["year"], yearly["total"] / 1e9, color=colors, width=0.72, label="Contract value (J$B)")
    ax1.set_ylabel("Contract value (J$ billion, nominal)")
    ax1.set_xlabel("")
    ax1.set_xticks(yearly["year"])
    ax1.tick_params(axis="x", rotation=0)
    style_axes(ax1)
    ax2 = ax1.twinx()
    ax2.plot(yearly["year"], yearly["contracts"], color=GOLD, marker="o", linewidth=2.2, label="Contracts")
    ax2.set_ylabel("Number of contracts", color=GOLD)
    ax2.tick_params(axis="y", colors=GOLD)
    ax2.grid(False)
    for side in ("top", "left"):
        ax2.spines[side].set_visible(False)
    fig.suptitle("Annual contract value and volume, 2000-2013", x=0.01, y=0.99,
                 ha="left", fontsize=15, fontweight="bold", color=NAVY)
    fig.text(0.01, 0.93, "Grey bars mark partial years (2000 starts in June; 2013 ends in October)",
             fontsize=8.5, color=SLATE)
    fig.tight_layout(rect=(0, 0, 1, 0.90))
    save_figure(fig, "01_annual_value_and_volume.png")

    # 2. Funding mix --------------------------------------------------------
    funding = pd.DataFrame(metrics["funding"])
    funding_year = pd.DataFrame(metrics["funding_year"])
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.2), gridspec_kw={"width_ratios": [1.45, 1]})
    ax = axes[0]
    ax.stackplot(
        funding_year["year"],
        [funding_year[c] / 1e9 for c in ["GOJ", "Non-GOJ", "Unknown"]],
        labels=["GOJ", "Non-GOJ", "Unknown"],
        colors=[FUNDING_COLORS["GOJ"], FUNDING_COLORS["Non-GOJ"], FUNDING_COLORS["Unknown"]],
        alpha=0.92,
    )
    ax.set_title("Funding mix by value")
    ax.set_ylabel("J$ billion (nominal)")
    ax.legend(loc="upper left", frameon=False, fontsize=8.5, ncol=3)
    ax.axvline(2007.5, color=CORAL, linestyle=":", linewidth=1.3)
    ax.text(2007.7, ax.get_ylim()[1] * 0.92, "Funder reporting\nstarts in 2008",
            fontsize=8, color=CORAL, va="top")
    style_axes(ax)

    ax = axes[1]
    ordered = funding.set_index("funding").reindex(["GOJ", "Non-GOJ", "Unknown"]).dropna(how="all")
    bars = ax.barh(
        ordered.index, ordered["total"] / 1e9,
        color=[FUNDING_COLORS.get(i, SLATE) for i in ordered.index],
    )
    ax.set_title("Total value by funding class")
    ax.set_xlabel("J$ billion")
    ax.invert_yaxis()
    style_axes(ax, "x")
    for bar, value, pct in zip(bars, ordered["total"] / 1e9, ordered["value_share"]):
        ax.text(value + max(ordered["total"] / 1e9) * 0.015, bar.get_y() + bar.get_height() / 2,
                f"J${value:,.1f}B  ({pct:.1f}%)", va="center", fontsize=8.5, color=NAVY)
    fig.suptitle("Who funds Jamaica's public contracts?", x=0.02, ha="left", fontsize=15, fontweight="bold", color=NAVY)
    fig.text(0.02, 0.915, "Funder reporting is largely absent before 2008, so the funding split is effectively a 2008-2013 view.",
             fontsize=8.5, color=SLATE)
    fig.tight_layout(rect=(0, 0, 1, 0.90))
    save_figure(fig, "02_funding_mix.png")

    # 3. Top agencies -------------------------------------------------------
    agents = pd.DataFrame(metrics["agencies"]).head(12).sort_values("total")
    fig, ax = plt.subplots(figsize=(11, 6))
    bars = ax.barh(agents["agency"], agents["total"] / 1e9, color=TEAL, alpha=0.9)
    ax.set_title("Top 12 government agencies by contract value")
    ax.set_xlabel("J$ billion (nominal)")
    style_axes(ax, "x")
    for bar, value, count, share in zip(bars, agents["total"] / 1e9, agents["contracts"], agents["value_share"]):
        ax.text(value + agents["total"].max() / 1e9 * 0.012, bar.get_y() + bar.get_height() / 2,
                f"J${value:,.1f}B · {contract_count_label(count)} · {share:.1f}%",
                va="center", fontsize=8.5, color=NAVY)
    ax.margins(x=0.18)
    save_figure(fig, "03_top_agencies.png")

    # 4. Procurement mix ----------------------------------------------------
    methods = pd.DataFrame(metrics["methods"])
    stated_total = methods.loc[methods["method"] != "Not specified", "total"].sum()
    methods = methods[methods["method"] != "Not specified"].head(8)
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.8), gridspec_kw={"width_ratios": [1, 1.25]})
    ax = axes[0]
    wedges, _, autotexts = ax.pie(
        methods["total"],
        colors=[METHOD_COLORS.get(m, SLATE) for m in methods["method"]],
        startangle=90,
        autopct=lambda pct: f"{pct:.0f}%" if pct >= 4 else "",
        pctdistance=0.78,
        wedgeprops=dict(width=0.38, edgecolor="white"),
    )
    for text in autotexts:
        text.set_color("white")
        text.set_fontsize(8.5)
        text.set_fontweight("bold")
    ax.text(0, 0, f"J${stated_total/1e9:,.1f}B", ha="center", va="center", fontsize=15, fontweight="bold", color=NAVY)
    ax.text(0, -0.13, "value with stated method", ha="center", va="center", fontsize=8.5, color=SLATE)
    ax.set_title("Value share by procurement method")
    fig.text(0.02, 0.905,
             "Excludes the 47.6% of contract value with no stated procurement method.",
             fontsize=8.5, color=SLATE)

    ax = axes[1]
    ordered = methods.sort_values("median")
    bars = ax.barh(ordered["method"], ordered["median"] / 1e6, color=[METHOD_COLORS.get(m, SLATE) for m in ordered["method"]])
    ax.set_title("Median contract size by method")
    ax.set_xlabel("J$ million")
    style_axes(ax, "x")
    for bar, value in zip(bars, ordered["median"] / 1e6):
        ax.text(value + ordered["median"].max() / 1e6 * 0.02, bar.get_y() + bar.get_height() / 2,
                f"J${value:,.1f}M", va="center", fontsize=8.5)
    ax.margins(x=0.22)
    fig.suptitle("Procurement routes: value concentration vs typical deal size", x=0.02, ha="left",
                 fontsize=15, fontweight="bold", color=NAVY)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    save_figure(fig, "04_procurement_mix.png")

    # 5. Contractor concentration ------------------------------------------
    contractors = pd.DataFrame(metrics["contractors"]).head(10).sort_values("total")
    values = np.sort(df["amount_jmd"].to_numpy(dtype=float))[::-1]
    cumulative = np.cumsum(values) / values.sum() * 100
    ranks = np.arange(1, len(values) + 1) / len(values) * 100

    fig, axes = plt.subplots(1, 2, figsize=(13, 5.6), gridspec_kw={"width_ratios": [1.1, 1]})
    ax = axes[0]
    bars = ax.barh(contractors["contractor"], contractors["total"] / 1e9, color=GOLD)
    ax.set_title("Top 10 contractors by value")
    ax.set_xlabel("J$ billion (nominal)")
    style_axes(ax, "x")
    for bar, value, count in zip(bars, contractors["total"] / 1e9, contractors["contracts"]):
        ax.text(value + contractors["total"].max() / 1e9 * 0.015, bar.get_y() + bar.get_height() / 2,
                f"J${value:,.1f}B · {contract_count_label(count)}", va="center", fontsize=8.5)
    ax.margins(x=0.26)

    ax = axes[1]
    ax.plot(ranks, cumulative, color=TEAL, linewidth=2.4)
    ax.fill_between(ranks, cumulative, color=TEAL, alpha=0.10)
    ax.plot([0, 100], [0, 100], linestyle="--", color=SLATE, linewidth=1)
    for pct in (1, 5, 10, 25):
        idx = max(0, int(len(values) * pct / 100) - 1)
        ax.scatter([pct], [cumulative[idx]], color=CORAL, zorder=4, s=28)
        ax.annotate(f"top {pct}% = {cumulative[idx]:.0f}%", (pct, cumulative[idx]),
                    textcoords="offset points", xytext=(7, -13), fontsize=8, color=CORAL)
    ax.set_title("Contract value concentration (Pareto curve)")
    ax.set_xlabel("Largest contracts (%)")
    ax.set_ylabel("Cumulative value (%)")
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 101)
    style_axes(ax)
    fig.suptitle("Contractor landscape and value concentration", x=0.02, ha="left",
                 fontsize=15, fontweight="bold", color=NAVY)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    save_figure(fig, "05_contractor_concentration.png")

    # 6. Agency-year heatmap ------------------------------------------------
    data = metrics["agency_year"]
    matrix = pd.DataFrame(data["values"], index=data["agencies"], columns=data["years"]) / 1e9
    fig, ax = plt.subplots(figsize=(12, 6.2))
    sns.heatmap(matrix, cmap="YlGnBu", linewidths=0.4, linecolor="white", ax=ax,
                cbar_kws={"label": "J$ billion"})
    ax.set_title("Top 12 agencies: contract value by year (J$B, nominal)")
    ax.set_xlabel("")
    ax.set_ylabel("")
    ax.tick_params(axis="x", rotation=0, labelsize=8.5)
    ax.tick_params(axis="y", rotation=0, labelsize=8.5)
    save_figure(fig, "06_agency_year_heatmap.png")

    # 7. Contract size distribution -----------------------------------------
    positive = df[df["amount_jmd"] > 0]
    methods_order = positive.groupby("method")["amount_jmd"].median().sort_values(ascending=False).index.tolist()
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.4), gridspec_kw={"width_ratios": [1, 1.15]})
    ax = axes[0]
    ax.hist(np.log10(positive["amount_jmd"]), bins=40, color=TEAL, alpha=0.85)
    ax.set_title("Distribution of contract values")
    ax.set_xlabel("Contract value (J$, log scale)")
    ax.set_ylabel("Contracts")
    ax.set_xticks([6, 7, 8, 9])
    ax.set_xticklabels(["1M", "10M", "100M", "1B"])
    median_value = positive["amount_jmd"].median()
    ax.axvline(np.log10(median_value), color=CORAL, linestyle="--", linewidth=1.2)
    ax.annotate(f"median J${median_value/1e6:,.1f}M", (np.log10(median_value), ax.get_ylim()[1] * 0.92),
                xytext=(6, 0), textcoords="offset points", fontsize=8, color=CORAL)
    style_axes(ax)

    ax = axes[1]
    sns.boxplot(data=positive, x="amount_jmd", y="method", order=methods_order,
                color=TEAL, fliersize=2, linewidth=1, ax=ax)
    ax.set_xscale("log")
    ax.set_title("Contract value spread by procurement method")
    ax.set_xlabel("J$ (log scale)")
    ax.set_ylabel("")
    ax.tick_params(axis="y", labelsize=8.5)
    style_axes(ax, "x")
    fig.suptitle("Most awards are small; a handful of mega-contracts dominate the total",
                 x=0.02, ha="left", fontsize=15, fontweight="bold", color=NAVY)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    save_figure(fig, "07_contract_size.png")

    # 8. Data quality -------------------------------------------------------
    quality = pd.DataFrame(metrics["quality"]["missing"])
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.8), gridspec_kw={"width_ratios": [1.2, 1]})
    ax = axes[0]
    bars = ax.barh(quality["field"], quality["pct"], color=[CORAL, CORAL, GOLD, MINT])
    ax.set_title("Missing values by field")
    ax.set_xlabel("% of records")
    ax.invert_yaxis()
    ax.set_xlim(0, 100)
    style_axes(ax, "x")
    for bar, pct, count in zip(bars, quality["pct"], quality["missing"]):
        ax.text(pct + 1.5, bar.get_y() + bar.get_height() / 2, f"{pct:.1f}% ({count:,})",
                va="center", fontsize=8.5)

    ax = axes[1]
    currency = pd.DataFrame(metrics["quality"]["currency"])
    jmd_count = int(currency.loc[currency["currency"] == "JMD", "contracts"].sum())
    usd_count = int(currency.loc[currency["currency"] == "USD", "contracts"].sum())
    other_count = int(currency["contracts"].sum() - jmd_count - usd_count)
    ax.pie([jmd_count, usd_count, other_count], labels=["JMD", "USD", "Other*"],
           autopct=lambda pct: f"{pct:.1f}%", startangle=90,
           colors=[TEAL, GOLD, SLATE],
           wedgeprops=dict(width=0.4, edgecolor="white"), textprops={"fontsize": 8.5})
    ax.set_title("Original contract currency")
    ax.text(0, -1.32, "* GBP, CAD, EUR, CHF", ha="center", fontsize=8, color=SLATE)

    fig.suptitle("Data quality: funder and method disclosure are the binding constraints",
                 x=0.02, ha="left", fontsize=15, fontweight="bold", color=NAVY)
    fig.text(0.02, 0.915, "All 2000-2007 records lack a funder; 41.5% of all records lack a procurement method.",
             fontsize=8.5, color=SLATE)
    fig.tight_layout(rect=(0, 0, 1, 0.90))
    save_figure(fig, "08_data_quality.png")

    # 9. Model benchmark ----------------------------------------------------
    models = pd.DataFrame(metrics["models"]["models"])
    feature_sets = pd.DataFrame(metrics["models"]["feature_sets"])
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.4), gridspec_kw={"width_ratios": [1.25, 1]})
    ax = axes[0]
    x = np.arange(len(models))
    width = 0.36
    ax.bar(x - width / 2, models["accuracy"] * 100, width, color=TEAL, label="Accuracy")
    ax.bar(x + width / 2, models["macro_f1"] * 100, width, color=GOLD, label="Macro F1")
    ax.axhline(metrics["models"]["baseline_accuracy"] * 100, color=CORAL, linestyle="--", linewidth=1.3,
               label="Majority baseline")
    ax.set_xticks(x)
    ax.set_xticklabels(models["model"], rotation=18, ha="right", fontsize=8.5)
    ax.set_ylim(40, 90)
    ax.set_ylabel("%")
    ax.set_title("Model comparison (held-out 30%)")
    ax.legend(frameon=False, fontsize=8.5)
    style_axes(ax)

    ax = axes[1]
    bars = ax.barh(feature_sets["feature_set"], feature_sets["accuracy"] * 100, color=TEAL)
    ax.axvline(metrics["models"]["baseline_accuracy"] * 100, color=CORAL, linestyle="--", linewidth=1.3)
    ax.set_xlim(40, 90)
    ax.set_xlabel("Accuracy (%)")
    ax.set_title("Incremental value of feature groups")
    style_axes(ax, "x")
    for bar, value in zip(bars, feature_sets["accuracy"] * 100):
        ax.text(value + 0.8, bar.get_y() + bar.get_height() / 2, f"{value:.1f}%", va="center", fontsize=8.5)
    fig.suptitle("Funding source is predictable mainly through agency identity",
                 x=0.02, ha="left", fontsize=15, fontweight="bold", color=NAVY)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    save_figure(fig, "09_model_benchmark.png")

    # 10. Competition profile ----------------------------------------------
    competition = pd.DataFrame(metrics["competition"]).set_index("competition").reindex(
        ["Open competition", "Restricted competition", "Direct / sole source", "Not specified"]
    ).dropna(how="all").reset_index()
    fig, ax = plt.subplots(figsize=(9.5, 5.2))
    bars = ax.barh(competition["competition"], competition["total"] / 1e9,
                   color=[COMPETITION_COLORS.get(c, SLATE) for c in competition["competition"]])
    ax.set_title("Contract value by competition profile")
    ax.set_xlabel("J$ billion (nominal)")
    style_axes(ax, "x")
    for bar, value, pct, count in zip(bars, competition["total"] / 1e9,
                                      competition["value_share"], competition["contracts"]):
        ax.text(value + competition["total"].max() / 1e9 * 0.02, bar.get_y() + bar.get_height() / 2,
                f"J${value:,.1f}B · {pct:.1f}% · {contract_count_label(count)}", va="center", fontsize=8.5)
    ax.margins(x=0.25)
    save_figure(fig, "10_competition_profile.png")

    print(f"Wrote {len(list(FIG_DIR.glob('*.png')))} figures to {FIG_DIR}")


# ---------------------------------------------------------------------------
# Executive summary
# ---------------------------------------------------------------------------

def money_bn(value):
    return f"J${value/1e9:,.2f}B"


def money_m(value):
    return f"J${value/1e6:,.2f}M"


def contract_count_label(count) -> str:
    n = int(count)
    return f"{n:,} contract" + ("" if n == 1 else "s")


def build_report(metrics: dict) -> str:
    s = metrics["summary"]
    c = metrics["concentration"]
    missing = {row["field"]: row for row in metrics["quality"]["missing"]}
    funding = {row["funding"]: row for row in metrics["funding"]}
    agencies = metrics["agencies"]
    contractors = metrics["contractors"]
    methods = [m for m in metrics["methods"] if m["method"] != "Not specified"]
    competition = {row["competition"]: row for row in metrics["competition"]}
    yearly = metrics["yearly"]
    peak = max(yearly, key=lambda row: row["total"])
    latest = yearly[-1]
    first_full = next(row for row in yearly if row["year"] == 2001)
    direct = competition.get("Direct / sole source", {"value_share": 0, "contracts": 0})
    open_comp = competition.get("Open competition", {"value_share": 0, "contracts": 0})
    restricted = competition.get("Restricted competition", {"value_share": 0, "contracts": 0})
    unspecified = competition.get("Not specified", {"value_share": 0, "contracts": 0})
    top_agency = agencies[0]
    top_contractor = contractors[0]
    top_method = methods[0]
    models = metrics["models"]
    rf = next(m for m in models["models"] if m["model"] == "Random Forest")
    dt_entropy = next(m for m in models["models"] if "entropy" in m["model"])
    dt_gini = next(m for m in models["models"] if "gini" in m["model"])
    mlp = next(m for m in models["models"] if "MLP" in m["model"])
    agency_features = next(f for f in models["feature_sets"] if f["feature_set"] == "+ agency")
    base_features = next(f for f in models["feature_sets"] if f["feature_set"] == "Date + amount")

    top_agency_total = top_agency["total"] / 1e9
    top_contractor_total = top_contractor["total"] / 1e9

    lines = [
        "# NCC Government Contracts: Executive Analysis",
        "",
        f"**Prepared:** December 2026  ",
        f"**Data coverage:** {s['min_date']} to {s['max_date']} · {s['contracts']:,} contracts · {s['agencies']:,} agencies · {s['contractors']:,} contractors  ",
        f"**Total contract value:** {money_bn(s['total_value_jmd'])} (nominal Jamaican dollars, not inflation-adjusted)",
        "",
        "> This rebuild replaces the original 2019 notebook's ad-hoc cleaning with an auditable pipeline. "
        "The raw CSV is preserved; the cleaned data, dashboard, figures and this report are regenerated by "
        "`analysis/ncc_pipeline.py` and `analysis/build_dashboard.py`.",
        "",
        "## 1. At a glance",
        "",
        "| Indicator | Value |",
        "|---|---:|",
        f"| Contracts | {s['contracts']:,} |",
        f"| Total contract value | {money_bn(s['total_value_jmd'])} |",
        f"| Median contract | {money_m(s['median_contract_jmd'])} |",
        f"| Mean contract | {money_m(s['mean_contract_jmd'])} |",
        f"| Largest single contract | {money_bn(metrics['top_contracts'][0]['amount_jmd'])} |",
        f"| GOJ share of all contract value | {funding['GOJ']['value_share']:.1f}% |",
        f"| GOJ share of disclosed value | {funding['GOJ']['value_share']/(funding['GOJ']['value_share']+funding['Non-GOJ']['value_share'])*100:.1f}% |",
        f"| Non-GOJ share of all value | {funding['Non-GOJ']['value_share']:.1f}% |",
        f"| Funder not disclosed | {funding['Unknown']['value_share']:.1f}% of value ({s['missing_fund_pct']:.1f}% of records) |",
        f"| Funder reporting begins | 2008 (98.6% of 2000-2007 records lack a funder) |",
        f"| Top 10% of contracts | {c['top_10pct_share']:.1f}% of total value |",
        f"| Top 1% of contracts | {c['top_1pct_share']:.1f}% of total value |",
        f"| Direct / sole-source value | {direct['value_share']:.1f}% |",
        f"| Open-competition value | {open_comp['value_share']:.1f}% |",
        "",
        "## 2. What the data says",
        "",
        f"**1. A small number of awards carry most of the money.** The top 1% of contracts "
        f"({max(1, int(round(s['contracts']*0.01))):,} awards) account for {c['top_1pct_share']:.1f}% of value; "
        f"the top 10% account for {c['top_10pct_share']:.1f}%. The single largest contract is "
        f"{money_bn(metrics['top_contracts'][0]['amount_jmd'])}. Contract-size analysis should therefore use "
        "medians and log scales, not averages alone.",
        "",
        f"**2. Spending is concentrated in a handful of agencies.** {top_agency['agency']} leads with "
        f"{money_bn(top_agency['total'])} ({top_agency['value_share']:.1f}% of value) across "
        f"{int(top_agency['contracts']):,} contracts. The top five agencies account for "
        f"{sum(a['value_share'] for a in agencies[:5]):.1f}% of total value. Agency-level drill-down is the "
        "most useful lens for budget oversight.",
        "",
        f"**3. Funding is only partly transparent - and the gap is structural.** {s['missing_fund_pct']:.1f}% of "
        f"records have no funder and {s['missing_method_pct']:.1f}% have no procurement method. Critically, "
        "2,585 of the 2,622 records dated before 2008 have no funder; disclosure only becomes usable in 2008. "
        f"Among records with a disclosed funder, GOJ accounts for "
        f"{funding['GOJ']['value_share']/ (funding['GOJ']['value_share']+funding['Non-GOJ']['value_share'])*100:.1f}% "
        "of disclosed value. The original notebook silently converted every missing funder to GOJ, which "
        "made '2000-2007' effectively synonymous with the GOJ class and distorted both the target and the model results.",
        "",
        f"**4. Procurement is dominated by selective and sole-source routes.** "
        f"{top_method['method']} is the largest method by value ({top_method['value_share']:.1f}%), followed by "
        f"{methods[1]['method']} ({methods[1]['value_share']:.1f}%). Direct/sole-source routes account for "
        f"{direct['value_share']:.1f}% of value across {int(direct['contracts']):,} awards, while open competition "
        f"accounts for {open_comp['value_share']:.1f}% of value. Restricted competition accounts for "
        f"{restricted['value_share']:.1f}%, and {unspecified['value_share']:.1f}% of value has no stated method.",
        "",
        f"**5. The contractor market is broad but top-heavy.** {s['contractors']:,} distinct contractors appear, "
        f"yet the top contractor, {top_contractor['contractor']}, accounts for J${top_contractor_total:.2f}B "
        f"({top_contractor['value_share']:.1f}% of value) from {int(top_contractor['contracts'])} awards. "
        f"The top 10 contractors account for {sum(x['value_share'] for x in contractors[:10]):.1f}% of value. "
        "This is moderately concentrated, not a pure oligopoly, but repeat winners matter.",
        "",
        f"**6. Activity peaked in {peak['year']}.** {peak['year']} recorded {int(peak['contracts']):,} contracts "
        f"worth {money_bn(peak['total'])}. The latest year, {latest['year']}, is partial (ends 30 October) and "
        f"covers {int(latest['contracts']):,} contracts worth {money_bn(latest['total'])}. 2000 and 2013 should "
        "not be compared directly with full years.",
        "",
        "## 3. Drill-down highlights",
        "",
        "### Agencies",
        "",
        "| Agency | Contracts | Total value | Median | Share of value | GOJ share of disclosed value | Top contractor |",
        "|---|---:|---:|---:|---:|---:|---|",
    ]
    for a in agencies[:10]:
        goj = a["goj_share"]
        goj_text = "—" if pd.isna(goj) else f"{goj:.0f}%"
        lines.append(
            f"| {a['agency']} | {int(a['contracts']):,} | {money_bn(a['total'])} | {money_m(a['median'])} | "
            f"{a['value_share']:.1f}% | {goj_text} | {a['top_contractor']} |"
        )
    lines += [
        "",
        "The agency table is the strongest operational drill-down: it combines volume, value, typical deal size, "
        "funding mix and the agency's largest contractor. In the dashboard, clicking an agency bar filters every "
        "chart to that agency.",
        "",
        "### Contractors",
        "",
        "| Contractor | Contracts | Total value | Median | Agencies served | Share of value |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for x in contractors[:10]:
        lines.append(
            f"| {x['contractor']} | {int(x['contracts'])} | {money_bn(x['total'])} | {money_m(x['median'])} | "
            f"{int(x['agencies'])} | {x['value_share']:.1f}% |"
        )
    lines += [
        "",
        "### Procurement",
        "",
        "| Method | Contracts | Total value | Median | Share of value | Competition profile |",
        "|---|---:|---:|---:|---:|---|",
    ]
    for m in methods[:8]:
        lines.append(
            f"| {m['method']} | {int(m['contracts']):,} | {money_bn(m['total'])} | {money_m(m['median'])} | "
            f"{m['value_share']:.1f}% | {m.get('competition', '—')} |"
        )
    lines += [
        "",
        "## 4. Model findings: better than the original, but modest",
        "",
        f"The target is **GOJ vs Non-GOJ funding** for the {models['n_known']:,} records with a disclosed funder "
        f"(all from 2008 onward). The majority-class baseline is **{models['baseline_accuracy']*100:.1f}%** "
        "(Non-GOJ). Using a reproducible, stratified 70/30 split with a fixed random seed:",
        "",
        "| Model | Accuracy | Macro F1 |",
        "|---|---:|---:|",
        f"| Decision Tree (entropy, depth 3) | {dt_entropy['accuracy']*100:.1f}% | {dt_entropy['macro_f1']*100:.1f}% |",
        f"| Decision Tree (gini, depth 3) | {dt_gini['accuracy']*100:.1f}% | {dt_gini['macro_f1']*100:.1f}% |",
        f"| Random Forest | {rf['accuracy']*100:.1f}% | {rf['macro_f1']*100:.1f}% |",
        f"| Neural Network (MLP) | {mlp['accuracy']*100:.1f}% | {mlp['macro_f1']*100:.1f}% |",
        "",
        f"**Best model:** {models['best_model']} at {models['best_accuracy']*100:.1f}% accuracy "
        f"({next(m for m in models['models'] if m['model'] == models['best_model'])['macro_f1']*100:.1f}% macro F1).",
        "",
        f"Agency identity is the dominant signal: date and amount alone reach {base_features['accuracy']*100:.1f}%, "
        f"while adding agency lifts accuracy to {agency_features['accuracy']*100:.1f}%. Adding contractor does not "
        "improve the result. This is an organisational pattern (some agencies are structurally GOJ-funded or "
        "donor-funded), not evidence that project attributes cause a funding route.",
        "",
        "**Why the original results should be read cautiously:**",
        "",
        f"- The original code replaced every blank Fund value with GOJ (**2,586 raw blanks**), which made the GOJ class 67.6% of all awards. Because every record before 2008 is blank, this made the GOJ class almost identical to the pre-2008 era; a model could score well by learning the year rather than procurement behaviour.",
        "- The original train/test split was not stratified and had no random seed, so results were not reproducible.",
        "- The original 'clean' file filled missing procurement methods with a contractor's name (`SURREY PAVING & AGGREGATE CO. LTD`), which is not a valid procurement category.",
        "- The original agency and contractor fields contained spelling and whitespace variants; without canonicalisation, the same entity was split across multiple categories.",
        "",
        "## 5. Data quality and method notes",
        "",
        "| Issue | Count | Share |",
        "|---|---:|---:|",
        f"| Missing funder | {missing['Fund (funder)']['missing']:,} | {s['missing_fund_pct']:.1f}% |",
        "| Funder blank before 2008 | 2,585 of 2,622 | 98.6% |",
        f"| Missing procurement method | {missing['Procurement Method']['missing']:,} | {s['missing_method_pct']:.1f}% |",
        f"| Missing contractor | {missing['Contractor']['missing']:,} | {s['missing_contractor_pct']:.1f}% |",
        f"| Zero-value contracts | {s['zero_value_contracts']:,} | {s['zero_value_pct']:.1f}% |",
        f"| Duplicate non-null IDs | {s['duplicate_id_contracts']:,} | {s['duplicate_id_contracts']/s['contracts']*100:.1f}% |",
        "",
        "**Cleaning decisions:**",
        "",
        "- Dates are parsed to day-level and records are sorted chronologically.",
        "- Whitespace, punctuation and case variants are normalised; major agency and contractor aliases are grouped explicitly (see the pipeline dictionaries).",
        "- Procurement codes are mapped to readable labels: LCB, ICB, OT, ST, LT, DC, SS and GG.",
        "- A funder is classified as GOJ only when the raw fund string contains the token `GOJ`; missing funders stay `Unknown` rather than being imputed. Since funder data starts in 2008, funding splits and the classifier are effectively 2008-2013 analyses.",
        "- Amounts use the provided `Jamaican Equivalent` in nominal JMD. They are **not** inflation-adjusted, so cross-year value comparisons mix price and volume effects.",
        "- Zero-value awards are retained for counts but excluded from log-scale value charts.",
        "",
        "## 6. Recommendations",
        "",
        "1. **Publish funder and procurement method for every award.** Missingness is the biggest barrier to oversight, and it directly weakens any predictive model.",
        "2. **Monitor the top 1% of contracts separately.** Routine dashboards average away the mega-projects that dominate spend.",
        "3. **Use agency-level drill-downs for accountability.** Agency identity explains most funding variation; a whole-of-government view hides it.",
        "4. **Flag direct/sole-source awards.** These routes represent a large share of value and should carry explicit justification metadata.",
        "5. **Deflate contract values before comparing years.** A real (inflation-adjusted) series would separate price growth from procurement activity.",
        "6. **Treat predictive modelling as a monitoring aid, not a causal claim.** Use it to flag unusual combinations, not to assert why a funder was chosen.",
        "",
        "## 7. Delivered files",
        "",
        "| Path | Purpose |",
        "|---|---|",
        "| `dashboard/ncc_executive_dashboard.html` | Standalone interactive executive dashboard (no server required) |",
        "| `data/ncc_contracts_clean.csv` | Audit-ready cleaned dataset |",
        "| `data/ncc_metrics.json` | All computed metrics, chart data and model results |",
        "| `reports/figures/*.png` | Static charts for slides and the report |",
        "| `analysis/ncc_pipeline.py` | Cleaning, metrics, figures and model benchmark |",
        "| `analysis/build_dashboard.py` | Builds the standalone dashboard |",
        "| `reports/NCC_Executive_Summary.md` | This report |",
        "",
        "## 8. Reproduce",
        "",
        "```bash",
        "cd \"DWDM Project 2019\"",
        "python3 -m venv .venv",
        ".venv/bin/pip install -r requirements.txt",
        ".venv/bin/python analysis/ncc_pipeline.py",
        ".venv/bin/python analysis/build_dashboard.py",
        "```",
        "",
        "The dashboard is a single HTML file; open it directly in a browser. It embeds Plotly.js, so it also works offline.",
    ]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    DATA_DIR.mkdir(exist_ok=True)
    REPORT_DIR.mkdir(exist_ok=True)
    FIG_DIR.mkdir(exist_ok=True)

    df = load_clean()
    metrics = compute_metrics(df)
    print("Building model benchmark ...")
    metrics["models"] = build_model_results(df)

    with open(DATA_DIR / "ncc_metrics.json", "w", encoding="utf-8") as handle:
        json.dump(metrics, handle, indent=2, ensure_ascii=False)

    print("Building static figures ...")
    make_figures(df, metrics)

    report = build_report(metrics)
    (REPORT_DIR / "NCC_Executive_Summary.md").write_text(report, encoding="utf-8")

    print(f"Wrote {DATA_DIR / 'ncc_metrics.json'}")
    print(f"Wrote {REPORT_DIR / 'NCC_Executive_Summary.md'}")
    print("Done.")


if __name__ == "__main__":
    main()
