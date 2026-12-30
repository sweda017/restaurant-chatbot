"""Groq chat-completions wrapper + tool-calling loop.

Django remains the source of truth: the model can only read/write business data
through the validated functions in restaurant/tools.py.
"""
import json
import logging
from dataclasses import dataclass, field

from django.conf import settings
from openai import OpenAI

logger = logging.getLogger(__name__)
MAX_TOOL_ROUNDS = 4
FALLBACK_REPLY = "Sorry, I couldn't complete that. Let me connect you to our team."
_client = None


class GroqUnavailable(Exception):
    """Raised when Groq is unavailable or misconfigured."""



class ToolError(Exception):
    """Validation problem inside a tool; safe to show to the model."""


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
        key = settings.GROQ_API_KEY
        if not key or key.startswith("your-") or key.startswith("paste-"):
            raise GroqUnavailable("GROQ_API_KEY is not set. Put your key in backend/.env, then restart runserver.")
        _client = OpenAI(
            api_key=key,
            base_url="https://api.groq.com/openai/v1",
            timeout=settings.GROQ_TIMEOUT_SECONDS,
        )
    return _client


def describe_groq_error(exc):
    text = str(exc)
    low = text.lower()
    if "groq_api_key" in low or "not configured" in low or "not set" in low:
        return "GROQ_API_KEY is not set. Add your key to backend/.env and restart runserver."
    if "401" in low or "403" in low or "invalid_api_key" in low or "authentication" in low:
        return "Groq rejected the API key. Create/check your key at console.groq.com and update GROQ_API_KEY."
    if "model" in low and ("decommission" in low or "not found" in low or "does not exist" in low):
        return f"Groq model '{settings.GROQ_MODEL}' is unavailable. Set GROQ_MODEL to a model enabled in your Groq account."
    if "429" in low or "rate_limit" in low or "quota" in low:
        return "Groq rate limit or quota reached. Wait and try again, or check your Groq console limits."
    if "timeout" in low or "timed out" in low or "connect" in low:
        return "Could not reach Groq. Check your internet connection and try again."
    return text[:220]


def history_to_contents(rows):
    """Convert stored (sender, text) rows to OpenAI-compatible chat messages."""
    messages = []
    for sender, text in rows:
        if not text:
            continue
        role = "user" if sender == "user" else "assistant"
        if not messages and role == "assistant":
            continue
        messages.append({"role": role, "content": text})
    return messages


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
    except Exception:  # noqa: BLE001
        logger.exception("Tool %s crashed", name)
        return {"success": False, "error": "Internal error while running this tool."}
    return dict(result)


def run_chat(system_prompt, history, user_msg, tool_decls, tool_impls):
    """Run a Groq turn, executing only the declared Django tools."""
    try:
        client = get_client()
        messages = [{"role": "system", "content": system_prompt}]
        messages.extend(history)
        messages.append({"role": "user", "content": user_msg})
        tools = [{"type": "function", "function": decl} for decl in tool_decls]
        cards, quick_replies, used = [], [], []

        for _ in range(MAX_TOOL_ROUNDS):
            response = client.chat.completions.create(
                model=settings.GROQ_MODEL,
                messages=messages,
                tools=tools,
                tool_choice="auto",
            )
            message = response.choices[0].message
            if not message.tool_calls:
                reply = (message.content or "").strip()
                if reply:
                    return ChatResult(reply, cards, quick_replies, used)
                break

            messages.append({
                "role": "assistant",
                "content": message.content or "",
                "tool_calls": [tc.model_dump(exclude_none=True) for tc in message.tool_calls],
            })
            for call in message.tool_calls:
                name = call.function.name
                try:
                    args = json.loads(call.function.arguments or "{}")
                    if not isinstance(args, dict):
                        raise ValueError("Tool arguments must be an object")
                except (json.JSONDecodeError, ValueError):
                    result = {"success": False, "error": "Invalid tool arguments."}
                else:
                    result = _execute(tool_impls, name, args)
                used.append(name)
                cards.extend(result.pop("_cards", []))
                if "_quick_replies" in result:
                    quick_replies = result.pop("_quick_replies")
                messages.append({
                    "role": "tool",
                    "tool_call_id": call.id,
                    "content": json.dumps(result, ensure_ascii=False, default=str),
                })

        return ChatResult(FALLBACK_REPLY, cards, [], used, fallback=True)
    except GroqUnavailable:
        raise
    except Exception as exc:  # noqa: BLE001
        logger.exception("Groq call failed")
        raise GroqUnavailable(describe_groq_error(exc)) from exc
