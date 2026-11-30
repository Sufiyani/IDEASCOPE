"""Tests of ClaudeProvider's retry and error handling with a fake client (no network, no cost)."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
from pydantic import BaseModel

from app.ai.providers.base import LLMError
from app.ai.providers.claude_provider import ClaudeProvider


class Answer(BaseModel):
    name: str
    score: int


def response(stop_reason: str = "end_turn", text: str = "", tokens: int = 10):
    return SimpleNamespace(
        model="claude-opus-5-5",
        stop_reason=stop_reason,
        usage=SimpleNamespace(input_tokens=tokens, output_tokens=tokens),
        content=[SimpleNamespace(type="text", text=text)],
    )


class FakeMessages:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return self.responses.pop(0)


@pytest.fixture
def provider(monkeypatch, tmp_path):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setenv("LLM_USAGE_LOG", str(tmp_path / "usage.jsonl"))
    return ClaudeProvider(model="claude-opus-5-5")


def use(provider, *responses) -> FakeMessages:
    messages = FakeMessages(responses)
    provider.client = SimpleNamespace(beta=SimpleNamespace(messages=messages))
    return messages


def test_valid_answer_is_returned_and_request_is_shaped_right(provider, tmp_path):
    messages = use(provider, response(text=json.dumps({"name": "x", "score": 3})))
    result, usage = provider.complete_json("task", "system", "user", Answer, effort="low")
    assert result == Answer(name="x", score=3)
    assert usage.attempts == 1 and usage.success
    call = messages.calls[0]
    assert call["output_config"]["effort"] == "low"
    assert call["output_config"]["format"]["type"] == "json_schema"
    assert call["fallbacks"] == "default"
    assert (tmp_path / "usage.jsonl").read_text().count("\n") == 1  # usage logged


def test_cut_off_or_invalid_answers_are_retried(provider):
    use(
        provider,
        response(stop_reason="max_tokens"),
        response(text='{"name": "x"}'),  # missing field
        response(text=json.dumps({"name": "y", "score": 1})),
    )
    result, usage = provider.complete_json("task", "s", "u", Answer)
    assert result.name == "y"
    assert usage.attempts == 3
    assert usage.input_tokens == 30  # tokens of all attempts are counted


def test_gives_up_after_three_bad_answers(provider, tmp_path):
    use(provider, *[response(text="not json")] * 3)
    with pytest.raises(LLMError, match="after 3 attempt"):
        provider.complete_json("task", "s", "u", Answer)
    assert '"success": false' in (tmp_path / "usage.jsonl").read_text()


def test_refusal_stops_at_once(provider):
    messages = use(provider, response(stop_reason="refusal"), response())
    with pytest.raises(LLMError, match="declined"):
        provider.complete_json("task", "s", "u", Answer)
    assert len(messages.calls) == 1
