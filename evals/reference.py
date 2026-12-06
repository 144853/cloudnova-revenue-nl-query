"""Independent reference implementation of the stakeholder metrics.

Deliberately shares NO code with src/cloudnova: plain csv + dicts, its own
normalization tables, read straight from the raw file. If this and the
pipeline agree, a bug would have to be made twice in two different styles.
Rule IDs refer to specs/01-cleaned-schema.md.
"""
from __future__ import annotations

import csv
import re
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path

RAW = Path(__file__).resolve().parents[1] / "data" / "cloudnova_invoices.csv"

PRICE = {"Starter": 49, "Pro": 99, "Enterprise": 299}
FX = {"USD": 1.0, "EUR": 1.08, "GBP": 1.27}
PRECEDENCE = ["refunded", "void", "paid", "failed", "pending"]


def _plan(v: str) -> str:
    v = v.strip().lower()
    if v in ("starter", "start", "tier 1"):
        return "Starter"
    if v in ("pro", "professional", "tier 2"):
        return "Pro"
    if v in ("enterprise", "ent", "tier 3"):
        return "Enterprise"
    raise ValueError(v)


def _status(v: str) -> str:
    v = v.strip().lower()
    for canonical, variants in {
        "paid": ("paid", "complete", "completed", "success"),
        "pending": ("pending", "in_review", "awaiting"),
        "failed": ("failed", "declined", "error"),
        "refunded": ("refunded", "refund", "charged_back"),
        "void": ("void", "cancelled", "canceled"),
    }.items():
        if v in variants:
            return canonical
    raise ValueError(v)


def _ambiguous(v: str) -> bool:
    m = re.fullmatch(r"(\d{2})-(\d{2})-\d{4}", v.strip())
    return bool(m) and int(m.group(1)) <= 12 and int(m.group(2)) <= 12


def _date(v: str) -> date:
    v = v.strip()
    if re.fullmatch(r"\d{4}[-/]\d{2}[-/]\d{2}", v):
        y, m, d = re.split(r"[-/]", v)
    elif re.fullmatch(r"\d{2}/\d{2}/\d{4}", v):
        m, d, y = v.split("/")
    elif re.fullmatch(r"\d{2}-\d{2}-\d{4}", v):
        d, m, y = v.split("-")
    else:
        return datetime.strptime(v, "%b %d %Y").date()
    return date(int(y), int(m), int(d))


def _amount(v: str) -> float:
    return float(re.sub(r"[^0-9.\-]", "", v))


def load(fx_direction: str = "multiply") -> list[dict]:
    """One dict per invoice_id after R-01/R-02."""
    best: dict[str, dict] = {}
    with RAW.open(newline="") as f:
        for row in csv.DictReader(f):
            status = _status(row["status"])
            cur = best.get(row["invoice_id"])
            if cur is not None and PRECEDENCE.index(cur["status"]) <= PRECEDENCE.index(status):
                continue
            plan = _plan(row["plan"])
            local = _amount(row["amount"])
            rate = FX[row["currency"].strip()]
            best[row["invoice_id"]] = {
                "invoice_id": row["invoice_id"],
                "account_id": row["account_id"].strip(),
                "account_name": row["account_name"].strip(),
                "region": row["region"].strip(),
                "plan": plan,
                "status": status,
                "currency": row["currency"].strip(),
                "annual": row["billing_cycle"].strip().lower() != "monthly",
                "amount_usd": local * rate if fx_direction == "multiply" else local / rate,
                "mrr": PRICE[plan] * int(row["seats"]) * (1 - float(row["discount_pct"]) / 100),
                "invoice_date": _date(row["invoice_date"]),
                "invoice_date_ambiguous": _ambiguous(row["invoice_date"]),
                "churned": row["churned"].strip().lower() in ("true", "yes", "1", "y"),
                "csat": int(row["csat_score"]) if row["csat_score"].strip() else None,
            }
    return list(best.values())


def _accounts(inv: list[dict]) -> dict[str, dict]:
    """R-14: latest invoice wins, tie-break on invoice_id."""
    latest: dict[str, dict] = {}
    net: dict[str, float] = defaultdict(float)
    flags: dict[str, list[bool]] = defaultdict(list)
    scores: dict[str, list[int]] = defaultdict(list)
    for r in inv:
        flags[r["account_id"]].append(r["churned"])
        if r["csat"] is not None:
            scores[r["account_id"]].append(r["csat"])
        cur = latest.get(r["account_id"])
        if cur is None or (r["invoice_date"], r["invoice_id"]) > (cur["invoice_date"], cur["invoice_id"]):
            latest[r["account_id"]] = r
        if r["status"] in ("paid", "refunded"):
            net[r["account_id"]] += r["amount_usd"]
    return {k: {**v, "net_revenue": net[k], "churned_any": any(flags[k]),
                "churned_all": all(flags[k]),
                "min_csat": min(scores[k]) if scores[k] else None} for k, v in latest.items()}


def metrics(fx_direction: str = "multiply") -> dict:
    inv = load(fx_direction)
    acc = _accounts(inv)

    by_region: dict[str, list[float]] = defaultdict(list)
    for a in acc.values():
        if not a["churned"]:
            by_region[a["region"]].append(a["mrr"])
    avg_mrr = {k: sum(v) / len(v) for k, v in by_region.items()}

    def churn(plan: str, key: str = "churned") -> float:
        rows = [a for a in acc.values() if a["plan"] == plan]
        return sum(a[key] for a in rows) / len(rows)

    # D-6 alternative: the latest invoice must also be paid for the account to count as active.
    paid_active: dict[str, list[float]] = defaultdict(list)
    for a in acc.values():
        if not a["churned"] and a["status"] == "paid":
            paid_active[a["region"]].append(a["mrr"])
    avg_mrr_paid = {k: sum(v) / len(v) for k, v in paid_active.items()}
    paid_2024 = [r for r in inv if r["status"] == "paid" and r["invoice_date"].year == 2024]

    top5 = sorted(acc.items(), key=lambda kv: -kv[1]["net_revenue"])[:5]
    stuck = [r for r in inv if r["status"] in ("pending", "failed")]
    non_usd = [r for r in inv if r["currency"] != "USD"]
    reconciling = [
        r for r in non_usd
        if abs(abs(r["amount_usd"]) - r["mrr"] * (10 if r["annual"] else 1))
        <= 0.01 * r["mrr"] * (10 if r["annual"] else 1)
    ]
    return {
        "invoice_count": len(inv),
        "account_count": len(acc),
        "revenue_paid_2024": sum(r["amount_usd"] for r in paid_2024),
        "revenue_paid_2024_invoice_date_ambiguous": sum(
            r["amount_usd"] for r in paid_2024 if r["invoice_date_ambiguous"]),
        "avg_mrr_by_region": avg_mrr,
        "top_region_by_avg_mrr": max(avg_mrr, key=avg_mrr.get),
        "refunds_given_back": -sum(r["amount_usd"] for r in inv if r["status"] == "refunded"),
        "churn_rate_enterprise": churn("Enterprise"),
        "churn_rate_starter": churn("Starter"),
        "top5_accounts": [(k, round(v["net_revenue"], 2), v["csat"]) for k, v in top5],
        "top5_low_csat": [k for k, v in top5 if v["csat"] is not None and v["csat"] <= 2],
        # passes on the latest score but scored <= 2 on an earlier invoice of the same id
        "top5_low_csat_earlier_only": [
            k for k, v in top5
            if not (v["csat"] is not None and v["csat"] <= 2)
            and v["min_csat"] is not None and v["min_csat"] <= 2],
        "sensitivity": {
            "avg_mrr_by_region_latest_invoice_paid": avg_mrr_paid,
            "churn_enterprise_any_invoice": churn("Enterprise", "churned_any"),
            "churn_starter_any_invoice": churn("Starter", "churned_any"),
            "churn_enterprise_every_invoice": churn("Enterprise", "churned_all"),
            "churn_starter_every_invoice": churn("Starter", "churned_all"),
        },
        "stuck_invoice_count": len(stuck),
        "stuck_exposed_usd": sum(r["amount_usd"] for r in stuck),
        "non_usd_reconcile_share": len(reconciling) / len(non_usd),
    }


if __name__ == "__main__":
    import json
    print(json.dumps(metrics(), indent=2, default=str))
