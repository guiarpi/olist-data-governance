# Data Governance Policy — Olist Data Platform

*A one-page policy defining ownership, escalation, and how contracts get
agreed. Written for the marts produced by `olist-data-platform`; applies by
extension to the governance artefacts in this repo.*

## 1. Ownership

Every table has exactly one accountable owning team (recorded in each
`data_contracts/*.yml` and shown in the generated `governance/data_dictionary.md`):

| Table | Owner | Backup contact |
|---|---|---|
| mart_orders | Analytics Engineering | @guiarpi (GitHub) |
| mart_seller_performance | Marketplace Operations | @guiarpi (GitHub) |
| mart_customer_segments | Data Science / Growth | @guiarpi (GitHub) |

The owning team is responsible for: the table's data contract staying
accurate, responding to quality incidents, and approving/rejecting proposed
schema changes.

The **encarregado** (data protection officer under LGPD Art. 41) is the
contact for data subjects and the ANPD, and signs off privacy classifications
(section 4). In this portfolio project every role is held by the repo owner.

## 2. How a new consumer requests access or a schema change

1. Open an issue in `olist-data-platform` tagged `data-request` describing
   the need (new column, new table, or access to an existing one).
2. The owning team reviews within 5 business days: approve, reject, or
   request more context.
3. If approved and it's a **breaking change** (column removed/retyped,
   grain changed), the owner bumps the contract version, updates the YAML
   in `governance/data_contracts/` (with a `changelog` entry), and gives consumers the notice window
   defined in that table's contract (minimum 2 weeks) before shipping.
4. **Non-breaking additions** (new nullable column, new table) can ship
   without a notice window, but still require a contract update in the same
   PR that ships the model change.

## 3. Escalation path for data quality incidents

1. **Detect**: CI (`.github/workflows/quality_check.yml`) rebuilds the marts
   and runs the contract validator and the scorecard on every push and pull
   request. A contract violation, a table below grade B (90%), or any failed
   business rule fails the run, and that is an incident.
2. **Triage**: the owning team investigates within 1 business day — is it a
   real upstream issue (source data changed) or a pipeline bug?
3. **Communicate**: post the finding (even if still investigating) to
   whatever channel consumers watch — for this portfolio project, that's a
   GitHub issue tagged `data-quality-incident` linking the scorecard run.
4. **Resolve**: fix forward (patch the model/test) or roll back the mart to
   the last known-good run. Document root cause in the issue before closing.
5. **Review**: if the incident recurs on the same table twice in a quarter,
   the owning team adds a permanent dbt test to catch it earlier in staging.

## 4. Who can approve a new data contract

New contracts (a brand-new table entering the marts layer) require sign-off
from:
- The owning team (technical accuracy of the schema/SLA).
- Whoever holds the "privacy review" role for that dataset, if any column
  is flagged non-`None` in the PII classification — confirming the
  classification and legal basis in `governance/privacy/privacy_annotations.md`
  are still accurate for the new table.

## 5. Review cadence

- Contracts: enforced by CI. `governance/tools/validate_contracts.py` fails
  when the built marts drift from a contract (missing or undeclared column,
  type change, NULLs, duplicates, unexpected values). So a model change that
  isn't reflected in its contract can't pass unnoticed.
- Data dictionary: generated from the contracts
  (`governance/tools/generate_dictionary.py`). CI fails if it is stale.
- Privacy annotations: reviewed at least every 6 months, or immediately when
  a column with a non-`none` PII class is added.
- This policy document itself: reviewed annually or when the ownership
  table in §1 changes.
