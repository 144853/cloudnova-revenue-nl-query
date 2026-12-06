"""Raw ledger -> cleaned invoice frame. Implements specs/01-cleaned-schema.md.

Every transformation cites its rule ID. Anything that matches no rule raises
DataContractError (R-15) rather than becoming a silent NULL.
"""
from __future__ import annotations

import re
from typing import Any

import pandas as pd

RAW_COLUMNS = [
    "invoice_id", "account_id", "account_name", "contact_email", "region", "industry",
    "plan", "billing_cycle", "seats", "currency", "amount", "discount_pct", "status",
    "payment_method", "signup_date", "invoice_date", "churned", "csat_score", "support_tickets",
]

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[a-z]+$")

# R-08: (shape regex, strptime format, can-be-ambiguous)
_DATE_SHAPES = [
    (re.compile(r"^\d{4}-\d{2}-\d{2}$"), "%Y-%m-%d", False),
    (re.compile(r"^\d{4}/\d{2}/\d{2}$"), "%Y/%m/%d", False),
    (re.compile(r"^\d{2}/\d{2}/\d{4}$"), "%m/%d/%Y", False),   # slash => US order (D-1)
    (re.compile(r"^\d{2}-\d{2}-\d{4}$"), "%d-%m-%Y", True),    # dash  => day first (D-1)
    (re.compile(r"^[A-Za-z]{3} \d{1,2} \d{4}$"), "%b %d %Y", False),
]


class DataContractError(ValueError):
    """The raw data violated the contract in specs/01 (R-15)."""


def read_raw(path) -> pd.DataFrame:
    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    missing = [c for c in RAW_COLUMNS if c not in df.columns]
    if missing:
        raise DataContractError(f"Raw file is missing columns: {missing}")
    return df[RAW_COLUMNS]


def _map_strict(s: pd.Series, mapping: dict[str, str], column: str) -> pd.Series:
    key = s.str.strip().str.lower()
    out = key.map(mapping)
    bad = sorted(s[out.isna()].unique())
    if bad:
        raise DataContractError(f"{column}: unmapped values {bad[:10]}")
    return out


def _parse_dates(s: pd.Series, column: str) -> tuple[pd.Series, pd.Series]:
    """R-08. Returns (dates, ambiguous flag). Format chosen by shape, per value."""
    s = s.str.strip()
    dates = pd.Series(pd.NaT, index=s.index, dtype="datetime64[ns]")
    ambiguous = pd.Series(False, index=s.index)
    matched = pd.Series(False, index=s.index)
    for shape, fmt, may_be_ambiguous in _DATE_SHAPES:
        m = s.str.match(shape) & ~matched
        if not m.any():
            continue
        dates[m] = pd.to_datetime(s[m], format=fmt, errors="coerce")
        if may_be_ambiguous:
            ambiguous[m] = s[m].str[:2].astype(int).le(12) & s[m].str[3:5].astype(int).le(12)
        matched |= m
    bad = sorted(s[dates.isna()].unique())
    if bad:
        raise DataContractError(f"{column}: unparseable dates {bad[:10]}")
    return dates.dt.date, ambiguous


def _parse_amount(amount: pd.Series, currency: pd.Series, markers: dict[str, str]) -> pd.Series:
    """R-06."""
    pattern = "(" + "|".join(re.escape(m) for m in markers) + ")"
    marker = amount.str.extract(pattern)[0].map(markers)
    clash = marker.notna() & (marker != currency)
    if clash.any():
        raise DataContractError(
            f"amount: currency marker disagrees with currency column on {int(clash.sum())} rows"
        )
    cleaned = amount.str.replace(r"[^0-9.\-]", "", regex=True)
    out = pd.to_numeric(cleaned, errors="coerce")
    if out.isna().any():
        raise DataContractError(f"amount: unparseable {sorted(amount[out.isna()].unique())[:10]}")
    return out


def _to_int(s: pd.Series, column: str, nullable: bool = False) -> pd.Series:
    blank = s.str.strip() == ""
    out = pd.to_numeric(s.where(~blank), errors="coerce")
    if (out.isna() & ~blank).any() or (blank.any() and not nullable):
        raise DataContractError(f"{column}: non-integer or missing values")
    return out.astype("Int64")


def clean(raw: pd.DataFrame, cfg: dict[str, Any]) -> tuple[pd.DataFrame, list[dict]]:
    """Returns (cleaned invoices at invoice_id grain, dq report rows)."""
    dq: list[dict] = []

    def note(rule: str, description: str, rows: int) -> None:
        dq.append({"rule_id": rule, "description": description, "rows_affected": int(rows)})

    note("INPUT", "raw rows read", len(raw))

    # R-01 full duplicates
    df = raw.drop_duplicates(keep="first").copy()
    note("R-01", "full-duplicate rows removed", len(raw) - len(df))
    df["_row"] = range(len(df))

    # R-03 / R-04 / R-05 categories
    df["plan"] = _map_strict(df["plan"], cfg["plan_map"], "plan")
    df["billing_cycle"] = _map_strict(df["billing_cycle"], cfg["billing_cycle_map"], "billing_cycle")
    df["status"] = _map_strict(df["status"], cfg["status_map"], "status")

    pm = df["payment_method"].str.strip().str.lower()
    df["payment_method"] = pm.map(cfg["payment_method_map"])
    bad_pm = sorted(pm[df["payment_method"].isna() & (pm != "")].unique())
    if bad_pm:
        raise DataContractError(f"payment_method: unmapped values {bad_pm}")
    note("NULL", "payment_method blank -> NULL", (pm == "").sum())

    # R-11 booleans
    ch = df["churned"].str.strip().str.lower()
    true, false = set(cfg["boolean_true"]), set(cfg["boolean_false"])
    if not ch.isin(true | false).all():
        raise DataContractError(f"churned: unmapped {sorted(ch[~ch.isin(true | false)].unique())}")
    df["churned"] = ch.isin(true)

    # simple fields
    for col in ("account_name", "region", "currency", "invoice_id", "account_id"):
        df[col] = df[col].str.strip()
    if not df["region"].isin(cfg["regions"]).all():
        raise DataContractError("region: value outside NA/EMEA/APAC/LATAM")
    if not df["currency"].isin(cfg["fx_to_usd"]).all():
        raise DataContractError("currency: no FX rate configured for some rows")
    df["industry"] = df["industry"].str.strip().replace("", None)
    note("NULL", "industry blank -> NULL", df["industry"].isna().sum())

    df["seats"] = _to_int(df["seats"], "seats")
    df["support_tickets"] = _to_int(df["support_tickets"], "support_tickets")
    if (df["support_tickets"] < 0).any():
        raise DataContractError("support_tickets: must be >= 0")
    df["csat_score"] = _to_int(df["csat_score"], "csat_score", nullable=True)
    note("NULL", "csat_score blank -> NULL", df["csat_score"].isna().sum())
    if (df["seats"] <= 0).any() or (~df["csat_score"].dropna().between(1, 5)).any():
        raise DataContractError("seats must be > 0 and csat_score within 1-5")
    df["discount_pct"] = pd.to_numeric(df["discount_pct"], errors="coerce")
    if df["discount_pct"].isna().any() or not df["discount_pct"].between(0, 100).all():
        raise DataContractError("discount_pct: must be numeric within 0-100")

    # R-09 email
    email = df["contact_email"].str.strip().str.lower()
    repaired = email.str.contains("_at_", regex=False)
    email = email.str.replace("_at_", "@", regex=False)
    blank = email == ""
    invalid = ~blank & ~email.str.match(_EMAIL_RE)
    df["contact_email"] = email.where(~blank & ~invalid, None)
    note("R-09", "emails repaired (_at_ -> @)", repaired.sum())
    note("R-09", "emails blank -> NULL", blank.sum())
    note("R-09", "emails still invalid -> NULL", invalid.sum())

    # R-08 dates
    df["signup_date"], df["signup_date_ambiguous"] = _parse_dates(df["signup_date"], "signup_date")
    df["invoice_date"], df["invoice_date_ambiguous"] = _parse_dates(df["invoice_date"], "invoice_date")

    # R-06 amount
    df["amount_local"] = _parse_amount(df["amount"], df["currency"], cfg["amount_currency_markers"])
    refund_positive = (df["status"] == "refunded") & (df["amount_local"] > 0)
    df.loc[refund_positive, "amount_local"] *= -1
    note("R-06", "refunded rows with positive amount, sign forced negative", refund_positive.sum())

    # R-02 near-duplicates: lifecycle precedence, then file order
    rank = {s: i for i, s in enumerate(cfg["status_precedence"])}
    df["_rank"] = df["status"].map(rank)
    conflict = df.groupby("invoice_id")["status"].transform("nunique") > 1
    before = len(df)
    near_dup_ids = int((df.groupby("invoice_id").size() > 1).sum())
    df = (
        df.assign(dedup_conflict=conflict)
        .sort_values(["invoice_id", "_rank", "_row"])
        .drop_duplicates("invoice_id", keep="first")
        .sort_values("_row")
    )
    note("R-02", "invoice_ids with near-duplicate rows", near_dup_ids)
    note("R-02", "near-duplicate rows removed", before - len(df))
    note("R-02", "invoices where source systems disagreed on status", df["dedup_conflict"].sum())

    # R-07 FX
    rate = df["currency"].map(cfg["fx_to_usd"]).astype(float)
    df["amount_usd"] = (
        df["amount_local"] * rate if cfg["fx_direction"] == "multiply" else df["amount_local"] / rate
    ).round(2)

    # R-10 / R-12 / R-13
    df["is_recognized_revenue"] = df["status"] == "paid"
    df["mrr_usd"] = (
        df["plan"].map(cfg["list_price_usd"]).astype(float)
        * df["seats"].astype(float)
        * (1 - df["discount_pct"] / 100)
    ).round(2)
    months = df["billing_cycle"].map({"annual": cfg["annual_months_billed"], "monthly": 1})
    df["expected_amount_usd"] = (df["mrr_usd"] * months).round(2)
    df["amount_reconciles"] = (
        (df["amount_usd"].abs() - df["expected_amount_usd"]).abs()
        <= cfg["reconcile_tolerance"] * df["expected_amount_usd"]
    )

    note("R-08", "invoices with an ambiguous invoice_date (day/month may be swapped; year certain)",
         df["invoice_date_ambiguous"].sum())
    note("R-08", "invoices with an ambiguous signup_date", df["signup_date_ambiguous"].sum())
    note("R-06", "non-refunded invoices with a negative amount (left as-is)",
         ((df["status"] != "refunded") & (df["amount_local"] < 0)).sum())
    note("R-13", "invoices whose USD amount does not reconcile to list price (1%)",
         (~df["amount_reconciles"]).sum())
    note("R-13", "... of which non-USD (see D-2)",
         (~df["amount_reconciles"] & (df["currency"] != "USD")).sum())
    note("CHECK", "invoices dated before the account signup date",
         (df["invoice_date"] < df["signup_date"]).sum())
    note("OUTPUT", "invoices in fact_invoice", len(df))

    columns = [
        "invoice_id", "account_id", "account_name", "contact_email", "region", "industry", "plan",
        "billing_cycle", "seats", "currency", "amount_local", "amount_usd", "discount_pct", "status",
        "is_recognized_revenue", "payment_method", "signup_date", "invoice_date",
        "invoice_date_ambiguous", "signup_date_ambiguous",
        "churned", "csat_score", "support_tickets", "mrr_usd", "expected_amount_usd",
        "amount_reconciles", "dedup_conflict",
    ]
    return df[columns].reset_index(drop=True), dq
