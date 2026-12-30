"""Groq tool-calling loop tests using fake OpenAI-compatible responses."""
from types import SimpleNamespace
import json
import pytest
from core import groq_client as gc


def tc(call_id, name, args):
    return SimpleNamespace(id=call_id, function=SimpleNamespace(name=name, arguments=json.dumps(args)), model_dump=lambda exclude_none=True: {"id": call_id, "type": "function", "function": {"name": name, "arguments": json.dumps(args)}})


def response(content=None, calls=None):
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content, tool_calls=calls or []))])


class FakeCompletions:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return self.responses.pop(0)


@pytest.fixture
def fake_client(monkeypatch):
    completions = FakeCompletions([
        response(calls=[tc("call-1", "search_menu", {"veg_only": True})]),
        response(content="Here are our vegetarian dishes!"),
    ])
    monkeypatch.setattr(gc, "get_client", lambda: SimpleNamespace(chat=SimpleNamespace(completions=completions)))
    return completions


def test_tool_loop_runs_tool_and_collects_cards(fake_client):
    impls = {"search_menu": lambda veg_only=False: {"items": ["paneer"], "_cards": [{"type": "menu_item"}], "_quick_replies": ["Book"]}}
    result = gc.run_chat("system", [], "show veg food", [{"name": "search_menu", "description": "search", "parameters": {"type": "object", "properties": {}}}], impls)
    assert result.reply == "Here are our vegetarian dishes!"
    assert result.cards == [{"type": "menu_item"}]
    assert result.quick_replies == ["Book"]
    assert result.used_tools == ["search_menu"]
    assert fake_client.calls[1]["messages"][-1]["role"] == "tool"
    assert fake_client.calls[1]["messages"][-1]["tool_call_id"] == "call-1"


def test_tool_error_is_returned_to_model(monkeypatch):
    comp = FakeCompletions([response(calls=[tc("c1", "bad", {})]), response(content="Sorry")])
    monkeypatch.setattr(gc, "get_client", lambda: SimpleNamespace(chat=SimpleNamespace(completions=comp)))
    def bad(**kwargs):
        raise gc.ToolError("not allowed")
    result = gc.run_chat("s", [], "hi", [], {"bad": bad})
    assert result.reply == "Sorry"
    assert "not allowed" in comp.calls[1]["messages"][-1]["content"]


def test_stops_after_max_tool_rounds(monkeypatch):
    comp = FakeCompletions([response(calls=[tc(f"c{i}", "t", {})]) for i in range(gc.MAX_TOOL_ROUNDS)])
    monkeypatch.setattr(gc, "get_client", lambda: SimpleNamespace(chat=SimpleNamespace(completions=comp)))
    result = gc.run_chat("s", [], "hi", [], {"t": lambda: {"ok": True}})
    assert result.fallback and result.reply == gc.FALLBACK_REPLY


def test_error_descriptions():
    assert "GROQ_API_KEY" in gc.describe_groq_error(Exception("GROQ_API_KEY is not configured"))
    assert "Groq" in gc.describe_groq_error(Exception("401 authentication failed"))
    assert "rate limit" in gc.describe_groq_error(Exception("429 rate_limit_exceeded")).lower()


def test_history_conversion_starts_with_user():
    messages = gc.history_to_contents([("bot", "welcome"), ("user", "hi"), ("bot", "hello"), ("staff", "hey")])
    assert [m["role"] for m in messages] == ["user", "assistant", "assistant"]


def test_search_menu_schema_allows_missing_budget():
    from restaurant.tools import DECLARATIONS
    declaration = next(tool for tool in DECLARATIONS if tool["name"] == "search_menu")
    assert declaration["parameters"]["properties"]["max_price"]["type"] == ["number", "null"]
