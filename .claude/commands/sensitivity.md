---
description: Quantify how much the stakeholder answers move under each judgment call
argument-hint: "[decision id, e.g. D-2 | all]"
allowed-tools: Read, Grep, Bash(python:*), Bash(python -m evals.reference:*)
---
Quantify the sensitivity of the six stakeholder answers to: $ARGUMENTS (empty = all decisions).

Read-only, and do not change `config/rules.yaml`. Use environment overrides
(`CLOUDNOVA_FX_DIRECTION=divide`) and scratch scripts built on `evals/reference.py`; build any
alternate database to a temp path via `CLOUDNOVA_CONFIG`, never over `build/cloudnova.duckdb`.

For each decision, compute every stakeholder answer under the current rule and under each
credible alternative:

- **D-1 dates** — ambiguous dash dates read month-first instead of day-first.
- **D-2 FX** — `multiply` vs `divide`.
- **D-3 near-duplicates** — current precedence vs "paid wins" vs "first row in file".
- **D-4 account key** — `account_id` vs (`account_id`, `account_name`).
- **D-5 MRR population** — active accounts only vs all accounts.
- **D-6 "active"** — not churned vs not churned and latest invoice paid; churn on latest / any / every invoice.

Output one table: rows = the six answers, columns = baseline and each alternative, cells = value
and % change from baseline. Mark any cell where the *answer itself* changes (a different top
region, a different top-5 list), not just the magnitude.

Then rank the decisions by impact and say, for each, whether it is something finance must decide
(material) or something we can note and move on from (immaterial — give the threshold you used).
If an alternative needs a rule the reference implementation doesn't have, write it in the scratch
script and say that it is unreviewed.
