import json

from django.conf import settings
from django.core.cache import cache
from django.http import JsonResponse
from django.views.decorators.http import require_POST

from accounts.models import ProfilUtilisateur
from .models import ChatbotLog
from .services import handle_chat_message


def _json_body(request):
    try:
        return json.loads(request.body.decode("utf-8") or "{}")
    except json.JSONDecodeError:
        return {}


def _role_for_user(user):
    if user.is_superuser:
        return ProfilUtilisateur.ROLE_ADMIN
    profile = getattr(user, "profil_clinique", None)
    return profile.role if profile else ""


def _is_authorized_user(user):
    if not user.is_authenticated or not user.is_active:
        return False
    if user.is_superuser:
        return True
    profile = getattr(user, "profil_clinique", None)
    if not profile or not profile.actif:
        return False
    if profile.role == ProfilUtilisateur.ROLE_MEDECIN:
        medecin = getattr(user, "fiche_medecin", None)
        return bool(medecin and medecin.actif)
    return profile.role in {
        ProfilUtilisateur.ROLE_ADMIN,
        ProfilUtilisateur.ROLE_RECEPTION,
    }


def _rate_limited(user):
    limit = getattr(settings, "CHATBOT_RATE_LIMIT_REQUESTS", 30)
    window = getattr(settings, "CHATBOT_RATE_LIMIT_WINDOW_SECONDS", 60)
    if limit <= 0:
        return False

    key = f"chatbot_rate:{user.pk}"
    try:
        current = cache.add(key, 1, timeout=window)
        if current:
            return False
        count = cache.incr(key)
    except Exception:
        return False
    return count > limit


def _log_attempt(user, role, message, function_name, reply, success=False, error=""):
    ChatbotLog.objects.create(
        user=user if getattr(user, "is_authenticated", False) else None,
        role=role,
        message=(message or "")[:1000],
        function_name=function_name,
        arguments={},
        reply=(reply or "")[:2000],
        success=success,
        error=(error or "")[:2000],
    )


@require_POST
def chatbot_api(request):
    payload = _json_body(request)
    message = (payload.get("message") or "").strip()
    user = request.user
    role = _role_for_user(user)

    if not _is_authorized_user(user):
        _log_attempt(
            user,
            role,
            message,
            "authentication_required",
            "Session invalide. Reconnectez-vous.",
            success=False,
            error="Unauthenticated or inactive chatbot request.",
        )
        return JsonResponse(
            {
                "success": False,
                "reply": "Session invalide. Reconnectez-vous.",
                "function": "authentication_required",
            },
            status=403,
        )

    if _rate_limited(user):
        _log_attempt(
            user,
            role,
            message,
            "rate_limited",
            "Trop de requetes. Reessayez dans un instant.",
            success=False,
            error="Chatbot rate limit exceeded.",
        )
        return JsonResponse(
            {
                "success": False,
                "reply": "Trop de requetes. Reessayez dans un instant.",
                "function": "rate_limited",
            },
            status=429,
        )

    try:
        result = handle_chat_message(user, message)
        ChatbotLog.objects.create(
            user=user,
            role=role,
            message=message[:1000],
            function_name=result.get("function", ""),
            arguments=result.get("arguments", {}),
            reply=(result.get("reply", "") or "")[:2000],
            success=bool(result.get("success")),
        )
        return JsonResponse(result)
    except Exception as exc:
        ChatbotLog.objects.create(
            user=user,
            role=role,
            message=message[:1000],
            function_name="server_error",
            arguments={},
            reply="",
            success=False,
            error=str(exc)[:2000],
        )
        return JsonResponse(
            {
                "success": False,
                "reply": "Erreur serveur chatbot. Consultez le journal chatbot dans Django admin.",
                "function": "server_error",
            },
            status=500,
        )
