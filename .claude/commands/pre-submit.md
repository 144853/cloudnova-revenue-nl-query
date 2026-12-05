---
description: Final gate before pushing — checks every required deliverable from the take-home brief
allowed-tools: Read, Grep, Glob, Bash(python:*), Bash(git status), Bash(git log:*), Bash(git diff:*), Bash(git ls-files:*), Bash(git clone:*), Bash(pip install:*)
---
Run the pre-submission gate. Read-only on the repo; do not push, tag or create a remote.

**Required deliverables (a submission missing 1–5 is incomplete):**

1. **README.md** has all four: what it does + setup + the single demo command · the spec (inline
   or linked) · design decisions, trade-offs, "with another day" · known limitations and failure
   modes. Check each is present and non-trivial.
2. **AI steering config** — `CLAUDE.md` and `.claude/` exist and are specific to this repo; a
   trimmed session log is under `docs/`.
3. **Architecture diagram** committed under `docs/architecture.*` and matching the code.
4. **`specs/`** — schema spec, NL contract, eval spec. Confirm from `git log --follow` that the
   specs were committed before the code they drive.
5. **Eval harness** — runnable, shows pass/fail, seeded from the stakeholder questions, includes
   one expected failure with the reason.
6. **(Bonus) one hardening touch** — present and working; exactly one is enough.

**Track B bar:** spec for the cleaned schema covers types, constraints, dedup, normalization,
dates, FX, MRR · transformation code generated from it · NL question → query with the generated
query shown · the revenue / MRR / churn questions answered correctly.

**Works from scratch.** Clone to a temp directory, create a fresh venv, `pip install -e ".[dev]"`,
then run `python -m cloudnova`, `python -m pytest -q`, `python -m evals.run`. Paste the summary
lines. Anything that only works in the original checkout is a failure.

**Hygiene.**
- No secrets in tracked files or history; `.env` ignored; `.env.example` has placeholders only.
- No build output, virtualenv, database file or OS cruft tracked (`git ls-files`).
- The exercise brief itself (the `.docx`) is not in the repo.
- Git history is several small honest commits, not one dump; messages describe what changed.
- Working tree clean.

**Honesty check.** Read the README as a skeptical reviewer: is there any claim that was not
actually run and observed? Any limitation known but unlisted? If NL evals were skipped, the
README must say the NL layer is unverified.

Output: a checklist with ✅ / ❌ / ⚠️ per item and the evidence for each, then the list of what
must be fixed before pushing, most important first. If everything passes, say so in one line and
remind me that pushing and the optional screen recording are mine to do.
