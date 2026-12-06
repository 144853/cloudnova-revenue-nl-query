"""CLI. `python -m cloudnova` builds the store and answers the stakeholder questions."""
from __future__ import annotations

import argparse
import os
import sys

from . import agent, config, store

STAKEHOLDER_QUESTIONS = [
    "What was our total recognized revenue in USD for paid invoices in 2024?",
    "Which region has the highest average MRR per account?",
    "How much have we given back in refunds?",
    "What's the churn rate among Enterprise accounts vs Starter?",
    "List the top 5 accounts by revenue, and flag any with CSAT <= 2.",
    "How many invoices are stuck in pending/failed and what's the exposed $?",
]


def _table(columns: list[str], rows: list[tuple]) -> str:
    def fmt(v):
        if v is None:
            return "NULL"
        if isinstance(v, float):
            return f"{v:,.2f}"
        return str(v)
    cells = [[fmt(v) for v in row] for row in rows]
    widths = [max(len(c), *(len(r[i]) for r in cells)) if cells else len(c)
              for i, c in enumerate(columns)]
    line = lambda vals: "  ".join(v.ljust(w) for v, w in zip(vals, widths))
    return "\n".join([line(columns), line(["-" * w for w in widths]), *map(line, cells)])


def cmd_build(cfg) -> None:
    s = store.build(cfg)
    print(f"Built {s['database']}")
    print(f"  {s['raw_rows']:,} raw rows -> {s['invoices']:,} invoices, {s['accounts']:,} accounts")
    print(f"  FX direction: {cfg['fx_direction']}  (see specs/01, decision D-2)\n")
    print("Data-quality report")
    for r in s["dq"]:
        print(f"  {r['rule_id']:<7}{r['rows_affected']:>6,}  {r['description']}")


def print_answer(a: agent.Answer) -> None:
    print(f"\nQ: {a.question}")
    if not a.answerable:
        print(f"  Not answerable from this ledger: {a.explanation}")
        return
    print("\n  SQL:")
    print("\n".join("    " + line for line in a.sql.splitlines()))
    if a.error:
        print(f"\n  FAILED after {a.attempts} attempt(s): {a.error}")
        return
    print("\n  Result:")
    print("\n".join("    " + line for line in _table(a.columns, a.rows).splitlines()))
    if a.truncated:
        print(f"    ... result cut off at {len(a.rows)} rows; the query returns more.")
    print(f"\n  Why: {a.explanation}")
    for item in a.assumptions:
        print(f"  Assumption: {item}")
    print(f"  [{a.attempts} attempt(s), {a.latency_s}s, {a.input_tokens} in / {a.output_tokens} out tokens]")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m cloudnova", description=__doc__)
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("build", help="clean the raw ledger and build the DuckDB store")
    p_ask = sub.add_parser("ask", help="ask one question in plain English")
    p_ask.add_argument("question")
    sub.add_parser("demo", help="build, then answer the six stakeholder questions (default)")
    args = parser.parse_args(argv)
    cfg = config.load()

    try:
        if args.command == "build":
            cmd_build(cfg)
        elif args.command == "ask":
            print_answer(agent.ask(args.question, cfg))
        else:
            cmd_build(cfg)
            if not os.environ.get("ANTHROPIC_API_KEY") and not os.environ.get("ANTHROPIC_AUTH_TOKEN"):
                print("\nNo ANTHROPIC_API_KEY set: skipping the natural-language demo.\n"
                      "Copy .env.example to .env and add a key, or run `python -m evals.run` "
                      "for the deterministic checks.")
                return 0
            for q in STAKEHOLDER_QUESTIONS:
                print_answer(agent.ask(q, cfg))
    except (agent.AgentError, FileNotFoundError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
