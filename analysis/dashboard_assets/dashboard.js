/* NCC Contracts executive dashboard — vanilla JS + Plotly */
'use strict';

const C = {
  navy: '#0B2545',
  teal: '#0F7C8C',
  tealDark: '#0B5F6B',
  gold: '#D9A441',
  coral: '#D95D5D',
  mint: '#5FB49C',
  slate: '#6B7C93',
  grid: '#EDF2F6',
  line: '#D9E2EA',
  muted: '#829AB1',
  ink: '#334E68',
  white: '#FFFFFF'
};

const FUND_COLORS = { 'GOJ': '#0F7C8C', 'Non-GOJ': '#D9A441', 'Unknown': '#A8B3BD' };
const COMP_COLORS = {
  'Open competition': '#0F7C8C',
  'Restricted competition': '#D9A441',
  'Direct / sole source': '#D95D5D',
  'Not specified': '#A8B3BD'
};
const METHOD_COLORS = {
  'Selective Tender': '#0B2545',
  'Sole Source': '#D95D5D',
  'Open Tender': '#0F7C8C',
  'Direct Contracting': '#D9A441',
  'Limited Tender': '#5FB49C',
  'Local Competitive Bidding': '#7A8FA6',
  'International Competitive Bidding': '#B07AA1',
  'Government-to-Government': '#9C755F',
  'Not specified': '#A8B3BD'
};
const METHOD_ORDER = [
  'Local Competitive Bidding',
  'International Competitive Bidding',
  'Open Tender',
  'Selective Tender',
  'Limited Tender',
  'Direct Contracting',
  'Sole Source',
  'Government-to-Government',
  'Not specified'
];

const NUM = new Intl.NumberFormat('en-JM');
const METHOD_SHORT = {
  'International Competitive Bidding': 'International CB',
  'Local Competitive Bidding': 'Local CB',
  'Government-to-Government': 'Gov-to-Gov'
};
const shortMethod = name => METHOD_SHORT[name] || name;
const YEARS = [...new Set(RECORDS.map(r => r.year))].sort((a, b) => a - b);
const AGENCIES = [...new Set(RECORDS.map(r => r.agency))].sort((a, b) => a.localeCompare(b));
const METHODS = [...new Set(RECORDS.map(r => r.method))];
const CONFIG = { responsive: true, displayModeBar: false, scrollZoom: false };
const state = { year: 'all', funding: 'all', method: 'all', agency: 'all' };
let activeTab = 'overview';
let selectedContractor = null;
let resizeTimer = null;

const $ = id => document.getElementById(id);
const esc = value => String(value == null ? '' : value).replace(/[&<>"']/g, ch => ({
  '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
}[ch]));
const trunc = (value, n = 28) => {
  const text = String(value == null ? '' : value);
  return text.length > n ? text.slice(0, n - 1) + '…' : text;
};
const fmtInt = value => NUM.format(Math.round(Number(value) || 0));
const fmtPct = (value, digits = 1) => (Number.isFinite(value) ? value : 0).toFixed(digits) + '%';
function fmtMoney(value) {
  if (!Number.isFinite(value)) return '—';
  const abs = Math.abs(value);
  if (abs >= 1e9) return 'J$' + (value / 1e9).toFixed(2) + 'B';
  if (abs >= 1e6) return 'J$' + (value / 1e6).toFixed(1) + 'M';
  if (abs >= 1e3) return 'J$' + (value / 1e3).toFixed(0) + 'K';
  return 'J$' + value.toFixed(0);
}
function median(values) {
  if (!values || !values.length) return 0;
  const sorted = values.slice().sort((a, b) => a - b);
  const mid = Math.floor(sorted.length / 2);
  return sorted.length % 2 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2;
}
function sumValues(values) {
  return values.reduce((acc, value) => acc + (Number(value) || 0), 0);
}
function totalOf(rows) {
  return rows.reduce((acc, row) => acc + (Number(row.amount) || 0), 0);
}
function groupRows(rows, keyFn) {
  const map = new Map();
  for (const row of rows) {
    const key = keyFn(row);
    if (key === undefined || key === null) continue;
    let group = map.get(key);
    if (!group) {
      group = { key: key, count: 0, total: 0, amounts: [] };
      map.set(key, group);
    }
    group.count += 1;
    const amount = Number(row.amount) || 0;
    group.total += amount;
    group.amounts.push(amount);
  }
  return [...map.values()];
}
function groupByValue(rows, keyFn) {
  return groupRows(rows, keyFn).sort((a, b) => b.total - a.total);
}
function emptyChart(id, message) {
  const el = $(id);
  if (!el) return;
  Plotly.react(el, [], layout({
    xaxis: { visible: false },
    yaxis: { visible: false },
    annotations: [{
      text: message || 'No records match these filters',
      xref: 'paper', yref: 'paper', x: 0.5, y: 0.5,
      showarrow: false, font: { size: 12, color: C.muted }
    }]
  }), CONFIG);
}
function layout(extra) {
  const base = {
    paper_bgcolor: 'rgba(0,0,0,0)',
    plot_bgcolor: 'rgba(0,0,0,0)',
    font: { family: '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif', size: 11, color: C.ink },
    margin: { l: 54, r: 18, t: 12, b: 46 },
    hoverlabel: { bgcolor: C.navy, bordercolor: C.navy, font: { color: '#fff', size: 11 } },
    colorway: [C.teal, C.gold, C.coral, C.mint, C.slate, '#B07AA1', '#9C755F', '#7A8FA6'],
    legend: { orientation: 'h', x: 0, y: 1.06, yanchor: 'bottom', font: { size: 10 } },
    xaxis: { gridcolor: C.grid, zeroline: false, linecolor: C.line, tickfont: { size: 10 }, automargin: true },
    yaxis: { gridcolor: C.grid, zeroline: false, linecolor: C.line, tickfont: { size: 10 }, automargin: true }
  };
  const out = Object.assign({}, base, extra || {});
  out.xaxis = Object.assign({}, base.xaxis, (extra && extra.xaxis) || {});
  out.yaxis = Object.assign({}, base.yaxis, (extra && extra.yaxis) || {});
  if (extra && extra.yaxis2) {
    out.yaxis2 = Object.assign({
      overlaying: 'right', side: 'right', showgrid: false, zeroline: false, tickfont: { size: 10 }
    }, extra.yaxis2);
  }
  return out;
}
function draw(id, traces, extra) {
  const el = $(id);
  if (!el) return;
  Plotly.react(el, traces, layout(extra), CONFIG);
}
function filtered(options) {
  const opts = options || {};
  const ignoreYear = !!opts.ignoreYear;
  const ignoreAgency = !!opts.ignoreAgency;
  return RECORDS.filter(row => {
    if (!ignoreYear && state.year !== 'all' && row.year !== Number(state.year)) return false;
    if (state.funding !== 'all' && row.funding !== state.funding) return false;
    if (state.method !== 'all' && row.method !== state.method) return false;
    if (!ignoreAgency && state.agency !== 'all' && row.agency !== state.agency) return false;
    return true;
  });
}

/* ------------------------------------------------------------------ */
/* Filters                                                             */
/* ------------------------------------------------------------------ */

function initFilters() {
  $('yearFilter').innerHTML = '<option value="all">All years</option>' + YEARS.map(year =>
    `<option value="${year}">${year}${year === 2000 || year === 2013 ? ' (partial)' : ''}</option>`
  ).join('');

  $('fundingFilter').innerHTML = '<option value="all">All funding</option>' +
    ['GOJ', 'Non-GOJ', 'Unknown'].map(value => `<option value="${value}">${value}</option>`).join('');

  const methodSet = new Set(METHODS);
  const orderedMethods = [
    ...METHOD_ORDER.filter(method => methodSet.has(method)),
    ...METHODS.filter(method => !METHOD_ORDER.includes(method)).sort()
  ];
  $('methodFilter').innerHTML = '<option value="all">All methods</option>' +
    orderedMethods.map(method => `<option value="${esc(method)}">${esc(method)}</option>`).join('');

  $('agencyFilter').innerHTML = '<option value="all">All agencies</option>' +
    AGENCIES.map(agency => `<option value="${esc(agency)}">${esc(agency)}</option>`).join('');
}

function syncFilters() {
  $('yearFilter').value = state.year;
  $('fundingFilter').value = state.funding;
  $('methodFilter').value = state.method;
  $('agencyFilter').value = state.agency;
}

function resetFilters() {
  state.year = 'all';
  state.funding = 'all';
  state.method = 'all';
  state.agency = 'all';
  selectedContractor = null;
  syncFilters();
  updateAll();
}

/* ------------------------------------------------------------------ */
/* KPI and insight helpers                                             */
/* ------------------------------------------------------------------ */

function updateKpis(rows) {
  const total = totalOf(rows);
  const known = rows.filter(row => row.funding !== 'Unknown');
  const knownTotal = totalOf(known);
  const gojTotal = totalOf(known.filter(row => row.funding === 'GOJ'));
  const unknownTotal = totalOf(rows.filter(row => row.funding === 'Unknown'));
  const agencies = new Set(rows.map(row => row.agency)).size;
  const contractors = new Set(rows.map(row => row.contractor)).size;
  const topAgency = groupByValue(rows, row => row.agency)[0];
  const direct = totalOf(rows.filter(row => row.competition === 'Direct / sole source'));
  const open = totalOf(rows.filter(row => row.competition === 'Open competition'));

  $('kpiValue').textContent = total ? fmtMoney(total) : '—';
  $('kpiValueSub').textContent = `${fmtInt(rows.length)} contracts in view`;
  $('kpiContracts').textContent = fmtInt(rows.length);
  $('kpiContractsSub').textContent = `${fmtInt(agencies)} agencies · ${fmtInt(contractors)} contractors`;
  $('kpiMedian').textContent = rows.length ? fmtMoney(median(rows.map(row => row.amount))) : '—';
  $('kpiMedianSub').textContent = rows.length ? `Average ${fmtMoney(total / rows.length)}` : 'No records';

  if (knownTotal > 0) {
    $('kpiGoj').textContent = fmtPct(gojTotal / knownTotal * 100);
    $('kpiGojSub').textContent = `${fmtPct(total ? unknownTotal / total * 100 : 0)} of value has no funder`;
  } else {
    $('kpiGoj').textContent = '—';
    $('kpiGojSub').textContent = 'No disclosed funder in view';
  }

  $('kpiTopAgency').textContent = topAgency ? topAgency.key : '—';
  $('kpiTopAgencySub').textContent = topAgency
    ? `${fmtMoney(topAgency.total)} · ${fmtPct(total ? topAgency.total / total * 100 : 0)} of value`
    : 'No records';

  $('kpiDirect').textContent = total ? fmtPct(direct / total * 100) : '—';
  $('kpiDirectSub').textContent = total
    ? `Open competition ${fmtPct(open / total * 100)} of value`
    : 'No records';
}

function updateFilterSummary(rows) {
  const total = totalOf(rows);
  const active = [];
  if (state.year !== 'all') active.push(state.year);
  if (state.funding !== 'all') active.push(state.funding);
  if (state.method !== 'all') active.push(state.method);
  if (state.agency !== 'all') active.push(trunc(state.agency, 34));
  $('filterSummary').innerHTML = `Showing <strong>${fmtInt(rows.length)}</strong> contracts · <strong>${fmtMoney(total)}</strong>` +
    (active.length ? ` · ${active.map(esc).join(' · ')}` : '');
}

function renderOverviewInsight(rows) {
  if (!rows.length) {
    $('overviewInsight').innerHTML = '<div class="insight-item"><span class="dot"></span><div><strong>No records</strong>Adjust or reset the filters to restore the view.</div></div>';
    return;
  }
  const total = totalOf(rows);
  const amounts = rows.map(row => row.amount).sort((a, b) => b - a);
  const top1 = sumValues(amounts.slice(0, Math.max(1, Math.ceil(amounts.length * 0.01))));
  const top10 = sumValues(amounts.slice(0, Math.max(1, Math.ceil(amounts.length * 0.10))));
  const topAgency = groupByValue(rows, row => row.agency)[0];
  const known = rows.filter(row => row.funding !== 'Unknown');
  const knownTotal = totalOf(known);
  const gojShare = knownTotal ? totalOf(known.filter(row => row.funding === 'GOJ')) / knownTotal * 100 : NaN;
  const unknownShare = total ? totalOf(rows.filter(row => row.funding === 'Unknown')) / total * 100 : 0;
  const directShare = total ? totalOf(rows.filter(row => row.competition === 'Direct / sole source')) / total * 100 : 0;
  const openShare = total ? totalOf(rows.filter(row => row.competition === 'Open competition')) / total * 100 : 0;

  $('overviewInsight').innerHTML = `
    <div class="insight-item"><span class="dot"></span><div><strong>Filtered scope</strong>${fmtInt(rows.length)} contracts worth ${fmtMoney(total)}. ${esc(topAgency.key)} is the largest agency at ${fmtPct(topAgency.total / total * 100)} of value.</div></div>
    <div class="insight-item"><span class="dot"></span><div><strong>Concentration</strong>The largest 1% of awards hold ${fmtPct(top1 / total * 100)} of value; the largest 10% hold ${fmtPct(top10 / total * 100)}.</div></div>
    <div class="insight-item"><span class="dot"></span><div><strong>Funding &amp; route</strong>${Number.isFinite(gojShare) ? 'GOJ is ' + fmtPct(gojShare) + ' of disclosed value' : 'No disclosed funders'}; ${fmtPct(unknownShare)} of value has no funder. Direct/sole source is ${fmtPct(directShare)} of value versus ${fmtPct(openShare)} open competition.</div></div>`;
}

/* ------------------------------------------------------------------ */
/* Overview                                                            */
/* ------------------------------------------------------------------ */

function renderOverview() {
  const rows = filtered();
  renderTrend();
  renderFundingMix();
  renderTopAgencies();
  renderProcurementDonut(rows);
  renderTopContracts(rows);
  renderOverviewInsight(rows);
}

function renderTrend() {
  const rows = filtered({ ignoreYear: true });
  const byYear = new Map(groupRows(rows, row => row.year).map(group => [group.key, group]));
  const totals = YEARS.map(year => ((byYear.get(year) || {}).total || 0) / 1e9);
  const counts = YEARS.map(year => (byYear.get(year) || {}).count || 0);
  if (!rows.length) { emptyChart('chartTrend'); return; }
  const colors = YEARS.map(year => state.year !== 'all' && Number(state.year) === year ? C.gold : C.teal);
  draw('chartTrend', [
    {
      type: 'bar', name: 'Contract value', x: YEARS, y: totals,
      marker: { color: colors }, hovertemplate: '%{x}: J$%{y:,.2f}B<extra></extra>'
    },
    {
      type: 'scatter', mode: 'lines+markers', name: 'Contracts', x: YEARS, y: counts, yaxis: 'y2',
      line: { color: C.gold, width: 2.4 }, marker: { size: 5, color: C.gold },
      hovertemplate: '%{x}: %{y:,} contracts<extra></extra>'
    }
  ], {
    margin: { l: 58, r: 58, t: 12, b: 42 },
    bargap: 0.3,
    hovermode: 'x unified',
    yaxis: { title: { text: 'Contract value (J$B)', font: { size: 10 } }, rangemode: 'tozero' },
    yaxis2: { title: { text: 'Contracts', font: { size: 10 } }, rangemode: 'tozero' },
    xaxis: { dtick: 1 }
  });
}

function renderFundingMix() {
  const rows = filtered({ ignoreYear: true });
  if (!rows.length) { emptyChart('chartFunding'); return; }
  const years = [...new Set(rows.map(row => row.year))].sort((a, b) => a - b);
  const byYear = {};
  for (const row of rows) {
    if (!byYear[row.year]) byYear[row.year] = {};
    byYear[row.year][row.funding] = (byYear[row.year][row.funding] || 0) + row.amount;
  }
  const keys = ['GOJ', 'Non-GOJ', 'Unknown'];
  const traces = keys.map(key => ({
    type: 'scatter', mode: 'lines', name: key, x: years,
    y: years.map(year => ((byYear[year] || {})[key] || 0) / 1e9),
    stackgroup: 'funding', line: { width: 0.5, color: FUND_COLORS[key] },
    fillcolor: FUND_COLORS[key],
    hovertemplate: `%{x} · ${key}: J$%{y:,.1f}B<extra></extra>`
  }));
  draw('chartFunding', traces, {
    margin: { l: 54, r: 18, t: 12, b: 42 },
    hovermode: 'x unified',
    yaxis: { title: { text: 'J$ billion (nominal)', font: { size: 10 } }, rangemode: 'tozero' },
    xaxis: { dtick: 1 },
    shapes: [{ type: 'line', x0: 2007.5, x1: 2007.5, y0: 0, y1: 1, yref: 'paper', line: { color: C.coral, dash: 'dot', width: 1.3 } }],
    annotations: [{ x: 2004, y: 0.9, yref: 'paper', text: 'Funder reporting begins in 2008 →', showarrow: false, font: { size: 8, color: C.coral } }]
  });
}

function renderTopAgencies() {
  const rows = filtered({ ignoreAgency: true });
  const groups = groupByValue(rows, row => row.agency).slice(0, 10).reverse();
  if (!groups.length) { emptyChart('chartAgencies'); return; }
  const total = totalOf(rows);
  const colors = groups.map(group => state.agency !== 'all' && group.key === state.agency ? C.gold : C.teal);
  draw('chartAgencies', [{
    type: 'bar', orientation: 'h',
    x: groups.map(group => group.total / 1e9),
    y: groups.map(group => group.key),
    marker: { color: colors },
    text: groups.map(group => `${fmtMoney(group.total)} · ${fmtPct(total ? group.total / total * 100 : 0)}`),
    textposition: 'outside', cliponaxis: false, textfont: { size: 9, color: C.ink },
    hovertemplate: '<b>%{y}</b><br>J$%{x:,.2f}B<extra></extra>'
  }], {
    margin: { l: 150, r: 118, t: 8, b: 38 },
    bargap: 0.26,
    xaxis: { title: { text: 'J$ billion (nominal)', font: { size: 10 } }, rangemode: 'tozero' },
    yaxis: { tickfont: { size: 10 }, automargin: true }
  });
  const el = $('chartAgencies');
  if (el) {
    if (el.removeAllListeners) el.removeAllListeners('plotly_click');
    el.on('plotly_click', event => {
      const agency = event.points[0].y;
      state.agency = state.agency === agency ? 'all' : agency;
      syncFilters();
      updateAll();
    });
  }
}

function renderProcurementDonut(rows) {
  const groups = groupByValue(rows, row => row.method);
  if (!groups.length) { emptyChart('chartProcurement'); return; }
  const total = totalOf(rows);
  draw('chartProcurement', [{
    type: 'pie', hole: 0.62,
    labels: groups.map(group => group.key),
    values: groups.map(group => group.total),
    marker: { colors: groups.map(group => METHOD_COLORS[group.key] || C.slate), line: { color: '#fff', width: 1.4 } },
    textinfo: 'percent', textfont: { size: 9, color: '#fff' },
    insidetextorientation: 'radial',
    hovertemplate: '<b>%{label}</b><br>J$%{value:,.0f}<br>%{percent}<extra></extra>',
    sort: false
  }], {
    margin: { l: 8, r: 118, t: 8, b: 8 },
    showlegend: true,
    legend: { orientation: 'v', x: 1.02, y: 0.98, xanchor: 'left', yanchor: 'top', font: { size: 8.5 } },
    annotations: [
      { text: fmtMoney(total), x: 0.42, y: 0.52, xref: 'paper', yref: 'paper', showarrow: false, font: { size: 17, color: C.navy, weight: 700 } },
      { text: 'contract value', x: 0.42, y: 0.43, xref: 'paper', yref: 'paper', showarrow: false, font: { size: 9, color: C.muted } }
    ]
  });
}

function renderTopContracts(rows) {
  const body = $('topContractsBody');
  if (!body) return;
  const top = rows.slice().sort((a, b) => b.amount - a.amount).slice(0, 8);
  if (!top.length) {
    body.innerHTML = '<tr><td colspan="5" class="empty-cell">No records match these filters.</td></tr>';
    return;
  }
  body.innerHTML = top.map(row => `
    <tr data-agency="${esc(row.agency)}">
      <td class="mono">${esc(row.date)}</td>
      <td>${esc(trunc(row.agency, 34))}</td>
      <td>${esc(trunc(row.contractor, 34))}</td>
      <td><span class="badge grey">${esc(row.method)}</span></td>
      <td class="num">${fmtMoney(row.amount)}</td>
    </tr>`).join('');
}

/* ------------------------------------------------------------------ */
/* Agencies                                                            */
/* ------------------------------------------------------------------ */

function renderAgencies() {
  const rows = filtered();
  const allAgencies = filtered({ ignoreAgency: true });
  renderAgencyChip();
  renderTreemap(rows);
  renderAgencyBubble(allAgencies);
  renderAgencyHeatmap(filtered({ ignoreYear: true, ignoreAgency: true }));
  renderAgencyContractors(rows);
  renderAgencyTable(allAgencies);
}

function renderAgencyChip() {
  const el = $('agencyFocus');
  if (!el) return;
  if (state.agency === 'all') {
    el.innerHTML = '<span class="chip">All agencies</span>';
  } else {
    el.innerHTML = `<span class="chip">${esc(trunc(state.agency, 48))} <button id="clearAgency" type="button" aria-label="Clear agency filter">×</button></span>`;
    const clear = $('clearAgency');
    if (clear) clear.onclick = () => { state.agency = 'all'; syncFilters(); updateAll(); };
  }
}

function renderTreemap(rows) {
  if (!rows.length) { emptyChart('chartTreemap'); return; }
  const total = totalOf(rows);
  const topAgencies = groupByValue(rows, row => row.agency).slice(0, 9);
  const rootValue = topAgencies.reduce((acc, agency) => acc + agency.total, 0);
  const labels = [''];
  const ids = ['root'];
  const parents = [''];
  const values = [rootValue];
  const text = [''];
  const custom = [''];
  const colors = ['#FFFFFF'];
  const contractorShades = ['#2E8896', '#5FA9B3', '#8CC3C9', '#B7DBDF'];

  topAgencies.forEach((agency, agencyIndex) => {
    const agencyShare = total ? agency.total / total * 100 : 0;
    labels.push(agency.key);
    ids.push('A' + agencyIndex);
    parents.push('root');
    values.push(agency.total);
    text.push(`${agency.key}<br>${agencyShare.toFixed(1)}% of all value`);
    custom.push(agency.key);
    colors.push('#0B5563');

    const contractors = groupByValue(rows.filter(row => row.agency === agency.key), row => row.contractor).slice(0, 4);
    let contractorCovered = 0;
    contractors.forEach((contractor, contractorIndex) => {
      contractorCovered += contractor.total;
      const share = agency.total ? contractor.total / agency.total * 100 : 0;
      labels.push(contractor.key);
      ids.push('A' + agencyIndex + 'C' + contractorIndex);
      parents.push('A' + agencyIndex);
      values.push(contractor.total);
      text.push(`${contractor.key}<br>${share.toFixed(0)}% of agency`);
      custom.push(agency.key);
      colors.push(contractorShades[contractorIndex % contractorShades.length]);
    });
    const rest = agency.total - contractorCovered;
    if (rest > 0) {
      const share = agency.total ? rest / agency.total * 100 : 0;
      labels.push('Other contractors');
      ids.push('A' + agencyIndex + 'O');
      parents.push('A' + agencyIndex);
      values.push(rest);
      text.push(`Other contractors<br>${share.toFixed(0)}% of agency`);
      custom.push(agency.key);
      colors.push('#DCEBEE');
    }
  });

  draw('chartTreemap', [{
    type: 'treemap',
    labels: labels, ids: ids, parents: parents, values: values,
    text: text, textinfo: 'text', textfont: { size: 9.5 },
    customdata: custom,
    branchvalues: 'total',
    marker: {
      colors: colors,
      line: { color: '#fff', width: 1.2 },
      pad: { t: 15, l: 2, r: 2, b: 2 }
    },
    hovertemplate: '<b>%{label}</b><br>J$%{value:,.0f}<br>%{percentParent:.1%} of parent<extra></extra>',
    pathbar: { visible: false }
  }], {
    margin: { l: 4, r: 4, t: 4, b: 4 }
  });

  const el = $('chartTreemap');
  if (el) {
    if (el.removeAllListeners) el.removeAllListeners('plotly_click');
    el.on('plotly_click', event => {
      const point = event.points[0];
      const agency = Array.isArray(point.customdata) ? point.customdata[0] : point.customdata;
      if (agency) {
        state.agency = agency;
        syncFilters();
        updateAll();
      }
    });
  }
}

function renderAgencyBubble(rows) {
  const groups = groupByValue(rows, row => row.agency).slice(0, 20);
  if (!groups.length) { emptyChart('chartAgencyBubble'); return; }
  groups.forEach(group => {
    const agencyRows = rows.filter(row => row.agency === group.key);
    const known = agencyRows.filter(row => row.funding !== 'Unknown');
    group.median = median(agencyRows.map(row => row.amount));
    group.goj = totalOf(known) ? totalOf(known.filter(row => row.funding === 'GOJ')) / totalOf(known) * 100 : 0;
  });
  const bubbleSize = value => Math.max(7, Math.min(30, 5 + Math.log10(Math.max(value, 1e5) / 1e5) * 5.2));
  const sizes = groups.map(group => bubbleSize(group.median));
  const labelSet = new Set(groups.slice(0, 5).map(group => group.key));
  draw('chartAgencyBubble', [{
    type: 'scatter', mode: 'markers+text',
    x: groups.map(group => group.count),
    y: groups.map(group => group.total / 1e9),
    text: groups.map(group => labelSet.has(group.key) ? trunc(group.key, 18) : ''),
    textposition: 'top center',
    textfont: { size: 8, color: C.muted },
    customdata: groups.map(group => [group.median / 1e6, group.goj, group.key]),
    marker: {
      size: sizes,
      sizemode: 'diameter',
      color: groups.map(group => group.goj),
      colorscale: [[0, C.gold], [1, C.teal]],
      cmin: 0, cmax: 100,
      line: {
        color: groups.map(group => group.key === state.agency ? C.gold : '#fff'),
        width: groups.map(group => group.key === state.agency ? 3 : 1)
      },
      colorbar: { title: { text: 'GOJ share (%)', side: 'top' }, thickness: 10, len: 0.6, tickfont: { size: 9 } },
      opacity: 0.78
    },
    hovertemplate: '<b>%{customdata[2]}</b><br>%{x:,} contracts · J$%{y:,.2f}B<br>Median J$%{customdata[0]:,.1f}M · GOJ %{customdata[1]:.1f}%<extra></extra>'
  }], {
    margin: { l: 58, r: 62, t: 22, b: 48 },
    hovermode: 'closest',
    xaxis: { title: { text: 'Number of contracts', font: { size: 10 } }, rangemode: 'tozero' },
    yaxis: { title: { text: 'Total value (J$B)', font: { size: 10 } }, rangemode: 'tozero' }
  });
  const el = $('chartAgencyBubble');
  if (el) {
    if (el.removeAllListeners) el.removeAllListeners('plotly_click');
    el.on('plotly_click', event => {
      const agency = event.points[0].customdata[2];
      state.agency = state.agency === agency ? 'all' : agency;
      syncFilters();
      updateAll();
    });
  }
}

function renderAgencyHeatmap(rows) {
  if (!rows.length) { emptyChart('chartAgencyHeatmap'); return; }
  const groups = groupByValue(rows, row => row.agency).slice(0, 12);
  const z = groups.map(group => YEARS.map(year => {
    return totalOf(rows.filter(row => row.agency === group.key && row.year === year)) / 1e9;
  }));
  const flat = z.flat().filter(value => value > 0).sort((a, b) => a - b);
  const zmax = flat.length ? flat[Math.floor(flat.length * 0.93)] : undefined;
  draw('chartAgencyHeatmap', [{
    type: 'heatmap',
    x: YEARS, y: groups.map(group => trunc(group.key, 34)), z: z,
    colorscale: [[0, '#F2F8FA'], [0.35, '#B9DCE0'], [0.7, '#3E97A3'], [1, '#0B3553']],
    zmin: 0, zmax: zmax,
    colorbar: { title: { text: 'J$B', side: 'top' }, thickness: 10, len: 0.55, tickfont: { size: 9 } },
    hovertemplate: '%{y}<br>%{x}: J$%{z:,.2f}B<extra></extra>',
    xgap: 1, ygap: 1
  }], {
    margin: { l: 8, r: 16, t: 12, b: 42 },
    xaxis: { dtick: 1, tickangle: 0, tickfont: { size: 8.5 } },
    yaxis: { tickfont: { size: 9 }, autorange: 'reversed', automargin: true }
  });
}

function renderAgencyContractors(rows) {
  const title = $('agencyContractorTitle');
  if (title) title.textContent = state.agency === 'all' ? 'Top contractors in view' : 'Top contractors — ' + trunc(state.agency, 42);
  const groups = groupByValue(rows, row => row.contractor).slice(0, 10).reverse();
  if (!groups.length) { emptyChart('chartAgencyContractors'); return; }
  const total = totalOf(rows);
  draw('chartAgencyContractors', [{
    type: 'bar', orientation: 'h',
    x: groups.map(group => group.total / 1e9),
    y: groups.map(group => group.key),
    marker: { color: groups.map(group => group.key === selectedContractor ? C.gold : C.teal) },
    text: groups.map(group => `${fmtMoney(group.total)} · ${group.count}`),
    textposition: 'outside', cliponaxis: false, textfont: { size: 8.5, color: C.ink },
    hovertemplate: '<b>%{y}</b><br>J$%{x:,.2f}B<br>%{text}<extra></extra>'
  }], {
    margin: { l: 158, r: 92, t: 8, b: 36 },
    bargap: 0.26,
    xaxis: { title: { text: 'J$ billion (nominal)', font: { size: 10 } }, rangemode: 'tozero' },
    yaxis: { tickfont: { size: 9.5 }, automargin: true }
  });
  const el = $('chartAgencyContractors');
  if (el) {
    if (el.removeAllListeners) el.removeAllListeners('plotly_click');
    el.on('plotly_click', event => {
      selectedContractor = event.points[0].y;
      activateTab('contractors');
    });
  }
}

function renderAgencyTable(rows) {
  const body = $('agencyTableBody');
  if (!body) return;
  const groups = groupByValue(rows, row => row.agency).slice(0, 15);
  if (!groups.length) {
    body.innerHTML = '<tr><td colspan="6" class="empty-cell">No records match these filters.</td></tr>';
    return;
  }
  body.innerHTML = groups.map(group => {
    const agencyRows = rows.filter(row => row.agency === group.key);
    const known = agencyRows.filter(row => row.funding !== 'Unknown');
    const goj = totalOf(known) ? totalOf(known.filter(row => row.funding === 'GOJ')) / totalOf(known) * 100 : NaN;
    const topContractor = groupByValue(agencyRows, row => row.contractor)[0];
    return `<tr data-agency="${esc(group.key)}" class="${group.key === state.agency ? 'selected' : ''}">
      <td>${esc(trunc(group.key, 40))}</td>
      <td class="num">${fmtInt(group.count)}</td>
      <td class="num">${fmtMoney(group.total)}</td>
      <td class="num">${fmtMoney(median(group.amounts))}</td>
      <td class="num">${Number.isFinite(goj) ? fmtPct(goj, 0) : '—'}</td>
      <td>${topContractor ? esc(trunc(topContractor.key, 30)) : '—'}</td>
    </tr>`;
  }).join('');
}

/* ------------------------------------------------------------------ */
/* Contractors                                                         */
/* ------------------------------------------------------------------ */

function renderContractors() {
  const rows = filtered();
  const groups = groupByValue(rows, row => row.contractor);
  if (groups.length && (!selectedContractor || !groups.some(group => group.key === selectedContractor))) {
    selectedContractor = groups[0].key;
  }
  renderTopContractors(groups);
  renderPareto(rows);
  renderBuckets(rows);
  renderContractorScatter(groups);
  renderContractorTable(rows, groups);
  renderContractorProfile(rows, groups);
}

function renderTopContractors(groups) {
  const top = groups.slice(0, 15).reverse();
  if (!top.length) { emptyChart('chartTopContractors'); return; }
  draw('chartTopContractors', [{
    type: 'bar', orientation: 'h',
    x: top.map(group => group.total / 1e9),
    y: top.map(group => group.key),
    marker: { color: top.map(group => group.key === selectedContractor ? C.gold : C.teal) },
    text: top.map(group => `${fmtMoney(group.total)} · ${group.count}`),
    textposition: 'outside', cliponaxis: false, textfont: { size: 8.5, color: C.ink },
    hovertemplate: '<b>%{y}</b><br>J$%{x:,.2f}B<br>%{text}<extra></extra>'
  }], {
    margin: { l: 168, r: 94, t: 8, b: 36 },
    bargap: 0.26,
    xaxis: { title: { text: 'J$ billion (nominal)', font: { size: 10 } }, rangemode: 'tozero' },
    yaxis: { tickfont: { size: 9.5 }, automargin: true }
  });
  const el = $('chartTopContractors');
  if (el) {
    if (el.removeAllListeners) el.removeAllListeners('plotly_click');
    el.on('plotly_click', event => {
      selectedContractor = event.points[0].y;
      renderContractors();
    });
  }
}

function renderPareto(rows) {
  const values = rows.map(row => row.amount).filter(value => value > 0).sort((a, b) => b - a);
  if (!values.length) { emptyChart('chartPareto'); return; }
  const total = sumValues(values);
  let cumulative = 0;
  const x = [];
  const y = [];
  values.forEach((value, index) => {
    cumulative += value;
    x.push((index + 1) / values.length * 100);
    y.push(cumulative / total * 100);
  });
  const markers = [1, 5, 10, 25].map(percent => {
    const index = Math.max(0, Math.ceil(values.length * percent / 100) - 1);
    return { percent: percent, value: y[index] };
  });
  draw('chartPareto', [
    { type: 'scatter', mode: 'lines', x: x, y: y, line: { color: C.teal, width: 2.6 }, fill: 'tozeroy', fillcolor: 'rgba(15,124,140,0.10)', hovertemplate: 'Top %{x:.1f}% of awards = %{y:.0f}% of value<extra></extra>', showlegend: false },
    { type: 'scatter', mode: 'lines', x: [0, 100], y: [0, 100], line: { color: C.slate, width: 1, dash: 'dash' }, hoverinfo: 'skip', showlegend: false },
    { type: 'scatter', mode: 'markers', x: markers.map(marker => marker.percent), y: markers.map(marker => marker.value), marker: { color: C.coral, size: 7 }, hovertemplate: 'top %{x}% = %{y:.0f}%<extra></extra>', showlegend: false }
  ], {
    margin: { l: 54, r: 18, t: 22, b: 44 },
    xaxis: { title: { text: 'Largest contracts (%)', font: { size: 10 } }, range: [0, 100] },
    yaxis: { title: { text: 'Cumulative value (%)', font: { size: 10 } }, range: [0, 101] },
    annotations: markers.map(marker => ({
      x: marker.percent, y: marker.value, xref: 'x', yref: 'y',
      text: `top ${marker.percent}% = ${marker.value.toFixed(0)}%`,
      showarrow: false, xanchor: 'left', yanchor: 'top', xshift: 8, yshift: -4,
      font: { size: 8.5, color: C.coral }
    }))
  });
}

function renderBuckets(rows) {
  const groups = groupRows(rows, row => row.contractor);
  if (!groups.length) { emptyChart('chartBuckets'); return; }
  const definitions = [
    { label: '1 contract', test: group => group.count === 1 },
    { label: '2-3 contracts', test: group => group.count >= 2 && group.count <= 3 },
    { label: '4-9 contracts', test: group => group.count >= 4 && group.count <= 9 },
    { label: '10+ contracts', test: group => group.count >= 10 }
  ];
  const buckets = definitions.map(definition => {
    const inBucket = groups.filter(definition.test);
    return {
      label: definition.label,
      contractors: inBucket.length,
      contracts: inBucket.reduce((acc, group) => acc + group.count, 0),
      value: inBucket.reduce((acc, group) => acc + group.total, 0)
    };
  });
  const totalContractors = groups.length || 1;
  const totalContracts = rows.length || 1;
  const totalValue = totalOf(rows) || 1;
  draw('chartBuckets', [
    { type: 'bar', name: 'Share of contractors', x: buckets.map(b => b.label), y: buckets.map(b => b.contractors / totalContractors * 100), marker: { color: C.teal }, hovertemplate: '%{x}: %{y:.1f}% of contractors<extra></extra>' },
    { type: 'bar', name: 'Share of contracts', x: buckets.map(b => b.label), y: buckets.map(b => b.contracts / totalContracts * 100), marker: { color: C.slate }, hovertemplate: '%{x}: %{y:.1f}% of contracts<extra></extra>' },
    { type: 'bar', name: 'Share of value', x: buckets.map(b => b.label), y: buckets.map(b => b.value / totalValue * 100), marker: { color: C.gold }, hovertemplate: '%{x}: %{y:.1f}% of value<extra></extra>' }
  ], {
    barmode: 'group', margin: { l: 50, r: 18, t: 28, b: 44 },
    yaxis: { title: { text: '% of total', font: { size: 10 } }, rangemode: 'tozero' },
    legend: { orientation: 'h', x: 0, y: 1.12, yanchor: 'bottom' }
  });
}

function renderContractorScatter(groups) {
  const top = groups.slice(0, 25);
  if (!top.length) { emptyChart('chartContractorScatter'); return; }
  top.forEach(group => {
    group.median = median(group.amounts);
    group.average = group.total / group.count;
  });
  const bubbleSize = value => Math.max(7, Math.min(30, 5 + Math.log10(Math.max(value, 1e5) / 1e5) * 5.2));
  const labelSet = new Set(top.slice(0, 5).map(group => group.key));
  draw('chartContractorScatter', [{
    type: 'scatter', mode: 'markers+text',
    x: top.map(group => group.count),
    y: top.map(group => group.total / 1e9),
    text: top.map(group => labelSet.has(group.key) ? trunc(group.key, 20) : ''),
    textposition: top.map(group => (labelSet.has(group.key) && group.count <= 2) ? 'middle right' : 'top center'),
    textfont: { size: 8, color: C.muted },
    customdata: top.map(group => [group.median / 1e6, group.average / 1e6, group.key]),
    marker: {
      size: top.map(group => bubbleSize(group.median)),
      sizemode: 'diameter',
      color: top.map(group => group.key === selectedContractor ? C.gold : C.teal),
      line: { color: top.map(group => group.key === selectedContractor ? C.gold : '#fff'), width: top.map(group => group.key === selectedContractor ? 3 : 1) },
      opacity: 0.72
    },
    hovertemplate: '<b>%{customdata[2]}</b><br>%{x:,} awards · J$%{y:,.2f}B<br>Median J$%{customdata[0]:,.1f}M · Average J$%{customdata[1]:,.1f}M<extra></extra>'
  }], {
    margin: { l: 56, r: 24, t: 30, b: 46 },
    xaxis: { title: { text: 'Number of awards', font: { size: 10 } }, rangemode: 'tozero' },
    yaxis: { title: { text: 'Total value (J$B)', font: { size: 10 } }, rangemode: 'tozero' }
  });
  const el = $('chartContractorScatter');
  if (el) {
    if (el.removeAllListeners) el.removeAllListeners('plotly_click');
    el.on('plotly_click', event => {
      selectedContractor = event.points[0].customdata[2];
      renderContractors();
    });
  }
}

function renderContractorTable(rows, groups) {
  const body = $('contractorTableBody');
  if (!body) return;
  const top = groups.slice(0, 15);
  if (!top.length) {
    body.innerHTML = '<tr><td colspan="6" class="empty-cell">No records match these filters.</td></tr>';
    return;
  }
  body.innerHTML = top.map(group => {
    const contractorRows = rows.filter(row => row.contractor === group.key);
    const topAgency = groupByValue(contractorRows, row => row.agency)[0];
    return `<tr data-contractor="${esc(group.key)}" class="${group.key === selectedContractor ? 'selected' : ''}">
      <td>${esc(trunc(group.key, 36))}</td>
      <td class="num">${fmtInt(group.count)}</td>
      <td class="num">${fmtMoney(group.total)}</td>
      <td class="num">${fmtMoney(median(group.amounts))}</td>
      <td class="num">${new Set(contractorRows.map(row => row.agency)).size}</td>
      <td>${topAgency ? esc(trunc(topAgency.key, 30)) : '—'}</td>
    </tr>`;
  }).join('');
}

function renderContractorProfile(rows, groups) {
  const container = $('contractorProfile');
  if (!container) return;
  let group = selectedContractor ? groups.find(item => item.key === selectedContractor) : null;
  if (!group) group = groups[0];
  if (!group) {
    container.innerHTML = '<h3>Contractor profile</h3><p class="note">No contractor records match these filters.</p>';
    const focus = $('contractorFocus');
    if (focus) focus.textContent = 'Select a contractor';
    return;
  }
  selectedContractor = group.key;
  const contractorRows = rows.filter(row => row.contractor === group.key);
  const known = contractorRows.filter(row => row.funding !== 'Unknown');
  const goj = totalOf(known) ? totalOf(known.filter(row => row.funding === 'GOJ')) / totalOf(known) * 100 : NaN;
  const total = totalOf(rows);
  const agencies = groupByValue(contractorRows, row => row.agency).slice(0, 4);
  const maxAgency = agencies.length ? agencies[0].total : 1;
  const focus = $('contractorFocus');
  if (focus) focus.innerHTML = `<span class="chip">${esc(trunc(group.key, 44))}</span>`;

  container.innerHTML = `
    <h3>${esc(trunc(group.key, 42))}</h3>
    <div class="profile-sub">${fmtInt(group.count)} awards · ${new Set(contractorRows.map(row => row.agency)).size} agencies · ${fmtPct(total ? group.total / total * 100 : 0)} of filtered value</div>
    <div class="profile-kpis">
      <div class="profile-kpi"><span>Total value</span><strong>${fmtMoney(group.total)}</strong></div>
      <div class="profile-kpi"><span>Median award</span><strong>${fmtMoney(median(group.amounts))}</strong></div>
      <div class="profile-kpi"><span>Largest award</span><strong>${fmtMoney(Math.max(...group.amounts))}</strong></div>
      <div class="profile-kpi"><span>GOJ share</span><strong>${Number.isFinite(goj) ? fmtPct(goj, 0) : '—'}</strong></div>
    </div>
    <div class="profile-bars">
      <h4>Top agencies served</h4>
      ${agencies.map(agency => `<div class="bar-row"><div><div>${esc(trunc(agency.key, 28))}</div><div class="bar-track"><div class="bar-fill" style="width:${Math.max(2, agency.total / maxAgency * 100)}%"></div></div></div><div class="bar-value">${fmtMoney(agency.total)}</div></div>`).join('')}
    </div>
    <button class="btn ghost" id="clearContractor" type="button" style="margin-top:9px;padding:5px 10px;font-size:10.5px">Clear profile</button>`;
  const clear = $('clearContractor');
  if (clear) clear.onclick = () => { selectedContractor = null; renderContractors(); };
}

/* ------------------------------------------------------------------ */
/* Procurement                                                         */
/* ------------------------------------------------------------------ */

function renderProcurementTab() {
  const rows = filtered();
  renderProcurementKpis(rows);
  renderMethodBars(rows);
  renderCompetitionDonut(rows);
  renderMethodTrend();
  renderMethodBox(rows);
  renderMethodSize(rows);
  renderMethodTable(rows);
  renderProcurementInsight(rows);
  const focus = $('procurementFocus');
  if (focus) focus.textContent = state.method === 'all' ? 'All methods' : state.method;
}

function renderProcurementKpis(rows) {
  const total = totalOf(rows);
  const definitions = [
    { key: 'Open competition', value: 'procOpen', sub: 'procOpenSub' },
    { key: 'Restricted competition', value: 'procRestricted', sub: 'procRestrictedSub' },
    { key: 'Direct / sole source', value: 'procDirect', sub: 'procDirectSub' },
    { key: 'Not specified', value: 'procUnspecified', sub: 'procUnspecifiedSub' }
  ];
  definitions.forEach(definition => {
    const group = groupRows(rows.filter(row => row.competition === definition.key), row => row.competition)[0];
    const amount = group ? group.total : 0;
    const count = group ? group.count : 0;
    $(definition.value).textContent = total ? fmtPct(amount / total * 100) : '—';
    $(definition.sub).textContent = total ? `${fmtMoney(amount)} · ${fmtInt(count)} contracts` : 'No records';
  });
}

function renderMethodBars(rows) {
  const groups = groupByValue(rows, row => row.method);
  if (!groups.length) { emptyChart('chartMethodBars'); return; }
  draw('chartMethodBars', [
    { type: 'bar', name: 'Value', x: groups.map(group => shortMethod(group.key)), y: groups.map(group => group.total / 1e9), marker: { color: groups.map(group => METHOD_COLORS[group.key] || C.slate) }, customdata: groups.map(group => group.key), hovertemplate: '<b>%{customdata}</b><br>J$%{y:,.2f}B<extra></extra>' },
    { type: 'scatter', mode: 'lines+markers', name: 'Contracts', x: groups.map(group => shortMethod(group.key)), y: groups.map(group => group.count), yaxis: 'y2', line: { color: C.gold, width: 2.2 }, marker: { size: 5, color: C.gold }, customdata: groups.map(group => group.key), hovertemplate: '%{customdata}: %{y:,} contracts<extra></extra>' }
  ], {
    margin: { l: 56, r: 58, t: 14, b: 92 },
    yaxis: { title: { text: 'J$ billion', font: { size: 10 } }, rangemode: 'tozero' },
    yaxis2: { title: { text: 'Contracts', font: { size: 10 } }, rangemode: 'tozero' },
    xaxis: { tickangle: -20, tickfont: { size: 9 } },
    hovermode: 'x unified'
  });
}

function renderCompetitionDonut(rows) {
  const groups = groupRows(rows, row => row.competition).sort((a, b) => b.total - a.total);
  if (!groups.length) { emptyChart('chartCompetition'); return; }
  draw('chartCompetition', [{
    type: 'pie', hole: 0.62,
    labels: groups.map(group => group.key),
    values: groups.map(group => group.total),
    marker: { colors: groups.map(group => COMP_COLORS[group.key] || C.slate), line: { color: '#fff', width: 1.5 } },
    textinfo: 'percent', textfont: { size: 10, color: '#fff' },
    hovertemplate: '<b>%{label}</b><br>J$%{value:,.0f}<br>%{percent}<extra></extra>',
    sort: false
  }], {
    margin: { l: 8, r: 8, t: 8, b: 8 },
    showlegend: true,
    legend: { orientation: 'h', x: 0, y: -0.02, yanchor: 'top', font: { size: 9 } },
    annotations: [
      { text: fmtMoney(totalOf(rows)), x: 0.5, y: 0.52, xref: 'paper', yref: 'paper', showarrow: false, font: { size: 17, color: C.navy, weight: 700 } },
      { text: 'contract value', x: 0.5, y: 0.43, xref: 'paper', yref: 'paper', showarrow: false, font: { size: 9, color: C.muted } }
    ]
  });
}

function renderMethodTrend() {
  const rows = filtered({ ignoreYear: true });
  if (!rows.length) { emptyChart('chartMethodTrend'); return; }
  const years = [...new Set(rows.map(row => row.year))].sort((a, b) => a - b);
  const totals = groupByValue(rows, row => row.method);
  const topMethods = totals.slice(0, 6).map(group => group.key);
  const byYear = {};
  rows.forEach(row => {
    if (!byYear[row.year]) byYear[row.year] = {};
    const key = topMethods.includes(row.method) ? row.method : 'Other methods';
    byYear[row.year][key] = (byYear[row.year][key] || 0) + row.amount;
  });
  const keys = [...topMethods];
  if (rows.some(row => !topMethods.includes(row.method))) keys.push('Other methods');
  draw('chartMethodTrend', keys.map(key => ({
    type: 'scatter', mode: 'lines', name: key, x: years,
    y: years.map(year => (byYear[year] || {})[key] || 0),
    stackgroup: 'methods', groupnorm: 'percent',
    line: { width: 0.4, color: key === 'Other methods' ? C.slate : (METHOD_COLORS[key] || C.slate) },
    fillcolor: key === 'Other methods' ? C.slate : (METHOD_COLORS[key] || C.slate),
    hovertemplate: `%{x} · ${key}: %{y:.1f}%<extra></extra>`
  })), {
    margin: { l: 54, r: 18, t: 14, b: 42 },
    hovermode: 'x unified',
    yaxis: { title: { text: 'Share of annual value (%)', font: { size: 10 } }, range: [0, 100], ticksuffix: '%' },
    xaxis: { dtick: 1 },
    legend: { orientation: 'h', x: 0, y: 1.12, yanchor: 'bottom', font: { size: 8.5 } }
  });
}

function renderMethodBox(rows) {
  const positive = rows.filter(row => row.amount > 0);
  if (!positive.length) { emptyChart('chartMethodBox'); return; }
  const groups = groupRows(positive, row => row.method).sort((a, b) => b.count - a.count).slice(0, 8);
  draw('chartMethodBox', groups.map(group => ({
    type: 'box', name: shortMethod(group.key), y: group.amounts,
    boxpoints: 'outliers', jitter: 0.25, pointpos: 0,
    marker: { size: 2, opacity: 0.35, color: METHOD_COLORS[group.key] || C.slate },
    line: { width: 1, color: METHOD_COLORS[group.key] || C.slate },
    fillcolor: (METHOD_COLORS[group.key] || C.slate) + '33',
    hovertemplate: '<b>%{x}</b><br>J$%{y:,.0f}<extra></extra>'
  })), {
    margin: { l: 60, r: 18, t: 10, b: 84 },
    showlegend: false,
    yaxis: { type: 'log', title: { text: 'J$ (log scale)', font: { size: 10 } }, tickvals: [1e5, 1e6, 1e7, 1e8, 1e9, 1e10], ticktext: ['100K', '1M', '10M', '100M', '1B', '10B'] },
    xaxis: { tickangle: -18, tickfont: { size: 8.5 } }
  });
}

function renderMethodSize(rows) {
  const groups = groupByValue(rows, row => row.method).slice(0, 8).reverse();
  if (!groups.length) { emptyChart('chartMethodSize'); return; }
  draw('chartMethodSize', [
    { type: 'bar', orientation: 'h', name: 'Median', y: groups.map(group => shortMethod(group.key)), x: groups.map(group => median(group.amounts) / 1e6), marker: { color: C.teal }, customdata: groups.map(group => group.key), hovertemplate: '<b>%{customdata}</b><br>Median J$%{x:,.1f}M<extra></extra>' },
    { type: 'bar', orientation: 'h', name: 'Mean', y: groups.map(group => shortMethod(group.key)), x: groups.map(group => group.total / group.count / 1e6), marker: { color: C.gold }, customdata: groups.map(group => group.key), hovertemplate: '<b>%{customdata}</b><br>Mean J$%{x:,.1f}M<extra></extra>' }
  ], {
    barmode: 'group', margin: { l: 132, r: 32, t: 22, b: 42 },
    xaxis: { title: { text: 'J$ million', font: { size: 10 } }, rangemode: 'tozero' },
    yaxis: { tickfont: { size: 9.5 }, automargin: true },
    legend: { orientation: 'h', x: 0, y: 1.12, yanchor: 'bottom' }
  });
}

function renderMethodTable(rows) {
  const body = $('methodTableBody');
  if (!body) return;
  const groups = groupByValue(rows, row => row.method);
  const total = totalOf(rows);
  if (!groups.length) {
    body.innerHTML = '<tr><td colspan="6" class="empty-cell">No records match these filters.</td></tr>';
    return;
  }
  body.innerHTML = groups.map(group => {
    const methodRows = rows.filter(row => row.method === group.key);
    const profile = groupRows(methodRows, row => row.competition)[0];
    return `<tr data-method="${esc(group.key)}" class="${group.key === state.method ? 'selected' : ''}">
      <td>${esc(group.key)}</td>
      <td class="num">${fmtInt(group.count)}</td>
      <td class="num">${fmtMoney(group.total)}</td>
      <td class="num">${fmtMoney(median(group.amounts))}</td>
      <td class="num">${fmtPct(total ? group.total / total * 100 : 0)}</td>
      <td><span class="badge grey">${profile ? esc(profile.key) : '—'}</span></td>
    </tr>`;
  }).join('');
}

function renderProcurementInsight(rows) {
  if (!rows.length) {
    $('procurementInsight').innerHTML = '<div class="insight-item"><span class="dot"></span><div><strong>No records</strong>Adjust or reset the filters.</div></div>';
    return;
  }
  const total = totalOf(rows);
  const share = key => total ? totalOf(rows.filter(row => row.competition === key)) / total * 100 : 0;
  const count = key => rows.filter(row => row.competition === key).length;
  const notSpecified = share('Not specified');
  $('procurementInsight').innerHTML = `
    <div class="insight-item"><span class="dot"></span><div><strong>Open competition</strong>${fmtPct(share('Open competition'))} of value across ${fmtInt(count('Open competition'))} awards.</div></div>
    <div class="insight-item"><span class="dot"></span><div><strong>Restricted competition</strong>${fmtPct(share('Restricted competition'))} of value; selective and limited tenders are the main routes.</div></div>
    <div class="insight-item"><span class="dot"></span><div><strong>Disclosure gap</strong>${fmtPct(notSpecified)} of value has no stated method, so competition shares are lower bounds.</div></div>`;
}

/* ------------------------------------------------------------------ */
/* Quality and models                                                  */
/* ------------------------------------------------------------------ */

function renderQuality() {
  const summary = META.summary;
  $('qRecords').textContent = fmtInt(summary.contracts);
  $('qMissingFund').textContent = fmtPct(summary.missing_fund_pct);
  $('qMissingMethod').textContent = fmtPct(summary.missing_method_pct);
  $('qZero').textContent = fmtInt(summary.zero_value_contracts);
  $('qKnown').textContent = fmtInt(summary.known_funding_contracts);

  renderMissing();
  renderDisclosure();
  renderCurrency();
  renderModelCompare();
  renderFeatureSets();
  renderConfusion();
  renderImportance();
  renderModelNotes();
}

function renderMissing() {
  const rows = META.quality.missing;
  draw('chartMissing', [{
    type: 'bar', orientation: 'h',
    x: rows.map(row => row.pct),
    y: rows.map(row => row.field),
    marker: { color: rows.map((row, index) => index < 2 ? C.coral : C.gold) },
    text: rows.map(row => `${fmtPct(row.pct)} (${fmtInt(row.missing)})`),
    textposition: 'outside', cliponaxis: false, textfont: { size: 9 },
    hovertemplate: '<b>%{y}</b><br>%{x:.1f}% missing<extra></extra>'
  }], {
    margin: { l: 138, r: 82, t: 8, b: 38 },
    xaxis: { title: { text: '% of records', font: { size: 10 } }, range: [0, 100] },
    yaxis: { autorange: 'reversed', tickfont: { size: 9.5 } }
  });
}

function renderDisclosure() {
  const byYear = {};
  for (const row of RECORDS) {
    if (!byYear[row.year]) byYear[row.year] = { known: 0, unknown: 0 };
    if (row.funding === 'Unknown') byYear[row.year].unknown += 1;
    else byYear[row.year].known += 1;
  }
  const known = YEARS.map(year => (byYear[year] || {}).known || 0);
  const unknown = YEARS.map(year => (byYear[year] || {}).unknown || 0);
  const share = YEARS.map((year, index) => {
    const total = known[index] + unknown[index];
    return total ? known[index] / total * 100 : 0;
  });
  draw('chartDisclosure', [
    { type: 'bar', name: 'Funder disclosed', x: YEARS, y: known, marker: { color: C.teal }, hovertemplate: '%{x}: %{y:,} with funder<extra></extra>' },
    { type: 'bar', name: 'Funder missing', x: YEARS, y: unknown, marker: { color: '#C9D2DA' }, hovertemplate: '%{x}: %{y:,} missing<extra></extra>' },
    { type: 'scatter', mode: 'lines+markers', name: 'Disclosure rate', x: YEARS, y: share, yaxis: 'y2', line: { color: C.gold, width: 2 }, marker: { size: 4, color: C.gold }, hovertemplate: '%{x}: %{y:.1f}% disclosed<extra></extra>' }
  ], {
    barmode: 'stack', margin: { l: 56, r: 56, t: 18, b: 42 },
    yaxis: { title: { text: 'Contracts', font: { size: 10 } } },
    yaxis2: { title: { text: 'Disclosure rate (%)', font: { size: 10 } }, range: [0, 105], ticksuffix: '%', showgrid: false },
    xaxis: { dtick: 1 },
    shapes: [{ type: 'line', x0: 2007.5, x1: 2007.5, y0: 0, y1: 1, yref: 'paper', line: { color: C.coral, dash: 'dot', width: 1.3 } }],
    annotations: [{ x: 2004, y: 0.72, yref: 'paper', text: 'Funder reporting begins 2008 →', showarrow: false, font: { size: 8, color: C.coral } }],
    hovermode: 'x unified'
  });
}

function renderCurrency() {
  const rows = META.quality.currency;
  const jmd = rows.filter(row => row.currency === 'JMD').reduce((acc, row) => acc + row.contracts, 0);
  const usd = rows.filter(row => row.currency === 'USD').reduce((acc, row) => acc + row.contracts, 0);
  const other = rows.reduce((acc, row) => acc + row.contracts, 0) - jmd - usd;
  draw('chartCurrency', [{
    type: 'pie', hole: 0.58,
    labels: ['JMD', 'USD', 'Other*'],
    values: [jmd, usd, other],
    marker: { colors: [C.teal, C.gold, C.slate], line: { color: '#fff', width: 1.4 } },
    textinfo: 'label+percent', textfont: { size: 10 },
    hovertemplate: '<b>%{label}</b><br>%{value:,} contracts<br>%{percent}<extra></extra>'
  }], {
    margin: { l: 8, r: 8, t: 8, b: 8 },
    showlegend: false,
    annotations: [
      { text: 'Currency', x: 0.5, y: 0.5, xref: 'paper', yref: 'paper', showarrow: false, font: { size: 11, color: C.muted } },
      { text: '* GBP, CAD, EUR, CHF', x: 0.5, y: -0.08, xref: 'paper', yref: 'paper', showarrow: false, font: { size: 8, color: C.muted } }
    ]
  });
}

function renderModelCompare() {
  const models = META.models.models;
  const shortName = name => name.replace('Decision Tree', 'DT').replace('Neural Network', 'Neural Net');
  draw('chartModelCompare', [
    { type: 'bar', name: 'Accuracy', x: models.map(model => shortName(model.model)), y: models.map(model => model.accuracy * 100), marker: { color: C.teal }, customdata: models.map(model => model.model), text: models.map(model => fmtPct(model.accuracy * 100, 1)), textposition: 'outside', textfont: { size: 9 }, hovertemplate: '<b>%{customdata}</b><br>Accuracy %{y:.1f}%<extra></extra>' },
    { type: 'bar', name: 'Macro F1', x: models.map(model => shortName(model.model)), y: models.map(model => model.macro_f1 * 100), marker: { color: C.gold }, customdata: models.map(model => model.model), text: models.map(model => fmtPct(model.macro_f1 * 100, 1)), textposition: 'outside', textfont: { size: 9 }, hovertemplate: '<b>%{customdata}</b><br>Macro F1 %{y:.1f}%<extra></extra>' },
    { type: 'scatter', mode: 'lines', name: 'Majority baseline', x: [shortName(models[0].model), shortName(models[models.length - 1].model)], y: [META.models.baseline_accuracy * 100, META.models.baseline_accuracy * 100], line: { color: C.coral, dash: 'dash', width: 1.4 }, hoverinfo: 'skip' }
  ], {
    barmode: 'group', margin: { l: 48, r: 18, t: 24, b: 74 },
    yaxis: { title: { text: '%', font: { size: 10 } }, range: [40, 92] },
    xaxis: { tickangle: 0, tickfont: { size: 9 } },
    legend: { orientation: 'h', x: 0, y: 1.14, yanchor: 'bottom', font: { size: 9 } }
  });
}

function renderFeatureSets() {
  const rows = META.models.feature_sets.slice().reverse();
  draw('chartFeatureSets', [{
    type: 'bar', orientation: 'h',
    x: rows.map(row => row.accuracy * 100),
    y: rows.map(row => row.feature_set),
    marker: { color: rows.map(row => row.feature_set === '+ agency' ? C.teal : C.gold) },
    text: rows.map(row => fmtPct(row.accuracy * 100, 1)),
    textposition: 'outside', cliponaxis: false, textfont: { size: 9 },
    hovertemplate: '<b>%{y}</b><br>Accuracy %{x:.1f}%<extra></extra>'
  }], {
    margin: { l: 138, r: 70, t: 12, b: 40 },
    xaxis: { title: { text: 'Accuracy (%)', font: { size: 10 } }, range: [40, 90] },
    yaxis: { tickfont: { size: 9.5 } },
    shapes: [{ type: 'line', x0: META.models.baseline_accuracy * 100, x1: META.models.baseline_accuracy * 100, y0: 0, y1: 1, yref: 'paper', line: { color: C.coral, dash: 'dash', width: 1.3 } }],
    annotations: [{ x: META.models.baseline_accuracy * 100, y: 1.02, yref: 'paper', text: 'baseline', showarrow: false, font: { size: 8, color: C.coral } }]
  });
}

function renderConfusion() {
  const labels = META.models.labels;
  const z = META.models.best_confusion;
  draw('chartConfusion', [{
    type: 'heatmap',
    x: labels, y: labels, z: z,
    colorscale: [[0, '#F3F8FA'], [1, '#0B5563']],
    text: z.map(row => row.map(value => fmtInt(value))),
    texttemplate: '%{text}', textfont: { size: 13 },
    hovertemplate: 'Actual %{y} · predicted %{x}: %{z:,}<extra></extra>',
    showscale: false,
    xgap: 2, ygap: 2
  }], {
    margin: { l: 76, r: 18, t: 16, b: 52 },
    xaxis: { title: { text: 'Predicted label', font: { size: 10 } }, side: 'bottom' },
    yaxis: { title: { text: 'Actual label', font: { size: 10 } }, autorange: 'reversed' }
  });
}

function renderImportance() {
  const rows = META.models.feature_importance.slice().reverse();
  draw('chartImportance', [{
    type: 'bar', orientation: 'h',
    x: rows.map(row => row.importance),
    y: rows.map(row => row.feature),
    marker: { color: rows.map((row, index) => index === rows.length - 1 ? C.teal : C.slate) },
    text: rows.map(row => fmtPct(row.importance, 1)),
    textposition: 'outside', cliponaxis: false, textfont: { size: 9 },
    hovertemplate: '<b>%{y}</b><br>%{x:.1f}% of importance<extra></extra>'
  }], {
    margin: { l: 138, r: 58, t: 10, b: 40 },
    xaxis: { title: { text: 'Importance (%)', font: { size: 10 } }, rangemode: 'tozero' },
    yaxis: { tickfont: { size: 9.5 } }
  });
}

function renderModelNotes() {
  const notes = META.models.notes || [];
  const best = META.models.models.find(model => model.model === META.models.best_model);
  $('modelNotes').innerHTML = `
    <p style="margin:0 0 8px"><strong>Best model:</strong> ${esc(META.models.best_model)} — ${fmtPct(META.models.best_accuracy * 100)} accuracy, ${best ? fmtPct(best.macro_f1 * 100) : '—'} macro F1.</p>
    <ul>${notes.map(note => `<li>${esc(note)}</li>`).join('')}</ul>
    <p style="margin:8px 0 0">The target is <strong>GOJ vs Non-GOJ</strong> for ${fmtInt(META.models.n_known)} records with a disclosed funder. Majority baseline: ${fmtPct(META.models.baseline_accuracy * 100)}.</p>`;
}

/* ------------------------------------------------------------------ */
/* Tabs, events, download                                              */
/* ------------------------------------------------------------------ */

function renderActiveTab() {
  if (activeTab === 'overview') renderOverview();
  else if (activeTab === 'agencies') renderAgencies();
  else if (activeTab === 'contractors') renderContractors();
  else if (activeTab === 'procurement') renderProcurementTab();
  else if (activeTab === 'quality') renderQuality();
}

const TABS = ['overview', 'agencies', 'contractors', 'procurement', 'quality'];

function activateTab(tab, options) {
  const opts = options || {};
  if (!TABS.includes(tab)) tab = 'overview';
  activeTab = tab;
  if (!opts.silent && window.location.hash !== '#' + tab) {
    try { history.replaceState(null, '', '#' + tab); } catch (error) { /* file:// edge cases */ }
  }
  document.querySelectorAll('.tab-btn').forEach(button => {
    const on = button.dataset.tab === tab;
    button.classList.toggle('active', on);
    button.setAttribute('aria-selected', on ? 'true' : 'false');
  });
  document.querySelectorAll('.tab-panel').forEach(panel => {
    panel.classList.toggle('active', panel.id === 'tab-' + tab);
  });
  const rows = filtered();
  updateKpis(rows);
  updateFilterSummary(rows);
  renderActiveTab();
  requestAnimationFrame(() => {
    document.querySelectorAll('#tab-' + tab + ' .chart').forEach(el => {
      if (el.data) Plotly.Plots.resize(el);
    });
  });
}

function updateAll() {
  const rows = filtered();
  updateKpis(rows);
  updateFilterSummary(rows);
  renderActiveTab();
}

function downloadCsv() {
  const rows = filtered();
  const headers = ['id', 'date', 'year', 'agency', 'contractor', 'fund', 'funding', 'method', 'competition', 'currency', 'amount', 'description'];
  const csvCell = value => `"${String(value == null ? '' : value).replace(/"/g, '""')}"`;
  const lines = [headers.join(',')].concat(rows.map(row => headers.map(header => csvCell(row[header])).join(',')));
  const blob = new Blob([lines.join('\n')], { type: 'text/csv;charset=utf-8;' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'ncc_filtered_contracts.csv';
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(a.href);
}

function bindEvents() {
  $('yearFilter').addEventListener('change', event => { state.year = event.target.value; updateAll(); });
  $('fundingFilter').addEventListener('change', event => { state.funding = event.target.value; updateAll(); });
  $('methodFilter').addEventListener('change', event => { state.method = event.target.value; updateAll(); });
  $('agencyFilter').addEventListener('change', event => { state.agency = event.target.value; updateAll(); });
  $('resetFilters').addEventListener('click', resetFilters);
  $('downloadCsv').addEventListener('click', downloadCsv);

  document.querySelectorAll('.tab-btn').forEach(button => {
    button.addEventListener('click', () => activateTab(button.dataset.tab));
  });

  const topTable = $('topContractsTable');
  if (topTable) {
    topTable.addEventListener('click', event => {
      const row = event.target.closest('tr[data-agency]');
      if (!row) return;
      state.agency = row.dataset.agency;
      syncFilters();
      updateAll();
    });
  }

  const agencyTable = $('agencyTable');
  if (agencyTable) {
    agencyTable.addEventListener('click', event => {
      const row = event.target.closest('tr[data-agency]');
      if (!row) return;
      state.agency = row.dataset.agency;
      syncFilters();
      updateAll();
    });
  }

  const contractorTable = $('contractorTable');
  if (contractorTable) {
    contractorTable.addEventListener('click', event => {
      const row = event.target.closest('tr[data-contractor]');
      if (!row) return;
      selectedContractor = row.dataset.contractor;
      renderContractors();
      const profile = $('contractorProfile');
      if (profile) profile.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    });
  }

  const methodTable = $('methodTable');
  if (methodTable) {
    methodTable.addEventListener('click', event => {
      const row = event.target.closest('tr[data-method]');
      if (!row) return;
      state.method = row.dataset.method;
      syncFilters();
      updateAll();
    });
  }

  window.addEventListener('resize', () => {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => {
      document.querySelectorAll('.tab-panel.active .chart').forEach(el => {
        if (el.data) Plotly.Plots.resize(el);
      });
    }, 120);
  });
}

function init() {
  initFilters();
  bindEvents();
  const initialTab = (window.location.hash || '').replace('#', '');
  activateTab(TABS.includes(initialTab) ? initialTab : 'overview', { silent: true });
}

window.addEventListener('hashchange', () => {
  const tab = (window.location.hash || '').replace('#', '');
  if (TABS.includes(tab) && tab !== activeTab) activateTab(tab, { silent: true });
});

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', init);
} else {
  init();
}
