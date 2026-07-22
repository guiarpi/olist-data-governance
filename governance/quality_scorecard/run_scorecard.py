"""
run_scorecard.py
-----------------
Computes a data quality scorecard (completeness, uniqueness, validity) for
the three marts produced by olist-data-platform, and writes a self-contained
HTML report.

Reads directly from the DuckDB file produced by that pipeline — this repo
does not duplicate or re-run the pipeline, it audits its output.

Usage:
    python governance/quality_scorecard/run_scorecard.py

Env vars:
    OLIST_DB_PATH   Path to olist.duckdb. Defaults to a sibling checkout:
                     ../olist-data-platform/data/olist.duckdb
"""

import datetime as dt
import os
from pathlib import Path

import duckdb

DB_PATH = os.environ.get(
    "OLIST_DB_PATH",
    str(Path(__file__).resolve().parents[3] / "olist-data-platform" / "data" / "olist.duckdb"),
)

OUTPUT_HTML = Path(__file__).resolve().parent / "scorecard.html"

# table -> (grain/key column, columns to check completeness on, {column: [accepted values]})
TABLES = {
    "main_marts.mart_orders": {
        "key": "order_id",
        "completeness_cols": [
            "order_id", "customer_id", "order_status", "ordered_at",
            "order_gross_value", "payment_total",
        ],
        "validity": {
            "order_status": ["delivered", "shipped", "canceled", "unavailable",
                              "invoiced", "processing", "created", "approved"],
        },
    },
    "main_marts.mart_seller_performance": {
        "key": "seller_id",
        "completeness_cols": [
            "seller_id", "total_orders", "gross_revenue", "revenue_tier", "is_at_risk",
        ],
        "validity": {
            "revenue_tier": ["platinum", "gold", "silver", "bronze"],
        },
    },
    "main_marts.mart_customer_segments": {
        "key": "customer_unique_id",
        "completeness_cols": [
            "customer_unique_id", "recency_days", "frequency", "monetary_value",
            "customer_segment",
        ],
        "validity": {
            "customer_segment": ["champions", "loyal", "promising", "at_risk",
                                  "lost", "potential_loyalist"],
        },
    },
}


def score_table(con, table, spec):
    row_count = con.execute(f"select count(*) from {table}").fetchone()[0]
    if row_count == 0:
        return {"table": table, "row_count": 0, "completeness": 0, "uniqueness": 0,
                "validity": 0, "overall": 0, "column_detail": []}

    # Completeness: avg % non-null across the specified columns
    col_completeness = []
    for col in spec["completeness_cols"]:
        non_null = con.execute(f"select count({col}) from {table}").fetchone()[0]
        pct = round(100.0 * non_null / row_count, 2)
        col_completeness.append((col, pct))
    completeness = round(sum(p for _, p in col_completeness) / len(col_completeness), 2)

    # Uniqueness: % unique values on the grain key
    distinct = con.execute(f"select count(distinct {spec['key']}) from {table}").fetchone()[0]
    uniqueness = round(100.0 * distinct / row_count, 2)

    # Validity: avg % of rows whose value is in the accepted set, per flagged column
    validity_scores = []
    for col, allowed in spec.get("validity", {}).items():
        allowed_sql = ", ".join(f"'{v}'" for v in allowed)
        valid = con.execute(
            f"select count(*) from {table} where {col} in ({allowed_sql})"
        ).fetchone()[0]
        validity_scores.append(round(100.0 * valid / row_count, 2))
    validity = round(sum(validity_scores) / len(validity_scores), 2) if validity_scores else 100.0

    overall = round((completeness + uniqueness + validity) / 3, 2)

    return {
        "table": table,
        "row_count": row_count,
        "completeness": completeness,
        "uniqueness": uniqueness,
        "validity": validity,
        "overall": overall,
        "column_detail": col_completeness,
    }


def grade(score):
    if score >= 98:
        return "A", "#1a7f37"
    if score >= 90:
        return "B", "#9a6700"
    if score >= 75:
        return "C", "#bf3b1a"
    return "D", "#cf222e"


def render_html(results, db_path):
    generated_at = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    rows_html = ""
    for r in results:
        letter, color = grade(r["overall"])
        col_rows = "".join(
            f"<tr><td>{c}</td><td>{p:.2f}%</td></tr>" for c, p in r["column_detail"]
        )
        rows_html += f"""
        <div class="card">
          <div class="card-header">
            <h2>{r['table']}</h2>
            <span class="grade" style="background:{color}">{letter}</span>
          </div>
          <div class="metrics">
            <div class="metric"><span class="label">Row count</span><span class="value">{r['row_count']:,}</span></div>
            <div class="metric"><span class="label">Completeness</span><span class="value">{r['completeness']:.2f}%</span></div>
            <div class="metric"><span class="label">Uniqueness (key)</span><span class="value">{r['uniqueness']:.2f}%</span></div>
            <div class="metric"><span class="label">Validity</span><span class="value">{r['validity']:.2f}%</span></div>
            <div class="metric overall"><span class="label">Overall</span><span class="value">{r['overall']:.2f}%</span></div>
          </div>
          <details>
            <summary>Per-column completeness</summary>
            <table><tr><th>Column</th><th>% non-null</th></tr>{col_rows}</table>
          </details>
        </div>
        """

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Data Quality Scorecard — olist-data-platform</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
          background: #f6f8fa; color: #1f2328; margin: 0; padding: 32px; }}
  h1 {{ font-size: 22px; margin-bottom: 4px; }}
  .subtitle {{ color: #57606a; font-size: 13px; margin-bottom: 24px; }}
  .card {{ background: #fff; border: 1px solid #d0d7de; border-radius: 8px;
           padding: 20px; margin-bottom: 20px; max-width: 780px; }}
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
  <div class="subtitle">olist-data-platform marts &middot; generated {generated_at} &middot; source: {db_path}</div>
  {rows_html}
</body>
</html>
"""


def main():
    print(f"Connecting to {DB_PATH}")
    con = duckdb.connect(DB_PATH, read_only=True)

    results = [score_table(con, table, spec) for table, spec in TABLES.items()]
    con.close()

    for r in results:
        letter, _ = grade(r["overall"])
        print(f"{r['table']:40s} overall={r['overall']:6.2f}%  grade={letter}  "
              f"(completeness={r['completeness']:.2f}%, uniqueness={r['uniqueness']:.2f}%, "
              f"validity={r['validity']:.2f}%, rows={r['row_count']:,})")

    OUTPUT_HTML.write_text(render_html(results, DB_PATH))
    print(f"\nReport written to {OUTPUT_HTML}")


if __name__ == "__main__":
    main()
