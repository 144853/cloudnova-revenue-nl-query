import pytest

from cloudnova.guardrails import UnsafeSQLError, validate


def test_select_is_wrapped_with_row_cap():
    out = validate("SELECT region, COUNT(*) FROM v_accounts GROUP BY region", 50)
    assert out.endswith("LIMIT 51")   # one extra row so truncation is detectable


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
    "PRAGMA table_info('fact_invoice')",
    "ATTACH 'x.db' AS x",
    "SET threads = 1",
    "EXPLAIN SELECT 1",
    "INSTALL httpfs",
    "LOAD httpfs",
    "CALL pragma_version()",
    "EXPORT DATABASE 'x'",
    "TRUNCATE v_invoices",
    "UPDATE v_invoices SET status = 'paid'",
    "WITH v_invoices AS (SELECT * FROM fact_invoice) SELECT * FROM v_invoices",   # CTE shadowing
    "SELECT * FROM read_parquet('x')",
    "SELECT * FROM read_csv_auto('x')",
    "SELECT * FROM parquet_scan('x')",
    "SELECT * FROM glob('*')",
    "SELECT * FROM sqlite_scan('a', 'b')",
    "SELECT * FROM 'data/cloudnova_invoices.csv'",
    "SELECT * FROM duckdb_tables()",
    "SELECT * FROM information_schema.tables",
    "SELECT * FROM range(100000000000)",
    "SELECT current_setting('threads') FROM v_invoices",
    "SELECT getenv('HOME') FROM v_invoices",
    "SELECT 1 /* x */; DELETE FROM v_invoices",
])
def test_unsafe_sql_is_rejected(sql):
    with pytest.raises(UnsafeSQLError):
        validate(sql, 10)


@pytest.mark.parametrize("sql", [
    "SELECT region, SUM(amount_usd) FILTER (WHERE status = 'paid') FROM v_invoices GROUP BY 1",
    "SELECT * FROM v_invoices UNION ALL SELECT * FROM v_invoices",
    "WITH a AS (SELECT account_id, ROW_NUMBER() OVER (PARTITION BY region ORDER BY current_mrr_usd DESC) rn"
    " FROM v_accounts) SELECT * FROM a WHERE rn <= 3",
    "SELECT DATE_TRUNC('month', invoice_date), ROUND(SUM(revenue_usd), 2) FROM v_revenue GROUP BY 1",
    "SELECT COALESCE(industry, 'unknown'), COUNT(DISTINCT account_id) FROM v_invoices GROUP BY 1",
    "SELECT STRFTIME(invoice_date, '%Y-%m'), MEDIAN(amount_usd) FROM v_invoices GROUP BY 1",
])
def test_legitimate_analysis_is_not_blocked(sql):
    validate(sql, 10)
