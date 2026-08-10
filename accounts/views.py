import json
from json import JSONDecodeError

from django.contrib.auth import authenticate, get_user_model
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt

from .models import ProfilUtilisateur


def read_json(request):
    try:
        return json.loads(request.body.decode("utf-8"))
    except (JSONDecodeError, UnicodeDecodeError):
        return None


def menu_for_role(role):
    if role == ProfilUtilisateur.ROLE_ADMIN:
        return ["Dashboard", "Patients", "Medecins", "Salles", "Rendez-vous", "Consultations", "Location bureaux", "Assistant"]
    if role == ProfilUtilisateur.ROLE_MEDECIN:
        return ["Dashboard", "Planning", "Patients", "Consultations", "Location bureaux", "Assistant"]
    return ["Dashboard", "Patients", "Rendez-vous", "Assistant"]


def title_for_role(role):
    if role == ProfilUtilisateur.ROLE_ADMIN:
        return "Administrateur"
    if role == ProfilUtilisateur.ROLE_MEDECIN:
        return "Medecin"
    return "Receptionniste"


def find_user_by_login(login):
    User = get_user_model()
    normalized = (login or "").strip()
    return (
        User.objects.filter(username__iexact=normalized).first()
        or User.objects.filter(email__iexact=normalized).first()
    )


@csrf_exempt
def login_api(request):
    if request.method != "POST":
        return JsonResponse({"error": "Methode non autorisee"}, status=405)

    data = read_json(request)
    if data is None:
        return JsonResponse({"error": "JSON invalide"}, status=400)

    login = data.get("email", "").strip()
    password = data.get("password", "")
    existing_user = find_user_by_login(login)
    username = existing_user.username if existing_user else login
    user = authenticate(request, username=username, password=password)

    if user is None:
        return JsonResponse({"error": "Email ou mot de passe incorrect."}, status=401)

    if not user.is_active:
        return JsonResponse({"error": "Compte desactive."}, status=403)

    if user.is_superuser:
        role = ProfilUtilisateur.ROLE_ADMIN
    else:
        try:
            profil = user.profil_clinique
        except ProfilUtilisateur.DoesNotExist:
            return JsonResponse({"error": "Compte sans profil utilisateur. Verifie le role dans l'administration."}, status=403)
        if not profil.actif:
            return JsonResponse({"error": "Profil utilisateur desactive."}, status=403)
        role = profil.role

    medecin_id = None
    if role == ProfilUtilisateur.ROLE_MEDECIN:
        if not hasattr(user, "fiche_medecin") or not user.fiche_medecin.actif:
            return JsonResponse({"error": "Compte medecin non lie a une fiche medecin active."}, status=403)
        medecin_id = user.fiche_medecin.id

    return JsonResponse({
        "id": user.id,
        "role": role,
        "title": title_for_role(role),
        "email": user.email or user.username,
        "name": user.get_full_name() or user.username,
        "medecin_id": medecin_id,
        "menu": menu_for_role(role),
    })