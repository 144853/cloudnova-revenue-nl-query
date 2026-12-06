---
description: Ask the NL layer a question, then review the generated SQL against the spec's metric definitions
argument-hint: <question in plain English>
allowed-tools: Read, Grep, Bash(python -m cloudnova:*), Bash(python:*)
---
Run: `python -m cloudnova ask "$ARGUMENTS"` and show the full output.

Then review the answer the way a careful analyst would before forwarding it to finance:

1. **Did it answer the question that was asked?** Restate the question, then restate what the SQL
   computes. If those differ in any way — population, time window, metric — say so first.
2. **Metric definition.** Which definition in `specs/01-cleaned-schema.md` applies, and does the
   SQL follow it? Check specifically: `amount_usd` not `amount_local`; revenue = `status = 'paid'`
   (or `v_revenue` when net is intended); MRR from `mrr_usd` / `current_mrr_usd`, never from
   amounts; per-account metrics on `v_accounts`, not invoices; churned accounts excluded from MRR;
   date filter on `invoice_date`.
3. **Grain and joins.** Any join that could fan out rows? Any `COUNT(*)` that should be
   `COUNT(DISTINCT ...)`? NULL handling for `csat_score`, `industry`?
4. **Independent check.** Write your own SQL for the same question from the spec, run it
   read-only against `build/cloudnova.duckdb`, and compare. Report both numbers.
5. **Caveats.** Which of D-1…D-6 materially affect this answer, and by roughly how much? Did the
   model's `assumptions` mention them?

Verdict in one line: **trust as-is / trust with caveat / do not use**, and why. If the SQL is
wrong, do not rewrite the prompt on the spot — say which rule the prompt failed to convey, and
whether this deserves an eval case (`/add-eval-case`).
