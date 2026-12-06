# Spec 01 — Cleaned schema & transformation rules

Status: **approved, drives `src/cloudnova/clean.py` and `config/rules.yaml`**.
Source of truth for business logic: `data/BUSINESS_CONTEXT.md`. Where the
briefing is silent or the data contradicts it, the decision is recorded in the
"Decisions" table at the bottom with the evidence that drove it.

Every rule below has an ID (`R-xx`). Code comments and eval cases cite these IDs.

## Input

`data/cloudnova_invoices.csv` — 5,125 rows, 19 columns, all read as strings
(`dtype=str`, no NA inference) so that no value is silently coerced.

## Output tables (DuckDB, `build/cloudnova.duckdb`)

### `fact_invoice` — one row per `invoice_id` (grain enforced, R-01)

| Column | Type | Null? | Rule |
|---|---|---|---|
| `invoice_id` | VARCHAR | no | PK. Unique after dedup (R-01, R-02). |
| `account_id` | VARCHAR | no | FK → `dim_account`. |
| `account_name` | VARCHAR | no | trimmed. |
| `contact_email` | VARCHAR | yes | R-09. |
| `region` | VARCHAR | no | one of NA/EMEA/APAC/LATAM. |
| `industry` | VARCHAR | yes | blank → NULL. |
| `plan` | VARCHAR | no | `Starter`/`Pro`/`Enterprise` (R-03). |
| `billing_cycle` | VARCHAR | no | `monthly`/`annual` (R-04). |
| `seats` | INTEGER | no | > 0. |
| `currency` | VARCHAR | no | USD/EUR/GBP. |
| `amount_local` | DOUBLE | no | R-06. Signed. |
| `amount_usd` | DOUBLE | no | R-07. Signed. |
| `discount_pct` | DOUBLE | no | 0–100. |
| `status` | VARCHAR | no | paid/pending/failed/refunded/void (R-05). |
| `is_recognized_revenue` | BOOLEAN | no | `status = 'paid'` (R-10). |
| `payment_method` | VARCHAR | yes | credit_card/ach/wire/invoice; blank → NULL. |
| `signup_date` | DATE | no | R-08. |
| `invoice_date` | DATE | no | R-08. |
| `invoice_date_ambiguous` | BOOLEAN | no | R-08. `invoice_date` was a `DD-MM-YYYY` with both parts ≤ 12. Day and month may be swapped; the year is certain. |
| `signup_date_ambiguous` | BOOLEAN | no | R-08. Same, for `signup_date`. Kept separate so a filter on one date is not caveated by the other. |
| `churned` | BOOLEAN | no | R-11. |
| `csat_score` | INTEGER | yes | 1–5; blank → NULL. |
| `support_tickets` | INTEGER | no | ≥ 0 (enforced). Invoice-level; it is not on `dim_account` and is not a per-account total. |
| `mrr_usd` | DOUBLE | no | R-12. |
| `expected_amount_usd` | DOUBLE | no | R-13. List-price value of the invoice. |
| `amount_reconciles` | BOOLEAN | no | R-13. |
| `dedup_conflict` | BOOLEAN | no | R-02. True if source systems disagreed on status. |

### `dim_account` — one row per `account_id` (R-14)

`account_id`, `account_name`, `region`, `industry`, `plan`, `seats`,
`churned`, `csat_score`, `signup_date`, `current_mrr_usd`, `invoice_count`,
`net_revenue_usd`, `latest_invoice_status`, `min_csat_score`, `account_id_conflict`,
`churned_conflict`, `region_conflict`, `plan_conflict`, `csat_conflict` (the `*_conflict` flags:
the account's invoices disagree on that attribute).

### `dq_report` — one row per rule: `rule_id`, `description`, `rows_affected`.

### Views (the *only* objects the NL layer may query — see spec 02)

- `v_invoices` = `fact_invoice`
- `v_accounts` = `dim_account`
- `v_revenue` = `fact_invoice` filtered to `status IN ('paid','refunded')`
  with `revenue_usd = amount_usd` (refunds are negative, so `SUM` nets them).

## Rules

- **R-01 Full duplicates.** Rows identical on all 19 raw columns are collapsed
  to one. (82 rows.)
- **R-02 Near-duplicates.** Rows sharing `invoice_id` but differing in any
  column are resolved to one winner by **status lifecycle precedence**:
  `refunded > void > paid > failed > pending`. Rationale: the latest lifecycle
  state is the best-informed one; a refund or void can only be recorded *after*
  an invoice was issued/paid, and a `paid` supersedes a stale `pending`/`failed`
  from a slower system. Conservative for revenue: when systems disagree, we do
  not recognize revenue a system says was voided/refunded. Ties (same canonical
  status) keep the first row in file order — the rows are otherwise identical.
  Winners of a genuine disagreement get `dedup_conflict = true`.
- **R-03 Plan.** trim + lowercase, then map:
  `starter|start|tier 1 → Starter`, `pro|professional|tier 2 → Pro`,
  `enterprise|ent|tier 3 → Enterprise`. Unmapped → pipeline fails (R-15).
- **R-04 Billing cycle.** `monthly → monthly`; `annual|annually|yearly → annual`.
- **R-05 Status.** per the briefing table:
  paid ← paid/complete/completed/success · pending ← pending/in_review/awaiting ·
  failed ← failed/declined/error · refunded ← refunded/refund/charged_back ·
  void ← void/cancelled/canceled.
- **R-06 Amount parsing.** Strip currency symbols (`$ € £`), ISO suffixes
  (`USD/EUR/GBP`; the marker table is in config), thousands separators and whitespace; keep sign. Missing cents
  (`"31432"`) are accepted as-is. If a symbol/suffix is present it must agree
  with the `currency` column, else fail (R-15). Invariant: `refunded` ⇒ amount < 0
  (sign is forced negative); non-refunded negative amounts are reported in
  `dq_report`, not altered.
- **R-07 FX → USD.** `amount_usd = amount_local × rate`, rates from the
  briefing (`EUR 1.08`, `GBP 1.27`, `USD 1.0`), fixed, in config. See D-2: the
  direction is configurable because the ledger does not reconcile under it.
- **R-08 Dates.** Format is decided per value by shape, never by guessing:
  `YYYY-MM-DD`, `YYYY/MM/DD` → ISO order · `MM/DD/YYYY` (slash ⇒ US order) ·
  `DD-MM-YYYY` (dash ⇒ day first) · `Mon D YYYY`. A dash date with both parts
  ≤ 12 is genuinely ambiguous: parsed day-first and flagged per column
  (`invoice_date_ambiguous`, `signup_date_ambiguous`). Every accepted format carries
  a 4-digit year, so ambiguity can move a date between months but never between
  years. Unparseable → fail (R-15).
- **R-09 Email.** `_at_ → @`; lowercase; blank → NULL; anything still not
  matching `^[^@\s]+@[^@\s]+\.[a-z]+$` → NULL and counted in `dq_report`.
- **R-10 Recognized revenue.** Only `status = 'paid'`. `refunded` rows are
  negative and net against it. `pending/failed/void` are never revenue.
- **R-11 Churned.** `true|yes|1|y → true`; `false|no|0|n → false`
  (case-insensitive).
- **R-12 MRR.** `mrr_usd = list_price[plan] × seats × (1 − discount_pct/100)`
  with list prices Starter 49 / Pro 99 / Enterprise 299 USD. Derived from the
  plan, **never** from the invoice amount, so annual lump sums are not
  double-counted and FX does not enter.
- **R-13 Reconciliation.** `expected_amount_usd = mrr_usd × (10 if annual else 1)`
  (annual bills 10 months). `amount_reconciles = |abs(amount_usd) − expected| ≤ 1%`.
  A check, not a correction.
- **R-14 Account dimension.** One row per `account_id`; descriptive attributes
  come from the account's **latest invoice** (max `invoice_date`, tie-break
  `invoice_id`). `current_mrr_usd` = that invoice's `mrr_usd`.
  `net_revenue_usd` = Σ `amount_usd` over paid + refunded.
  `latest_invoice_status` = that invoice's status.
  `account_id_conflict` = the id appears with more than one `account_name`;
  `churned_conflict` / `region_conflict` / `plan_conflict` / `csat_conflict` likewise
  for those attributes (`csat_conflict`: more than one distinct non-null score).
  `csat_score` is the latest score, as the briefing defines it; `min_csat_score` is
  the lowest score on any invoice of the id, so a low score recorded under an
  earlier name is not lost. Each conflict count is written to `dq_report`.
- **R-15 Fail loud.** Any value that hits no mapping/format raises
  `DataContractError` naming the column and offending values. No silent NULLs
  for required columns.

## Metric definitions (used by spec 02 and 03)

| Metric | Definition |
|---|---|
| Recognized revenue | Σ `amount_usd` where `status='paid'`. |
| Net revenue | Σ `amount_usd` where `status IN ('paid','refunded')`. |
| Refunds given back | −Σ `amount_usd` where `status='refunded'`. |
| Exposed $ | Σ `amount_usd` where `status IN ('pending','failed')`. |
| Avg MRR per account | AVG `current_mrr_usd` over **non-churned** accounts. |
| Churn rate | churned accounts ÷ all accounts, by the account's latest plan. |

## Decisions (where judgment was needed)

| ID | Decision | Evidence | Risk if wrong |
|---|---|---|---|
| D-1 | Slash dates are `MM/DD`, dash dates are `DD-MM`. | In 1,320 slash invoice dates the first part is never > 12 and the second is > 12 in 786. In 239 dash invoice dates the first part is > 12 in 151 and the second never. | 88 raw dash invoice dates are still ambiguous; flagged. Month-level answers can be off for them; year-level answers cannot. |
| D-2 | FX is applied as the briefing states (`local × rate`). | **But** non-USD amounts in the ledger equal *USD list price × rate* (median ratio 1.08 / 1.27; every row within 1% of it), so converted EUR/GBP revenue lands 8% / 27% above list. Either the billing tool wrote the rate the wrong way or non-USD customers really pay more. Needs a finance answer; `fx_direction: divide` in config flips it. | Non-USD recognized revenue over- or under-stated by 1.08² / 1.27². |
| D-3 | Near-dup winner by lifecycle precedence (R-02). | 43 ids; 27 agree after normalization, 16 genuinely conflict (7 paid/pending, 5 paid/void, 2 failed/paid, 2 paid/refunded). Amounts never differ. Both paid/refunded rows are already negative, supporting `refunded`. | 5 paid/void invoices: we drop revenue a system calls paid. |
| D-4 | An "account" is an `account_id`, attributes from latest invoice. | The id is not a clean entity key. Of 3,815 ids, invoices disagree on `account_name` for 976, `region` 774, `support_tickets` 650, `plan` 644, `csat_score` 588, `churned` 334. | Per-account *rankings* are stable under other tie-breaks; *levels* are not. Churn: Enterprise 21.9% / Starter 18.8% (latest invoice) vs 26.0% / 23.3% (churned on any invoice) vs 17.4% / 14.7% (churned on every invoice). CSAT: in the top 5 by revenue no account has a latest CSAT ≤ 2, but ACC-1196 scored 2 on an earlier invoice under a different name. |
| D-5 | Avg MRR excludes churned accounts. | Briefing: MRR is "for an active subscription". | Stakeholder may have meant all accounts. |
| D-6 | "Active" means `churned = false` only; the status of the latest invoice is not considered. | Of 3,062 non-churned accounts, 972 have a latest invoice that is not `paid` (300 pending, 241 void, 239 failed, 192 refunded) and still count toward avg MRR. The briefing does not say whether those are active. | APAC avg MRR is $6,147 as specified vs $6,272 if the latest invoice must also be paid. APAC stays first either way. |
