---
description: Profile the raw ledger (or one column) and report data-quality evidence — changes nothing
argument-hint: "[column name | 'all' | a question about the data]"
allowed-tools: Read, Grep, Glob, Bash(python:*)
---
Profile `data/cloudnova_invoices.csv` for: $ARGUMENTS (empty = all columns).

Read-only. Use a throwaway script via `python - <<'EOF'`; do not add files to the repo.
Read everything as strings (`pd.read_csv(..., dtype=str, keep_default_na=False)`) — the point is
to see what is actually in the file before any parser has an opinion.

Report, per column in scope:

- **Shape census** — replace digits with `9` and letters with `a`, then count shapes. This is how
  mixed date and amount formats show up.
- **Distinct values** with counts for anything categorical (≤ 40 distinct); for the rest, min,
  max, and the 5 most and least common.
- **Blanks, whitespace padding, casing variants.**
- **Values the current config would not map** — check against `config/rules.yaml`.

Cross-column checks (run those relevant to the scope):

- Full duplicates; `invoice_id`s with more than one distinct row, and which columns differ.
- Amount ÷ (list price × seats × months × (1 − discount)) by currency — min / median / max.
  A median that is not 1.0 is a finding.
- Currency symbol or suffix in `amount` vs the `currency` column.
- Sign of amount by status.
- For `NN-NN-YYYY` and `NN/NN/YYYY` dates: how often the first part > 12, the second part > 12,
  both ≤ 12. This is the evidence for which order a separator implies.
- `invoice_date` before `signup_date`; dates outside a plausible range.
- Per `account_id`: how many ids carry more than one value of name, region, plan, churned.

Finish with **Findings**: each is one sentence, the count behind it, and which spec rule or
decision it supports, contradicts, or is not yet covered by. Separate what the data proves from
what you are inferring. Do not propose code — if a new rule is needed, say so and point at
`/new-rule`.
