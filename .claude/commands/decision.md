---
description: Record a judgment call as a D-x decision with evidence, alternatives and impact
argument-hint: <the ambiguity or contradiction found>
---
Record a decision about: $ARGUMENTS

A decision record is for the cases where the briefing is silent, ambiguous, or contradicted by
the data. It exists so that a reviewer can overturn the choice without re-doing the analysis.

1. **State the question** in one sentence a finance lead would recognize.
2. **Evidence.** Counts, ratios and example rows from the raw file (see `/profile-data`). Separate
   what the data proves from what is inferred.
3. **Options.** At least two, including "follow the briefing literally" whenever the briefing
   says anything on the point.
4. **Impact.** What each option does to the six stakeholder answers (see `/sensitivity`).
5. **Choice and reason.** Defaults: the briefing wins over inference; the conservative reading
   wins for revenue; anything material stays switchable in `config/rules.yaml`.
6. **Risk if wrong**, and who can settle it (finance, billing-tool owner, CRM owner) with the
   exact question to ask them.

Then write it down, in this order:

- a `D-x` row in the Decisions table of `specs/01-cleaned-schema.md`;
- a flag column and/or `dq_report` line so affected rows are visible, if not already there;
- a caveat line in `src/cloudnova/prompt.py` if it should appear in answers' assumptions;
- an eval case — `xfail` with a `why` if the decision leaves a known inconsistency open;
- the README's limitations section.

Never resolve a contradiction by quietly choosing the option that makes the numbers look tidy.
