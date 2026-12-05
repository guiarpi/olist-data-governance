# olist-data-governance

Governance layer for the marts produced by
[`olist-data-platform`](https://github.com/guiarpi/olist-data-platform):
data contracts **enforced in CI**, a data dictionary generated from those contracts,
a quality scorecard with business-rule checks, LGPD-first privacy annotations, and a
governance policy. This repo doesn't rebuild the pipeline. It governs its output.

| Repo | What it does |
|---|---|
| [olist-data-platform](https://github.com/guiarpi/olist-data-platform) | dbt + DuckDB pipeline: the source of truth |
| **olist-data-governance** (this repo) | Contracts, dictionary, quality scorecard, privacy, policy |
| [olist-business-case](https://github.com/guiarpi/olist-business-case) | Seller growth strategy: SQL, exec summary, deck, dashboard |
| [olist-product-analytics](https://github.com/guiarpi/olist-product-analytics) | Engagement, cohorts, experiment design, geography |

## Why this exists

Most portfolio data projects stop at "clean data and a model". This one answers the
questions a data steward or governance analyst gets next: *who owns this table, what
is guaranteed about it, is it clean right now, and what happens when it isn't?*

The answers here are checked by code, not only written down. On every push, CI
rebuilds the platform's marts and fails if:
- the marts drift from their contracts
- the dictionary is out of date
- a table drops below grade B
- any business rule is broken

## How it fits together

```mermaid
flowchart LR
    C[data_contracts/*.yml<br/>schema, types, rules, PII, owner, SLA] -->|generate_dictionary.py| D[data_dictionary.md]
    C --> V{validate_contracts.py}
    M[(platform marts<br/>built in CI)] --> V
    M --> S{run_scorecard.py}
    C --> S
    V -->|violation| X[CI fails = incident]
    S -->|grade < B or rule broken| X
```

```
olist-data-governance/
├── governance/
│   ├── data_contracts/            # one YAML per mart: every column's type, nullability, rules, PII class; owner, SLA, changelog
│   ├── data_dictionary.md         # GENERATED from the contracts
│   ├── tools/
│   │   ├── validate_contracts.py  # contracts vs the built tables; exits 1 on any violation
│   │   └── generate_dictionary.py # contracts -> dictionary (--check fails if stale)
│   ├── quality_scorecard/
│   │   └── run_scorecard.py       # completeness / uniqueness / validity / business rules -> HTML
│   ├── privacy/
│   │   └── privacy_annotations.md # LGPD-first field classification, legal basis, retention, data subject rights
│   └── policy/
│       └── governance_policy.md   # ownership, change process, incident escalation, review cadence
├── tests/                         # unit tests proving the validator catches each violation type
├── docs/
│   ├── lineage.md                 # how these artefacts map onto the platform's dbt DAG
│   └── scorecard.html             # latest full-dataset scorecard snapshot
└── .github/workflows/quality_check.yml
```

## Data contracts

Each contract declares, for every column: the exact DuckDB type, whether NULLs are
allowed, uniqueness, accepted values, numeric bounds, a PII class, and a description.
It also records owner, SLA, consumers and a changelog. `validate_contracts.py` checks
all of it against the built tables. Run against a build from before the platform's
audit fixes, it reports 12 violations, including:
- the NULL `monetary_value` that was being scored as a top spender
- frequency scores outside the new 1–3 bands
- segment labels outside the contract's list
- oversized `HUGEINT` counts

## Data quality scorecard

[`docs/scorecard.html`](docs/scorecard.html) is the current full-dataset snapshot.
All three marts grade A and all 8 business rules pass.

| Dimension | What it measures |
|---|---|
| Completeness | % non-null on key columns, only over rows where a value is expected (e.g. `delivered_at` on delivered orders, not on canceled ones) |
| Uniqueness | % unique values on the contract's grain key |
| Validity | % of values inside each contract's `accepted_values` |
| Business rules | Cross-column rules, e.g. repeat-buyer segments contain only repeat buyers; at-risk sellers have ≥ 5 deliveries; seller revenue reconciles to order GMV |

## Privacy

[`privacy_annotations.md`](governance/privacy/privacy_annotations.md) treats the
**LGPD** (Lei 13.709/2018) as the governing law, since Olist's customers and sellers
are in Brazil, and maps each point to its GDPR equivalent. It covers:
- field-level classification, including sole-trader (MEI) sellers as natural persons
- legal bases under Art. 7, and retention aligned with Brazilian tax and consumer-claim periods
- data subject rights, and the encarregado's role

## Run it

```bash
pip install -r requirements.txt
export OLIST_DB_PATH=../olist-data-platform/data/olist.duckdb   # default if repos are siblings

python governance/tools/validate_contracts.py        # enforce contracts
python governance/tools/generate_dictionary.py       # regenerate the dictionary after editing a contract
python governance/quality_scorecard/run_scorecard.py # scorecard -> governance/quality_scorecard/scorecard.html
python -m unittest discover -s tests                 # validator unit tests
```

## Roadmap

- Publish the scorecard to GitHub Pages and keep a score history to show trends
- Express contracts in the Open Data Contract Standard (ODCS) and/or dbt `contract: enforced`
- RACI per table; DSAR runbook with ready-made access and erasure queries
- dbt exposures linking marts to the business-case deck and dashboard
