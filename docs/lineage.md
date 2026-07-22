# Data Lineage Map

Full column-level lineage lives in `olist-data-platform`'s generated dbt
docs (`dbt docs generate && dbt docs serve` in that repo — screenshot it for
your CV/LinkedIn, it's the most impressive artifact this project produces).
This doc gives the governance-relevant view: where each mart's data comes
from, and where this repo's artefacts sit relative to it.

```mermaid
flowchart TB
    subgraph P1["olist-data-platform (Project 1)"]
        raw[(raw schema\n8 Olist source tables)]
        stg[staging views]
        int[intermediate\nephemeral rollups]
        marts[(mart_orders\nmart_seller_performance\nmart_customer_segments)]
        raw --> stg --> int --> marts
    end

    subgraph P2["olist-data-governance (this repo)"]
        dict[data_dictionary.md]
        contracts[data_contracts/*.yml]
        scorecard[quality_scorecard\nrun_scorecard.py]
        privacy[gdpr_annotations.md]
        policy[governance_policy.md]
    end

    marts -.->|documents| dict
    marts -.->|defines SLA for| contracts
    marts -->|reads live data from| scorecard
    marts -.->|classifies fields of| privacy
    contracts -.->|enforced per| policy
```

**Note the dashed vs. solid arrows**: the dictionary, contracts, privacy
annotations, and policy are *documentation about* the marts — static
artefacts that need to stay in sync with the pipeline but don't execute
against it. The quality scorecard is the one governance artefact that
actually *queries* the live DuckDB file produced by Project 1 — it's an
audit, not just documentation.

## Why lineage matters for governance

Lineage answers "if this column changes upstream, what breaks?" — which is
exactly what the data contracts in `governance/data_contracts/` encode
explicitly (the `source_path` field in each contract points back to the
exact dbt model that produces it). Anyone consuming a mart can trace a
column back to its raw source table via `olist-data-platform`'s dbt docs,
and forward to every downstream artefact via this repo.
