"""The Q5 matcher must tell the latest-CSAT flag from a secondary "low earlier" flag."""
from evals.run import top5_matches

EXPECTED = [("A", 500.0, 4), ("B", 400.0, None), ("C", 300.0, 3), ("D", 200.0, 5), ("E", 100.0, 4)]
COLS = ["account_id", "net_revenue_usd", "low_csat_flag", "low_csat_on_earlier_invoice"]


def rows(main, earlier):
    return [(a, r, a in main, a in earlier) for a, r, _ in EXPECTED]


def test_secondary_flag_is_not_mistaken_for_the_main_flag():
    assert top5_matches(EXPECTED, [], ["C"], COLS, rows([], ["C"]))[0]
    # column order must not matter
    swapped = [(a, r, e, m) for a, r, m, e in rows([], ["C"])]
    assert top5_matches(EXPECTED, [], ["C"], [COLS[0], COLS[1], COLS[3], COLS[2]], swapped)[0]


def test_wrong_flags_orders_and_amounts_fail():
    assert not top5_matches(EXPECTED, [], ["C"], COLS, rows(["C"], []))[0]       # main flag wrong
    assert not top5_matches(EXPECTED, [], ["C"], COLS, rows([], []))[0]          # earlier flag wrong
    assert not top5_matches(EXPECTED, ["B"], [], COLS, rows([], []))[0]          # missed a low score
    assert not top5_matches(EXPECTED, [], [], COLS, list(reversed(rows([], []))))[0]   # wrong order
    off = [(a, r + 5, m, e) for a, r, m, e in rows([], [])]
    assert not top5_matches(EXPECTED, [], [], COLS, off)[0]                      # amount off by $5
    assert not top5_matches(EXPECTED, [], [], COLS[:2], [r[:2] for r in rows([], [])])[0]  # no flag
