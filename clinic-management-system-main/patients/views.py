from accounts.access import role_for_user, scoped_queryset
import json
from datetime import date
from json import JSONDecodeError

from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt

from .models import Patient, validate_cin


def parse_date(value):
    if isinstance(value, date):
        return value
    if isinstance(value, str) and value:
        return date.fromisoformat(value)
    return None


def serialize_date(value):
    parsed = parse_date(value)
    return parsed.isoformat() if parsed else ""


def serialize_patient(patient):
    return {
        "id": patient.id,
        "nom": patient.nom,
        "prenom": patient.prenom,
        "date_naissance": serialize_date(patient.date_naissance),
        "sexe": patient.sexe,
        "telephone": patient.telephone,
        "email": patient.email,
        "numero_identite": patient.numero_identite or "",
        "groupe_sanguin": patient.groupe_sanguin or "",
        "adresse": patient.adresse,
        "allergies": patient.allergies,
        "antecedents": patient.antecedents,
        "traitements_en_cours": patient.traitements_en_cours,
        "actif": patient.actif,
    }


def read_json(request):
    try:
        return json.loads(request.body.decode("utf-8"))
    except (JSONDecodeError, UnicodeDecodeError):
        return None



def apply_patient_data(patient, data):
    required_fields = ["nom", "prenom", "date_naissance", "sexe", "numero_identite"]
    missing = [field for field in required_fields if not data.get(field)]
    if missing:
        labels = {"numero_identite": "CIN"}
        missing_labels = [labels.get(field, field) for field in missing]
        return JsonResponse({"error": f"Champs obligatoires manquants: {', '.join(missing_labels)}"}, status=400)

    try:
        patient.date_naissance = parse_date(data["date_naissance"])
    except ValueError:
        return JsonResponse({"error": "Date naissance invalide. Format attendu: YYYY-MM-DD"}, status=400)

    try:
        cin = validate_cin(data.get("numero_identite"))
    except ValidationError as exc:
        return JsonResponse({"error": exc.messages[0] if exc.messages else "CIN invalide."}, status=400)

    duplicate = Patient.objects.filter(numero_identite__iexact=cin)
    if patient.pk:
        duplicate = duplicate.exclude(pk=patient.pk)
    if duplicate.exists():
        return JsonResponse({"error": "Ce CIN existe deja pour un autre patient."}, status=400)

    patient.nom = data["nom"]
    patient.prenom = data["prenom"]
    patient.sexe = data["sexe"]
    patient.telephone = data.get("telephone", "")
    patient.email = data.get("email", "")
    patient.numero_identite = cin
    patient.groupe_sanguin = data.get("groupe_sanguin", "")
    patient.adresse = data.get("adresse", "")
    patient.allergies = data.get("allergies", "")
    patient.antecedents = data.get("antecedents", "")
    patient.traitements_en_cours = data.get("traitements_en_cours", "")
    patient.actif = data.get("actif", True)

    try:
        patient.save()
    except IntegrityError:
        return JsonResponse({"error": "Ce CIN existe deja pour un autre patient."}, status=400)

    return JsonResponse(serialize_patient(patient), status=201)


@csrf_exempt
def patients_api(request, pk=None):
    if request.method == "GET":
        patients = scoped_queryset(Patient.objects.all(), request.user).all()
        return JsonResponse([serialize_patient(patient) for patient in patients], safe=False)

    if request.method == "POST":
        data = read_json(request)
        if data is None:
            return JsonResponse({"error": "JSON invalide"}, status=400)
        return apply_patient_data(Patient(), data)

    if request.method == "PUT" and pk:
        data = read_json(request)
        if data is None:
            return JsonResponse({"error": "JSON invalide"}, status=400)
        try:
            patient = scoped_queryset(Patient.objects.all(), request.user).get(pk=pk)
        except Patient.DoesNotExist:
            return JsonResponse({"error": "Patient introuvable"}, status=404)
        response = apply_patient_data(patient, data)
        if response.status_code == 201:
            response.status_code = 200
        return response

    if request.method == "DELETE" and pk:
        try:
            scoped_queryset(Patient.objects.all(), request.user).get(pk=pk).delete()
        except Patient.DoesNotExist:
            return JsonResponse({"error": "Patient introuvable"}, status=404)
        return JsonResponse({"deleted": True})

    return JsonResponse({"error": "Methode non autorisee"}, status=405)
