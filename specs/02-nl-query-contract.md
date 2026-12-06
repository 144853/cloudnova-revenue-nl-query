# Spec 02 — Natural-language query contract

## Interface

```
python -m cloudnova ask "Which region has the highest average MRR per account?"
python -m cloudnova            # build + answer the six stakeholder questions
```

Programmatic: `cloudnova.agent.ask(question: str) -> Answer`.

## `Answer`

| Field | Meaning |
|---|---|
| `question` | Echo of the input. |
| `answerable` | `false` when the data cannot answer the question. |
| `sql` | The generated DuckDB SQL — **always shown** to the user. |
| `columns`, `rows` | Result set (capped at `max_rows`). |
| `truncated` | `true` when the cap cut the result; the user is told. |
| `explanation` | 1–3 sentences: which business rules were applied. |
| `assumptions` | Anything the model had to assume (e.g. "revenue = paid only"). |
| `attempts` | Number of generation attempts (1 unless self-repair ran). |

## Behaviour

- **N-1** One LLM call translates question → SQL using a system prompt that
  contains: the view schemas, the metric definitions from spec 01, and the
  caveats D-1…D-6. The model never sees row data, only schema + rules.
- **N-2** Output is schema-constrained (`answerable`, `sql`, `explanation`,
  `assumptions`) — no free-text parsing.
- **N-3 Guardrails**, enforced in code, not in the prompt:
  1. exactly one statement, and it parses as a `SELECT` (CTEs allowed);
  2. only `v_invoices`, `v_accounts`, `v_revenue` may be referenced;
  3. executed on a **read-only** connection;
  4. result capped at `max_rows`, and the cap is reported when it binds;
  5. query interrupted after `query_timeout_s`.
- **N-4 Self-repair.** If the SQL fails a guardrail or errors at execution, the
  error is fed back once (max `max_repair_attempts`). Then fail with the error.
- **N-5** Questions the data cannot answer (forecasts, entities not in the
  ledger) return `answerable=false` with a reason and **no SQL is executed**.
- **N-6** The answer shown to the user is the query result itself. The model
  does not paraphrase numbers, so it cannot misreport them.
- **N-7** Empty/overlong questions are rejected before any LLM call.

## Non-goals

Multi-turn conversation, charts, write access, row-level security.
