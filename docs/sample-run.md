# Sample run

Output of `python -m cloudnova` (model `claude-opus-5-5`), captured 2026-12-05. Unedited.

**This transcript predates the review fixes** and could not be regenerated (the API account ran
out of credit). Read it with these corrections, all made since:

- The single `date_ambiguous` flag is now `invoice_date_ambiguous` and `signup_date_ambiguous`.
  The "36 ambiguous invoices" in Q1 counted either date; 20 have an ambiguous *issue* date, and
  no ambiguity can move an invoice across a year boundary — that remark in Q1 was wrong.
- Q6 says `dedup_conflict` rows "carry some uncertainty in amount or status". Only status was
  ever in dispute; amounts never differed. The prompt now states the dedup rule.
- The data-quality report now also lists account-level conflicts.

The result values are unchanged and match the current build.

```text
Built /Users/ashokasangapallar/Desktop/studyrepo/opsguru/cloudnova-revenue-nl-query/build/cloudnova.duckdb
  5,125 raw rows -> 5,000 invoices, 3,815 accounts
  FX direction: multiply  (see specs/01, decision D-2)

Data-quality report
  INPUT   5,125  raw rows read
  R-01       82  full-duplicate rows removed
  NULL      629  payment_method blank -> NULL
  NULL      417  industry blank -> NULL
  NULL      612  csat_score blank -> NULL
  R-09      140  emails repaired (_at_ -> @)
  R-09      288  emails blank -> NULL
  R-09        0  emails still invalid -> NULL
  R-06        0  refunded rows with positive amount, sign forced negative
  R-02       43  invoice_ids with near-duplicate rows
  R-02       43  near-duplicate rows removed
  R-02       16  invoices where source systems disagreed on status
  R-08      212  invoices with an ambiguous DD-MM/MM-DD date (parsed day-first)
  R-06        0  non-refunded invoices with a negative amount (left as-is)
  R-13    1,524  invoices whose USD amount does not reconcile to list price (1%)
  R-13    1,524  ... of which non-USD (see D-2)
  CHECK       0  invoices dated before the account signup date
  OUTPUT  5,000  invoices in fact_invoice

Q: What was our total recognized revenue in USD for paid invoices in 2024?

  SQL:
    WITH paid_2024 AS (
      SELECT amount_usd, currency, date_ambiguous
      FROM v_invoices
      WHERE status = 'paid'
        AND invoice_date >= DATE '2024-01-01'
        AND invoice_date < DATE '2025-01-01'
    )
    SELECT
      ROUND(SUM(amount_usd), 2) AS recognized_revenue_usd_2024,
      COUNT(*) AS paid_invoice_count,
      ROUND(SUM(CASE WHEN currency <> 'USD' THEN amount_usd ELSE 0 END), 2) AS non_usd_portion_usd,
      SUM(CASE WHEN date_ambiguous THEN 1 ELSE 0 END) AS ambiguous_date_invoices
    FROM paid_2024

  Result:
    recognized_revenue_usd_2024  paid_invoice_count  non_usd_portion_usd  ambiguous_date_invoices
    ---------------------------  ------------------  -------------------  -----------------------
    32,686,371.17                891                 12,532,079.32        36                     

  Why: Recognized revenue is SUM(amount_usd) over invoices with status = 'paid'; refunds are not netted because the question asks about paid invoices. Invoices are filtered to invoice_date in calendar year 2024, and money comes from amount_usd only.
  Assumption: 2024 means the calendar year: invoice_date from 2024-01-01 through 2024-12-31.
  Assumption: Refunds are not subtracted. This is gross recognized revenue for paid invoices, not net revenue.
  Assumption: Pending, failed and void invoices are excluded because they are never revenue.
  Assumption: EUR and GBP invoices are converted at the fixed rates EUR→USD 1.08 and GBP→USD 1.27. These invoices do not reconcile to list price after conversion, and finance has an open question on FX direction, so the non-USD portion (shown separately) carries that caveat.
  Assumption: Some invoice dates are ambiguous and were read day-first (date_ambiguous). Those invoices could fall in the wrong period, especially near the year boundary. Their count is shown.
  [1 attempt(s), 6.17s, 2175 in / 655 out tokens]

Q: Which region has the highest average MRR per account?

  SQL:
    WITH active_accounts AS (
      SELECT account_id, region, current_mrr_usd
      FROM v_accounts
      WHERE churned = FALSE
    )
    SELECT
      region,
      COUNT(*) AS active_accounts,
      ROUND(AVG(current_mrr_usd), 2) AS avg_mrr_per_account_usd,
      ROUND(SUM(current_mrr_usd), 2) AS total_mrr_usd
    FROM active_accounts
    GROUP BY region
    ORDER BY avg_mrr_per_account_usd DESC

  Result:
    region  active_accounts  avg_mrr_per_account_usd  total_mrr_usd
    ------  ---------------  -----------------------  -------------
    APAC    753              6,147.30                 4,628,914.65 
    NA      739              5,632.84                 4,162,667.30 
    EMEA    781              5,327.66                 4,160,905.50 
    LATAM   789              5,187.55                 4,092,973.95 

  Why: Averages the precomputed current_mrr_usd (list price × seats × (1 − discount)) from v_accounts by region, over accounts that have not churned, since MRR is defined only for active subscriptions. Regions are ranked best first so the runner-up is visible; MRR is never derived from invoice amounts.
  Assumption: 'MRR per account' uses current_mrr_usd from v_accounts and includes only accounts that have not churned.
  Assumption: Each account's region, plan, seats and MRR come from its latest invoice, so an account that changed region or plan is counted only under its current values.
  Assumption: account_id is not a clean key: about a quarter of ids appear under more than one account_name (account_id_conflict), so per-account averages and account counts are approximate.
  Assumption: MRR is computed from USD list prices and discounts, not from invoice amounts, so the FX reconciliation issue on EUR/GBP invoices does not directly affect these figures.
  Assumption: No date filter is applied: this is the current MRR snapshot per account, not MRR as of a past period.
  [1 attempt(s), 6.16s, 2165 in / 669 out tokens]

Q: How much have we given back in refunds?

  SQL:
    WITH refunded_invoices AS (
      SELECT amount_usd, currency
      FROM v_invoices
      WHERE status = 'refunded'
    )
    SELECT
      ROUND(-SUM(amount_usd), 2) AS refunds_given_back_usd,
      COUNT(*) AS refunded_invoice_count,
      COUNT(*) FILTER (WHERE currency <> 'USD') AS non_usd_refunded_invoices
    FROM refunded_invoices

  Result:
    refunds_given_back_usd  refunded_invoice_count  non_usd_refunded_invoices
    ----------------------  ----------------------  -------------------------
    8,925,163.83            292                     103                      

  Why: Refunds given back = -SUM(amount_usd) over invoices with status = 'refunded'. Refund rows are stored as negative amounts, so the total is flipped to report a positive dollar figure. The query also returns the number of refunded invoices and how many of them are not in USD, for context.
  Assumption: The figure covers all time, since the question gives no date range.
  Assumption: Amounts use amount_usd at fixed FX rates (EUR→USD 1.08, GBP→USD 1.27). Non-USD invoices do not reconcile to list price after conversion, and finance still has an open question on FX direction, so any EUR/GBP refunds in the total carry that caveat.
  Assumption: Only invoices with status 'refunded' are counted. Void and failed invoices are not treated as refunds.
  [1 attempt(s), 4.93s, 2162 in / 449 out tokens]

Q: What's the churn rate among Enterprise accounts vs Starter?

  SQL:
    WITH plan_accounts AS (
      SELECT account_id, plan, churned
      FROM v_accounts
      WHERE plan IN ('Enterprise', 'Starter')
    )
    SELECT
      plan,
      COUNT(*) AS total_accounts,
      SUM(CASE WHEN churned THEN 1 ELSE 0 END) AS churned_accounts,
      ROUND(100.0 * SUM(CASE WHEN churned THEN 1 ELSE 0 END) / COUNT(*), 2) AS churn_rate_pct
    FROM plan_accounts
    GROUP BY plan
    ORDER BY churn_rate_pct DESC

  Result:
    plan        total_accounts  churned_accounts  churn_rate_pct
    ----------  --------------  ----------------  --------------
    Enterprise  780             171               21.92         
    Starter     1882            354               18.81         

  Why: Churn rate is churned accounts divided by all accounts, computed on v_accounts (one row per account) rather than on invoices. The result is split by plan for Enterprise and Starter only, with the higher churn rate listed first.
  Assumption: Each account's plan comes from its latest invoice. An account that changed plan is counted under its most recent plan.
  Assumption: The churned flag is used as recorded, with no time window. This is all-time churn status, not churn within a specific period.
  Assumption: account_id is not a clean key: about a quarter of ids appear under more than one account_name (account_id_conflict). Account counts, and therefore churn rates, are approximate.
  Assumption: Pro accounts are excluded because the question compares only Enterprise and Starter.
  [1 attempt(s), 6.17s, 2173 in / 783 out tokens]

Q: List the top 5 accounts by revenue, and flag any with CSAT <= 2.

  SQL:
    WITH account_revenue AS (
      SELECT
        a.account_id,
        a.account_name,
        a.region,
        a.plan,
        ROUND(a.net_revenue_usd, 2) AS net_revenue_usd,
        a.csat_score,
        COALESCE(a.csat_score <= 2, FALSE) AS low_csat_flag,
        a.account_id_conflict
      FROM v_accounts AS a
    )
    SELECT
      account_id,
      account_name,
      region,
      plan,
      net_revenue_usd,
      csat_score,
      low_csat_flag,
      account_id_conflict
    FROM account_revenue
    ORDER BY net_revenue_usd DESC
    LIMIT 5

  Result:
    account_id  account_name         region  plan        net_revenue_usd  csat_score  low_csat_flag  account_id_conflict
    ----------  -------------------  ------  ----------  ---------------  ----------  -------------  -------------------
    ACC-7509    Stark Inc            APAC    Enterprise  1,210,592.75     4           False          True               
    ACC-1420    Tyrell Industries    NA      Enterprise  1,208,092.75     NULL        False          True               
    ACC-9946    Initech LLC          NA      Enterprise  1,205,642.75     4           False          False              
    ACC-1196    Pied Piper Partners  NA      Enterprise  1,107,352.84     3           False          True               
    ACC-5211    Oscorp Industries    EMEA    Enterprise  1,085,078.48     5           False          False              

  Why: Revenue per account uses the net revenue rule: paid invoices plus refunded invoices (refunds are negative), taken from v_accounts.net_revenue_usd, which is in USD. The top 5 accounts by that figure are listed best first, and low_csat_flag is TRUE where the account's CSAT score is 2 or lower.
  Assumption: 'Revenue' per account is interpreted as net revenue: paid plus refunded, with refunds netted out. Pending, failed and void invoices are excluded.
  Assumption: CSAT and the other account attributes come from each account's latest invoice, so the flag reflects the most recent CSAT score, not an average.
  Assumption: Accounts with no CSAT score (NULL) are not flagged; csat_score is shown so these cases are visible.
  Assumption: account_id is not a clean key: about a quarter of ids appear under more than one account_name. Per-account revenue may therefore combine different customers, so treat the ranking as approximate. account_id_conflict is included to show which rows are affected.
  Assumption: Totals that include EUR/GBP invoices carry the open FX caveat: non-USD invoices do not reconcile to list price after conversion.
  Assumption: Accounts with equal net revenue at the 5th position are tie-broken arbitrarily.
  [1 attempt(s), 7.4s, 2179 in / 841 out tokens]

Q: How many invoices are stuck in pending/failed and what's the exposed $?

  SQL:
    WITH exposed_invoices AS (
      SELECT invoice_id, status, amount_usd
      FROM v_invoices
      WHERE status IN ('pending', 'failed')
    )
    SELECT
      status,
      COUNT(*) AS invoice_count,
      ROUND(SUM(amount_usd), 2) AS exposed_usd
    FROM exposed_invoices
    GROUP BY status
    UNION ALL
    SELECT
      'total' AS status,
      COUNT(*) AS invoice_count,
      ROUND(SUM(amount_usd), 2) AS exposed_usd
    FROM exposed_invoices
    ORDER BY CASE status WHEN 'total' THEN 2 ELSE 1 END, status

  Result:
    status   invoice_count  exposed_usd  
    -------  -------------  -------------
    failed   396            13,157,652.34
    pending  498            15,825,603.59
    total    894            28,983,255.93

  Why: Exposed dollars are SUM(amount_usd) over invoices with status 'pending' or 'failed', per the business rule. The query counts those invoices and sums their USD amounts, broken out by status and with a combined total row.
  Assumption: 'Stuck' means status is pending or failed as of the current ledger snapshot. Invoice age is not considered, so recently issued pending invoices are included.
  Assumption: Amounts use amount_usd at fixed FX rates (EUR→USD 1.08, GBP→USD 1.27). Non-USD invoices do not reconcile to list price (amount_reconciles = false), so totals that include EUR/GBP carry the open FX-direction caveat.
  Assumption: The total is across all time, with no invoice_date filter applied.
  Assumption: v_invoices is already de-duplicated. Rows with dedup_conflict = true may still carry some uncertainty in amount or status.
  [1 attempt(s), 5.85s, 2175 in / 574 out tokens]
```
