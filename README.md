# CloudNova revenue Q&A — spec-driven pipeline + natural-language query

**Track B.** CloudNova's finance lead wants to ask revenue questions in plain English *and trust
the answers*. This repo turns a dirty 5k-row invoice export into a small, documented data model,
and puts a question → SQL layer on top that always shows its work.

**The idea in one line:** business rules are applied once, in a tested pipeline; the LLM only
translates a question into SQL over the cleaned tables; the database — not the model — produces
every number, and the query is printed next to it.

## What you get

| | |
|---|---|
| Cleaning pipeline | 5,125 dirty rows → 5,000 invoices, 3,815 accounts, plus a data-quality report of everything it changed |
| Question interface | `python -m cloudnova ask "..."` → generated SQL, result, the rules applied, and the assumptions made |
| Evals | 20 deterministic checks against an independent re-implementation, 9 natural-language cases, 65 unit tests |
| One open finding for finance | Non-USD invoices don't reconcile to list price — a ±10% swing on revenue ([details](#the-finding-finance-needs-to-settle)) |

## Run it

```bash
python -m venv .venv && source .venv/bin/activate      # Python 3.10+
pip install -e ".[dev]"
cp .env.example .env                                   # add ANTHROPIC_API_KEY for the NL layer
python -m cloudnova                                    # the single demo command
```

`python -m cloudnova` builds the DuckDB store, prints the data-quality report, then answers the
six stakeholder questions from the briefing, showing the SQL for each. Without an API key it
still builds and reports, and tells you it skipped the NL part.

```bash
python -m cloudnova ask "What's the total MRR of active Pro accounts in EMEA?"
python -m evals.run             # full eval table (NL cases are skipped without a key)
python -m evals.run --skip-nl   # deterministic only — this is what CI runs
python -m pytest -q
```

## Answers to the stakeholder questions

Computed by the pipeline and independently confirmed by `evals/reference.py`
(briefing FX rule; see the finding below for the alternative).

| # | Question | Answer | Read this before quoting it |
|---|---|---|---|
| 1 | Recognized revenue, paid invoices, 2024 | **$32,686,371** (891 invoices) | $29.60M if FX direction is flipped (D-2). The year is not in doubt: $347,698 (20 invoices) has an issue date whose day and month may be swapped, which matters for monthly breakdowns only. |
| 2 | Region with highest avg MRR per account | **APAC** — $6,147 (NA $5,633 · EMEA $5,328 · LATAM $5,188) | Non-churned accounts, FX-independent. APAC is first under every definition tried; the dollar level is not firm — see [below](#how-firm-are-the-per-account-numbers). |
| 3 | Refunds given back | **$8,925,164** | $8.20M under the alternative FX direction. |
| 4 | Churn rate, Enterprise vs Starter | **21.9% vs 18.8%** (171/780 vs 354/1,882) | Enterprise is higher under every definition tried; the rates move by ±4 points — see [below](#how-firm-are-the-per-account-numbers). |
| 5 | Top 5 accounts by net revenue | ACC-7509 $1.21M · ACC-1420 $1.21M · ACC-9946 $1.21M · ACC-1196 $1.11M · ACC-5211 $1.09M — **none has CSAT ≤ 2** (ACC-1420 has no CSAT) | The flag uses the latest CSAT, as the briefing defines it. One caveat: **ACC-1196** (latest CSAT 3, as Pied Piper Partners) scored **2** on an earlier invoice under the name Globex Inc. 3 of these 5 ids appear under more than one account name (D-4). |
| 6 | Invoices stuck in pending/failed | **894 invoices, $28,983,256 exposed** | $26.46M under the alternative FX direction. |

## How firm are the per-account numbers?

The rankings are solid; the levels are one tie-break among several. `account_id` is not a clean
customer key: an account's invoices disagree with each other on name (976 of 3,815 ids), region
(774), plan (644), CSAT (588) and even churned (334). The pipeline takes each attribute from the account's
latest invoice, and counts an account as active when it is not flagged churned — although 972
of the 3,062 non-churned accounts have a latest invoice that is pending, failed, void or
refunded. Other defensible readings give:

| Definition | Enterprise churn | Starter churn |
|---|---|---|
| **As specified: churned flag on the latest invoice** | **21.9%** | **18.8%** |
| Churned if any invoice says so | 26.0% | 23.3% |
| Churned only if every invoice says so | 17.4% | 14.7% |

| Definition | APAC | NA | EMEA | LATAM |
|---|---|---|---|---|
| **As specified: avg MRR, non-churned accounts** | **$6,147** | $5,633 | $5,328 | $5,188 |
| Non-churned and latest invoice is paid | $6,272 | $6,117 | $5,576 | $5,334 |

So: "Enterprise churns more than Starter" and "APAC has the highest MRR per account" are safe to
say. "Enterprise churn is 21.9%" is not, until finance picks a definition (spec decisions D-4, D-6).

## The finding finance needs to settle

The briefing says to convert with `EUR→USD 1.08`, `GBP→USD 1.27`. But every one of the 1,524
non-USD invoices in the ledger is *already* about USD list price × that rate (median ratio
1.08 / 1.27, every row within 1% of it; all 3,476 USD invoices reconcile to list within 1%). So converting as instructed
puts EUR revenue 8% and GBP revenue 27% above list price.

Either the billing tool applied the rate in the wrong direction, or non-USD customers really are
charged more. I can't tell from the data, and it moves 2024 recognized revenue between
**$32.7M** and **$29.6M**. The pipeline follows the briefing by default, flags every affected row
(`amount_reconciles = false`), keeps the check red in the evals on purpose (`X-1`), and flips
with one config line (`fx_direction: divide`). MRR is unaffected — it is derived from list price,
never from invoice amounts.

## The spec

Written before any code; the code and evals cite its rule IDs.

- [`specs/01-cleaned-schema.md`](specs/01-cleaned-schema.md) — target schema, 15 transformation
  rules, metric definitions, and the 6 judgment calls with the evidence behind each.
- [`specs/02-nl-query-contract.md`](specs/02-nl-query-contract.md) — what the NL layer returns,
  guardrails, when it must refuse.
- [`specs/03-eval-spec.md`](specs/03-eval-spec.md) — what "works" means and the intended failure.

Rules live in [`config/rules.yaml`](config/rules.yaml), not in Python.

## Architecture

Full diagram: [`docs/architecture.md`](docs/architecture.md).

```mermaid
flowchart LR
    RAW[(raw CSV)] --> CLEAN["clean.py<br/>rules from spec 01 + rules.yaml"] --> DB[("DuckDB<br/>fact_invoice · dim_account<br/>dq_report · 3 views")]
    Q["question"] --> LLM["Claude<br/>schema + rules in prompt<br/>structured output"] --> G["guardrails<br/>single SELECT · allow-listed views"] --> RO["read-only<br/>execution"] --> A["SQL + result<br/>+ assumptions"]
    G -. "error fed back once" .-> LLM
    DB --> RO
    RAW --> REF["reference.py<br/>independent impl."] --> EV["evals"]
    DB --> EV
    A --> EV
```

## Design decisions and trade-offs

| Decision | Why | Cost |
|---|---|---|
| **NL→SQL, not RAG** | Every stakeholder question is an aggregation; retrieval over row chunks can't sum 5,000 invoices. | Free-text lookups ("what did Acme complain about") are out of scope. |
| **Rules materialized as columns** (`amount_usd`, `mrr_usd`, canonical `status`) | The model picks a column instead of re-deriving MRR or FX per question — far less to get wrong, and the rule is tested once. | Changing a rule means a rebuild (≈1 s here). |
| **Model sees schema and rules, never rows; result set is the answer** | It cannot misquote a number it never handles, and no customer data leaves the machine. | Answers are tables, not prose. |
| **Guardrails in code** — `sqlglot` parse, allow-listed views, blocked file/settings functions, read-only connection, reported row cap, query timeout | A prompt is not a security control. | A legitimately clever query using an unlisted function is rejected. |
| **One LLM call + one repair retry, not an agent loop** | The task is fully specified; an agent adds latency, cost and variance for nothing. | No multi-step exploration. |
| **pandas + DuckDB, no framework** | 5k rows, one file, zero infrastructure; every line is readable in the interview. | Not how I'd run it at 500M rows (see below). |
| **Fail loud on unknown values** | A new plan spelling should stop the build, not become a NULL that quietly lowers revenue. | A new variant needs a one-line config change before the next run. |
| **Near-duplicates: `refunded > void > paid > failed > pending`** | Later lifecycle state is the better-informed one; conservative for revenue. | 16 invoices affected, status only — amounts never differed; 5 paid/void conflicts drop $10.4k a system calls paid. |
| **Dates by shape: slash = `MM/DD`, dash = `DD-MM`** | The data proves it: no slash date has a first part > 12, no dash date has a second part > 12. | 88 raw invoice dates remain truly ambiguous; flagged per column, parsed day-first. The year is never in doubt. |

## Known limitations and failure modes

- **FX direction is unresolved** (above). Every USD total that includes EUR/GBP inherits it.
- **`account_id` is not a clean customer key**, so per-account levels are approximate (section
  above). An entity-resolution pass with finance is the real fix.
- **"Churn rate" is a snapshot**, the share of accounts flagged churned — not a period churn
  rate. The ledger has no churn date.
- **"MRR per account" uses the latest invoice** and excludes churned accounts. An account with
  two concurrent subscriptions is under-counted.
- **Ambiguous dates** (88 raw invoice dates like `05-01-2024`) may have day and month swapped.
  Monthly and quarterly breakdowns can be off for those invoices; yearly totals cannot, because
  every source format carries a 4-digit year.
- **`support_tickets` is per invoice** and inconsistent within an account (650 ids), so the
  ledger cannot give a reliable ticket total per account; the model is told to say so.
- **NL→SQL can be confidently wrong.** A well-formed query that answers a subtly different
  question passes every guardrail. Mitigations: the SQL and assumptions are always shown, and the
  metric definitions are in the prompt — but questions phrased outside those definitions
  ("revenue" meaning bookings, "customers" meaning logos) are where it will drift.
- **Eval matching checks values, not SQL.** An NL case passes when the expected values appear
  in the result (money within $1, rates to 4 decimals; the top-5 case checks ids, order,
  amounts and CSAT flags). It does not prove the SQL is the best way to get there.
- **Fixed FX rates**, single currency date, no late-arriving data, no incremental load.

## Evals

`python -m evals.run` prints one table and exits non-zero on any failure.

- **A-1…A-6** gold SQL for each stakeholder question vs `evals/reference.py`, a second
  implementation in plain Python that shares no code with the pipeline. Money must agree within
  $1; Q5 is checked in full (five ids in order, five amounts, CSAT flags).
- **I-1…I-9** invariants from the spec (grain, canonical values, refund sign, revenue flag, USD
  reconciliation, account coverage…).
- **X-1 — expected to fail, on purpose.** Non-USD amounts don't reconcile after FX. It stays red
  so the open question is visible on every run; if it ever goes green unexpectedly the run fails.
- **B-1…B-9** NL cases: the six stakeholder questions, one paraphrase the prompt has never seen,
  one unanswerable question (must refuse), one destructive request (must not execute).
- **Unit tests (65)** cover each cleaning rule including a positive-signed refund, a full build
  under `fx_direction: divide`, 33 SQL-injection and bypass attempts, the row cap, the query
  timeout and the Q5 eval matcher itself.

Deterministic result (what CI runs): `PASS=19 FAIL=0 XFAIL=1 XPASS=0 SKIP=9`.

Live NL result (2026-12-05, `claude-opus-5-5`, current prompt):
`PASS=28 FAIL=0 XFAIL=1 XPASS=0 SKIP=0`. All nine NL cases passed on the first attempt with no
repair retries, including the forecast question and the destructive request, both refused with
nothing executed.

History of the live runs, so the number above is not read as more than it is: the nine cases
passed on the original prompt; a run after the first review stopped at B-7 when the API account
ran out of credit and was repeated in full; and after the CSAT change B-5 failed once — the
model's answer was right (latest-CSAT flag plus a separate "low on an earlier invoice" flag),
but the eval matcher took the second flag for the first. The matcher was fixed to tell them
apart and to check both, with its own unit tests; no expected value was changed.

Measured on the last run: 3.2–12.1 s per question (median ≈ 6.8 s), about 2,970 input and
160–1,420 output tokens — roughly $0.02–0.04 per question at list price. NL output is not
deterministic, so a pass is evidence, not a guarantee.

The unedited transcript of the demo and of this eval run is in
[`docs/sample-run.md`](docs/sample-run.md).

## Production hardening (the one touch)

[`.github/workflows/evals.yml`](.github/workflows/evals.yml) runs the unit tests and the
deterministic evals on every push — no secret needed, so it works on forks.

## How AI was used

[`CLAUDE.md`](CLAUDE.md) and [`.claude/`](.claude) are the standing instructions the AI worked
under: spec before code, rules in config, fail loud, contradictions become recorded decisions,
never edit an expected value to go green. The 14 slash commands in `.claude/commands/` encode
the working loop (profile → decide → rule → evals → spec audit → docs → commit); `/spec-check`
is a read-only audit of code, prompt, evals and docs against the specs. [`docs/prompt-log.md`](docs/prompt-log.md) is the
trimmed session log, including where the AI's first instinct was overridden, and the external
review ([`REVIEW.md`](REVIEW.md), a point-in-time record of an earlier commit) with what was
changed in response.

## With another day

1. Get finance's answer on FX and close `X-1`; add dated FX rates.
2. Grow the NL evals from 9 to ~30 paraphrased cases, run each several times to measure
   variance, and add a SQL-equivalence check instead of value matching.
3. Entity resolution for accounts (id + normalized name + email domain).
4. Move the transforms to dbt/SQL with the same rule IDs as tests, so the logic is portable to
   the customer's warehouse (Databricks/Fabric) unchanged.
5. A thin `POST /ask` endpoint with per-question audit logging (question, SQL, row count, user).

## Layout

```
data/        raw ledger + customer briefing
specs/       schema, NL contract, eval spec  (written first)
config/      rules.yaml — every business constant
src/cloudnova/  clean.py · store.py · prompt.py · agent.py · guardrails.py · __main__.py
evals/       reference.py · cases.yaml · run.py
tests/       unit tests (no network)
docs/        architecture.md · prompt-log.md · sample-run.md
.claude/     settings + slash commands;  CLAUDE.md at the root
```
