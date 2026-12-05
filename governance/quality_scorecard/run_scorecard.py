"""
run_scorecard.py
-----------------
Data quality scorecard for the three marts produced by olist-data-platform.
Reads the built DuckDB file (this repo audits the pipeline's output, it doesn't
re-run it) and writes a self-contained HTML report.

Dimensions per table:
  - Completeness: % non-null on analytically important columns, measured only
    over the rows where a value is expected (e.g. delivered_at on delivered orders)
  - Uniqueness:   % unique values on the grain key
  - Validity:     % of non-null values inside each contract's accepted_values
  - Business rules: cross-column rules that schema checks can't express
    (e.g. repeat-buyer segments contain only repeat buyers)

Exit code is non-zero if any table grades below B (overall < 90%) or any
business rule is violated, so CI treats a quality regression as an incident
(governance_policy.md, section 3).

Usage:
    python governance/quality_scorecard/run_scorecard.py [--db PATH]

Env: OLIST_DB_PATH (default: sibling checkout ../olist-data-platform/data/olist.duckdb)
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import os
import sys
from pathlib import Path

import duckdb
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DB = REPO_ROOT.parent / "olist-data-platform" / "data" / "olist.duckdb"
CONTRACTS_DIR = REPO_ROOT / "governance" / "data_contracts"
OUTPUT_HTML = Path(__file__).resolve().parent / "scorecard.html"
SCHEMA = "main_marts"
FAIL_BELOW = 90.0  # grade B threshold

# Completeness checks: (column, filter for rows where a value is expected).
COMPLETENESS = {
    "mart_orders": [
        ("order_id", None), ("customer_unique_id", None), ("customer_state", None),
        ("ordered_at", None), ("order_gross_value", "order_status not in ('canceled', 'unavailable')"),
        ("payment_total", None), ("delivered_at", "is_delivered"), ("review_score", "is_delivered"),
    ],
    "mart_seller_performance": [
        ("seller_id", None), ("gross_revenue", None), ("seller_state", None),
        ("late_delivery_pct", "delivered_orders > 0"), ("avg_review_score", "delivered_orders > 0"),
        ("risk_status", None),
    ],
    "mart_customer_segments": [
        ("customer_unique_id", None), ("recency_days", None), ("monetary_value", None),
        ("avg_review_score", None), ("customer_segment", None),
    ],
}

# Business rules: (name, table, SQL counting violating rows). Each would have
# caught a real defect found in the platform's audit history.
RULES = [
    ("Repeat-buyer segments contain only repeat buyers", "mart_customer_segments",
     "select count(*) from {t} where (customer_segment in ('champions','loyal','at_risk') and frequency < 2) "
     "or (customer_segment not in ('champions','loyal','at_risk') and frequency <> 1)"),
    ("Recency is never negative", "mart_customer_segments",
     "select count(*) from {t} where recency_days < 0"),
    ("At-risk sellers have at least 5 delivered orders", "mart_seller_performance",
     "select count(*) from {t} where is_at_risk and delivered_orders < 5"),
    ("Seller late % is within 0-100", "mart_seller_performance",
     "select count(*) from {t} where late_delivery_pct < 0 or late_delivery_pct > 100"),
    ("Seller revenue = item revenue + freight revenue", "mart_seller_performance",
     "select count(*) from {t} where abs(gross_revenue - item_revenue - freight_revenue) > 0.01"),
    ("Total seller revenue reconciles to order GMV", "mart_seller_performance",
     "select (abs((select sum(gross_revenue) from {t}) - (select sum(order_gross_value) from "
     + SCHEMA + ".mart_orders)) > 1)::int"),
    ("Late flag only on delivered orders", "mart_orders",
     "select count(*) from {t} where is_late_delivery and not is_delivered"),
    ("Delivered orders are not dated before purchase", "mart_orders",
     "select count(*) from {t} where delivered_at < ordered_at"),
]


def accepted_values_from_contracts() -> dict[str, dict[str, list]]:
    out: dict[str, dict[str, list]] = {}
    for path in CONTRACTS_DIR.glob("*.yml"):
        doc = yaml.safe_load(path.read_text())
        out[doc["contract"]["name"]] = {
            c["column"]: c["accepted_values"] for c in doc["schema"] if "accepted_values" in c
        }
    return out


def grains_from_contracts() -> dict[str, str]:
    return {
        (doc := yaml.safe_load(p.read_text()))["contract"]["name"]: doc["grain"]
        for p in CONTRACTS_DIR.glob("*.yml")
    }


def lit(v) -> str:
    return str(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else "'" + str(v).replace("'", "''") + "'"


def score_table(con, table: str, key: str, validity: dict[str, list]) -> dict:
    t = f"{SCHEMA}.{table}"
    rows = con.execute(f"select count(*) from {t}").fetchone()[0]

    detail = []
    for col, where in COMPLETENESS[table]:
        cond = f"where {where}" if where else ""
        expected, filled = con.execute(f"select count(*), count({col}) from {t} {cond}").fetchone()
        detail.append((col, where or "all rows", 100.0 * filled / expected if expected else 100.0))
    completeness = sum(p for *_, p in detail) / len(detail)

    distinct = con.execute(f"select count(distinct {key}) from {t}").fetchone()[0]
    uniqueness = 100.0 * distinct / rows if rows else 0.0

    v_scores = []
    for col, allowed in validity.items():
        allowed_sql = ", ".join(lit(v) for v in allowed)
        n, ok = con.execute(
            f"select count({col}), count({col}) filter (where {col} in ({allowed_sql})) from {t}"
        ).fetchone()
        v_scores.append(100.0 * ok / n if n else 100.0)
    validity_pct = sum(v_scores) / len(v_scores) if v_scores else 100.0

    overall = (completeness + uniqueness + validity_pct) / 3
    return dict(table=table, rows=rows, completeness=completeness, uniqueness=uniqueness,
                validity=validity_pct, overall=overall, detail=detail)


def grade(score: float) -> tuple[str, str]:
    if score >= 98:
        return "A", "#1a7f37"
    if score >= 90:
        return "B", "#9a6700"
    if score >= 75:
        return "C", "#bf3b1a"
    return "D", "#cf222e"


def render_html(results: list[dict], rules: list[tuple], db_name: str) -> str:
    generated_at = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    cards = ""
    for r in results:
        letter, color = grade(r["overall"])
        col_rows = "".join(
            f"<tr><td><code>{c}</code></td><td>{html.escape(w)}</td><td>{p:.2f}%</td></tr>"
            for c, w, p in r["detail"]
        )
        cards += f"""
    <div class="card">
      <div class="card-header"><h2>{r['table']}</h2><span class="grade" style="background:{color}">{letter}</span></div>
      <div class="metrics">
        <div class="metric"><span class="label">Rows</span><span class="value">{r['rows']:,}</span></div>
        <div class="metric"><span class="label">Completeness</span><span class="value">{r['completeness']:.2f}%</span></div>
        <div class="metric"><span class="label">Uniqueness (key)</span><span class="value">{r['uniqueness']:.2f}%</span></div>
        <div class="metric"><span class="label">Validity</span><span class="value">{r['validity']:.2f}%</span></div>
        <div class="metric overall"><span class="label">Overall</span><span class="value">{r['overall']:.2f}%</span></div>
      </div>
      <details><summary>Completeness by column</summary>
        <table><tr><th>Column</th><th>Measured over</th><th>% non-null</th></tr>{col_rows}</table>
      </details>
    </div>"""
    rule_rows = "".join(
        f"<tr><td>{'&#10003;' if n == 0 else '&#10007;'}</td><td>{html.escape(name)}</td>"
        f"<td><code>{table}</code></td><td>{n:,}</td></tr>"
        for name, table, n in rules
    )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Data Quality Scorecard: olist-data-platform</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
          background: #f6f8fa; color: #1f2328; margin: 0; padding: 32px; }}
  h1 {{ font-size: 22px; margin-bottom: 4px; }}
  .subtitle {{ color: #57606a; font-size: 13px; margin-bottom: 24px; }}
  .card {{ background: #fff; border: 1px solid #d0d7de; border-radius: 8px; padding: 20px; margin-bottom: 20px; max-width: 820px; }}
  .card-header {{ display: flex; align-items: center; justify-content: space-between; }}
  .card-header h2 {{ font-size: 16px; margin: 0; font-family: ui-monospace, monospace; }}
  .grade {{ color: white; font-weight: 700; padding: 4px 12px; border-radius: 6px; font-size: 14px; }}
  .metrics {{ display: flex; gap: 20px; margin-top: 16px; flex-wrap: wrap; }}
  .metric {{ display: flex; flex-direction: column; }}
  .metric .label {{ font-size: 11px; color: #57606a; text-transform: uppercase; letter-spacing: 0.03em; }}
  .metric .value {{ font-size: 20px; font-weight: 600; }}
  .metric.overall .value {{ color: #0969da; }}
  details {{ margin-top: 16px; font-size: 13px; }}
  summary {{ cursor: pointer; color: #0969da; }}
  table {{ border-collapse: collapse; margin-top: 8px; width: 100%; }}
  td, th {{ text-align: left; padding: 4px 8px; border-bottom: 1px solid #eaeef2; font-size: 13px; }}
</style>
</head>
<body>
  <h1>Data Quality Scorecard</h1>
  <div class="subtitle">olist-data-platform marts &middot; generated {generated_at} &middot; source: {html.escape(db_name)}
  &middot; grade A &ge; 98%, B &ge; 90% (below B fails CI)</div>
  {cards}
  <div class="card">
    <div class="card-header"><h2>Business rules</h2></div>
    <table><tr><th></th><th>Rule</th><th>Table</th><th>Violating rows</th></tr>{rule_rows}</table>
  </div>
</body>
</html>
"""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", default=os.environ.get("OLIST_DB_PATH", str(DEFAULT_DB)))
    args = parser.parse_args(argv)

    con = duckdb.connect(args.db, read_only=True)
    validity = accepted_values_from_contracts()
    grains = grains_from_contracts()
    results = [score_table(con, t, grains[t], validity.get(t, {})) for t in COMPLETENESS]
    rules = [(name, table, con.execute(sql.format(t=f"{SCHEMA}.{table}")).fetchone()[0])
             for name, table, sql in RULES]
    con.close()

    failed = False
    for r in results:
        letter, _ = grade(r["overall"])
        flag = "" if r["overall"] >= FAIL_BELOW else "  <-- below B"
        failed |= r["overall"] < FAIL_BELOW
        print(f"{r['table']:28s} grade={letter} overall={r['overall']:6.2f}%  completeness={r['completeness']:.2f}% "
              f"uniqueness={r['uniqueness']:.2f}% validity={r['validity']:.2f}% rows={r['rows']:,}{flag}")
    print()
    for name, table, n in rules:
        failed |= n > 0
        print(f"{'PASS' if n == 0 else 'FAIL'}  {name} ({table}){'' if n == 0 else f': {n:,} violating rows'}")

    OUTPUT_HTML.write_text(render_html(results, rules, Path(args.db).name))
    print(f"\nReport written to {OUTPUT_HTML.relative_to(REPO_ROOT)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
