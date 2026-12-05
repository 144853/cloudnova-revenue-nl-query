---
description: Add an eval case (gold SQL, invariant, or NL question) with an independently derived expectation
argument-hint: <the question or invariant to cover>
---
Add an eval case for: $ARGUMENTS

1. **Classify it.** Gold number (Layer A), invariant (must return 0), NL question (Layer B),
   refusal case (`expect_unanswerable`), or expected failure (`xfail`). One question can warrant
   both an A and a B case — the B case is checked against the A number.
2. **Pin the definition.** State in one sentence which metric definition from
   `specs/01-cleaned-schema.md` applies. If the question can be read two ways (revenue: paid only
   vs net of refunds; accounts: all vs active), say which reading you are testing and why, and
   consider one case per reading. If no existing definition fits, stop — the spec needs the
   definition first.
3. **Derive the expectation independently.** Add the metric to `evals/reference.py::metrics()`
   computed from the raw CSV in plain Python. Do not compute the expected value with the pipeline
   or by running the gold SQL and copying its output: an expectation produced by the thing under
   test proves nothing. For a one-off NL paraphrase, `gold_sql` is acceptable, and say so.
4. **Write the case** in `evals/cases.yaml` with an id following the existing scheme, a name that
   cites the rule or stakeholder question, and for xfail a `why` that says what would make it pass.
5. **Check the matcher can't pass for the wrong reason.** If the expected value is small or
   round (a count like 5, a rate like 0.2), it may appear in an unrelated column — use
   `where: first_row`, or tighten the case.
6. **Run** `python -m evals.run` and show the row. A new case that passes first time deserves a
   moment of suspicion: break the rule on purpose in a scratch run and confirm the case goes red,
   then restore.
7. Update the eval counts in the README.
