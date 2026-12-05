---
description: Add or change a cleaning rule the spec-first way (stops for approval after the spec edit)
argument-hint: <what the rule should do>
---
Add or change this rule: $ARGUMENTS

The order matters — spec, then config, then code, then an independent re-implementation, then
tests. Stop after step 2 and wait for my approval before writing any code.

1. **Evidence.** Profile `data/cloudnova_invoices.csv` for what this rule touches: how many rows,
   which distinct values, three example rows. If the rule involves a choice (which record wins,
   how to read an ambiguous value), find what in the data supports each option. Read the raw file
   as strings (`dtype=str`, no NA inference) so nothing is coerced before you look at it.
2. **Spec.** Propose the edit to `specs/01-cleaned-schema.md` as a diff: a new or amended `R-xx`,
   schema-table changes if a column is added, and a `D-x` row (decision · evidence · risk if
   wrong) whenever judgment is involved. If the rule contradicts `data/BUSINESS_CONTEXT.md`, say
   so plainly — the briefing stays the default and the alternative goes behind a config switch.
   **Stop here.**
3. **Config.** Any constant, mapping or ordering goes in `config/rules.yaml`.
4. **Code.** Implement in `src/cloudnova/clean.py` (or `store.py` for account-level logic) with the
   rule ID in a comment. Unmapped or unparseable values raise `DataContractError`. Add a
   `dq_report` line counting affected rows.
5. **Reference.** Implement the same rule separately in `evals/reference.py`, in its own style,
   importing nothing from `cloudnova`.
6. **Prompt.** If the rule changes a column, a metric definition or a caveat the model should
   know, update `src/cloudnova/prompt.py` and spec 02 together.
7. **Tests.** A unit test in `tests/test_clean.py` that fails without the rule, plus an invariant
   or gold case in `evals/cases.yaml` if it affects a stakeholder number.
8. **Verify.** Run `python -m pytest -q` and `python -m evals.run --skip-nl`; show the table.
9. **Impact.** State how each of the six stakeholder answers moved (before → after). If one moved
   and you did not expect it to, stop and explain before going further.
10. **Docs.** Update the README numbers and limitations that changed.
