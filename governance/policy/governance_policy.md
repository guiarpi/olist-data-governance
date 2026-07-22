# Data Governance Policy — Olist Data Platform

*A one-page policy defining ownership, escalation, and how contracts get
agreed. Written for the marts produced by `olist-data-platform`; applies by
extension to the governance artefacts in this repo.*

## 1. Ownership

Every table has exactly one accountable owning team (see
`governance/data_dictionary.md` and each `data_contracts/*.yml` for the
current assignment):

| Table | Owner | Backup contact |
|---|---|---|
| mart_orders | Analytics Engineering | guilherme.arpi@gmail.com |
| mart_seller_performance | Marketplace Operations | guilherme.arpi@gmail.com |
| mart_customer_segments | Data Science / Growth | guilherme.arpi@gmail.com |

The owning team is responsible for: the table's data contract staying
accurate, responding to quality incidents, and approving/rejecting proposed
schema changes.

## 2. How a new consumer requests access or a schema change

1. Open an issue in `olist-data-platform` tagged `data-request` describing
   the need (new column, new table, or access to an existing one).
2. The owning team reviews within 5 business days: approve, reject, or
   request more context.
3. If approved and it's a **breaking change** (column removed/retyped,
   grain changed), the owner bumps the contract version, updates the YAML
   in `governance/data_contracts/`, and gives consumers the notice window
   defined in that table's contract (minimum 2 weeks) before shipping.
4. **Non-breaking additions** (new nullable column, new table) can ship
   without a notice window, but still require a contract update in the same
   PR that ships the model change.

## 3. Escalation path for data quality incidents

1. **Detect**: the scorecard (`governance/quality_scorecard/run_scorecard.py`)
   should run on a schedule; a score drop below grade B (90%) on any table
   is an incident.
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
  classification and lawful basis in `governance/privacy/gdpr_annotations.md`
  are still accurate for the new table.

## 5. Review cadence

- Data dictionary and contracts: reviewed each time the source dbt models
  change (enforced by CI, not just calendar-based).
- GDPR/privacy annotations: reviewed at minimum every 6 months, or
  immediately if a new PII-adjacent column is added.
- This policy document itself: reviewed annually or when the ownership
  table in §1 changes.
