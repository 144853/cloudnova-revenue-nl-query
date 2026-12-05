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

## Slash commands (`.claude/commands/`)

| Command | Use it when | Edits? |
|---|---|---|
| `/spec-check [area]` | Auditing code, config, prompt, evals and docs against the specs | no |
| `/profile-data [column]` | You need evidence from the raw ledger before deciding anything | no |
| `/decision <ambiguity>` | The briefing is silent or the data contradicts it | spec first |
| `/new-rule <rule>` | Adding or changing a cleaning rule (stops for approval after the spec edit) | yes |
| `/sensitivity [D-x]` | Quantifying how far the answers move under each judgment call | no |
| `/explain-number <metric>` | Tracing one figure back to raw rows and rules | no |
| `/ask <question>` | Running an NL question and reviewing the SQL like an analyst would | no |
| `/prompt-review [--live]` | Checking the system prompt against the specs; probing with paraphrases | no |
| `/guardrail-test` | Red-teaming the SQL guardrails and filling test gaps | tests |
| `/add-eval-case <question>` | Adding a case with an independently derived expectation | yes |
| `/run-evals [--skip-nl]` | Running everything and triaging failures to a cause | no |
| `/docs-sync [--check]` | README numbers, diagram or limitations may be stale | docs |
| `/pre-submit` | Final gate against the take-home's required deliverables | no |
| `/commit` | Committing as small honest commits; never pushes | git |

Typical loop for a change: `/profile-data` → `/decision` or `/new-rule` → `/run-evals` →
`/spec-check` → `/docs-sync` → `/commit`. Before handing in: `/pre-submit`.

## Secrets

`ANTHROPIC_API_KEY` comes from the environment or `.env` (git-ignored). Never print it, write
it to a file, or commit it. `.claude/settings.json` denies reading `.env`.

## Style

Python 3.10+, type hints, small functions, no new dependencies without a reason in the PR text.
Keep the README readable by a finance lead in three minutes.
