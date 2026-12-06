"""Full build under the alternative FX direction (D-2), on a temp database."""
from cloudnova import config, store
from evals import reference


def test_divide_build_matches_reference_and_reconciles(tmp_path):
    cfg = {**config.load(), "fx_direction": "divide"}
    cfg["paths"] = {**cfg["paths"], "database": tmp_path / "divide.duckdb"}
    store.build(cfg)
    con = store.connect_readonly(cfg)
    revenue_2024, not_reconciled = con.execute(
        "SELECT SUM(amount_usd) FILTER (WHERE status = 'paid' AND YEAR(invoice_date) = 2024),"
        "       COUNT(*) FILTER (WHERE NOT amount_reconciles) FROM fact_invoice").fetchone()
    con.close()
    ref = reference.metrics("divide")
    assert abs(revenue_2024 - ref["revenue_paid_2024"]) < 1.0
    assert abs(revenue_2024 - 29_595_624) < 1.0          # the figure quoted in the README
    assert not_reconciled == 0                            # X-1 goes green under divide
    assert ref["non_usd_reconcile_share"] == 1.0
