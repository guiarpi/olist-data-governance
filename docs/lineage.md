# Data Lineage Map

Full column-level lineage lives in `olist-data-platform`'s generated dbt
docs (`dbt docs generate && dbt docs serve` in that repo).
This doc gives the governance-relevant view: where each mart's data comes
from, and where this repo's artefacts sit relative to it.

```mermaid
flowchart TB
    subgraph P1["olist-data-platform"]
        raw[(raw schema\n8 Olist source tables)]
        stg[staging views]
        int[intermediate\nephemeral rollups]
        marts[(mart_orders\nmart_seller_performance\nmart_customer_segments)]
        raw --> stg --> int --> marts
    end

    subgraph P2["olist-data-governance (this repo)"]
        contracts[data_contracts/*.yml]
        validator[validate_contracts.py]
        dict[data_dictionary.md\ngenerated]
        scorecard[quality_scorecard\nrun_scorecard.py]
        privacy[privacy_annotations.md]
        policy[governance_policy.md]
    end

    contracts -->|generates| dict
    marts -->|checked against contracts by| validator
    contracts --> validator
    marts -->|reads live data from| scorecard
    marts -.->|classifies fields of| privacy
    contracts -.->|enforced per| policy
```

**Solid arrows execute; dashed arrows are documentation.** The contracts are
the single definition of each mart: the dictionary is generated from them, and
the validator checks them against the built tables on every CI run. The
scorecard queries the same tables for completeness, validity and business
rules. Privacy annotations and the policy are reviewed documents (see the
policy's review cadence).

## Why lineage matters for governance

Lineage answers "if this column changes upstream, what breaks?" — which is
exactly what the data contracts in `governance/data_contracts/` encode
explicitly (the `source_path` field in each contract points back to the
exact dbt model that produces it). Anyone consuming a mart can trace a
column back to its raw source table via `olist-data-platform`'s dbt docs,
and forward to every downstream artefact via this repo.
