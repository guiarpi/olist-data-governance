# GDPR / Privacy Annotations

Scope: the three marts in `olist-data-platform` (`mart_orders`,
`mart_seller_performance`, `mart_customer_segments`). This is a portfolio
exercise on a public, pre-anonymized Kaggle dataset — the annotations below
are written *as if* this were a live production system processing real EU
customer data, to demonstrate the governance thinking, not because the
actual Olist Kaggle export contains regulated personal data in its current
form (see caveat at the bottom).

## 1. What's already good about this pipeline (data minimization)

The staging layer (`stg_reviews`) retains `review_comment_title` and
`review_comment_message` — free-text fields that could contain anything a
customer typed, including names, addresses, or other personal data pasted
into a review. **These fields are deliberately never carried into
`mart_orders`** — only the numeric `review_score` and a derived
`is_negative_review` boolean flow downstream. This is GDPR's data
minimization principle (Art. 5(1)(c)) applied by design: the marts only
carry what's needed for the analysis, not the raw free text.

## 2. Field-level classification

| Field(s) | Classification | Rationale |
|---|---|---|
| `customer_id`, `customer_unique_id` | Pseudonymous identifier | Hashed/generated IDs, not directly identifying on their own, but re-identifying when combined with other data sources (GDPR Recital 26 — pseudonymized data is still personal data if re-identification is reasonably possible). |
| `customer_city`, `customer_state` | Indirect identifier (quasi-identifier) | Low granularity (city/state, not street address) but combinable with other attributes to narrow down an individual. |
| `seller_id`, `seller_city`, `seller_state` | Not personal data | Sellers on Olist are registered business entities, not natural persons. Business data, not GDPR-scoped personal data. |
| `review_score`, `is_negative_review`, order/payment amounts, timestamps | Not personal data on their own | Only become personal data in combination with `customer_id`/`customer_unique_id` — treat the *table*, not the individual column, as in scope. |
| Free-text review fields (`review_comment_title`, `review_comment_message`) | Potential direct PII | Excluded from marts (see §1). If ever needed downstream, would require redaction/NLP scrubbing before use. |

No names, email addresses, phone numbers, or street-level addresses are
present anywhere in this dataset — the original Kaggle export was already
anonymized by Olist before publication.

## 3. Lawful basis for processing (illustrative)

- **Order fulfillment data** (`mart_orders` core columns): Art. 6(1)(b) —
  necessary for performance of the sales contract with the customer.
- **Segmentation / RFM analysis** (`mart_customer_segments`): Art. 6(1)(f) —
  legitimate interest in understanding and retaining customers, balanced
  against the individual's expectations. A production deployment would need
  a documented Legitimate Interests Assessment (LIA) and an opt-out
  mechanism for marketing use specifically (distinct from operational
  analytics).
- **Seller performance scoring** (`mart_seller_performance`): Art. 6(1)(b)/(f)
  — performance of the marketplace agreement with the seller; not personal
  data in the GDPR sense since sellers are businesses, but commercial
  confidentiality still applies.

## 4. Retention (illustrative policy)

- Order and payment records: retained 7 years from order completion, to
  satisfy typical financial/tax record-keeping obligations (jurisdiction-
  dependent — 7 years is common in several EU states; confirm locally).
- `customer_unique_id`-level segmentation data: retained only while the
  customer relationship is active plus a defined inactivity window (e.g. 3
  years), after which the identifier should be hashed with a rotating salt
  or the row deleted, whichever the retention policy specifies.
- Right to erasure requests would require deleting/pseudonymizing the
  customer's rows across `mart_orders` and `mart_customer_segments`, and
  confirming no free-text review content elsewhere still references them.

## 5. Caveat

This is a static, historical (2016–2018) Kaggle export already stripped of
direct identifiers by the publisher. The classifications and policy above
are written to demonstrate governance/GDPR reasoning for a portfolio
audience — they are not a claim that this specific dataset is currently
subject to GDPR enforcement action, nor legal advice. A real deployment
would need sign-off from legal/DPO counsel.
