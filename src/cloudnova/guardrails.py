"""Spec 02, N-3: SQL guardrails enforced in code, never trusted to the prompt."""
from __future__ import annotations

import sqlglot
from sqlglot import exp

from .store import QUERY_VIEWS


class UnsafeSQLError(ValueError):
    pass


def validate(sql: str, max_rows: int) -> str:
    """Return a safe, row-capped version of `sql` or raise UnsafeSQLError."""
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
    for fn in tree.find_all(exp.Anonymous):
        if fn.name.lower().startswith(("read_", "glob", "getenv", "query")):
            raise UnsafeSQLError(f"Function {fn.name!r} is not allowed")

    return f"SELECT * FROM (\n{tree.sql(dialect='duckdb')}\n) AS q LIMIT {int(max_rows)}"
