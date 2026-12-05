# Privacy Annotations (LGPD-first, GDPR mapped)

Scope: the three marts produced by `olist-data-platform` (`mart_orders`,
`mart_seller_performance`, `mart_customer_segments`).

Olist is a Brazilian marketplace and its customers and sellers are in Brazil, so the
governing law is the **LGPD** (Lei Geral de Proteção de Dados, Lei 13.709/2018),
supervised by the **ANPD** (Autoridade Nacional de Proteção de Dados). The EU GDPR
would only apply if the business offered goods to people in the EU (GDPR Art. 3(2)).
It is mapped alongside here because the two frameworks are close and many reviewers
know GDPR terms.

This is a portfolio exercise on a public, already-anonymised Kaggle export. The
annotations are written *as if* the marts held live production data, to show the
reasoning. They are not legal advice.

## 1. Data minimisation already in the pipeline

The raw reviews table has two free-text fields (`review_comment_title`,
`review_comment_message`, renamed `review_title` / `review_body` in `stg_reviews`).
Customers could type anything there, including names or addresses. **Neither field
reaches the marts**: only the numeric `review_score` and the derived
`is_negative_review` flow downstream. This applies LGPD's *necessidade* principle
(Art. 6, III: processing limited to the minimum needed for the purpose), the
equivalent of GDPR's data minimisation (Art. 5(1)(c)).

## 2. Field-level classification

The `pii` attribute of every column in `data_contracts/*.yml` (and the generated data
dictionary) follows this classification.

| Field(s) | Class | Rationale |
|---|---|---|
| `customer_id`, `customer_unique_id` | Pseudonymous | Generated IDs with no meaning on their own, but linkable to a person by whoever holds the mapping. Under LGPD, pseudonymised data (Art. 13, §4) is still personal data; only data that cannot be re-identified with reasonable effort counts as anonymised (Art. 12). GDPR takes the same view (Recital 26). |
| `customer_city`, `customer_state` | Indirect | Coarse location, but a quasi-identifier when combined with order dates and values. |
| `seller_id` | Pseudonymous | Many Olist sellers are sole traders (MEI, *microempreendedor individual*), i.e. natural persons. For them, seller data **is** personal data under LGPD Art. 5, I. It must not be treated as purely "business data". |
| `seller_city`, `seller_state` | Indirect | Combined with `seller_id`, can locate a sole-trader seller. |
| Scores, flags, amounts, timestamps | None on their own | Personal data only in combination with a customer or seller ID, so the *table* is in scope, not the individual column. |
| Free-text review fields (staging only) | Potentially direct | Excluded from the marts (section 1). Any downstream use would need redaction first. |

No names, emails, phone numbers, CPF/CNPJ or street addresses exist anywhere in the
dataset: Olist removed them before publication. No sensitive personal data
(*dados pessoais sensíveis*, LGPD Art. 5, II) is present.

## 3. Legal basis (illustrative)

| Processing | LGPD basis (Art. 7) | GDPR equivalent (Art. 6(1)) |
|---|---|---|
| Order fulfilment, delivery tracking (`mart_orders`) | V: performance of a contract | (b) contract |
| Fiscal and accounting record keeping on orders and payments | II: legal or regulatory obligation | (c) legal obligation |
| Seller performance and risk status (`mart_seller_performance`) | V: contract (marketplace agreement); IX: legitimate interest for quality monitoring | (b) / (f) |
| RFM segmentation for retention and CRM (`mart_customer_segments`) | IX: legitimate interest, subject to Art. 10 (concrete purpose, data strictly necessary, transparency to the data subject) | (f) legitimate interest, with a Legitimate Interests Assessment |

For legitimate interest, the ANPD can request a data protection impact report
(*Relatório de Impacto à Proteção de Dados Pessoais*, RIPD, Art. 10 §3 and Art. 38).
A production deployment would keep a RIPD for the segmentation use case and give
customers an easy marketing opt-out, separate from operational analytics.

## 4. Retention (illustrative)

LGPD requires deleting personal data once the purpose ends (Art. 15–16), except where
keeping it is needed for a legal obligation.

- **Orders and payments:** kept for 5 years after the order. Five years matches the
  tax authorities' window to assess and collect taxes (Código Tributário Nacional,
  Art. 173–174) and the consumer-claims limitation period (Código de Defesa do
  Consumidor, Art. 27). After that, de-identify the rows or delete them.
- **Customer segmentation:** kept while the customer is active, plus a defined
  inactivity window (e.g. 2 years). Then aggregate or drop `customer_unique_id`.
- Confirm all periods with counsel. Other obligations (e.g. accounting rules) may
  extend specific records.

## 5. Data subject rights (LGPD Art. 18)

Customers can request confirmation and access, correction, anonymisation, blocking or
deletion of unnecessary data, portability, and information about sharing. For these
marts that means:

- **Access and portability:** export the customer's rows from `mart_orders` and
  `mart_customer_segments` keyed on `customer_unique_id`.
- **Deletion or anonymisation:** apply it at the source (raw/staging) and rebuild,
  not only in the marts. Otherwise the next `dbt build` would recreate the rows.
  Records under a legal retention obligation (section 4) are blocked from other use
  rather than deleted until the obligation ends.

## 6. Accountability

- **Encarregado** (data protection officer, LGPD Art. 41): named contact for data
  subjects and the ANPD. In this portfolio the role sits with the repo owner (see
  `policy/governance_policy.md`).
- **Records of processing** (Art. 37): this file plus the data contracts document what
  is processed, why and for whom.
- **International transfer** (Art. 33): DuckDB runs locally. A cloud warehouse outside
  Brazil would need a transfer mechanism (e.g. ANPD standard contractual clauses).

## 7. Caveat

A static, historical (2016–2018) export that its publisher already stripped of direct
identifiers. The classifications above show governance reasoning for a portfolio
audience, not a statement that this dataset is subject to enforcement today. A real
deployment needs sign-off from the encarregado and legal counsel.
