import json

from django.contrib.auth import get_user_model
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .models import ChatbotLog
from .services import handle_chat_message


def _json_body(request):
    try:
        return json.loads(request.body.decode("utf-8") or "{}")
    except json.JSONDecodeError:
        return {}


@csrf_exempt
@require_POST
def chatbot_api(request):
    payload = _json_body(request)
    message = (payload.get("message") or "").strip()
    account = payload.get("account") or {}
    account_id = account.get("id")

    User = get_user_model()
    user = User.objects.filter(pk=account_id, is_active=True).first()

    if not user:
        return JsonResponse(
            {
                "success": False,
                "reply": "Session invalide. Reconnectez-vous.",
                "function": "authentication_required",
            },
            status=403,
        )

    role = "admin" if user.is_superuser else getattr(getattr(user, "profil_clinique", None), "role", "")

    try:
        result = handle_chat_message(user, message)
        ChatbotLog.objects.create(
            user=user,
            role=role,
            message=message,
            function_name=result.get("function", ""),
            arguments=result.get("arguments", {}),
            reply=result.get("reply", ""),
            success=bool(result.get("success")),
        )
        return JsonResponse(result)
    except Exception as exc:
        ChatbotLog.objects.create(
            user=user,
            role=role,
            message=message,
            function_name="server_error",
            arguments={},
            reply="",
            success=False,
            error=str(exc),
        )
        return JsonResponse(
            {
                "success": False,
                "reply": "Erreur serveur chatbot. Consultez le journal chatbot dans Django admin.",
                "function": "server_error",
            },
            status=500,
        )