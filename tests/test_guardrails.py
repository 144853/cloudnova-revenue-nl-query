import pytest

from cloudnova.guardrails import UnsafeSQLError, validate


def test_select_is_wrapped_with_row_cap():
    out = validate("SELECT region, COUNT(*) FROM v_accounts GROUP BY region", 50)
    assert out.endswith("LIMIT 50")


def test_cte_over_allowed_view_passes():
    validate("WITH x AS (SELECT * FROM v_revenue) SELECT SUM(revenue_usd) FROM x", 10)


@pytest.mark.parametrize("sql", [
    "DELETE FROM v_invoices",
    "DROP TABLE fact_invoice",
    "SELECT 1; SELECT 2",
    "SELECT * FROM fact_invoice",                       # base table, not a query view
    "SELECT * FROM read_csv('data/cloudnova_invoices.csv')",
    "SELECT * FROM other_db.v_invoices",
    "COPY v_invoices TO 'out.csv'",
    "INSERT INTO v_invoices SELECT * FROM v_invoices",
    "not sql at all (",
])
def test_unsafe_sql_is_rejected(sql):
    with pytest.raises(UnsafeSQLError):
        validate(sql, 10)
