# AI session log (trimmed)

Tool: Claude Code (desktop app). One session. This is a faithful summary, not a transcript —
tool output is condensed, nothing is invented.

## Human prompts

1. *"use opguru folder and complete the work … don't push anything to git … until after review"*
2. *"create the git repo with meaningful name … pick track B and align it with as per the
   requirements document"*

3. *"I'll run it"* (the live NL run, after the AI reported its session key was rejected)
4. *"can you add the Anthropic API key and run it"* — declined: the AI does not handle API keys;
   the key goes into `.env` by hand.
5. *"build a exhaustive .claude commands and spec-check.md"* — produced the 14 commands under
   `.claude/commands/`, with `/spec-check` rewritten as a four-part read-only audit.
6. *"create the .env file … i will add the anthropic key"*, then *"i have added the anthropic
   key … now run the tests and test it once"* — ran unit tests, the live demo and the full evals.
7. *"i am reviewing it with Grok and let you know shortly"*, then *"check the Review.md and fix it
   accordingly"* — the human had the repo reviewed independently (`REVIEW.md`: 4 major, 5 minor
   findings). The AI re-derived the review's numbers from the database before changing anything;
   all nine findings held and were fixed, spec first.
8. *"Credit added, re-run"* — the first live re-run after the review fixes had stopped at B-7
   when the API account ran out of credit. Re-ran: all nine NL cases pass on the revised prompt;
   `docs/sample-run.md` regenerated from that run.
9. Pasted a second-pass review (three leftovers). The AI confirmed the ACC-1196 CSAT history in the
   database, then added `csat_conflict` / `min_csat_score`, corrected the `support_tickets`
   sentence in the prompt, and marked `REVIEW.md` as a point-in-time record.
   The live re-run then failed B-5: the model had added a correct second flag for "low on an
   earlier invoice" and the eval matcher read it as the main flag. The matcher was corrected and
   unit-tested; the expectation was not loosened.

The human set direction (track, repo, no push before review); the AI proposed the spec and the
judgment calls below, which are listed so each one can be accepted or overturned at review.

## What the AI did, in order

| Step | Action | Outcome |
|---|---|---|
| 1 | Read the exercise brief and `BUSINESS_CONTEXT.md` | Chose NL→SQL over cleaned tables; all six stakeholder questions are aggregations. |
| 2 | Profiled the raw CSV *before* writing anything (value counts, date/amount shapes, duplicate structure, amount ÷ list price by currency) | Produced the evidence behind D-1…D-5. |
| 3 | Wrote `specs/01–03` and committed them | First commit contains data + specs only. |
| 4 | Generated `config/rules.yaml`, `clean.py`, `store.py` from spec 01 | 5,125 → 5,000 invoices; DQ report printed. |
| 5 | Generated `guardrails.py`, `prompt.py`, `agent.py`, CLI from spec 02 | — |
| 6 | Wrote `evals/reference.py` with no imports from the pipeline, then `cases.yaml` and the runner | Pipeline and reference agreed on all eight numbers first time. |
| 7 | Unit tests with a stubbed model client | 28 pass. |
| 8 | README, diagram, `CLAUDE.md`, `.claude/`, CI | — |

## Judgment calls and overrides

- **FX direction (D-2).** Profiling showed non-USD amounts equal list × rate. The tempting move
  was to divide instead of multiply because it makes the numbers reconcile. Rejected: the
  briefing is the customer's stated rule, and silently inverting it hides a question only finance
  can answer. Kept the briefing as default, made it a config switch, quantified the swing, and
  left a deliberately failing eval.
- **Ambiguous dates (D-1).** The first instinct was "treat `NN-NN-YYYY` as ambiguous, pick one".
  Checked instead: separators turned out to carry the format, which shrank the truly ambiguous
  set to dates where both parts are ≤ 12. Those are flagged, not guessed silently.
- **Near-duplicates (D-3).** Considered "keep the last row in the file" — rejected, file order
  carries no meaning across three source systems. Used lifecycle precedence and checked it
  against the data (both paid/refunded pairs already carry negative amounts).
- **Account key (D-4).** Found 976 ids with several names. Did not invent an entity-resolution
  scheme inside the timebox; documented it and flagged the rows.
- **Model output.** Dropped the idea of letting the model write a prose answer with the numbers
  in it; the result set is the answer, so a number cannot be misreported.
- **Guardrails.** Not left to the prompt: parse + allow-list + read-only connection, with tests.
- **Test fixed, not weakened.** One unit test failed on `NaN is None`; the assertion was
  corrected to `pd.isna`, behaviour unchanged.
- **Verified late, and said so.** The key available in the build session was rejected, so the
  first version of the README stated the NL layer was unverified. After the human added a key to
  `.env`, the demo and all nine NL eval cases ran and passed first attempt; the README was then
  updated with the real result, latency and cost.
- **Bug found by the live run.** Token accounting ignored cache-write tokens and reported 20
  input tokens per question; fixed to count them (≈2,170).

## Response to the external review

| Finding | What changed |
|---|---|
| 1. Per-account levels firmer than the data | New decision D-6; D-4 widened; `*_conflict` flags and `latest_invoice_status` on `dim_account`; six new `dq_report` lines; README shows churn and MRR under alternate definitions; prompt told `support_tickets` is per invoice |
| 2. Date caveat described the wrong risk | `date_ambiguous` split per column; README cites $347,698 with an ambiguous issue date and states the year is certain; new eval A-1b |
| 3. Evals would pass if answers drifted | Tolerance 0.5% → $1; Q5 checked in full; I-4 now reads `is_recognized_revenue`; positive-refund test; full build under `divide` |
| 4. Prompt lacked the dedup rule | Precedence, "amounts never differed", and the $10.4k effect added to the prompt |
| Minor 1–5 | Query timeout; row cap reported; 24 more guardrail tests and `current_setting` blocked; `support_tickets ≥ 0` enforced and currency markers moved to config; I-7 no longer invents bounds |

What the AI got wrong first time, per the review: it quoted account-level figures to a precision
the data doesn't support, wrote a year-boundary caveat that cannot occur, and wrote an invariant
(I-4) that was true by construction.

## Standing instructions

See `CLAUDE.md` (rules of the repo and the command index) and `.claude/commands/` (14 commands;
`/spec-check` and `/pre-submit` are the two review gates).
