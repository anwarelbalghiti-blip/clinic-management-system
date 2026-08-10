import json
from json import JSONDecodeError

from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt

from .models import Medecin
from .services import normalize_email, normalize_text, sync_medecin_user


def read_json(request):
    try:
        return json.loads(request.body.decode("utf-8"))
    except (JSONDecodeError, UnicodeDecodeError):
        return None


def serialize_errors(errors):
    if isinstance(errors, dict):
        return " ".join(str(value) for value in errors.values())
    return str(errors)


def serialize_medecin(medecin):
    return {
        "id": medecin.id,
        "user": medecin.user_id,
        "nom": medecin.nom,
        "prenom": medecin.prenom,
        "specialite": medecin.specialite,
        "numero_ordre": medecin.numero_ordre,
        "telephone": medecin.telephone,
        "email": medecin.email,
        "adresse_cabinet": medecin.adresse_cabinet,
        "actif": medecin.actif,
        "has_login": bool(medecin.user_id),
    }


def save_medecin(medecin, data):
    is_new = medecin.pk is None
    required = ["nom", "prenom", "specialite", "numero_ordre", "email"]
    if is_new:
        required.append("password")

    missing = [field for field in required if not data.get(field)]
    if missing:
        return JsonResponse({"error": f"Champs obligatoires manquants: {', '.join(missing)}"}, status=400)

    password = data.get("password") or ""
    password_confirm = data.get("password_confirm") or ""
    if password or password_confirm:
        if len(password) < 8:
            return JsonResponse({"error": "Le mot de passe doit contenir au moins 8 caracteres."}, status=400)
        if password != password_confirm:
            return JsonResponse({"error": "Les deux mots de passe ne correspondent pas."}, status=400)

    medecin.nom = normalize_text(data["nom"])
    medecin.prenom = normalize_text(data["prenom"])
    medecin.specialite = data["specialite"]
    medecin.numero_ordre = normalize_text(data["numero_ordre"])
    medecin.telephone = normalize_text(data.get("telephone", ""))
    medecin.email = normalize_email(data.get("email", ""))
    medecin.adresse_cabinet = data.get("adresse_cabinet", "")
    medecin.actif = data.get("actif", True)

    try:
        with transaction.atomic():
            medecin.save()
            user, errors = sync_medecin_user(
                medecin,
                password=data.get("password") or None,
                require_password=is_new or medecin.user_id is None,
            )
            if errors:
                transaction.set_rollback(True)
                return JsonResponse({"error": serialize_errors(errors), "fields": errors}, status=400)
    except IntegrityError as exc:
        return JsonResponse({"error": f"Donnee medecin dupliquee ou invalide: {exc}"}, status=400)

    return JsonResponse(serialize_medecin(medecin), status=201 if is_new else 200)


@csrf_exempt
def medecins_api(request, pk=None):
    if request.method == "GET":
        medecins = Medecin.objects.select_related("user").all()
        return JsonResponse([serialize_medecin(medecin) for medecin in medecins], safe=False)

    if request.method == "POST":
        data = read_json(request)
        if data is None:
            return JsonResponse({"error": "JSON invalide"}, status=400)
        return save_medecin(Medecin(), data)

    if request.method == "PUT" and pk:
        data = read_json(request)
        if data is None:
            return JsonResponse({"error": "JSON invalide"}, status=400)
        try:
            medecin = Medecin.objects.get(pk=pk)
        except Medecin.DoesNotExist:
            return JsonResponse({"error": "Medecin introuvable"}, status=404)
        return save_medecin(medecin, data)

    if request.method == "DELETE" and pk:
        try:
            medecin = Medecin.objects.get(pk=pk)
        except Medecin.DoesNotExist:
            return JsonResponse({"error": "Medecin introuvable"}, status=404)
        if medecin.user_id:
            medecin.user.is_active = False
            medecin.user.save(update_fields=["is_active"])
        medecin.delete()
        return JsonResponse({"deleted": True})

    return JsonResponse({"error": "Methode non autorisee"}, status=405)
