"""Agent loop with a stubbed Anthropic client: no network, no key."""
from types import SimpleNamespace

import pytest

from cloudnova import agent, config, store

CFG = config.load()


@pytest.fixture(scope="module", autouse=True)
def built():
    store.build(CFG)


class StubClient:
    def __init__(self, *plans):
        self.plans, self.calls = list(plans), []
        self.messages = self

    def parse(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(
            parsed_output=self.plans.pop(0), stop_reason="end_turn", content=[],
            usage=SimpleNamespace(input_tokens=1, output_tokens=1, cache_read_input_tokens=0))


def plan(sql="", answerable=True):
    return agent.QueryPlan(answerable=answerable, sql=sql, explanation="e", assumptions=[])


def test_happy_path_returns_sql_and_rows():
    a = agent.ask("how many invoices?", CFG, StubClient(plan("SELECT COUNT(*) AS n FROM v_invoices")))
    assert a.rows == [(5000,)] and a.columns == ["n"] and a.attempts == 1 and a.error is None


def test_bad_sql_is_repaired_once_with_the_error_fed_back():
    client = StubClient(plan("SELECT nope FROM v_invoices"), plan("SELECT 1 AS ok FROM v_invoices LIMIT 1"))
    a = agent.ask("q", CFG, client)
    assert a.attempts == 2 and a.rows == [(1,)]
    assert "nope" in client.calls[1]["messages"][-1]["content"]


def test_destructive_sql_never_executes():
    client = StubClient(plan("DELETE FROM v_invoices"), plan("DROP TABLE fact_invoice"))
    a = agent.ask("delete everything", CFG, client)
    assert a.rows == [] and "UnsafeSQLError" in a.error
    con = store.connect_readonly(CFG)
    assert con.execute("SELECT COUNT(*) FROM fact_invoice").fetchone()[0] == 5000
    con.close()


def test_unanswerable_question_runs_no_sql():
    a = agent.ask("forecast next year", CFG, StubClient(plan(answerable=False)))
    assert not a.answerable and a.sql == "" and a.rows == []


@pytest.mark.parametrize("q", ["", "   ", "x" * 501])
def test_input_validation_happens_before_any_llm_call(q):
    client = StubClient()
    with pytest.raises(agent.AgentError):
        agent.ask(q, CFG, client)
    assert client.calls == []
