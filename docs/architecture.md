# Architecture

What is actually built — every box is a file in this repo.

```mermaid
flowchart TD
    subgraph SPEC["Specs & rules (written first)"]
        S1["specs/01-cleaned-schema.md<br/>rules R-01..R-15, decisions D-1..D-6"]
        S2["specs/02-nl-query-contract.md"]
        CFG["config/rules.yaml<br/>prices, FX, category maps, precedence"]
    end

    RAW[("data/cloudnova_invoices.csv<br/>5,125 dirty rows")]

    subgraph PIPE["Pipeline — python -m cloudnova build"]
        CLEAN["clean.py (pandas)<br/>dedup, normalize, parse dates/amounts,<br/>FX to USD, MRR, reconciliation<br/>fails loud on unmapped values"]
        STORE["store.py<br/>atomic build of DuckDB file"]
    end

    subgraph DB["build/cloudnova.duckdb"]
        FACT["fact_invoice<br/>5,000 rows, 1 per invoice_id"]
        DIM["dim_account<br/>3,815 rows, latest invoice wins"]
        DQ["dq_report"]
        VIEWS["views: v_invoices, v_accounts, v_revenue<br/>the only objects the NL layer may touch"]
    end

    subgraph NL["NL query — python -m cloudnova ask '...'"]
        Q["question"]
        PROMPT["prompt.py<br/>schema + business rules + caveats<br/>(no row data)"]
        LLM["Claude API<br/>structured output: answerable, sql,<br/>explanation, assumptions"]
        GUARD["guardrails.py (sqlglot)<br/>single SELECT, allow-listed views, row cap"]
        EXEC["read-only DuckDB connection"]
        ANS["answer = SQL shown + result rows<br/>+ assumptions"]
    end

    subgraph EVAL["Evals — python -m evals.run"]
        REF["evals/reference.py<br/>independent plain-Python implementation"]
        RUN["evals/run.py<br/>gold SQL, invariants, xfail, NL cases"]
    end

    S1 --> CLEAN
    CFG --> CLEAN
    CFG --> PROMPT
    S2 --> GUARD
    RAW --> CLEAN --> STORE --> FACT --> DIM
    STORE --> DQ
    FACT --> VIEWS
    DIM --> VIEWS

    Q --> LLM
    PROMPT --> LLM
    LLM --> GUARD
    GUARD -- "unsafe or SQL error: fed back once" --> LLM
    GUARD --> EXEC
    VIEWS --> EXEC --> ANS

    RAW --> REF --> RUN
    VIEWS --> RUN
    ANS --> RUN
```

## Why this shape

- **The LLM writes SQL; it never computes or restates numbers.** Aggregation over 5k rows is the
  database's job. The number a stakeholder reads comes straight from DuckDB, next to the query
  that produced it.
- **Business logic is applied once, in the pipeline**, and materialized as columns
  (`amount_usd`, `mrr_usd`, `status`, `is_recognized_revenue`). The model only has to pick the
  right column and filter — a much smaller surface to get wrong than re-deriving MRR per question.
- **Views are the security boundary.** The model is told about three views; the guardrail rejects
  anything else; the connection is read-only. Three independent layers, none of them a prompt.
