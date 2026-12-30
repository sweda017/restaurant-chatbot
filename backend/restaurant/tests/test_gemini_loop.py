"""Tool-calling loop tested with a fake Gemini client (no network)."""
from types import SimpleNamespace

import pytest
from google.genai import types

from core import gemini_client as gc


class FakeModels:
    def __init__(self, responses):
        self.responses, self.calls = list(responses), []

    def generate_content(self, model, contents, config):
        self.calls.append(list(contents))
        return self.responses.pop(0)


@pytest.fixture(autouse=True)
def reset_model_memory():
    gc._working_model = None
    yield
    gc._working_model = None


def call_response(*calls):
    parts = [types.Part(function_call=types.FunctionCall(id=f"call-{i}", name=n, args=a)) for i, (n, a) in enumerate(calls)]
    return SimpleNamespace(
        function_calls=[SimpleNamespace(id=f"call-{i}", name=n, args=a) for i, (n, a) in enumerate(calls)],
        candidates=[SimpleNamespace(content=types.Content(role="model", parts=parts))],
        text=None,
    )


def text_response(text):
    return SimpleNamespace(function_calls=None, candidates=[], text=text)


def patch_client(monkeypatch, responses):
    fake = SimpleNamespace(models=FakeModels(responses))
    monkeypatch.setattr(gc, "get_client", lambda: fake)
    return fake


def test_tool_loop_runs_tools_and_collects_cards(monkeypatch):
    fake = patch_client(monkeypatch, [
        call_response(("search_menu", {"veg_only": True}), ("get_x", {})),
        text_response("Here are our veg dishes!"),
    ])
    impls = {
        "search_menu": lambda veg_only=False: {"items": ["a"], "_cards": [{"type": "menu_item"}], "_quick_replies": ["Book"]},
        "get_x": lambda: {"ok": True},
    }
    res = gc.run_chat("sys", [], "veg?", [], impls)
    assert res.reply == "Here are our veg dishes!"
    assert res.cards == [{"type": "menu_item"}] and res.quick_replies == ["Book"]
    assert res.used_tools == ["search_menu", "get_x"]
    # second request contains: user, model call, ONE user turn holding both function responses
    second = fake.models.calls[1]
    assert [c.role for c in second] == ["user", "model", "user"] and len(second[2].parts) == 2
    # newer Gemini models require the call id to be echoed back together with the name
    assert [p.function_response.id for p in second[2].parts] == ["call-0", "call-1"]
    assert [p.function_response.name for p in second[2].parts] == ["search_menu", "get_x"]


def test_no_sampling_parameters_are_sent(monkeypatch):
    seen = {}

    class M(FakeModels):
        def generate_content(self, model, contents, config):
            seen["cfg"] = config
            return super().generate_content(model, contents, config)

    monkeypatch.setattr(gc, "get_client", lambda: SimpleNamespace(models=M([text_response("hi")])))
    gc.run_chat("s", [], "hi", [], {})
    assert seen["cfg"].temperature is None and seen["cfg"].top_p is None and seen["cfg"].top_k is None


def test_retired_model_falls_back_to_next_model(monkeypatch, settings):
    settings.GEMINI_MODEL, settings.GEMINI_FALLBACK_MODELS = "old-model", ["new-model"]
    tried = []

    class M:
        def generate_content(self, model, contents, config):
            tried.append(model)
            if model == "old-model":
                raise RuntimeError("404 NOT_FOUND: model is no longer available")
            return text_response("works")

    monkeypatch.setattr(gc, "get_client", lambda: SimpleNamespace(models=M()))
    assert gc.run_chat("s", [], "hi", [], {}).reply == "works"
    assert tried == ["old-model", "new-model"]
    gc.run_chat("s", [], "again", [], {})
    assert tried[-1] == "new-model" and tried.count("old-model") == 1  # remembers the working model


def test_error_descriptions_are_helpful():
    assert "GEMINI_API_KEY" in gc.describe_gemini_error(Exception("GEMINI_API_KEY is not configured"))
    assert "check_gemini" in gc.describe_gemini_error(Exception("404 NOT_FOUND"))
    assert "quota" in gc.describe_gemini_error(Exception("429 RESOURCE_EXHAUSTED")).lower()


def test_tool_errors_are_returned_to_model_not_raised(monkeypatch):
    def bad(**kw):
        raise gc.ToolError("nope")
    patch_client(monkeypatch, [call_response(("t", {})), text_response("sorry")])
    assert gc.run_chat("s", [], "hi", [], {"t": bad}).reply == "sorry"


def test_gives_up_after_max_rounds(monkeypatch):
    patch_client(monkeypatch, [call_response(("t", {})) for _ in range(gc.MAX_TOOL_ROUNDS)])
    res = gc.run_chat("s", [], "hi", [], {"t": lambda: {}})
    assert res.fallback and res.reply == gc.FALLBACK_REPLY


def test_api_errors_become_gemini_unavailable(monkeypatch):
    class Boom:
        models = SimpleNamespace(generate_content=lambda **k: (_ for _ in ()).throw(TimeoutError("slow")))
    monkeypatch.setattr(gc, "get_client", lambda: Boom())
    with pytest.raises(gc.GeminiUnavailable):
        gc.run_chat("s", [], "hi", [], {})


def test_missing_api_key_is_unavailable(settings):
    settings.GEMINI_API_KEY = ""
    gc._client = None
    with pytest.raises(gc.GeminiUnavailable):
        gc.run_chat("s", [], "hi", [], {})


def test_history_conversion_starts_with_user_turn():
    contents = gc.history_to_contents([("bot", "welcome"), ("user", "hi"), ("bot", "hello"), ("staff", "hey")])
    assert [c.role for c in contents] == ["user", "model", "model"]
