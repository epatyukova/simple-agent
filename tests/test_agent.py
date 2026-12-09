import json
from collections.abc import Iterator

import pytest

from simple_agent.agent import HISTORY_TURNS, Agent, Turn
from simple_agent.cli import chat, render
from simple_agent.contracts import Action, Message, ModelError, QueryError, QueryResult

RESULT = QueryResult(("title",), (("Actual film",),))


class ModelStub:
    def __init__(self, *responses: Action | ModelError) -> None:
        self.responses = iter(responses)
        self.calls: list[list[Message]] = []

    def respond(self, messages: list[Message]) -> Action:
        self.calls.append(messages)
        answer = next(self.responses)
        if isinstance(answer, ModelError):
            raise answer
        return answer


class RunnerStub:
    def __init__(self, *responses: QueryResult | QueryError) -> None:
        self.responses = iter(responses)
        self.calls: list[str] = []

    def execute(self, sql: str) -> QueryResult:
        self.calls.append(sql)
        response = next(self.responses)
        if isinstance(response, QueryError):
            raise response
        return response


def test_chat_and_clarification_do_not_query() -> None:
    runner = RunnerStub()
    agent = Agent(
        ModelStub(Action("reply", "Hello!"), Action("clarify", "By revenue or rental count?")),
        runner,
    )
    assert agent.ask("Hello") == Turn("reply", "Hello!")
    assert agent.ask("What was best?") == Turn("clarify", "By revenue or rental count?")
    assert not runner.calls


def test_followup_receives_query_context_but_never_raw_rows() -> None:
    first_sql = "SELECT title FROM film"
    second_sql = "SELECT title FROM film JOIN inventory USING (film_id) WHERE store_id = 2"
    model = ModelStub(Action("query", first_sql), Action("query", second_sql))
    runner = RunnerStub(RESULT, RESULT)
    agent = Agent(model, runner)
    assert agent.ask("Which film titles are in stock?").result == RESULT
    assert agent.ask("What about store 2?").result == RESULT
    assert runner.calls == [first_sql, second_sql]
    messages = model.calls[1]
    assert [item["role"] for item in messages] == ["system", "user", "assistant", "user"]
    assert json.loads(messages[2]["content"])["content"] == first_sql
    assert "Actual film" not in str(messages)
    fresh_model = ModelStub(Action("clarify", "What do you want to filter?"))
    assert Agent(fresh_model, runner).ask("What about store 2?").kind == "clarify"
    assert len(fresh_model.calls[0]) == 2


def test_history_is_bounded() -> None:
    model = ModelStub(*(Action("reply", "Hello!") for _ in range(HISTORY_TURNS + 3)))
    agent = Agent(model, RunnerStub())
    for index in range(HISTORY_TURNS + 3):
        agent.ask(f"Turn {index}")
    assert len(model.calls[-1]) == 2 + 2 * HISTORY_TURNS
    assert all(message["content"] != "Turn 0" for message in model.calls[-1])


def test_single_repair_keeps_original_question_and_effective_sql() -> None:
    invalid = "SELECT typo FROM film"
    replacement = "SELECT title FROM film"
    model = ModelStub(Action("query", invalid), Action("query", replacement))
    runner = RunnerStub(QueryError("repairable", "Unknown column.", executed=True), RESULT)
    answer = Agent(model, runner).ask("List film titles.")
    assert answer.sql == replacement
    assert answer.result == RESULT
    assert runner.calls == [invalid, replacement]
    assert model.calls[1][-3]["content"] == "List film titles."
    assert "Unknown column." in model.calls[1][-1]["content"]


def test_failed_repair_is_not_retried_and_next_turn_works() -> None:
    model = ModelStub(
        Action("query", "SELECT x"), Action("query", "SELECT y"), Action("reply", "Hi")
    )
    failure = QueryError("repairable", "Unknown column.", executed=True)
    runner = RunnerStub(failure, failure)
    agent = Agent(model, runner)
    assert agent.ask("List titles.") == Turn("error", "Unknown column.", "SELECT y")
    assert agent.ask("Hello") == Turn("reply", "Hi")
    assert len(runner.calls) == 2
    assert len(model.calls[-1]) == 2


@pytest.mark.parametrize(
    "problem",
    [QueryError("rejected", "Rejected."), QueryError("timeout", "Timed out.", executed=True)],
)
def test_policy_rejection_and_timeout_are_not_repaired(problem: QueryError) -> None:
    model = ModelStub(Action("query", "SELECT 1"))
    result = Agent(model, RunnerStub(problem)).ask("query")
    assert result.kind == "error"
    assert result.sql == ("SELECT 1" if problem.executed else None)
    assert len(model.calls) == 1


def test_a_failed_model_turn_is_not_recorded() -> None:
    model = ModelStub(ModelError("Model unavailable."), Action("reply", "Hi"))
    agent = Agent(model, RunnerStub())
    assert agent.ask("Test").text == "Model unavailable."
    assert agent.ask("Hello").kind == "reply"
    assert len(model.calls[1]) == 2


def test_render_and_terminal_exit() -> None:
    assert render(Turn("result", sql="SELECT 1", result=QueryResult(("n",), ()))) == (
        "SQL:\nSELECT 1\nn\nNo rows matched."
    )
    truncated = Turn("result", result=QueryResult(("n",), (("a\x1b\n|b",),), True))
    assert render(truncated) == r"n" + "\n" + r"a\x1b\n\|b" + (
        "\nShowing the first 1 rows (output truncated)."
    )
    assert "No rows" not in render(Turn("error", "Timed out."))
    inputs: Iterator[str] = iter(["", "Hi", "/exit"])
    outputs: list[str] = []
    chat(
        Agent(ModelStub(Action("reply", "Hello")), RunnerStub()),
        lambda _: next(inputs),
        outputs.append,
    )
    assert outputs[1:] == ["Hello", "Goodbye."]
