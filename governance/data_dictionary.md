# Data Dictionary — olist-data-platform marts

Source of truth for every column exposed in the three analysis-ready marts
produced by [`olist-data-platform`](https://github.com/guiarpi/olist-data-platform).
This dictionary documents the *consumption layer* only — staging/intermediate
columns are internal to the pipeline and not covered here (see that repo's
`dbt docs` for full lineage).

Legend — **PII**: `None` / `Indirect` (quasi-identifier, re-identifying only
in combination with other data) / `Pseudonymous` (a stable non-human-readable
ID) / `Direct` (none present in this dataset — see [`privacy/gdpr_annotations.md`](privacy/gdpr_annotations.md)).

---

## mart_orders

Grain: one row per order. Owner: **Analytics Engineering**. Update frequency: **daily batch** (illustrative — this project runs on a static historical export).

| Column | Type | Description | PII |
|---|---|---|---|
| order_id | VARCHAR | Primary key. Unique order identifier. | None |
| customer_id | VARCHAR | Order-level customer identifier (not the same customer across repeat orders — see `customer_unique_id`). | Pseudonymous |
| customer_unique_id | VARCHAR | Stable identifier for the actual person across all their orders. | Pseudonymous |
| customer_state | VARCHAR | Brazilian state (2-letter code) of the customer. | Indirect |
| customer_city | VARCHAR | City of the customer. | Indirect |
| order_status | VARCHAR | Order lifecycle status (`delivered`, `shipped`, `canceled`, etc.). | None |
| is_delivered | BOOLEAN | Derived flag: `order_status = 'delivered'`. | None |
| is_late_delivery | BOOLEAN | Derived flag: delivered after `estimated_delivery_at`. | None |
| ordered_at | TIMESTAMP | Order placement timestamp. | None |
| approved_at | TIMESTAMP | Payment approval timestamp. | None |
| shipped_at | TIMESTAMP | Handover to carrier timestamp. | None |
| delivered_at | TIMESTAMP | Customer delivery timestamp. | None |
| estimated_delivery_at | TIMESTAMP | Delivery estimate shown to the customer at purchase. | None |
| days_to_deliver | INTEGER | `delivered_at - ordered_at`, in days. | None |
| estimated_delivery_days | INTEGER | `estimated_delivery_at - ordered_at`, in days. | None |
| item_count | INTEGER | Number of line items on the order. | None |
| items_subtotal | DECIMAL(10,2) | Sum of item prices, excluding freight. | None |
| freight_total | DECIMAL(10,2) | Sum of freight charges across items. | None |
| order_gross_value | DECIMAL(10,2) | `items_subtotal + freight_total`. | None |
| seller_count | INTEGER | Distinct sellers fulfilling this order. | None |
| payment_total | DECIMAL(10,2) | Sum of payment transactions recorded against the order. | None |
| payment_method_count | INTEGER | Distinct payment methods used. | None |
| max_installments | INTEGER | Highest installment count across the order's payments. | None |
| review_score | INTEGER | Most recent review score (1–5) if the customer reviewed. | None |
| is_negative_review | BOOLEAN | Derived flag: `review_score <= 2`. | None |

## mart_seller_performance

Grain: one row per seller. Owner: **Marketplace Operations**. Update frequency: **daily batch**.

| Column | Type | Description | PII |
|---|---|---|---|
| seller_id | VARCHAR | Primary key. Unique seller identifier. | None (business entity, not a natural person) |
| total_orders | INTEGER | Distinct orders this seller fulfilled at least one item on. | None |
| total_items_sold | INTEGER | Total line items sold. | None |
| gross_revenue | DECIMAL(10,2) | Sum of item price + freight across all this seller's items. | None |
| avg_item_price | DECIMAL(10,2) | Mean item price (excludes freight). | None |
| delivered_orders | INTEGER | Count of this seller's orders marked `delivered`. | None |
| late_deliveries | INTEGER | Count of this seller's orders delivered after the estimate. | None |
| late_delivery_pct | DECIMAL(5,2) | `late_deliveries / delivered_orders * 100`, rounded. | None |
| avg_review_score | DECIMAL(3,2) | Mean review score across orders containing this seller's items. | None |
| negative_review_count | INTEGER | Count of reviews scoring ≤ 2 on orders with this seller's items. | None |
| first_sale_at | TIMESTAMP | Earliest order timestamp for this seller. | None |
| last_sale_at | TIMESTAMP | Most recent order timestamp for this seller. | None |
| seller_city | VARCHAR | Registered city of the seller. | None (business address) |
| seller_state | VARCHAR | Registered state of the seller. | None (business address) |
| revenue_tier | VARCHAR | Business rule: `platinum` (≥50k) / `gold` (≥10k) / `silver` (≥1k) / `bronze` (<1k). | None |
| is_at_risk | BOOLEAN | Business rule: `avg_review_score < 3.0` OR `late_delivery_pct > 20`. | None |

## mart_customer_segments

Grain: one row per unique customer (`customer_unique_id`). Owner: **Data Science / Growth**. Update frequency: **daily batch**.

| Column | Type | Description | PII |
|---|---|---|---|
| customer_unique_id | VARCHAR | Primary key. Stable person-level identifier. | Pseudonymous |
| recency_days | INTEGER | Days between this customer's last order and the most recent order in the dataset. | None |
| frequency | INTEGER | Distinct delivered orders placed by this customer. | None |
| monetary_value | DECIMAL(10,2) | Total payment value across this customer's delivered orders. | None |
| r_score | INTEGER | Recency quintile (1–5, 5 = most recent). | None |
| f_score | INTEGER | Frequency quintile (1–5, 5 = most orders). | None |
| m_score | INTEGER | Monetary quintile (1–5, 5 = highest spend). | None |
| rfm_total | INTEGER | Sum of r/f/m scores (3–15). | None |
| customer_segment | VARCHAR | Business rule label: `champions`, `loyal`, `promising`, `at_risk`, `lost`, `potential_loyalist`. | None |
| avg_review_score | DECIMAL(3,2) | Mean review score across this customer's delivered orders. | None |
| late_deliveries_experienced | INTEGER | Count of this customer's orders that arrived late. | None |
| first_order_at | TIMESTAMP | This customer's earliest order timestamp. | None |
| last_order_at | TIMESTAMP | This customer's most recent order timestamp. | None |

---

*Types shown are DuckDB types as materialized by dbt; adjust if the mart is
rebuilt on a different warehouse (e.g. BigQuery would use `STRING`/`FLOAT64`/`TIMESTAMP`).*
