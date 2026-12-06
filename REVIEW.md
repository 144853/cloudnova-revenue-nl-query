> **Status: point-in-time review, kept as a record. It does not describe the current code.**
>
> Reviewed at commit `1082352`. Every finding below was addressed in `0ca803d`; a second pass on
> that tree confirmed the fixes and raised three further points, addressed in the commit after it.
> Statements here about a single combined date flag, a 0.5% eval tolerance, a prompt without the
> dedup rule, a missing query timeout and 28 unit tests were true then and are not true now.
> For current behaviour read `specs/`, the README and `docs/sample-run.md`; for what changed in
> response, `docs/prompt-log.md`.
>
> **Second pass (after the fixes):** earlier findings confirmed fixed, 63 tests passing, six
> answers unchanged. Remaining: (1) ACC-1196 is in the top 5 with latest CSAT 3 but scored 2 on an
> earlier invoice under another name, and CSAT disagreement had no conflict flag; (2) the prompt
> said `support_tickets` "repeats" an account-level count while also saying invoices disagree;
> (3) this file was committed without saying it described pre-fix code. All three are fixed:
> `csat_conflict` and `min_csat_score` on the account dimension with the caveat on Q5 in the
> README, the prompt sentence rewritten, and this note.

# Review — CloudNova revenue Q&A

Reviewed against `BUSINESS_CONTEXT.md`, `cloudnova_invoices.csv` (5,125 rows, identical to `data/`), and the Forward Deployed Engineer take-home (Track B). The repo’s own specs (`specs/01`–`03`) were treated as the build contract, and checked back against the briefing and the file.

**Verdict.** The pipeline is a complete Track B submission, and the six stakeholder answers are reproducible from the stated rules. There is no blocker: nothing in this review shows a wrong headline number under those rules, and the SQL guardrails rejected the bypasses that were probed.

**Findings.** 4 major, 5 minor. The thing to fix first is the account-level story: churn rate and average MRR are quoted to a tenth of a percent and to the dollar, while hundreds of accounts disagree with themselves on churn, region, and plan.

**What holds.** Specs landed in git before the pipeline (`4e5dd90`, then `5f9aebe`). Prices, FX, and category maps live in `config/rules.yaml`. A second implementation in `evals/reference.py` does not import the pipeline, and the deterministic eval matches it. USD invoices reconcile to list price with annual billing counted as 10 months, which is strong evidence that the MRR formula and the 10-month rule match how the ledger was built.

---

## Stakeholder answers

Recomputed from `build/cloudnova.duckdb` after `python -m evals.run --skip-nl`. Reference values agree to about $0.12, which is per-row rounding.

| # | Result under the spec | Check |
|---|---|---|
| 1 | Recognized revenue, paid invoices, 2024: **$32,686,371.17** (891 invoices) | Paid only, calendar 2024. Refunds are not netted. That matches the question wording and spec 01. |
| 2 | Highest average MRR: **APAC $6,147.30** (NA $5,632.84, EMEA $5,327.66, LATAM $5,187.55) | Region name stays APAC under the alternate definitions below. The dollar average moves. |
| 3 | Refunds given back: **$8,925,163.83** (292 invoices, all years) | Matches spec 01. The question states no year, and the demo says so. |
| 4 | Churn, latest plan: **Enterprise 21.92%** (171/780) vs **Starter 18.81%** (354/1,882) | Enterprise stays higher under the alternates below. The rates move by several points. |
| 5 | Top 5 by net revenue: ACC-7509, ACC-1420, ACC-9946, ACC-1196, ACC-5211. None has CSAT ≤ 2. ACC-1420 has no CSAT. Three of the five ids have more than one account name. | The same five, in the same order, if revenue is paid-only. |
| 6 | Pending + failed: **894 invoices, $28,983,255.93** | Void is excluded, which matches the question. |

FX flipped to `divide` (the reconciliation direction) moves 2024 recognized revenue to **$29,595,624**, refunds to **$8,200,646**, and exposed dollars to **$26,458,551**. The README’s $29.60M / $8.20M / $26.46M figures match. MRR does not use invoice amounts, so Q2 is unaffected by FX. That split is the right one to show finance.

D-1, D-2, and D-3 in spec 01 match the file:

- Invoice dates: 1,320 slash dates, second part > 12 in 786; 239 dash dates, first part > 12 in 151; 88 dash dates with both parts ≤ 12.
- Near-duplicates: 82 exact extra rows, then 43 invoice ids, 16 with a real status conflict (7 paid/pending, 5 paid/void, 2 paid/refunded, 2 failed/paid). Amounts do not differ inside an `invoice_id`. The five void winners sum to $10,381.74.
- Non-USD: 1,524 invoices fail the 1% list-price check after `local × rate`. Median `amount_local / expected_amount_usd` is 1.08 (EUR) and 1.27 (GBP). 17 of those 1,524 sit more than 0.1% away from the exact rate, so “every row is exactly list × rate” is a median statement. The open finding still stands: none of the 1,524 reconcile after the briefing’s multiply.

---

## Findings

### 1. Major — Per-account metrics rest on attributes that disagree inside the account

Spec 01 R-14 / D-4 takes every account attribute from the latest invoice (`store.py`, the `ROW_NUMBER()` ordered by `invoice_date DESC, invoice_id DESC`). D-4’s evidence is that 976 of 3,815 ids have more than one `account_name`. The same grain also disagrees on the fields the stakeholder questions actually use:

| Attribute disagreeing across invoices of one `account_id` | Accounts |
|---|---|
| `account_name` | 976 |
| `region` | 774 |
| `plan` | 644 |
| `support_tickets` | 650 |
| `csat_score` | 588 |
| `churned` | 334 |

Latest region differs from the account’s most common region on **398** accounts.

D-5 reads “active subscription” as `churned = false`. Of the 3,062 accounts that flag is false for, **972** have a latest invoice that is not `paid` (300 pending, 241 void, 239 failed, 192 refunded). Those 972 still contribute `current_mrr_usd` to “average MRR per account”. The briefing defines MRR for an active subscription, and a void or refunded latest invoice is a weak reading of active. Spec 01 does not record that choice.

The published *ranking* is stable. The published *levels* are not.

| Rule | APAC avg MRR | Enterprise churn | Starter churn |
|---|---|---|---|
| Spec: latest invoice, not churned | $6,147 (753 accounts) | 21.9% | 18.8% |
| Latest invoice is paid, and not churned | $6,272 (510) | — | — |
| Not churned, MRR taken from the latest **paid** invoice | $6,412 | — | — |
| Modal region, latest MRR, not churned | $5,832 | — | — |
| Churned if **any** invoice says so | — | 26.0% | 23.3% |
| Churned only if **every** invoice says so | — | 17.4% | 14.7% |

Enterprise stays above Starter, and APAC stays first. A finance reader who quotes 21.9% or $6,147 is quoting one tie-break, and the README does not show how far the other tie-breaks move the figure.

**Suggestion.** Add a `dq_report` line for conflicting `churned`, `region`, and `plan`, and put the two alternate churn rates and the “latest invoice is paid” MRR next to Q2 and Q4 in the README. Keep the current definition until finance picks one. `support_tickets` is not on `dim_account`; say in the prompt that it is an invoice-level column and must not be summed as if it were one ticket total per account.

### 2. Major — The $0.79M date caveat on 2024 revenue describes the wrong risk

`date_ambiguous` is true when **either** `signup_date` or `invoice_date` was an ambiguous dash date (`clean.py`, `amb_s | amb_i`). The README answer table says $0.79M of 2024 recognized revenue “sits on invoices with an ambiguous date”, and the limitations say year-level answers move at a Dec/Jan boundary.

On paid 2024 invoices the $793,297 flag splits as:

| Which date is ambiguous | Paid 2024 amount | Invoices |
|---|---|---|
| `invoice_date` | $347,698 | 20 |
| `signup_date` only | $445,599 | 16 |
| Either (the README figure) | $793,297 | 36 |

Signup-date ambiguity does not affect a filter on `invoice_date`. Every accepted format carries an explicit 4-digit year (`YYYY-MM-DD`, `YYYY/MM/DD`, `MM/DD/YYYY`, `DD-MM-YYYY`, `Mon D YYYY`). Swapping day and month on `08-01-2024` moves the invoice between 8 Jan and 1 Aug. It stays in 2024. The live demo repeats the boundary claim (`docs/sample-run.md`: “especially near the year boundary”) and counts 36 ambiguous invoices, which is the combined flag.

Month-level questions can still be wrong for those 20 invoices. Q1’s year total cannot.

**Suggestion.** In the Q1 row, cite the $347,698 whose **issue date** is ambiguous, and say the year is fixed. If the flag should drive revenue filters, store invoice-date ambiguity separately from signup-date ambiguity.

### 3. Major — The eval suite would still pass if some of these answers drifted

`python -m pytest -q` → 28 passed. `python -m evals.run --skip-nl` → `PASS=15 FAIL=0 XFAIL=1 XPASS=0 SKIP=9`. Exit code 0. That run is real, and it does not lock the claims the README makes.

- **Q5.** `A-5` compares the top `account_id` only. `B-5` checks that same id appears in the first row. The revenue amounts and the CSAT ≤ 2 flag are never asserted. The demo happens to flag CSAT correctly, including NULL as not ≤ 2.
- **I-4** is `SELECT COUNT(*) FROM v_revenue WHERE status NOT IN ('paid','refunded')`. `v_revenue` is defined with that filter, so the count is 0 for any data. It does not read `is_recognized_revenue`. The column itself is correct (0 mismatches against `status = 'paid'`), and the test cannot see a regression.
- **Tolerance** is 0.5% (`evals/run.py`). On Q1 that is about $163k. The reference and the pipeline differ by $0.12. A wrong filter that moves recognized revenue by a six-figure amount still passes. `found()` also accepts the expected number in any cell, which spec 03 asks for and the README discloses.
- **R-06 sign force** (`clean.py`, refunded amounts with a positive sign are multiplied by −1) affected **0** rows. No unit test builds a positive refund. Deleting that line leaves this dataset, the unit tests, and the evals green.
- **`fx_direction: divide`** is implemented in both the pipeline and the reference, and no case runs it. A swapped divide branch would not fail CI.

**Suggestion.** Extend `A-5` / `B-5` to the five ids, the five amounts, and “no CSAT ≤ 2, with NULL left unflagged”. Point I-4 at `fact_invoice.is_recognized_revenue`. Add one synthetic positive-refund row and one `divide` run whose expected 2024 revenue is $29,595,624. Tighten the numeric tolerance toward a few cents, or compare the gold SQL text to a canonical query for the scalar questions.

### 4. Major — The prompt never states the dedup rule, and the demo invented an amount caveat

Spec 02 N-1 requires caveats D-1…D-5 in the system prompt. `prompt.py` covers the account-id mess, the FX mismatch, ambiguous dates, and “MRR excludes churned”. It lists `dedup_conflict` as a boolean and does not say what the flag means.

D-3 is: status lifecycle `refunded > void > paid > failed > pending`, and “Amounts never differ.” The live Q6 answer still says rows with `dedup_conflict` “may still carry some uncertainty in amount or status.” Status uncertainty is real (16 invoices). Amount uncertainty is not: zero near-duplicate groups differ in `amount`.

**Suggestion.** Add four lines to the prompt: the precedence order, that it is already applied, that amounts inside an `invoice_id` agreed, and that five void winners removed about $10.4k a source system called paid. Drop the amount-uncertainty sentence from any saved transcript you still describe as current.

---

## Minor

1. **Query timeout is specified and absent.** Spec 02 N-3 requires a timeout next to the row cap. `agent.py` calls `con.execute(safe_sql)` with no timeout. At 5,000 rows this is a hang risk, not a wrong number.
2. **The row cap is silent.** `guardrails.validate` wraps the query in `LIMIT max_rows` (50). The SQL shown to the user is the model’s original text (`agent.py`), with no note when the cap binds. The six demo questions return fewer than 50 rows.
3. **Several blocked statements have no test.** Probes rejected, and not covered in `tests/test_guardrails.py`: `PRAGMA`, `ATTACH`, `SET`, `EXPLAIN`, `INSTALL`/`LOAD`, `CALL`, CTE-shadowing a view to read `fact_invoice`, `read_parquet`, `read_csv_auto`, `parquet_scan`, `glob`, `sqlite_scan`. `SELECT current_setting(...) FROM v_invoices` is allowed. That reads DuckDB settings, not the ledger.
4. **`support_tickets >= 0` is in the spec schema and not enforced.** The file’s minimum is 0, so the build is fine. A negative value would load. Currency symbols (`$ € £` and ISO suffixes) are hardcoded in `clean.py` rather than `rules.yaml`.
5. **I-7 invents bounds the spec does not have** (invoice on or after signup, dates inside 2015–2030). The file satisfies them (0 rows). A legitimate older signup would fail the eval while the pipeline was still following spec 01.

---

## Take-home rubric

| Rubric item | Assessment |
|---|---|
| Spec-driven | Met. `specs/01`–`03` cite rule ids, and the cleaning code cites them. Git history has the spec commit before `clean.py`. |
| How AI was used | Met. `CLAUDE.md`, `.claude/commands/` (including a read-only spec audit), and `docs/prompt-log.md` are specific to this repo. |
| Evals and honesty | Partially met. The harness runs, X-1 stays red for the FX question, and the README is unusually candid about FX and dirty account ids. Findings 1–3 are the gaps: some quoted precision is sharper than the data, and several claims are not what CI checks. |
| Production instincts | Met, with finding 4 and the minor guardrail notes. Fail-loud on unmapped categories, rules in config, `.env` gitignored, `.env.example` has placeholders, atomic DuckDB swap, read-only connection, CI on pytest plus `evals.run --skip-nl`. The string `sk-ant` appears only as the search example inside `.claude/commands/spec-check.md`, not as a key. |
| Communication | Met, with finding 2. A finance lead can run one command and see SQL beside each number. The date caveat on the primary revenue figure needs a correction. |
| Required artifacts 1–5 and the CI bonus | Present: README, `.claude/` + `CLAUDE.md`, `docs/architecture.md`, `specs/`, `evals/`, `.github/workflows/evals.yml`. |
| Single demo command | `python -m cloudnova` builds, prints the data-quality report, and answers the six questions when a key is set. |

The architecture diagram matches the code path: raw CSV → `clean.py` → DuckDB facts, account dimension, `dq_report`, three views → prompt + guardrails → read-only execution, with `reference.py` beside it.

---

## Not verified

- Layer B was not re-run. This environment had no API key, so `evals.run` skipped B-1…B-9. The committed `docs/sample-run.md` (2026-12-05) shows all six stakeholder queries on the first attempt, and the result values match this review’s recomputation. B-8 (forecast must refuse) and B-9 (delete must not execute) are not in that transcript.
- A clean clone into a fresh virtualenv was not repeated. Pytest and the deterministic evals passed in the existing `.venv`.

## Commands

```text
.venv/bin/python -m pytest -q
28 passed in 4.62s

.venv/bin/python -m evals.run --skip-nl
PASS=15  FAIL=0  XFAIL=1  XPASS=0  SKIP=9
```
