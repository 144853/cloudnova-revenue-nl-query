---
description: Bring README, diagram and session log back in line with what the code actually does
argument-hint: "[--check to report without editing]"
---
Sync the docs with reality. Options: $ARGUMENTS

1. Get the facts by running things, not by reading old docs:
   `python -m cloudnova build`, `python -m pytest -q`, `python -m evals.run` (with `--skip-nl` if
   there is no key), `python -m evals.reference`, and with `CLOUDNOVA_FX_DIRECTION=divide` for the
   sensitivity figures.
2. Compare against every number in `README.md`: row and account counts, the six answers, the
   sensitivity figures, the DQ counts, eval and test totals. List each mismatch as
   `where · README says · actual`.
3. **Diagram.** Check `docs/architecture.md` and the README's Mermaid block against the files in
   `src/cloudnova/` and `evals/`: every box is a real component, every component has a box, every
   arrow is a real data flow. The diagram must describe what is built, not what was planned.
4. **Limitations.** Each item must still be true. Remove fixed ones, add new ones; never soften
   one that is still true. In particular, the "live NL run not verified" item stays until an eval
   run with NL cases has actually passed in this checkout — then replace it with the real
   result, latency and token cost.
5. **Layout section** matches the tree.
6. **`docs/prompt-log.md`** — append what happened this session in the same factual register.
   Record only prompts that were actually given and decisions that were actually made; do not
   tidy the history or invent steering that did not happen.

With `--check`, stop after reporting. Otherwise make the edits, then show the diff. Keep the
README readable by a finance lead in three minutes — if an addition pushes it past that, move
detail into `docs/` and link it.
