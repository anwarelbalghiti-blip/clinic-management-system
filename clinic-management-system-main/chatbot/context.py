from django.core.cache import cache


CONTEXT_TTL_SECONDS = 1800
PENDING_ACTION_TTL_SECONDS = 300
MAX_RECENT_MESSAGES = 8
MAX_TEXT_LENGTH = 500


def _context_key(user):
    return f"chatbot_context:{user.pk}"


def _pending_action_key(user):
    return f"chatbot_pending_action:{user.pk}"


def _clean_text(value, limit=MAX_TEXT_LENGTH):
    return (value or "").strip()[:limit]


def get_conversation_context(user):
    context = cache.get(_context_key(user), {})
    if not isinstance(context, dict):
        return {}
    context.setdefault("recent_messages", [])
    return context


def save_conversation_context(user, context):
    recent = context.get("recent_messages") or []
    context["recent_messages"] = recent[-MAX_RECENT_MESSAGES:]
    cache.set(_context_key(user), context, timeout=CONTEXT_TTL_SECONDS)


def append_conversation_turn(user, user_message, assistant_reply):
    context = get_conversation_context(user)
    recent = context.get("recent_messages") or []
    recent.extend(
        [
            {"role": "user", "content": _clean_text(user_message)},
            {"role": "assistant", "content": _clean_text(assistant_reply)},
        ]
    )
    context["recent_messages"] = recent[-MAX_RECENT_MESSAGES:]
    save_conversation_context(user, context)


def remember_patient_context(user, patient_name):
    patient_name = _clean_text(patient_name, limit=160)
    if not patient_name:
        return
    context = get_conversation_context(user)
    context["current_patient"] = {"name": patient_name}
    save_conversation_context(user, context)


def remember_consultation_context(user, consultation_summary):
    if not isinstance(consultation_summary, dict):
        return
    context = get_conversation_context(user)
    context["current_consultation"] = {
        key: _clean_text(value, limit=160)
        for key, value in consultation_summary.items()
        if value
    }
    save_conversation_context(user, context)


def current_patient_name(user):
    patient = get_conversation_context(user).get("current_patient") or {}
    return patient.get("name") or ""


def current_consultation(user):
    consultation = get_conversation_context(user).get("current_consultation") or {}
    return consultation if isinstance(consultation, dict) else {}


def set_pending_action(user, action):
    if not isinstance(action, dict):
        return
    cache.set(_pending_action_key(user), action, timeout=PENDING_ACTION_TTL_SECONDS)


def get_pending_action(user):
    action = cache.get(_pending_action_key(user), {})
    return action if isinstance(action, dict) else {}


def clear_pending_action(user):
    cache.delete(_pending_action_key(user))


def context_summary_message(user):
    context = get_conversation_context(user)
    patient = context.get("current_patient") or {}
    lines = []
    if patient.get("name"):
        lines.append(f"Current patient under discussion: {patient['name']}")
    else:
        lines.append("Current patient under discussion: none")

    consultation = context.get("current_consultation") or {}
    if consultation.get("patient"):
        lines.append(f"Current consultation under discussion: {consultation}")
    else:
        lines.append("Current consultation under discussion: none")

    recent = context.get("recent_messages") or []
    if recent:
        lines.append("Recent conversation:")
        for item in recent[-MAX_RECENT_MESSAGES:]:
            lines.append(f"- {item.get('role')}: {_clean_text(item.get('content'))}")
    else:
        lines.append("Recent conversation: none")
    return "\n".join(lines)
