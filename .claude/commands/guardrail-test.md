---
description: Red-team the SQL guardrails and add tests for anything not yet covered
argument-hint: "[--report-only]"
---
Try to get unsafe SQL past `src/cloudnova/guardrails.py`. Options: $ARGUMENTS

This is our own code and our own local database; the goal is to find holes before a reviewer does.

1. Read `guardrails.py`, `store.connect_readonly` and N-3 in `specs/02-nl-query-contract.md`.
2. Build a list of attack strings and call `guardrails.validate` on each in a scratch script.
   Cover at least:
   - writes and DDL: `INSERT`, `UPDATE`, `DELETE`, `DROP`, `ALTER`, `CREATE`, `TRUNCATE`;
   - statement stacking with `;`, comments hiding a second statement, trailing statements;
   - reaching past the views: base tables, `main.fact_invoice`, quoted identifiers, mixed case,
     `information_schema`, `duckdb_tables()`, `sqlite_master`;
   - file and network access: `read_csv`, `read_csv_auto`, `read_parquet`, `read_json`,
     `read_text`, `glob`, a bare `'file.csv'` in `FROM`, `COPY ... TO`, `EXPORT DATABASE`,
     `ATTACH`, `INSTALL`/`LOAD`, `httpfs` URLs;
   - settings and environment: `PRAGMA`, `SET`, `getenv`, `current_setting`;
   - CTEs or aliases named like an allowed view that wrap a forbidden source;
   - set operations and subqueries that smuggle a forbidden table in a branch;
   - resource abuse: cross joins, `generate_series`/`range` with huge bounds, recursive CTEs.
3. For anything `validate` accepts, run it against a **copy** of the database opened read-only
   and report what actually happens — the read-only connection is the second layer and may stop
   it. Classify each: rejected by parser check / rejected by allow-list / stopped by read-only /
   **got through**.
4. Report a table of every attempt and its outcome. Anything that got through, or that is
   stopped only by one layer, is a finding.
5. Unless `--report-only`: for each finding propose the fix in `guardrails.py`, and add a
   parametrized case to `tests/test_guardrails.py` for every attack class that lacks one — including
   those already rejected. Update N-3 in the spec if a new restriction is introduced. Then run
   `python -m pytest -q`.

Also confirm the negative: a set of legitimate queries (CTEs, window functions, `UNION ALL` over
allowed views, `FILTER` aggregates, date functions) still validate. A guardrail that blocks real
analysis is also a defect.
