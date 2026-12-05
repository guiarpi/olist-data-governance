# olist-data-governance

A data governance framework wrapped around the marts produced by
[`olist-data-platform`](https://github.com/guiarpi/olist-data-platform) —
data dictionary, data contracts, a live-computed quality scorecard, GDPR/PII
annotations, and a governance policy doc. This repo doesn't rebuild the
pipeline; it governs its output.

## Why this exists

Most portfolio data projects stop at "clean data + a model." This one
answers the next question a Data Steward, Governance Analyst, or Data
Quality Analyst actually gets asked: *who owns this table, what's
guaranteed about it, is it actually clean right now, and what happens when
it isn't?*

## Repo structure

```
olist-data-governance/
├── governance/
│   ├── data_dictionary.md         # every column: type, description, owner, PII flag
│   ├── data_contracts/            # one YAML per mart: schema, SLA, owner, consumers
│   │   ├── mart_orders.yml
│   │   ├── mart_seller_performance.yml
│   │   └── mart_customer_segments.yml
│   ├── quality_scorecard/
│   │   └── run_scorecard.py       # reads the live DuckDB, scores completeness/uniqueness/validity
│   ├── privacy/
│   │   └── gdpr_annotations.md    # field-level PII classification, lawful basis, retention
│   └── policy/
│       └── governance_policy.md   # ownership, escalation, contract-change process
├── docs/
│   └── lineage.md                 # how this repo's artefacts map onto olist-data-platform's dbt DAG
└── .github/workflows/
    └── quality_check.yml          # cross-repo CI: builds olist-data-platform from sample data, scores it
```

## Data Quality Scorecard

`governance/quality_scorecard/run_scorecard.py` connects directly to the
DuckDB file `olist-data-platform` produces and computes, per mart:

- **Completeness** — average % non-null across key columns
- **Uniqueness** — % unique values on the table's grain key
- **Validity** — % of rows whose categorical fields fall within accepted values

...then writes a self-contained HTML report with a letter grade per table.

```bash
pip install -r requirements.txt

# Point at your olist-data-platform checkout's DuckDB file
# (defaults to ../olist-data-platform/data/olist.duckdb, i.e. a sibling checkout)
export OLIST_DB_PATH=/path/to/olist-data-platform/data/olist.duckdb
python governance/quality_scorecard/run_scorecard.py

open governance/quality_scorecard/scorecard.html
```

On the full dataset, all three marts currently score grade A (completeness
≥99.8%, uniqueness 100%, validity 100%).

## What this demonstrates

- Governance thinking beyond "clean the data": ownership, contracts, and an
  escalation path, not just a dictionary.
- Data contracts as an artefact — schema + SLA + breaking-change policy per
  table, versioned like code.
- GDPR reasoning applied to a real (if pre-anonymized) e-commerce dataset:
  field-level PII classification, lawful basis, retention, and a concrete
  example of data minimization already present in the upstream pipeline.
- Cross-repo CI: this repo's pipeline checks out `olist-data-platform`,
  rebuilds its marts from committed sample data, and re-scores them — proving
  the governance layer travels with the data, not just alongside it.

## Related

- [`olist-data-platform`](https://github.com/guiarpi/olist-data-platform) —
  the ELT pipeline and dbt project this repo governs.
