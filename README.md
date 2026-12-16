# NCC Government Contracts Intelligence — DWDM 2019

An analysis and executive dashboard for the National Contracts Commission (Jamaica) public-sector contract awards dataset, covering **28 June 2000 to 30 October 2013**.

This rebuild preserves the raw source data and replaces the 2019 analysis' ad-hoc cleaning and non-reproducible model with an auditable pipeline. It produces a self-contained offline dashboard, a cleaned dataset, ten static figures, a metrics payload, and an executive report.

## Deliverables

| Path | What it is |
|---|---|
| `dashboard/ncc_executive_dashboard.html` | Standalone interactive dashboard (7.4 MB, Plotly.js embedded, works offline) |
| `data/ncc_contracts_clean.csv` | Audit-ready cleaned dataset (6,091 records) |
| `data/ncc_metrics.json` | All computed metrics, chart data, and model results |
| `reports/NCC_Executive_Summary.md` | Executive report with findings and method notes |
| `reports/figures/01`–`10` | Static PNG charts for slides and reports |
| `Project DWDM 2019 .ipynb` | Reproducible notebook with interactive visual analysis and report links |
| `analysis/ncc_pipeline.py` | Cleaning, metrics, figures, model benchmark, report generation |
| `analysis/build_dashboard.py` | Builds the single-file HTML dashboard |
| `analysis/dashboard_assets/` | Dashboard HTML template, CSS, and JavaScript |

## Quick start

```bash
cd "DWDM Project 2019"

python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

.venv/bin/python analysis/ncc_pipeline.py
.venv/bin/python analysis/build_dashboard.py
```

Then open `dashboard/ncc_executive_dashboard.html` directly in a browser. No server or network connection is required.

To explore the analysis interactively, open `Project DWDM 2019 .ipynb` in Jupyter or VS Code and run its cells from top to bottom. The notebook calls the shared pipeline rather than maintaining a second implementation of cleaning and modelling.

Select the project's `.venv` as the notebook kernel before running it so the declared scikit-learn and notebook-rendering dependencies are used.

## Dashboard guide

The dashboard has five tabs, each with its own URL hash for deep-linking or bookmarking:

| Tab | Hash | Focus |
|---|---|---|
| Overview | `#overview` | Headline KPIs, annual value/volume, funding mix, agency ranking, procurement donut, largest awards |
| Agencies | `#agencies` | Agency → contractor treemap, scale vs frequency bubble chart, agency-year heatmap, agency league table |
| Contractors | `#contractors` | Top contractors, Pareto concentration curve, repeat-winner buckets, frequency vs scale, contractor league table and profile |
| Procurement | `#procurement` | Method value/volume, competition profiles, method mix over time, deal-size spread, method scorecard |
| Data quality & models | `#quality` | Missingness, disclosure by year, original currencies, model comparison, feature value, confusion matrix, feature importance |

The four global filters (year, funding, procurement method, agency) update every chart on the Overview, Agencies, Contractors, and Procurement tabs. Clicking a bar, treemap tile, bubble, or table row drills the dashboard into that agency or contractor. `Download filtered CSV` exports exactly the records currently in view.

## Key findings

- **6,091 awards worth J$370.43B (nominal).** Median award is J$14.28M and the mean is J$60.82M, so the distribution is heavily right-skewed.
- **Value is extremely concentrated.** The top 1% of awards (61 contracts) account for **40.0%** of value; the top 10% account for **71.7%**. The largest single award is J$17.85B.
- **A few agencies dominate.** Petrojam Limited (J$35.37B, 9.5%) and the National Works Agency (J$35.30B, 9.5%) lead; the top five agencies account for 41.6% of value.
- **The contractor market is broad but top-heavy.** 2,626 distinct contractors appear, yet Bouygues Travaux Publics alone accounts for J$26.72B (7.2%) from 5 awards. The top 10 contractors hold 31.2% of value.
- **Funding disclosure is the binding constraint.** 42.5% of records (48.1% of value) have no funder, and **2,585 of the 2,622 pre-2008 records are blank**. Funder reporting only becomes usable in 2008, so funding analysis is effectively a 2008–2013 view.
- **GOJ accounts for 34.6% of disclosed value** (18.0% of all value). Non-GOJ state and donor funding accounts for 34.0% of all value.
- **Procurement routing is opaque.** 47.6% of value has no stated method. Among stated routes, restricted competition is 21.1%, direct/sole source 17.2%, and open competition 14.1%.
- **Activity peaked in 2009** at 637 awards worth J$52.20B. 2000 and 2013 are partial years and should not be compared directly with full years.

## Data preparation

The rebuild starts from `ncc_consolidated.csv`, **not** the original `ncc_consolidated_clean_file.csv`. Key decisions:

- Dates are parsed to day level and records are sorted chronologically.
- Agency and contractor names are whitespace/punctuation/case normalised, with explicit alias mapping for major entities.
- Procurement codes are mapped to readable labels (`LCB`, `ICB`, `OT`, `ST`, `LT`, `DC`, `SS`, `GG`) and grouped into open, restricted, and direct/sole-source competition profiles.
- A funder is classified as `GOJ` only when the raw fund text contains the token `GOJ`; missing funders remain `Unknown` and are **not** imputed. GOJ vs Non-GOJ is defined over the 3,503 records with a disclosed funder.
- Amounts use the supplied `Jamaican Equivalent` in nominal JMD. They are not inflation-adjusted.
- Zero-value awards are retained for counts but excluded from log-scale value charts.
- Known deliberate flaw in the original clean file: missing procurement methods were filled with the contractor name `SURREY PAVING & AGGREGATE CO. LTD`; missing funders were filled with `GOJ`, which inflated the GOJ class to 67.6% and encoded the pre-2008 era into the model target. Neither is reproduced here.

## Model benchmark

The target is GOJ vs Non-GOJ funding for the 3,503 disclosed-funder records, using a reproducible, stratified 70/30 split (`random_state=42`).

| Model | Accuracy | Macro F1 |
|---|---:|---:|
| Majority-class baseline | 52.6% | — |
| Decision Tree (entropy, depth 3) | 63.2% | 59.7% |
| Decision Tree (gini, depth 3) | 69.7% | 68.1% |
| Random Forest | 83.2% | 83.1% |
| Neural Network (MLP) | **83.7%** | **83.7%** |

Agency identity dominates: date and amount alone reach 59.1%, adding agency lifts accuracy to 84.6%, and adding contractor does not help. This reflects organisational funding patterns, not a causal relationship. The model is a monitoring aid, not evidence that project attributes determine a funding route.

## Static figures

| Figure | Content |
|---|---|
| `01_annual_value_and_volume.png` | Nominal value and award counts by year |
| `02_funding_mix.png` | Funding mix over time and total value by funding class |
| `03_top_agencies.png` | Top agencies by value, contracts, and typical deal size |
| `04_procurement_mix.png` | Method value share and median contract size |
| `05_contractor_concentration.png` | Top contractors and cumulative concentration |
| `06_agency_year_heatmap.png` | Agency spending by year |
| `07_contract_size.png` | Contract-size distribution and spread by method |
| `08_data_quality.png` | Missingness and disclosure over time |
| `09_model_benchmark.png` | Model accuracy and feature-set comparison |
| `10_competition_profile.png` | Value by competition profile |

## Project structure

```
DWDM Project 2019/
├── analysis/
│   ├── ncc_pipeline.py          # cleaning → metrics → figures → report → models
│   ├── build_dashboard.py       # inlines assets into one HTML file
│   └── dashboard_assets/
│       ├── template.html
│       ├── dashboard.css
│       └── dashboard.js
├── dashboard/
│   └── ncc_executive_dashboard.html
├── data/
│   ├── ncc_contracts_clean.csv
│   └── ncc_metrics.json
├── reports/
│   ├── NCC_Executive_Summary.md
│   └── figures/*.png
├── ncc_consolidated.csv         # original raw source (untouched)
├── ncc_consolidated_clean_file.csv  # original flawed clean file (kept for reference)
├── Project DWDM 2019 .ipynb      # reproducible notebook and interactive analysis
└── Project DWDM 2019.pdf        # original report (kept)
```

## Caveats

- All values are nominal JMD. Cross-year comparisons mix inflation, exchange-rate movement, and procurement volume.
- 2000 and 2013 are partial calendar years.
- Missing funder or method values are disclosure gaps, not evidence of zero funding or zero competition.
- Agency identity is a strong predictive signal but should not be interpreted causally.
- The dashboard reflects the cleaned dataset at build time; rerun both scripts after changing the pipeline.
