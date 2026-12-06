"""Spec 02, N-3: SQL guardrails enforced in code, never trusted to the prompt."""
from __future__ import annotations

import logging

import sqlglot
from sqlglot import exp

from .store import QUERY_VIEWS


logging.getLogger("sqlglot").setLevel(logging.ERROR)  # unparseable input is rejected, not logged


class UnsafeSQLError(ValueError):
    pass


# File/network readers, environment and settings access. Checked on every function call,
# whether sqlglot knows the function or not.
_BLOCKED_FUNCTION_PREFIXES = (
    "read_", "glob", "getenv", "query", "current_setting", "parquet_", "sqlite_", "duckdb_",
    "pragma_", "csv_", "json_scan", "iceberg_", "delta_", "postgres_", "mysql_",
)


def validate(sql: str, max_rows: int) -> str:
    """Return a safe, row-capped version of `sql` or raise UnsafeSQLError.

    The cap is max_rows + 1 so the caller can tell "exactly max_rows" from "cut off".
    """
    try:
        statements = [s for s in sqlglot.parse(sql, read="duckdb") if s is not None]
    except sqlglot.errors.SqlglotError as e:
        raise UnsafeSQLError(f"SQL does not parse: {e}") from e
    if len(statements) != 1:
        raise UnsafeSQLError(f"Exactly one statement is allowed, got {len(statements)}")
    tree = statements[0]
    if not isinstance(tree, (exp.Select, exp.Union)):
        raise UnsafeSQLError(f"Only SELECT is allowed, got {type(tree).__name__}")

    forbidden = (exp.Insert, exp.Update, exp.Delete, exp.Create, exp.Drop, exp.Alter,
                 exp.Command, exp.Copy, exp.Pragma, exp.Attach, exp.Detach, exp.Set)
    if any(isinstance(node, forbidden) for node in tree.walk()):
        raise UnsafeSQLError("Statement contains a non-read operation")

    cte_names = {cte.alias_or_name.lower() for cte in tree.find_all(exp.CTE)}
    for table in tree.find_all(exp.Table):
        name = table.name.lower()
        if not name:  # table function such as read_csv('...')
            raise UnsafeSQLError("Table functions are not allowed")
        if table.db or table.catalog or (name not in QUERY_VIEWS and name not in cte_names):
            raise UnsafeSQLError(
                f"Table {table.sql()!r} is not allowed; use only {', '.join(QUERY_VIEWS)}")
    for fn in tree.find_all(exp.Func):
        name = (fn.name if isinstance(fn, exp.Anonymous) else fn.sql_name()).lower()
        if name.startswith(_BLOCKED_FUNCTION_PREFIXES):
            raise UnsafeSQLError(f"Function {name!r} is not allowed")

    return f"SELECT * FROM (\n{tree.sql(dialect='duckdb')}\n) AS q LIMIT {int(max_rows) + 1}"
