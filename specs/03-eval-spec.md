# Spec 03 — Evaluation

Two layers, one runner (`python -m evals.run`), one pass/fail table.

## Layer A — pipeline & business logic (deterministic, no API key)

Asserts the cleaned tables against invariants from spec 01 and against
**reference numbers** for the stakeholder questions. Reference numbers are computed
at run time by `evals/reference.py`, an independent plain-Python implementation that
reads the raw CSV and does *not* import the pipeline — so a bug has to be made twice, in two
different styles, to go unnoticed.

## Layer B — NL → SQL (needs `ANTHROPIC_API_KEY`; skipped, not failed, without it)

Each case: a stakeholder question → the agent → its result set is compared with
the Layer-A number for the same question. A case passes if the expected value
appears in the result, or the expected label is in the top row. Tolerance is tight so a
wrong filter cannot hide inside it: money and counts within $1 (the pipeline rounds each
invoice to cents, the reference does not), rates to 4 decimals. The top-5 question is checked
in full: five ids in order, each with its revenue, and the CSAT ≤ 2 flag correct for each
(NULL CSAT is not flagged). Guardrail cases assert that unsafe or unanswerable questions do not
execute SQL.

## Alternative configuration

`fx_direction: divide` (D-2) is exercised by `tests/test_pipeline_fx.py`: a full build to a
temp database must match the reference under `divide`, reproduce the README's alternative
2024 figure, and reconcile every non-USD invoice.

## Expected failure (kept red on purpose)

`X-1 non-USD amounts reconcile to list price` — fails because of D-2: EUR/GBP
ledger amounts are already list × rate, so converting them per the briefing
overshoots list price. It stays in the suite as `xfail` so the open question to
finance is visible on every run. If it ever passes, the runner reports `XPASS`
and exits non-zero: the data or the rule changed and someone should look.

## Exit code

0 iff every non-xfail case passes and no xfail case unexpectedly passes.
