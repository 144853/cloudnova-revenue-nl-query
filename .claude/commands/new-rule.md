---
description: Add or change a cleaning rule the spec-first way
argument-hint: <what the rule should do>
---
Add this rule: $ARGUMENTS

Work in this order and stop after step 1 for my approval:

1. Profile the raw CSV for the evidence (counts, example values) and propose the spec edit to
   `specs/01-cleaned-schema.md`: a new `R-xx`, and a `D-x` row if judgment is involved.
2. After approval: put any constants in `config/rules.yaml`, implement in `clean.py` with the
   rule ID in a comment, add a `dq_report` line.
3. Implement the same rule independently in `evals/reference.py` (no imports from `cloudnova`).
4. Add a unit test and, if it changes a stakeholder number, say by how much.
5. Run `python -m pytest -q` and `python -m evals.run --skip-nl` and show the table.
