"""Natural-language question -> SQL -> result. Implements specs/02-nl-query-contract.md."""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from typing import Any

import anthropic
import duckdb
from pydantic import BaseModel, Field

from . import config, guardrails, store
from .prompt import system_prompt


class QueryPlan(BaseModel):
    """N-2: the model's schema-constrained output."""
    answerable: bool = Field(description="False if the ledger cannot answer the question")
    sql: str = Field(description="One DuckDB SELECT over the allowed views; empty if not answerable")
    explanation: str
    assumptions: list[str]


@dataclass
class Answer:
    question: str
    answerable: bool
    sql: str = ""
    columns: list[str] = field(default_factory=list)
    rows: list[tuple] = field(default_factory=list)
    explanation: str = ""
    assumptions: list[str] = field(default_factory=list)
    attempts: int = 0
    truncated: bool = False
    error: str | None = None
    latency_s: float = 0.0
    input_tokens: int = 0
    output_tokens: int = 0


class AgentError(RuntimeError):
    pass


def _plan(client: anthropic.Anthropic, cfg: dict[str, Any], messages: list[dict]) -> tuple[QueryPlan, Any]:
    nl = cfg["nl"]
    try:
        response = client.messages.parse(
            model=nl["model"],
            max_tokens=nl["max_tokens"],
            system=[{"type": "text", "text": system_prompt(cfg),
                     "cache_control": {"type": "ephemeral"}}],
            output_config={"effort": nl["effort"]},
            messages=messages,
            output_format=QueryPlan,
        )
    except anthropic.AuthenticationError as e:
        raise AgentError("Anthropic credentials were rejected - check ANTHROPIC_API_KEY") from e
    except anthropic.RateLimitError as e:
        raise AgentError("Rate limited by the Anthropic API - retry shortly") from e
    except anthropic.APIStatusError as e:
        raise AgentError(f"Anthropic API error {e.status_code}: {e.message}") from e
    except anthropic.APIConnectionError as e:
        raise AgentError("Could not reach the Anthropic API") from e

    if response.stop_reason == "refusal":
        raise AgentError("The model declined to answer this question")
    if response.stop_reason == "max_tokens" or response.parsed_output is None:
        raise AgentError(f"No usable plan from the model (stop_reason={response.stop_reason})")
    return response.parsed_output, response


def ask(question: str, cfg: dict[str, Any] | None = None,
        client: anthropic.Anthropic | None = None) -> Answer:
    cfg = cfg or config.load()
    nl = cfg["nl"]

    question = (question or "").strip()                      # N-7
    if not question:
        raise AgentError("Question is empty")
    if len(question) > nl["max_question_chars"]:
        raise AgentError(f"Question is longer than {nl['max_question_chars']} characters")

    client = client or anthropic.Anthropic()
    answer = Answer(question=question, answerable=True)
    messages: list[dict] = [{"role": "user", "content": question}]
    started = time.perf_counter()

    for attempt in range(1, nl["max_repair_attempts"] + 2):
        plan, response = _plan(client, cfg, messages)
        answer.attempts = attempt
        answer.input_tokens += (response.usage.input_tokens + (response.usage.cache_read_input_tokens or 0)
                                + (getattr(response.usage, "cache_creation_input_tokens", 0) or 0))
        answer.output_tokens += response.usage.output_tokens
        answer.explanation, answer.assumptions = plan.explanation, plan.assumptions

        if not plan.answerable or not plan.sql.strip():      # N-5: nothing is executed
            answer.answerable, answer.sql = False, ""
            break

        answer.sql = plan.sql.strip()
        try:
            safe_sql = guardrails.validate(answer.sql, nl["max_rows"])       # N-3
            con = store.connect_readonly(cfg)
            try:
                timed_out = threading.Event()

                def _interrupt() -> None:
                    timed_out.set()
                    con.interrupt()

                timer = threading.Timer(nl["query_timeout_s"], _interrupt)   # N-3.5
                timer.start()
                try:
                    cur = con.execute(safe_sql)
                    answer.columns = [d[0] for d in cur.description]
                    rows = cur.fetchall()
                except duckdb.Error as e:
                    if timed_out.is_set():
                        raise duckdb.Error(
                            f"query exceeded the {nl['query_timeout_s']}s timeout") from e
                    raise
                finally:
                    timer.cancel()
                answer.truncated = len(rows) > nl["max_rows"]                # N-3.4
                answer.rows = rows[: nl["max_rows"]]
            finally:
                con.close()
            answer.error = None
            break
        except (guardrails.UnsafeSQLError, duckdb.Error) as e:
            answer.error = f"{type(e).__name__}: {e}"
            # N-4: feed the error back once, keeping the model's own turn in history.
            messages += [
                {"role": "assistant", "content": response.content},
                {"role": "user", "content": f"That query failed:\n{answer.error}\n"
                                            "Fix the SQL and answer the original question again."},
            ]

    answer.latency_s = round(time.perf_counter() - started, 2)
    return answer
