---
description: Full audit of code, config, prompt, evals and docs against the specs (read-only)
argument-hint: "[area: schema | nl | evals | docs | all]  (default: all)"
allowed-tools: Read, Grep, Glob, Bash(python -m pytest:*), Bash(python -m evals.run:*), Bash(python -m evals.reference:*), Bash(python -m cloudnova build), Bash(git status), Bash(git diff:*), Bash(git log:*)
---
Audit this repo against its specs and report drift. Scope: `$ARGUMENTS` (empty = all).

**This command is read-only.** Do not edit, create or delete files, and do not "fix while you are
there". The deliverable is the report. If something looks wrong, the report says so and stops.

The specs are the source of truth, in this order: `data/BUSINESS_CONTEXT.md` →
`specs/01-cleaned-schema.md` → `specs/02-nl-query-contract.md` → `specs/03-eval-spec.md` → code.
When code and spec disagree, the default finding is "code drifted". Say "spec is wrong" only when
the spec contradicts the briefing or the data, and show the evidence.

## How to work

- Read each spec in full before reading code. Build the list of rule IDs from the spec text, not
  from memory or from this file — rules may have been added since this command was written.
- Verify by reading the implementation, not by trusting a comment that cites a rule ID. A comment
  saying `# R-08` proves nothing about what the code does.
- Where a claim is checkable by running something, run it (tests, evals, a build) and quote the
  output. Where you only read code, say "by inspection".
- Every finding needs a location (`file:line`) and, for drift, the spec sentence it violates.
- If you could not check something, list it under "Not verified" with the reason. Never mark an
  item ok because nothing obviously contradicted it.

## Part 1 — Schema and transformation rules (spec 01)

For every `R-xx` in spec 01, establish all four of:

1. **Implemented** — where in `src/cloudnova/clean.py` or `store.py`, and does the behaviour match
   the rule's wording exactly (mappings, precedence order, tolerance, tie-breaks)?
2. **Configured** — are its constants read from `config/rules.yaml`, with nothing duplicated as a
   literal in Python? (Search `src/` for `49`, `99`, `299`, `1.08`, `1.27`, `10`, status and plan
   strings.)
3. **Tested** — which unit test in `tests/` or eval case in `evals/cases.yaml` would fail if the
   rule were removed or inverted? "Covered incidentally" is not coverage; name the assertion.
4. **Reported** — does it write a `dq_report` line where the spec implies rows are changed,
   dropped or flagged?

Specific things that are easy to get subtly wrong — check each explicitly:

- R-01/R-02: full-duplicate removal happens before near-duplicate resolution; precedence order
  equals the spec's; tie-break is file order; `dedup_conflict` is true only for genuine status
  disagreement, not for full duplicates.
- R-06: currency marker vs `currency` column mismatch raises; missing cents accepted; refund sign.
- R-07: `fx_direction` honoured in both directions; env override works; default matches D-2.
- R-08: format chosen by shape per value; the ambiguous flag covers both date columns; nothing
  falls through to a permissive parser.
- R-12/R-13: MRR never uses the invoice amount; annual uses `annual_months_billed` from config.
- R-14: latest-invoice tie-break; `net_revenue_usd` counts paid + refunded only.
- R-15: every required column has a failure path. List any column where a bad value would become
  NULL or be coerced silently.

Then the **output schema**: compare the column list, types and nullability of `fact_invoice`,
`dim_account` and the three views in spec 01 against the DDL in `store.py`. Report columns that
exist in one and not the other, and type mismatches.

Then the **decisions** `D-x`: for each, is the evidence in the spec still true of the current
data? Re-derive the counts if a build is available (`dq_report`, or a query) and report any
number in the spec that no longer matches.

## Part 2 — NL query contract (spec 02)

For every `N-x`, the same four questions, against `agent.py`, `guardrails.py`, `prompt.py` and
`__main__.py`. In addition:

- **Guardrails are code.** For each guardrail in N-3, name the enforcing line and the test that
  proves it. Flag any restriction that exists only as prompt wording.
- **Bypass review (by inspection).** Consider: multiple statements, base tables instead of views,
  schema-qualified names, table functions (`read_csv`, `read_parquet`, `glob`), `COPY`, `ATTACH`,
  `PRAGMA`, `SET`, CTE names shadowing a view, subqueries, `UNION`. For each, state whether
  `guardrails.validate` rejects it and which test covers it. Untested-but-rejected is a finding.
- **Answer shape.** `Answer` fields vs the spec table; SQL is always shown; nothing executes when
  `answerable` is false; row cap applied; repair attempts bounded by config.
- **Prompt parity.** Compare every metric definition and caveat in `prompt.py` with spec 01's
  "Metric definitions" and "Decisions". Report any definition that is missing, reworded so the
  meaning changes, or present in the prompt but not in the spec. Check that the view schemas in
  the prompt match the DDL column for column.
- **Prompt hygiene.** The prompt must be byte-stable (no timestamps, no per-request values), must
  contain no row data, and must take prices and FX from config.
- **Failure handling.** Each API error class, `refusal`, `max_tokens` and an empty parse lead to
  a clear `AgentError`; none is swallowed.

## Part 3 — Evals (spec 03)

- Every stakeholder question in `data/BUSINESS_CONTEXT.md` has a Layer-A gold case and a Layer-B
  NL case. List any that do not.
- `evals/reference.py` imports nothing from `cloudnova` (grep for it) and implements each rule on
  its own. Flag any logic copied verbatim from `clean.py`.
- Gold SQL in `cases.yaml` matches the metric definitions in spec 01 word for word in meaning.
- The xfail case exists, is still failing for the stated reason, and `XPASS` fails the run.
- Matching logic in `evals/run.py`: tolerance as specified; note any case that could pass for
  the wrong reason (e.g. the expected value appearing in an unrelated column).
- Exit code semantics match the spec.
- Run `python -m pytest -q` and `python -m evals.run --skip-nl` (or without `--skip-nl` if a key
  is configured) and paste the summary lines.

## Part 4 — Docs and repo hygiene

- **README numbers.** Every figure in the README (row counts, the six answers, sensitivity
  figures, eval totals) matches current output. List each mismatch with both values.
- **Diagram.** Every box in `docs/architecture.md` and the README diagram corresponds to a real
  file or object, and every real component appears. Arrows match actual data flow.
- **Limitations.** Each known limitation in the README is still true; each `D-x` caveat appears.
  Flag any limitation that has been fixed but is still listed, or the reverse.
- **CLAUDE.md** rules are actually followed by the code (spot-check each bullet).
- **Secrets.** No key in tracked files or history (`git log -p -S 'sk-ant' --all | head`);
  `.env` is ignored; `.env.example` has no real value.
- **Reproducibility.** `pyproject.toml` lists every import used in `src/`, `evals/`, `tests/`.
- **CI** runs what the README says it runs.

## Report format

Lead with a three-line verdict: overall status, count of findings by severity, and the single
most important thing to fix.

Then one table per part:

| ID | Requirement (short) | Implemented at | Covered by | Status | Note |

Status is one of: `ok` · `drift` (code differs from spec) · `spec-gap` (code does something the
spec doesn't say) · `untested` · `spec-wrong` · `not-verified`.

Then **Findings**, most severe first. Severity:

- **blocker** — a stakeholder number could be wrong, or unsafe SQL could run.
- **major** — spec and code disagree but current answers are unaffected; or a rule has no test.
- **minor** — docs, naming, stale counts.

For each finding: what the spec says (quote), what the code does (`file:line`), why it matters
in one sentence, and the smallest change that would resolve it — as a suggestion, not an edit.

End with **Not verified** (what and why) and the raw summary lines from the commands you ran.
Do not pad the report: if a part is fully clean, one line saying so is enough.
