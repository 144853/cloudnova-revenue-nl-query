"""Cleaned frame -> DuckDB: fact_invoice, dim_account (R-14), dq_report, query views."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

from . import clean as cleaning

QUERY_VIEWS = ("v_invoices", "v_accounts", "v_revenue")

_DDL = """
CREATE OR REPLACE TABLE fact_invoice AS
SELECT
    invoice_id, account_id, account_name, contact_email, region, industry, plan, billing_cycle,
    CAST(seats AS INTEGER) AS seats, currency, amount_local, amount_usd, discount_pct, status,
    is_recognized_revenue, payment_method,
    CAST(signup_date AS DATE) AS signup_date, CAST(invoice_date AS DATE) AS invoice_date,
    invoice_date_ambiguous, signup_date_ambiguous, churned, CAST(csat_score AS INTEGER) AS csat_score,
    CAST(support_tickets AS INTEGER) AS support_tickets,
    mrr_usd, expected_amount_usd, amount_reconciles, dedup_conflict
FROM invoices_df;

-- R-14: one row per account_id, attributes from the latest invoice.
CREATE OR REPLACE TABLE dim_account AS
WITH ranked AS (
    SELECT *, ROW_NUMBER() OVER (
        PARTITION BY account_id ORDER BY invoice_date DESC, invoice_id DESC) AS rn
    FROM fact_invoice
), agg AS (
    SELECT account_id,
           COUNT(*) AS invoice_count,
           COALESCE(SUM(amount_usd) FILTER (WHERE status IN ('paid','refunded')), 0) AS net_revenue_usd,
           COUNT(DISTINCT account_name) > 1 AS account_id_conflict,
           COUNT(DISTINCT churned) > 1 AS churned_conflict,
           COUNT(DISTINCT region) > 1 AS region_conflict,
           COUNT(DISTINCT plan) > 1 AS plan_conflict,
           COUNT(DISTINCT csat_score) > 1 AS csat_conflict,
           MIN(csat_score) AS min_csat_score
    FROM fact_invoice GROUP BY account_id
)
SELECT r.account_id, r.account_name, r.region, r.industry, r.plan, r.seats, r.churned,
       r.csat_score, r.signup_date, r.mrr_usd AS current_mrr_usd,
       a.invoice_count, ROUND(a.net_revenue_usd, 2) AS net_revenue_usd,
       r.status AS latest_invoice_status, a.min_csat_score,
       a.account_id_conflict, a.churned_conflict, a.region_conflict, a.plan_conflict, a.csat_conflict
FROM ranked r JOIN agg a USING (account_id)
WHERE r.rn = 1;

CREATE OR REPLACE TABLE dq_report AS SELECT * FROM dq_df;
-- R-14 / D-4 / D-6: make the account-level disagreements visible.
INSERT INTO dq_report
SELECT 'R-14', 'accounts whose invoices disagree on account_name', COUNT(*) FILTER (WHERE account_id_conflict) FROM dim_account
UNION ALL SELECT 'R-14', 'accounts whose invoices disagree on region', COUNT(*) FILTER (WHERE region_conflict) FROM dim_account
UNION ALL SELECT 'R-14', 'accounts whose invoices disagree on plan', COUNT(*) FILTER (WHERE plan_conflict) FROM dim_account
UNION ALL SELECT 'R-14', 'accounts whose invoices disagree on churned', COUNT(*) FILTER (WHERE churned_conflict) FROM dim_account
UNION ALL SELECT 'R-14', 'accounts whose invoices disagree on csat_score', COUNT(*) FILTER (WHERE csat_conflict) FROM dim_account
UNION ALL SELECT 'D-6', 'non-churned accounts whose latest invoice is not paid (still counted in avg MRR)',
       COUNT(*) FILTER (WHERE NOT churned AND latest_invoice_status <> 'paid') FROM dim_account
UNION ALL SELECT 'OUTPUT', 'accounts in dim_account', COUNT(*) FROM dim_account;

CREATE OR REPLACE VIEW v_invoices AS SELECT * FROM fact_invoice;
CREATE OR REPLACE VIEW v_accounts AS SELECT * FROM dim_account;
-- R-10: paid is revenue; refunded is negative and nets against it.
CREATE OR REPLACE VIEW v_revenue AS
SELECT *, amount_usd AS revenue_usd FROM fact_invoice WHERE status IN ('paid', 'refunded');
"""


def build(cfg: dict[str, Any]) -> dict[str, Any]:
    """Run the whole pipeline. Returns a small summary for the CLI."""
    raw = cleaning.read_raw(cfg["paths"]["raw_csv"])
    invoices_df, dq = cleaning.clean(raw, cfg)
    dq_df = pd.DataFrame(dq)

    db_path = Path(cfg["paths"]["database"])
    db_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = db_path.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    con = duckdb.connect(str(tmp))
    try:
        con.register("invoices_df", invoices_df)
        con.register("dq_df", dq_df)
        con.execute(_DDL)
        dupes = con.execute(
            "SELECT COUNT(*) - COUNT(DISTINCT invoice_id) FROM fact_invoice").fetchone()[0]
        if dupes:
            raise cleaning.DataContractError(f"fact_invoice grain violated: {dupes} duplicate ids")
        accounts = con.execute("SELECT COUNT(*) FROM dim_account").fetchone()[0]
        dq = [dict(zip(("rule_id", "description", "rows_affected"), row))
              for row in con.execute("SELECT * FROM dq_report").fetchall()]
    finally:
        con.close()
    tmp.replace(db_path)  # atomic swap: readers never see a half-built database
    return {"raw_rows": len(raw), "invoices": len(invoices_df), "accounts": accounts,
            "database": db_path, "dq": dq}


def connect_readonly(cfg: dict[str, Any]) -> duckdb.DuckDBPyConnection:
    path = Path(cfg["paths"]["database"])
    if not path.exists():
        raise FileNotFoundError(f"{path} not found - run `python -m cloudnova build` first")
    return duckdb.connect(str(path), read_only=True)
