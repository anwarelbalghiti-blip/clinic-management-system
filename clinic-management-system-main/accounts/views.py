import json
from json import JSONDecodeError

from django.contrib.auth import authenticate, get_user_model, login as auth_login
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.csrf import ensure_csrf_cookie

from .models import ProfilUtilisateur


def normalize_email(value):
    return (value or "").strip().lower()


def normalize_text(value):
    return (value or "").strip()


def read_json(request):
    try:
        return json.loads(request.body.decode("utf-8"))
    except (JSONDecodeError, UnicodeDecodeError):
        return None


def menu_for_role(role):
    if role == ProfilUtilisateur.ROLE_ADMIN:
        return ["Dashboard", "Patients", "Medecins", "Receptionnistes", "Salles", "Rendez-vous", "Consultations", "Assistant"]
    if role == ProfilUtilisateur.ROLE_MEDECIN:
        return ["Dashboard", "Planning", "Patients", "Consultations", "Assistant"]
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


def serialize_authenticated_user(user, role):
    medecin_id = None
    if role == ProfilUtilisateur.ROLE_MEDECIN:
        medecin_id = user.fiche_medecin.id
    return {
        "id": user.id,
        "role": role,
        "title": title_for_role(role),
        "email": user.email or user.username,
        "name": user.get_full_name() or user.username,
        "medecin_id": medecin_id,
        "menu": menu_for_role(role),
    }


@csrf_exempt
@ensure_csrf_cookie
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

    if role == ProfilUtilisateur.ROLE_MEDECIN:
        if not hasattr(user, "fiche_medecin") or not user.fiche_medecin.actif:
            return JsonResponse({"error": "Compte medecin non lie a une fiche medecin active."}, status=403)

    auth_login(request, user)

    return JsonResponse(serialize_authenticated_user(user, role))


def session_api(request):
    """Return the account associated with the current Django session cookie."""
    from accounts.access import role_for_user

    role = role_for_user(request.user)
    if not role:
        return JsonResponse({"error": "Session invalide ou expiree."}, status=401)
    return JsonResponse(serialize_authenticated_user(request.user, role))


def serialize_receptionniste(profile):
    user = profile.user
    return {
        "id": profile.id,
        "user": user.id,
        "nom": user.last_name,
        "prenom": user.first_name,
        "email": user.email or user.username,
        "telephone": profile.telephone,
        "adresse": profile.adresse,
        "actif": profile.actif and user.is_active,
        "has_login": True,
    }


def reception_duplicate_user(email, current_user_id=None):
    User = get_user_model()
    qs = User.objects.filter(email__iexact=email) | User.objects.filter(username__iexact=email)
    if current_user_id:
        qs = qs.exclude(pk=current_user_id)
    return qs.first()


def save_receptionniste(profile, data):
    is_new = profile.pk is None
    required = ["nom", "prenom", "email"]
    if is_new:
        required.append("password")

    missing = [field for field in required if not data.get(field)]
    if missing:
        return JsonResponse({"error": f"Champs obligatoires manquants: {', '.join(missing)}"}, status=400)

    email = normalize_email(data.get("email"))
    nom = normalize_text(data.get("nom"))
    prenom = normalize_text(data.get("prenom"))
    telephone = normalize_text(data.get("telephone", ""))
    adresse = data.get("adresse", "")
    actif = bool(data.get("actif", True))
    password = data.get("password") or ""
    password_confirm = data.get("password_confirm") or ""

    if password or password_confirm:
        if len(password) < 8:
            return JsonResponse({"error": "Le mot de passe doit contenir au moins 8 caracteres."}, status=400)
        if password != password_confirm:
            return JsonResponse({"error": "Les deux mots de passe ne correspondent pas."}, status=400)

    if is_new and not password:
        return JsonResponse({"error": "Le mot de passe est obligatoire pour creer le compte receptionniste."}, status=400)

    current_user_id = profile.user_id if profile.pk else None
    duplicate = reception_duplicate_user(email, current_user_id=current_user_id)
    if duplicate:
        return JsonResponse({"error": "Cet email est deja utilise par un autre compte."}, status=400)

    User = get_user_model()
    user = profile.user if profile.pk else User(username=email)
    user.username = email
    user.email = email
    user.first_name = prenom
    user.last_name = nom
    user.is_active = actif
    if password:
        user.set_password(password)

    try:
        with transaction.atomic():
            user.save()
            profile.user = user
            profile.role = ProfilUtilisateur.ROLE_RECEPTION
            profile.telephone = telephone
            profile.adresse = adresse
            profile.actif = actif
            profile.save()
    except IntegrityError as exc:
        return JsonResponse({"error": f"Impossible d'enregistrer le compte receptionniste: {exc}"}, status=400)

    return JsonResponse(serialize_receptionniste(profile), status=201 if is_new else 200)


@csrf_exempt
def receptionnistes_api(request, pk=None):
    if request.method == "GET":
        profiles = ProfilUtilisateur.objects.select_related("user").filter(
            role=ProfilUtilisateur.ROLE_RECEPTION
        ).order_by("user__last_name", "user__first_name")
        return JsonResponse([serialize_receptionniste(profile) for profile in profiles], safe=False)

    if request.method == "POST":
        data = read_json(request)
        if data is None:
            return JsonResponse({"error": "JSON invalide"}, status=400)
        return save_receptionniste(ProfilUtilisateur(), data)

    if request.method == "PUT" and pk:
        data = read_json(request)
        if data is None:
            return JsonResponse({"error": "JSON invalide"}, status=400)
        try:
            profile = ProfilUtilisateur.objects.select_related("user").get(
                pk=pk,
                role=ProfilUtilisateur.ROLE_RECEPTION,
            )
        except ProfilUtilisateur.DoesNotExist:
            return JsonResponse({"error": "Receptionniste introuvable"}, status=404)
        return save_receptionniste(profile, data)

    if request.method == "DELETE" and pk:
        try:
            profile = ProfilUtilisateur.objects.select_related("user").get(
                pk=pk,
                role=ProfilUtilisateur.ROLE_RECEPTION,
            )
        except ProfilUtilisateur.DoesNotExist:
            return JsonResponse({"error": "Receptionniste introuvable"}, status=404)
        profile.actif = False
        profile.save(update_fields=["actif", "date_modification"])
        profile.user.is_active = False
        profile.user.save(update_fields=["is_active"])
        return JsonResponse({"deleted": True})

    return JsonResponse({"error": "Methode non autorisee"}, status=405)
