---
description: Trace one reported number back to raw rows and the rules that shaped it
argument-hint: <a number or metric, e.g. "2024 paid revenue" or "ACC-7509 net revenue">
allowed-tools: Read, Grep, Bash(python:*), Bash(python -m cloudnova build)
---
Explain where this number comes from: $ARGUMENTS

Audience: a finance lead who will ask "why should I believe that?". Read-only.

1. **Definition.** The exact SQL over the views and the metric definition from spec 01 it
   implements.
2. **Funnel from raw to result.** Starting at 5,125 raw rows, show the count and USD total
   remaining after each step that affects this number: full-duplicate removal (R-01), near-dup
   resolution (R-02), status filter (R-10), date filter (R-08), FX (R-07). One row per step.
3. **Composition.** Break the number down by the dimensions that matter for it — currency,
   status, billing cycle, plan — so nothing is hiding in the total.
4. **What it rests on.** For each of D-1…D-6, how much of this number depends on that decision:
   - rows with `invoice_date_ambiguous` (or `signup_date_ambiguous` for signup filters) and their USD share — and whether the question is fine-grained enough for a day/month swap to matter;
   - rows with `dedup_conflict`;
   - non-USD share, and the value under `fx_direction: divide`;
   - accounts with `account_id_conflict`, for per-account numbers.
5. **Sample.** Five contributing invoices as raw CSV rows next to their cleaned rows, including
   at least one non-USD and one that was changed by a rule.
6. **Cross-check.** The same metric from `evals/reference.py` if it exists there.

End with a two-sentence plain-English statement of the number and its honest range.
