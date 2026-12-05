# CLAUDE.md — how to work in this repo

This is a spec-driven build. **The specs are the product; the code is generated from them.**

## Order of authority

1. `data/BUSINESS_CONTEXT.md` — the customer's rules. Never contradict it silently.
2. `specs/01-cleaned-schema.md` — schema, rule IDs (`R-xx`), decisions (`D-x`).
3. `specs/02-nl-query-contract.md` — NL layer behaviour (`N-x`).
4. `specs/03-eval-spec.md` — what "works" means.
5. Code. If code and spec disagree, the spec wins — or change the spec first, in the same commit.

## Rules for changes

- **Spec first.** A behaviour change starts as an edit to a spec, then code, then an eval case.
  Do not reverse-engineer a spec from code you already wrote.
- **No business constants in Python.** Prices, FX rates, category maps, precedence orders and
  model settings live in `config/rules.yaml`.
- **Cite the rule.** Every transform in `clean.py` carries its `R-xx` in a comment; every eval
  case names the rule or question it covers.
- **Fail loud (R-15).** An unmapped category, unparseable date or amount raises
  `DataContractError`. Never coerce to NULL to make a run pass.
- **Data contradicting the briefing is a finding, not a bug to fix.** Record it as a `D-x`
  decision with the evidence (counts, ratios), add a `dq_report` line, and keep the briefing's
  rule as default behind a config switch. See D-2 (FX direction) for the pattern.
- **`evals/reference.py` must not import `cloudnova`.** Its value is independence. If a rule
  changes, implement it there separately.
- **SQL safety is code, not prompt.** Anything the model must not do is enforced in
  `guardrails.py` and tested in `tests/test_guardrails.py`. Prompt wording is not a control.
- **The model never sees row data** and never restates numbers; the result set is the answer (N-6).

## Before you say "done"

```
python -m pytest -q
python -m evals.run            # add --skip-nl if there is no API key
```

Report the pass/fail table as it is. `X-1` is supposed to be `XFAIL`; if it turns `XPASS`,
stop and say so. Never edit an expected value to make a case green — say what disagreed and why.

## Secrets

`ANTHROPIC_API_KEY` comes from the environment or `.env` (git-ignored). Never print it, write
it to a file, or commit it. `.claude/settings.json` denies reading `.env`.

## Style

Python 3.10+, type hints, small functions, no new dependencies without a reason in the PR text.
Keep the README readable by a finance lead in three minutes.
