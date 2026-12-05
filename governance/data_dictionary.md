# Data Dictionary: olist-data-platform marts

<!-- GENERATED FILE: edit governance/data_contracts/*.yml, then run
     python governance/tools/generate_dictionary.py -->

Every column in the three marts produced by
[`olist-data-platform`](https://github.com/guiarpi/olist-data-platform). This file is
generated from the data contracts, and both are checked against the built tables in CI,
so types and rules shown here are what the data actually guarantees. Staging and
intermediate models are internal to the pipeline (see that repo's dbt docs).

**Nullable**: `no` means enforced not-null. **Rules**: enforced constraints.
**PII** (see [`privacy/privacy_annotations.md`](privacy/privacy_annotations.md)):
`none`, `indirect` (quasi-identifier, re-identifying only in combination),
`pseudonymous` (stable non-human-readable ID). No direct identifiers exist in the marts.


## mart_orders

Order-grain fact table. One row per order_id, all statuses. Primary table for GMV, delivery performance and satisfaction analysis.

Grain: `order_id` · Owner: **Analytics Engineering** · Contract: [`v2.0.0`](data_contracts/mart_orders.yml)

| Column | Type | Nullable | Rules | Description | PII |
|---|---|---|---|---|---|
| `order_id` | VARCHAR | no | unique | Order identifier (primary key). | none |
| `customer_id` | VARCHAR | no |  | Olist customer id. Issued per order, so not a person-level key. | pseudonymous |
| `customer_unique_id` | VARCHAR | no |  | Person-level customer key. Use this for any customer analysis. | pseudonymous |
| `customer_state` | VARCHAR | yes |  | Customer state (UF), e.g. SP, RJ. | indirect |
| `customer_city` | VARCHAR | yes |  | Customer city. | indirect |
| `order_status` | VARCHAR | no | in {delivered, shipped, canceled, unavailable, invoiced, processing, created, approved} | Olist order status. | none |
| `is_delivered` | BOOLEAN | no |  | True when order_status = 'delivered'. | none |
| `is_late_delivery` | BOOLEAN | no |  | True when a delivered order arrived on a calendar day after the estimated delivery date (date comparison; same-day delivery is on time). Always false for non-delivered orders. Late rate = late / delivered orders. | none |
| `ordered_at` | TIMESTAMP | no |  | Purchase timestamp. | none |
| `approved_at` | TIMESTAMP | yes |  | Payment approval timestamp. | none |
| `shipped_at` | TIMESTAMP | yes |  | Handed to carrier timestamp. | none |
| `delivered_at` | TIMESTAMP | yes |  | Delivered to customer timestamp (NULL for 8 delivered orders in source). | none |
| `estimated_delivery_at` | TIMESTAMP | yes |  | Estimated delivery date promised at purchase (date, at 00:00). | none |
| `days_to_deliver` | BIGINT | yes |  | Whole days from purchase to delivery. | none |
| `estimated_delivery_days` | BIGINT | yes |  | Whole days from purchase to the estimated delivery date. | none |
| `item_count` | BIGINT | yes |  | Number of items on the order. NULL for 775 orders with no items (mostly unavailable/canceled). | none |
| `items_subtotal` | DECIMAL(38,2) | yes |  | Sum of item prices (BRL). | none |
| `freight_total` | DECIMAL(38,2) | yes |  | Sum of freight charges (BRL). | none |
| `order_gross_value` | DECIMAL(38,2) | yes | >= 0 | items_subtotal + freight_total (BRL). The GMV measure. | none |
| `seller_count` | BIGINT | yes |  | Distinct sellers on the order. | none |
| `payment_total` | DECIMAL(38,2) | yes |  | Sum of payments (BRL). Differs from order_gross_value on ~0.25% of orders (vouchers, interest). | none |
| `payment_method_count` | BIGINT | yes |  | Distinct payment types used. | none |
| `max_installments` | INTEGER | yes |  | Highest installment count across the order's payments. | none |
| `review_score` | INTEGER | yes | in {1, 2, 3, 4, 5} | Score (1-5) of the most recent review on the order; ties broken by answer timestamp then review_id. NULL when the order has no review. | none |
| `is_negative_review` | BOOLEAN | yes |  | True when review_score <= 2. | none |


## mart_seller_performance

Seller-grain aggregate table. One row per seller_id. Revenue tiering and seller risk status.

Grain: `seller_id` · Owner: **Marketplace Operations** · Contract: [`v2.0.0`](data_contracts/mart_seller_performance.yml)

| Column | Type | Nullable | Rules | Description | PII |
|---|---|---|---|---|---|
| `seller_id` | VARCHAR | no | unique | Seller identifier (primary key). | pseudonymous (Sellers can be sole traders (MEI), i.e. natural persons under LGPD.) |
| `total_orders` | BIGINT | no |  | Distinct orders containing at least one of the seller's items (all statuses). | none |
| `total_items_sold` | BIGINT | yes |  | Order items sold (all statuses). | none |
| `gross_revenue` | DECIMAL(38,2) | no | >= 0 | item_revenue + freight_revenue across all order statuses (BRL). Reconciles exactly to total order GMV. | none |
| `item_revenue` | DECIMAL(38,2) | no |  | Sum of item prices (BRL), excluding freight. | none |
| `freight_revenue` | DECIMAL(38,2) | no |  | Sum of freight charged on the seller's items (BRL). | none |
| `avg_item_price` | DOUBLE | yes |  | Mean item price (BRL). | none |
| `delivered_orders` | BIGINT | no |  | Distinct delivered orders. | none |
| `late_deliveries` | BIGINT | no |  | Delivered orders that arrived after the estimated date. | none |
| `late_delivery_pct` | DOUBLE | yes |  | 100 * late_deliveries / delivered_orders. NULL when the seller has no delivered orders. | none |
| `avg_review_score` | DOUBLE | yes |  | Mean review score over the seller's reviewed orders (one review per order). NULL when unreviewed. | none |
| `negative_review_count` | BIGINT | yes |  | Reviewed orders with score <= 2. | none |
| `first_sale_at` | TIMESTAMP | yes |  | First order timestamp. | none |
| `last_sale_at` | TIMESTAMP | yes |  | Latest order timestamp. | none |
| `seller_city` | VARCHAR | yes |  | Seller city. | indirect (Combined with seller_id, may locate a sole-trader seller.) |
| `seller_state` | VARCHAR | yes |  | Seller state (UF). | indirect |
| `revenue_tier` | VARCHAR | no | in {platinum, gold, silver, bronze} | platinum / gold / silver / bronze by gross_revenue thresholds. | none |
| `risk_status` | VARCHAR | no | in {at_risk, healthy, insufficient_history} | 'insufficient_history' when the seller has fewer delivered orders than var at_risk_min_delivered_orders; otherwise 'at_risk' when avg review score < at_risk_max_avg_review or late_delivery_pct > at_risk_min_late_pct; else 'healthy'. | none |
| `is_at_risk` | BOOLEAN | no |  | True exactly when risk_status = 'at_risk'. | none |


## mart_customer_segments

Customer-grain RFM table. One row per customer_unique_id with at least one delivered order. Used for retention and second-order conversion targeting.

Grain: `customer_unique_id` · Owner: **Data Science / Growth** · Contract: [`v2.0.0`](data_contracts/mart_customer_segments.yml)

| Column | Type | Nullable | Rules | Description | PII |
|---|---|---|---|---|---|
| `customer_unique_id` | VARCHAR | no | unique | Person-level customer key (primary key). | pseudonymous |
| `recency_days` | BIGINT | no | >= 0 | Days from the customer's last delivered order to the last delivered order in the dataset. | none |
| `frequency` | BIGINT | no |  | Number of delivered orders. | none |
| `monetary_value` | DECIMAL(38,2) | no | >= 0 | Sum of order_gross_value over delivered orders (BRL). | none |
| `r_score` | BIGINT | no | in {1, 2, 3, 4, 5} | Recency quintile, 5 = most recent. | none |
| `f_score` | INTEGER | no | in {1, 2, 3} | Frequency band, 1 = one order, 2 = two orders, 3 = three or more. | none |
| `m_score` | BIGINT | no | in {1, 2, 3, 4, 5} | Monetary quintile, 5 = highest spend. | none |
| `rfm_total` | BIGINT | yes |  | r_score + f_score + m_score (range 3-13). | none |
| `is_repeat_customer` | BOOLEAN | no |  | True when frequency >= 2. | none |
| `customer_segment` | VARCHAR | no | in {champions, loyal, at_risk, recent_one_time, cooling_one_time, lapsed_high_value, lost} | Repeat buyers: champions (r>=4), loyal (r=3), at_risk (r<=2). One-time buyers: recent_one_time (r>=4), cooling_one_time (r=3), lapsed_high_value (r<=2, m>=4), lost (r<=2, m<=3). | none |
| `avg_review_score` | DOUBLE | yes |  | Mean review score across the customer's delivered orders. | none |
| `late_deliveries_experienced` | BIGINT | yes |  | Delivered orders that arrived late. | none |
| `first_order_at` | TIMESTAMP | yes |  | First delivered order timestamp. | none |
| `last_order_at` | TIMESTAMP | yes |  | Latest delivered order timestamp. | none |
