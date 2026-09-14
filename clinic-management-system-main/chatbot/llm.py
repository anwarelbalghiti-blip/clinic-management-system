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

    # Medical tools can identify one patient without calling ``search_patient``.
    # Keep that patient in the conversation context so a follow-up such as
    # "toutes les consultations" remains scoped to the same person.
    if tool_name == "get_patient_consultations":
        remember_patient_context(user, tool_result.get("patient"))

    if tool_name == "get_patient_medical_record" and tool_result.get("count") == 1:
        record = tool_result.get("records", [{}])[0]
        remember_patient_context(user, record.get("patient"))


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


def _assistant_message(data):
    if not isinstance(data, dict):
        raise LLMUnavailable("Invalid provider response.")
    choices = data.get("choices")
    if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
        raise LLMUnavailable("Missing provider response choices.")
    message = choices[0].get("message")
    if not isinstance(message, dict):
        raise LLMUnavailable("Invalid assistant message.")
    content = message.get("content")
    if content is not None and not isinstance(content, str):
        raise LLMUnavailable("Invalid assistant content.")
    calls = message.get("tool_calls") or []
    if not isinstance(calls, list) or len(calls) > 8:
        raise LLMUnavailable("Invalid tool calls.")
    for call in calls:
        if not isinstance(call, dict) or not isinstance(call.get("function"), dict):
            raise LLMUnavailable("Invalid tool call.")
        function = call["function"]
        if not isinstance(function.get("name"), str) or not isinstance(function.get("arguments", "{}"), str):
            raise LLMUnavailable("Invalid tool arguments.")
    return message


def generate_llm_reply(user, message):
    if settings.CHATBOT_LLM_PROVIDER != "openai":
        raise LLMUnavailable("Only the openai LLM provider is configured.")

    tool_definitions = chatbot_tool_definitions()
    messages = _base_messages(user, message)
    data = _post_openai_chat_completion(_openai_payload(user, message, tools=tool_definitions, messages=messages))
    assistant_message = _assistant_message(data)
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
        assistant_message = _assistant_message(data)

    failed = [item["result"] for item in executed_tools if not item["result"].get("success")]
    content = (assistant_message.get("content") or "").strip()
    if failed and len(failed) == len(executed_tools):
        content = "\n".join(item.get("message", "La demande n'a pas pu etre executee.") for item in failed)
    if not content:
        raise LLMUnavailable("OpenAI API returned an empty chatbot response.")

    return {
        "success": all(item["result"].get("success", False) for item in executed_tools),
        "function": "llm_tool_response" if executed_tools else "llm_response",
        "reply": content,
        "arguments": {
            "provider": "openai",
            "model": settings.CHATBOT_LLM_MODEL,
            "tools": [item["name"] for item in executed_tools],
        },
    }
