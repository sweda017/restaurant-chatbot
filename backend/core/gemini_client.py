"""Gemini wrapper + tool-calling loop (shared by every project).

Golden rule: Gemini understands the customer and writes friendly replies; Django reads and
writes the data. Gemini never sees or invents data that did not come from a tool result.
"""
import logging
from dataclasses import dataclass, field

from django.conf import settings
from google import genai
from google.genai import types

logger = logging.getLogger(__name__)

MAX_TOOL_ROUNDS = 4
FALLBACK_REPLY = "Sorry, I couldn't complete that. Let me connect you to our team."

_client = None
_working_model = None  # remembered once a model answers successfully


class GeminiUnavailable(Exception):
    """Raised on missing key, timeout, API error, etc. Caller falls back gracefully."""


class ToolError(Exception):
    """Validation problem inside a tool; the message is safe to show to the model."""


@dataclass
class ChatResult:
    reply: str
    cards: list = field(default_factory=list)
    quick_replies: list = field(default_factory=list)
    used_tools: list = field(default_factory=list)
    fallback: bool = False


def get_client():
    global _client
    if _client is None:
        if not settings.GEMINI_API_KEY or settings.GEMINI_API_KEY.startswith("your-"):
            raise GeminiUnavailable("GEMINI_API_KEY is not set. Put your key in backend/.env, then restart runserver.")
        _client = genai.Client(
            api_key=settings.GEMINI_API_KEY,
            http_options=types.HttpOptions(timeout=settings.GEMINI_TIMEOUT_MS),
        )
    return _client


def describe_gemini_error(exc):
    """Short, human-friendly explanation (shown in the dev console / DEBUG chat note)."""
    text = str(exc)
    low = text.lower()
    if "not configured" in low:
        return "GEMINI_API_KEY is not set. Put your key in backend/.env, then restart runserver."
    if "api key not valid" in low or "api_key_invalid" in low or "401" in low or "403" in low or "permission" in low:
        return "Google rejected the API key. Create a new key in Google AI Studio and update GEMINI_API_KEY."
    if "not found" in low or "404" in low:
        return (f"Model '{settings.GEMINI_MODEL}' is not available for your key. "
                "Run: python manage.py check_gemini  and set GEMINI_MODEL in backend/.env.")
    if "429" in low or "resource_exhausted" in low or "quota" in low:
        return "Gemini quota / rate limit reached. Wait a minute or check your plan in Google AI Studio."
    if "timeout" in low or "timed out" in low or "connect" in low or "getaddrinfo" in low:
        return "Could not reach Google's servers (network / firewall / timeout). Check your internet connection."
    return text[:220]


def _is_model_missing(exc):
    low = str(exc).lower()
    return "not found" in low or "404" in low or "no longer available" in low or "is not supported" in low


def history_to_contents(rows):
    """rows: iterable of (sender, text) with sender in user/bot/staff -> Gemini contents."""
    contents = []
    for sender, text in rows:
        if not text:
            continue
        role = "user" if sender == "user" else "model"
        if not contents and role == "model":
            continue  # Gemini history must start with a user turn
        contents.append(types.Content(role=role, parts=[types.Part(text=text)]))
    return contents


def _generate(client, contents, cfg):
    """generate_content with automatic fallback to other models if the main one is retired."""
    global _working_model
    candidates = [_working_model, settings.GEMINI_MODEL, *settings.GEMINI_FALLBACK_MODELS]
    seen, last_exc = set(), None
    for model in candidates:
        if not model or model in seen:
            continue
        seen.add(model)
        try:
            resp = client.models.generate_content(model=model, contents=contents, config=cfg)
            if model != _working_model:
                logger.info("Using Gemini model %s", model)
                _working_model = model
            return resp
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
            if not _is_model_missing(exc):
                raise
            logger.warning("Gemini model %s unavailable (%s); trying next", model, str(exc)[:120])
    raise last_exc


def _execute(tool_impls, name, args):
    impl = tool_impls.get(name)
    if impl is None:
        return {"success": False, "error": f"Unknown tool '{name}'."}
    try:
        result = impl(**args)
    except ToolError as exc:
        return {"success": False, "error": str(exc)}
    except TypeError as exc:
        logger.warning("Bad arguments for tool %s: %s", name, exc)
        return {"success": False, "error": "Invalid arguments for this tool."}
    except Exception:  # noqa: BLE001 - never leak internals to the model
        logger.exception("Tool %s crashed", name)
        return {"success": False, "error": "Internal error while running this tool."}
    return dict(result)


def run_chat(system_prompt, history, user_msg, tool_decls, tool_impls):
    """Run one user turn. `history` is a list of types.Content (already trimmed)."""
    try:
        client = get_client()
        # NOTE: no temperature/top_p/top_k - newer Gemini models ignore or reject sampling parameters.
        cfg = types.GenerateContentConfig(
            system_instruction=system_prompt,
            tools=[types.Tool(function_declarations=tool_decls)],
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        )
        contents = list(history) + [types.Content(role="user", parts=[types.Part(text=user_msg)])]
        cards, quick_replies, used = [], [], []

        for _ in range(MAX_TOOL_ROUNDS):
            resp = _generate(client, contents, cfg)
            calls = resp.function_calls
            if not calls:
                text = (resp.text or "").strip()
                if text:
                    return ChatResult(text, cards, quick_replies, used)
                break

            contents.append(resp.candidates[0].content)  # model turn, incl. thought signatures, verbatim
            response_parts = []
            for call in calls:
                result = _execute(tool_impls, call.name, dict(call.args or {}))
                used.append(call.name)
                cards.extend(result.pop("_cards", []))
                if "_quick_replies" in result:
                    quick_replies = result.pop("_quick_replies")
                # newer models require the call id to be echoed back with the name
                response_parts.append(types.Part(function_response=types.FunctionResponse(
                    id=getattr(call, "id", None), name=call.name, response={"result": result})))
            contents.append(types.Content(role="user", parts=response_parts))

        return ChatResult(FALLBACK_REPLY, cards, [], used, fallback=True)
    except GeminiUnavailable:
        raise
    except Exception as exc:  # noqa: BLE001 - timeouts, API errors, bad key...
        logger.exception("Gemini call failed")
        raise GeminiUnavailable(describe_gemini_error(exc)) from exc
