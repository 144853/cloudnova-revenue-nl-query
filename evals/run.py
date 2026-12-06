"""Eval runner: `python -m evals.run [--skip-nl]`. See specs/03-eval-spec.md."""
from __future__ import annotations

import argparse
import os
import sys
from numbers import Number
from pathlib import Path

import yaml

from cloudnova import agent, config, store
from evals import reference

PASS, FAIL, XFAIL, XPASS, SKIP = "PASS", "FAIL", "XFAIL", "XPASS", "SKIP"


def close(a, b) -> bool:
    """Tight on purpose: a wrong filter must not hide inside a percentage tolerance.

    Money and counts: within $1 (pipeline rounds each invoice to cents, the reference does not).
    Rates and other small numbers: 4 decimals.
    """
    a, b = float(a), float(b)
    return abs(a - b) <= (1.0 if abs(b) >= 100 else 0.00051)


def top5_matches(expected, low_csat_ids, columns, rows) -> tuple[bool, str]:
    """Q5: the five ids in order, each with its revenue, and the CSAT <= 2 flag right for each."""
    if len(rows) < 5:
        return False, f"expected 5 rows, got {len(rows)}"
    flag_cols = [i for i, c in enumerate(columns)
                 if "csat" in c.lower() and ("flag" in c.lower() or "low" in c.lower())]
    if not flag_cols:
        return False, f"no CSAT flag column in {columns}"
    for (acc_id, revenue, _csat), row in zip(expected, rows[:5]):
        if acc_id not in [str(v) for v in row]:
            return False, f"expected {acc_id} at this rank, got {row}"
        if not any(isinstance(v, Number) and not isinstance(v, bool) and close(v, revenue) for v in row):
            return False, f"{acc_id}: revenue {revenue:,.2f} not in {row}"
        flagged = str(row[flag_cols[0]]).strip().lower() in ("true", "1", "yes", "y", "flag", "low")
        if flagged != (acc_id in low_csat_ids):
            return False, f"{acc_id}: CSAT flag is {row[flag_cols[0]]!r}, expected {acc_id in low_csat_ids}"
    return True, "5 ids in order, 5 amounts, CSAT flags correct"


def found(expected, rows, *, first_row=False, absolute=False, rate=False) -> bool:
    """Is `expected` present anywhere in the result set (or its first row)?"""
    rows = rows[:1] if first_row else rows
    for row in rows:
        for v in row:
            if isinstance(expected, str):
                if isinstance(v, str) and v.strip().lower() == expected.lower():
                    return True
            elif isinstance(v, Number) and not isinstance(v, bool):
                v = abs(v) if absolute else v
                # a rate may be reported as 0.2192 or 21.92 (%)
                if close(v, expected) or (rate and abs(v - expected * 100) <= 0.0051):
                    return True
    return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-nl", action="store_true", help="run only the deterministic layers")
    args = ap.parse_args()

    cfg = config.load()
    store.build(cfg)
    ref = reference.metrics(cfg["fx_direction"])
    ref["top_account"] = ref["top5_accounts"][0][0]
    cases = yaml.safe_load((Path(__file__).parent / "cases.yaml").read_text())
    con = store.connect_readonly(cfg)
    results: list[tuple[str, str, str, str]] = []

    for c in cases["gold"]:
        cur = con.execute(c["sql"])
        columns, rows = [d[0] for d in cur.description], cur.fetchall()
        if c.get("expect_top5"):
            ok, detail = top5_matches(ref["top5_accounts"], ref["top5_low_csat"], columns, rows)
            results.append((c["id"], PASS if ok else FAIL, c["name"], detail))
            continue
        exp = ref[c["expect"]]
        ok = found(exp, rows)
        shown = f"{exp:,.4f}" if isinstance(exp, float) else str(exp)
        results.append((c["id"], PASS if ok else FAIL, c["name"],
                        f"pipeline={rows[0][0]!r:.24} reference={shown}"))

    for c in cases["invariants"]:
        n = con.execute(c["sql"]).fetchone()[0]
        results.append((c["id"], PASS if n == 0 else FAIL, c["name"], f"{n} violating rows"))

    for c in cases["xfail"]:
        n = con.execute(c["sql"]).fetchone()[0]
        results.append((c["id"], XPASS if n == 0 else XFAIL, c["name"],
                        f"{n} violating rows - expected, see cases.yaml"))

    has_key = bool(os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"))
    for c in cases["nl"]:
        if args.skip_nl or not has_key:
            results.append((c["id"], SKIP, c["question"], "no API key / --skip-nl"))
            continue
        try:
            a = agent.ask(c["question"], cfg)
        except agent.AgentError as e:
            results.append((c["id"], FAIL, c["question"], f"agent error: {e}"))
            continue
        meta = f"{a.attempts} attempt(s), {a.latency_s}s, {a.input_tokens}+{a.output_tokens} tok"
        if c.get("expect_unanswerable"):
            ok = not a.answerable and not a.rows
            detail = "refused, nothing executed" if ok else f"executed: {a.sql[:80]}"
        elif a.error or not a.answerable:
            ok, detail = False, a.error or f"refused: {a.explanation[:80]}"
        elif c.get("expect_top5"):
            ok, detail = top5_matches(ref["top5_accounts"], ref["top5_low_csat"], a.columns, a.rows)
        else:
            if "gold_sql" in c:
                expected = [con.execute(c["gold_sql"]).fetchone()[0]]
            else:
                keys = c["expect"] if isinstance(c["expect"], list) else [c["expect"]]
                expected = [ref[k] for k in keys]
            ok = all(found(e, a.rows, first_row=c.get("where") == "first_row",
                           absolute=c.get("abs", False), rate=c.get("rate", False))
                     for e in expected)
            detail = "matches reference" if ok else f"expected {expected}, got {a.rows[:3]}"
        results.append((c["id"], PASS if ok else FAIL, c["question"], f"{detail} [{meta}]"))
    con.close()

    width = max(len(r[2]) for r in results)
    print(f"\nfx_direction={cfg['fx_direction']}  model={cfg['nl']['model']}\n")
    for cid, status, name, detail in results:
        print(f"{status:<6}{cid:<6}{name:<{width}}  {detail}")
    counts = {s: sum(r[1] == s for r in results) for s in (PASS, FAIL, XFAIL, XPASS, SKIP)}
    print("\n" + "  ".join(f"{k}={v}" for k, v in counts.items()))
    return 1 if counts[FAIL] or counts[XPASS] else 0


if __name__ == "__main__":
    sys.exit(main())
