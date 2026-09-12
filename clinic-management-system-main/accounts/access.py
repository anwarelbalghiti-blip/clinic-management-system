"""Shared clinical data scoping and session-based API permissions."""
from django.db.models import Q
from django.http import JsonResponse
from django.middleware.csrf import CsrfViewMiddleware


def role_for_user(user):
    if not user.is_authenticated or not user.is_active:
        return ""
    if user.is_superuser:
        return "admin"
    profile = getattr(user, "profil_clinique", None)
    if not profile or not profile.actif:
        return ""
    if profile.role == "medecin":
        doctor = getattr(user, "fiche_medecin", None)
        if not doctor or not doctor.actif:
            return ""
    return profile.role


def scoped_queryset(qs, user):
    if role_for_user(user) != "medecin":
        return qs
    doctor = user.fiche_medecin
    label = qs.model._meta.label_lower
    if label == "patients.patient":
        return qs.filter(Q(rendezvous__medecin=doctor) | Q(consultations__medecin=doctor)).distinct()
    if label in ("rendezvous.rendezvous", "consultations.consultation"):
        return qs.filter(medecin=doctor)
    if label == "medecins.medecin":
        return qs.filter(pk=doctor.pk)
    return qs


class ClinicalAccessMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view, args, kwargs):
        if not request.path.startswith("/api/") or request.path in ("/api/accounts/login/", "/api/chatbot/"):
            return None
        if not request.user.is_authenticated:
            return JsonResponse({"error": "Authentification requise."}, status=401)
        role = role_for_user(request.user)
        if role not in ("admin", "medecin", "reception"):
            return JsonResponse({"error": "Acces refuse."}, status=403)
        name = request.resolver_match.url_name or ""
        read = request.method in ("GET", "HEAD", "OPTIONS")
        permitted = role == "admin"
        if role == "medecin":
            permitted = (read and name != "api_receptionnistes" and name != "api_receptionniste_detail") or (
                name.startswith("api_consultation") and request.method != "DELETE"
            ) or (name == "api_rendezvous_action" and kwargs.get("action") == "patient-arrive")
        elif role == "reception":
            permitted = not name.startswith(("api_consultation", "api_receptionniste")) and (
                read or name in ("api_patients", "api_patient_detail", "api_rendezvous", "api_rendezvous_detail", "api_rendezvous_action")
            )
        if not permitted:
            return JsonResponse({"error": "Acces refuse pour votre role."}, status=403)
        # Enforce CSRF even for legacy plain-Django views formerly marked exempt.
        return CsrfViewMiddleware(self.get_response).process_view(request, lambda r: None, (), {})
