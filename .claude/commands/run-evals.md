---
description: Run unit tests and evals, report the table as-is, and triage any failure to its cause
argument-hint: "[--skip-nl]"
allowed-tools: Read, Grep, Glob, Bash(python -m pytest:*), Bash(python -m evals.run:*), Bash(python -m evals.reference:*), Bash(python -m cloudnova:*)
---
Run the test suites and tell me exactly where things stand. Flags: $ARGUMENTS

1. `python -m pytest -q`
2. `python -m evals.run $ARGUMENTS`

Paste the summary line of each and the full eval table. Then:

- **PASS / SKIP counts** in one line. If NL cases were skipped, say they are unproven — a skip is
  not a pass.
- **X-1 must be `XFAIL`.** If it is `XPASS`, that is a failure: the data or the FX rule changed.
  Check `fx_direction` in config and the environment before anything else.
- **For every FAIL**, find the cause before suggesting anything. Work out which of these it is:
  1. the pipeline is wrong (spec says X, code does Y);
  2. the reference implementation is wrong;
  3. the spec changed and one side was not updated;
  4. for NL cases: the SQL answers a different question than was asked (quote the SQL and say
     which metric definition it departed from), the SQL is right but the matcher missed it, or
     the question is genuinely ambiguous.
  Show the two numbers, the SQL involved, and the rule ID.

Hard rules:

- **Never change an expected value, a tolerance, or a matcher to make a case pass.** If the
  expectation itself is wrong, say why and wait for my decision.
- Do not edit anything in this command. Diagnose, then propose the smallest fix and where it goes.
- For NL failures, do not tune the prompt against the specific eval question — that is fitting to
  the test. If the prompt is missing a rule, the fix is the general rule, and it goes in the spec
  first.

Close with the per-case latency and token counts for NL cases if they ran, and the total.
