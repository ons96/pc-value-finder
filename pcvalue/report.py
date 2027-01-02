"""Static HTML leaderboard report (no external assets or CDN dependencies)."""

from __future__ import annotations

import html
from pathlib import Path
from typing import Optional

STYLE = """
body { font-family: system-ui, -apple-system, "Segoe UI", sans-serif; margin: 0; padding: 24px;
       color: #17212b; background: #f6f8fa; line-height: 1.45; }
h1 { margin: 0 0 4px; font-size: 1.7rem; }
h2 { margin-top: 32px; font-size: 1.25rem; border-bottom: 1px solid #d0d7de; padding-bottom: 6px; }
h3 { margin: 20px 0 6px; font-size: 1.05rem; }
main { max-width: 1100px; margin: 0 auto; }
.meta, .note { color: #57606a; font-size: 0.9rem; }
.card { background: #fff; border: 1px solid #d0d7de; border-radius: 8px; padding: 14px 16px;
        margin: 12px 0; overflow-x: auto; }
table { border-collapse: collapse; width: 100%; font-size: 0.88rem; }
th, td { border-bottom: 1px solid #e6eaef; padding: 6px 8px; text-align: left; vertical-align: top; }
th { background: #f0f3f6; position: sticky; top: 0; }
td.num, th.num { text-align: right; font-variant-numeric: tabular-nums; }
.pass { color: #1a7f37; font-weight: 600; }
.miss { color: #cf222e; font-weight: 600; }
.drop { color: #1a7f37; }
.rise { color: #cf222e; }
.controls { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; margin: 10px 0; }
.controls input, .controls select { padding: 5px 8px; font-size: 0.9rem; }
button.cond { padding: 6px 12px; border: 1px solid #d0d7de; background: #fff; border-radius: 6px;
              cursor: pointer; }
button.cond.active { background: #0969da; color: #fff; border-color: #0969da; }
.assumptions { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 4px 18px; }
"""

FILTER_SCRIPT = """
(function () {
  var state = { condition: null, budget: null };
  var buttons = document.querySelectorAll('button.cond');
  var rows = document.querySelectorAll('#all-builds tbody tr');
  function apply() {
    rows.forEach(function (row) {
      var okCond = !state.condition || row.getAttribute('data-condition') === state.condition;
      var price = parseFloat(row.getAttribute('data-purchase'));
      var okBudget = !state.budget || isNaN(price) || price <= state.budget;
      row.style.display = (okCond && okBudget) ? '' : 'none';
    });
  }
  buttons.forEach(function (btn) {
    btn.addEventListener('click', function () {
      buttons.forEach(function (b) { b.classList.remove('active'); });
      btn.classList.add('active');
      state.condition = btn.getAttribute('data-condition');
      apply();
    });
  });
  var budget = document.getElementById('budget-input');
  if (budget) {
    budget.addEventListener('input', function () {
      state.budget = budget.value ? parseFloat(budget.value) : null;
      apply();
    });
  }
})();
"""


def _e(value) -> str:
    return html.escape("" if value is None else str(value))


def _money(value) -> str:
    if value is None:
        return "-"
    return f"${value:,.2f}"


def _score(value, digits: int = 1) -> str:
    if value is None:
        return "-"
    return f"{value:.{digits}f}"


def _row(b: dict) -> str:
    status = '<span class="pass">PASS</span>' if b["meets_target"] else '<span class="miss">MISS</span>'
    failed = "<br>".join(_e(x) for x in b.get("failed_requirements", []))
    notes = "<br>".join(_e(x) for x in b.get("upgrade_notes", []))
    return (
        f'<tr data-condition="{_e(b["condition_mix"])}" '
        f'data-purchase="{_e(b["purchase_cost_cad"])}">'
        f'<td>{_e(b["condition_mix"])}</td>'
        f'<td>{_e(b["cpu_id"])}<br>{_e(b["gpu_id"])}</td>'
        f'<td>{status}{("<br>" + failed) if failed else ""}</td>'
        f'<td class="num">{_money(b["purchase_cost_cad"])}</td>'
        f'<td class="num">{_money(b["net_tco_cad"])}</td>'
        f'<td class="num">{_score(b["performance_score"])}</td>'
        f'<td class="num">{_score(b["value_score"], 6)}</td>'
        f'<td class="num">{_score(b["tco_value_score"], 6)}</td>'
        f'<td>{"yes" if b["is_pareto"] else "no"}</td>'
        f'<td>{notes}</td>'
        f'</tr>'
    )


def _table(builds: list[dict], limit: int) -> str:
    if not builds:
        return '<p class="note">No builds match this view.</p>'
    header = (
        "<thead><tr><th>Condition</th><th>CPU / GPU</th><th>Target</th>"
        '<th class="num">Purchase CAD</th><th class="num">Net TCO CAD</th>'
        '<th class="num">Perf</th><th class="num">Value</th><th class="num">TCO value</th>'
        "<th>Pareto</th><th>Upgrade notes</th></tr></thead>"
    )
    rows = "".join(_row(b) for b in builds[:limit])
    return f"<table>{header}<tbody>{rows}</tbody></table>"


def _price_changes_html(price_changes: Optional[dict]) -> str:
    if not price_changes or price_changes.get("compared_to") is None:
        return '<p class="note">No previous snapshot yet. The next refresh will show price changes.</p>'
    drops = price_changes.get("drops", [])
    rises = price_changes.get("rises", [])

    def rows(items, css):
        if not items:
            return '<p class="note">None.</p>'
        out = [
            "<table><thead><tr><th>Part</th><th>Condition</th>"
            '<th class="num">Before CAD</th><th class="num">After CAD</th>'
            '<th class="num">Change</th><th class="num">Change %</th></tr></thead><tbody>'
        ]
        for item in items:
            out.append(
                f"<tr><td>{_e(item['part_id'])}</td><td>{_e(item['condition'])}</td>"
                f'<td class="num">{_money(item["from"])}</td>'
                f'<td class="num">{_money(item["to"])}</td>'
                f'<td class="num {css}">{item["change"]:+.2f}</td>'
                f'<td class="num {css}">{item["pct"]:+.2f}%</td></tr>'
            )
        out.append("</tbody></table>")
        return "".join(out)

    return (
        f'<p class="note">Compared with snapshot {_e(price_changes["compared_to"])}. '
        f'Unchanged prices: {_e(price_changes.get("unchanged", 0))}.</p>'
        f"<h3>Biggest drops</h3>{rows(drops, 'drop')}"
        f"<h3>Biggest rises</h3>{rows(rises, 'rise')}"
    )


def _assumptions_html(assumptions: dict) -> str:
    items = [
        ("Region", f"{assumptions.get('region')} ({assumptions.get('country')})"),
        ("Currency", assumptions.get("currency")),
        ("Condition", assumptions.get("condition")),
        ("Ownership", f"{assumptions.get('ownership_years')} years"),
        ("Load hours / week", assumptions.get("load_hours_per_week")),
        ("Idle hours / week", assumptions.get("idle_hours_per_week")),
        ("Electricity price", f"${assumptions.get('electricity_price_per_kwh')} / kWh"),
        ("Sales tax", f"{float(assumptions.get('tax_rate', 0)) * 100:.2f}% on {assumptions.get('tax_applies_to')}"),
        ("Regional rate source", assumptions.get("region_source_url")),
        ("Regional rates as of", assumptions.get("region_as_of")),
        ("FX (CAD per USD)", assumptions.get("fx_rate_cad_per_usd")),
        ("Budget", assumptions.get("budget")),
    ]
    cells = "".join(f"<div><strong>{_e(k)}:</strong> {_e(v)}</div>" for k, v in items)
    return f'<div class="assumptions">{cells}</div>'


def _sources_html(coverage: Optional[dict]) -> str:
    if not coverage:
        return '<p class="note">Prices come from the seed parts table (data/seed/parts.csv).</p>'
    rows = []
    for name, info in sorted(coverage.items()):
        reason = f" ({info.get('reason')})" if info.get("reason") else ""
        rows.append(
            f"<tr><td>{_e(name)}</td><td>{_e(info.get('status'))}</td>"
            f"<td class=\"num\">{_e(info.get('rows', 0))}</td><td>{_e(info.get('as_of', ''))}</td>"
            f"<td>{_e(reason)}</td></tr>"
        )
    return (
        "<table><thead><tr><th>Source</th><th>Status</th>"
        '<th class="num">Rows</th><th>As of</th><th>Note</th></tr></thead><tbody>'
        + "".join(rows)
        + "</tbody></table>"
    )


def render_leaderboard_html(
    views: dict[str, list[dict]],
    assumptions: dict,
    coverage: Optional[dict] = None,
    price_changes: Optional[dict] = None,
    target_description: str = "",
    as_of: str = "",
    limit: int = 10,
) -> str:
    """Render a static leaderboard page from builds grouped by condition."""
    conditions = list(views.keys())
    primary = conditions[0] if conditions else "new"
    primary_builds = views.get(primary, [])

    tco_builds = sorted(
        (b for b in primary_builds if b["meets_target"]),
        key=lambda b: b["net_tco_cad"],
    )
    value_builds = sorted(
        primary_builds,
        key=lambda b: (b["value_score"] if b["value_score"] is not None else -1),
        reverse=True,
    )

    all_builds = []
    for condition in conditions:
        all_builds.extend(views.get(condition, []))

    cond_buttons = "".join(
        f'<button class="cond{" active" if c == primary else ""}" '
        f'data-condition="{_e(mix)}">{_e(c)}</button>'
        for c in conditions
        for mix in [views[c][0]["condition_mix"] if views[c] else c]
    )

    target = target_description or "best value (no target)"
    sections = f"""
<main>
  <h1>PC Value Finder leaderboard</h1>
  <p class="meta">As of {_e(as_of)} &middot; Target: {_e(target)} &middot; Showing top {limit} builds per view</p>

  <h2>Assumptions</h2>
  <div class="card">{_assumptions_html(assumptions)}</div>

  <h2>Price changes</h2>
  <div class="card">{_price_changes_html(price_changes)}</div>

  <h2>Cheapest TCO that meets target</h2>
  <div class="card">{_table(tco_builds, limit)}</div>

  <h2>Best value builds</h2>
  <div class="card">{_table(value_builds, limit)}</div>

  <h2>All builds (filter by budget and condition)</h2>
  <div class="card">
    <div class="controls">
      <span>Condition:</span>{cond_buttons}
      <label for="budget-input">Max purchase budget (CAD):</label>
      <input id="budget-input" type="number" min="0" step="50" placeholder="e.g. 1500">
    </div>
    <table id="all-builds">
      <thead><tr><th>Condition</th><th>CPU / GPU</th><th>Target</th>
      <th class="num">Purchase CAD</th><th class="num">Net TCO CAD</th>
      <th class="num">Perf</th><th class="num">Value</th><th class="num">TCO value</th>
      <th>Pareto</th><th>Upgrade notes</th></tr></thead>
      <tbody>
        {"".join(_row(b) for b in all_builds)}
      </tbody>
    </table>
  </div>

  <h2>Data sources</h2>
  <div class="card">{_sources_html(coverage)}</div>
  <p class="note">Prices, power draw and rates are estimates. Verify before buying.
  No external scripts or CDN assets are used on this page.</p>
</main>
<script>{FILTER_SCRIPT}</script>
"""
    return (
        "<!DOCTYPE html>\n"
        '<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        "<title>PC Value Finder leaderboard</title>\n"
        f"<style>{STYLE}</style>\n</head>\n<body>\n{sections}</body>\n</html>\n"
    )


def write_html(path: Path, content: str) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
