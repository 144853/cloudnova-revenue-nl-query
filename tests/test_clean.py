import pandas as pd
import pytest

from cloudnova import clean, config

CFG = config.load()

BASE = {
    "invoice_id": "INV-1", "account_id": "ACC-1", "account_name": "Acme", "contact_email": "a_at_b.com",
    "region": "NA", "industry": "", "plan": "Tier 2", "billing_cycle": "yearly", "seats": "10",
    "currency": "EUR", "amount": "10,692.00 EUR", "discount_pct": "0", "status": "Complete",
    "payment_method": "Wire Transfer", "signup_date": "Jan 5 2024", "invoice_date": "05-01-2024",
    "churned": "Y", "csat_score": "", "support_tickets": "0",
}


def run(*overrides):
    rows = [{**BASE, **o} for o in overrides] or [BASE]
    return clean.clean(pd.DataFrame(rows, columns=clean.RAW_COLUMNS), CFG)[0]


def test_normalization_and_derivations():
    r = run().iloc[0]
    assert (r.plan, r.billing_cycle, r.status, r.payment_method) == ("Pro", "annual", "paid", "wire")
    assert r.contact_email == "a@b.com" and pd.isna(r.industry) and pd.isna(r.csat_score)
    assert r.churned and r.is_recognized_revenue
    assert r.amount_local == 10692.0
    assert r.mrr_usd == 990.0                    # 99 x 10 seats, not amount / 12
    assert r.expected_amount_usd == 9900.0       # annual bills 10 months


def test_ambiguous_dash_date_is_day_first_and_flagged():
    r = run().iloc[0]
    assert str(r.invoice_date) == "2024-01-05" and r.date_ambiguous
    r = run({"invoice_date": "01/05/2024"}).iloc[0]   # slash => US order, not ambiguous
    assert str(r.invoice_date) == "2024-01-05"


def test_near_duplicate_resolved_by_lifecycle_precedence():
    out = run({"status": "paid"}, {"status": "void"}, {"status": "PAID"})
    assert len(out) == 1 and out.iloc[0].status == "void" and out.iloc[0].dedup_conflict


def test_full_duplicates_collapse_without_conflict_flag():
    out = run({}, {})
    assert len(out) == 1 and not out.iloc[0].dedup_conflict


@pytest.mark.parametrize("bad", [
    {"plan": "Platinum"}, {"status": "maybe"}, {"invoice_date": "2024-13-45"},
    {"amount": "$100.00", "currency": "EUR"}, {"churned": "perhaps"}, {"seats": "ten"},
])
def test_contract_violations_fail_loudly(bad):
    with pytest.raises(clean.DataContractError):
        run(bad)
