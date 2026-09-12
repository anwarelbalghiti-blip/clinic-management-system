import json
import urllib.error
import urllib.request

from django.conf import settings

from accounts.models import ProfilUtilisateur

from .context import context_summary_message, remember_patient_context, set_pending_action
from .prompts import CLINIC_ASSISTANT_SYSTEM_PROMPT
from .tools import chatbot_tool_definitions, execute_chatbot_tool


class LLMUnavailable(Exception):
    pass


def _role_for_user(user):
    if user.is_superuser:
        return ProfilUtilisateur.ROLE_ADMIN
    profile = getattr(user, "profil_clinique", None)
    return profile.role if profile else "unknown"


def _user_context(user):
    role = _role_for_user(user)
    return (
        f"Authenticated Django user id: {user.pk}\n"
        f"Authenticated clinic role: {role}\n"
        "Backend-provided application data: none until a tool returns structured data.\n"
        "The model cannot choose user identity. Django always uses the authenticated request.user."
    )


def remember_tool_context(user, tool_name, tool_result):
    if tool_name == "search_patient" and tool_result.get("count") == 1:
        patient = tool_result.get("patients", [{}])[0]
        remember_patient_context(user, patient.get("name"))


def _conversation_context_message(user):
    return context_summary_message(user)


def _base_messages(user, message):
    return [
        {"role": "developer", "content": CLINIC_ASSISTANT_SYSTEM_PROMPT},
        {"role": "developer", "content": _user_context(user)},
        {"role": "developer", "content": _conversation_context_message(user)},
        {"role": "user", "content": message},
    ]


def _openai_payload(user, message, tools=None, messages=None):
    return {
        "model": settings.CHATBOT_LLM_MODEL,
        "messages": messages or _base_messages(user, message),
        "max_tokens": settings.CHATBOT_LLM_MAX_TOKENS,
        "temperature": 0.2,
        **({"tools": tools, "tool_choice": "auto"} if tools else {}),
    }


def _post_openai_chat_completion(payload):
    api_key = settings.OPENAI_API_KEY
    if not api_key:
        raise LLMUnavailable("OPENAI_API_KEY is not configured.")

    base_url = settings.OPENAI_API_BASE_URL.rstrip("/")
    request = urllib.request.Request(
        f"{base_url}/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=settings.CHATBOT_LLM_TIMEOUT_SECONDS) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise LLMUnavailable(f"OpenAI API request failed: {exc.code} {detail}") from exc
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise LLMUnavailable(f"OpenAI API request failed: {exc}") from exc


def generate_llm_reply(user, message):
    if settings.CHATBOT_LLM_PROVIDER != "openai":
        raise LLMUnavailable("Only the openai LLM provider is configured.")

    tool_definitions = chatbot_tool_definitions()
    messages = _base_messages(user, message)
    data = _post_openai_chat_completion(_openai_payload(user, message, tools=tool_definitions, messages=messages))
    choices = data.get("choices") or []
    assistant_message = (choices[0].get("message") or {}) if choices else {}
    tool_calls = assistant_message.get("tool_calls") or []

    executed_tools = []
    if tool_calls:
        messages.append(assistant_message)
        for tool_call in tool_calls:
            function = tool_call.get("function") or {}
            name = function.get("name") or ""
            try:
                args = json.loads(function.get("arguments") or "{}")
            except json.JSONDecodeError:
                args = {}
            tool_result = execute_chatbot_tool(name, args, user, user_message=message)
            remember_tool_context(user, name, tool_result)
            if tool_result.get("requires_confirmation") and tool_result.get("action"):
                set_pending_action(user, tool_result["action"])
            executed_tools.append({"name": name, "result": tool_result})
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tool_call.get("id"),
                    "name": name,
                    "content": json.dumps(tool_result, ensure_ascii=True),
                }
            )
        data = _post_openai_chat_completion(_openai_payload(user, message, messages=messages))
        choices = data.get("choices") or []
        assistant_message = (choices[0].get("message") or {}) if choices else {}

    content = (assistant_message.get("content") or "").strip()
    if not content:
        raise LLMUnavailable("OpenAI API returned an empty chatbot response.")

    return {
        "success": True,
        "function": "llm_tool_response" if executed_tools else "llm_response",
        "reply": content,
        "arguments": {
            "provider": "openai",
            "model": settings.CHATBOT_LLM_MODEL,
            "tools": [item["name"] for item in executed_tools],
        },
    }
