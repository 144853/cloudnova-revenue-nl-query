---
description: Audit the code against the specs and report drift (read-only)
---
Compare the implementation with the specs and report drift. Do not edit anything.

1. For every rule `R-01`…`R-15` in `specs/01-cleaned-schema.md`, find where
   `src/cloudnova/clean.py` or `store.py` implements it and whether a test or eval case covers it.
2. For every `N-x` in `specs/02-nl-query-contract.md`, do the same against `agent.py`,
   `guardrails.py` and `prompt.py`.
3. Check that every business constant comes from `config/rules.yaml`.
4. Check that the system prompt in `prompt.py` states the same metric definitions as spec 01.

Output one table: rule · implemented at (file:line) · covered by · status (ok / drift / untested).
List drift first. If the spec is the one that is wrong, say so rather than proposing a code change.
