import json
from datetime import datetime
from decimal import Decimal
from json import JSONDecodeError

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt

from .models import Consultation


def read_json(request):
    try:
        return json.loads(request.body.decode("utf-8"))
    except (JSONDecodeError, UnicodeDecodeError):
        return None


def parse_datetime(value):
    return datetime.fromisoformat(value)


def parse_decimal(value):
    return Decimal(value) if value not in ("", None) else None


def serialize_consultation(consultation):
    return {
        "id": consultation.id,
        "patient": consultation.patient_id,
        "patient_nom": str(consultation.patient),
        "medecin": consultation.medecin_id,
        "medecin_nom": str(consultation.medecin),
        "date_consultation": consultation.date_consultation.strftime("%Y-%m-%dT%H:%M"),
        "motif": consultation.motif,
        "symptomes": consultation.symptomes,
        "diagnostic": consultation.diagnostic,
        "tension_arterielle": consultation.tension_arterielle,
        "temperature": str(consultation.temperature or ""),
        "poids": str(consultation.poids or ""),
        "traitement": consultation.traitement,
        "recommandations": consultation.recommandations,
    }


def save_consultation(consultation, data):
    required = ["patient", "medecin", "date_consultation", "motif"]
    missing = [field for field in required if not data.get(field)]
    if missing:
        return JsonResponse({"error": f"Champs obligatoires manquants: {', '.join(missing)}"}, status=400)

    consultation.patient_id = data["patient"]
    consultation.medecin_id = data["medecin"]
    consultation.date_consultation = parse_datetime(data["date_consultation"])
    consultation.motif = data["motif"]
    consultation.symptomes = data.get("symptomes", "")
    consultation.diagnostic = data.get("diagnostic", "")
    consultation.tension_arterielle = data.get("tension_arterielle", "")
    consultation.temperature = parse_decimal(data.get("temperature"))
    consultation.poids = parse_decimal(data.get("poids"))
    consultation.traitement = data.get("traitement", "")
    consultation.recommandations = data.get("recommandations", "")
    consultation.save()
    return JsonResponse(serialize_consultation(consultation), status=201)


@csrf_exempt
def consultations_api(request, pk=None):
    if request.method == "GET":
        qs = Consultation.objects.select_related("patient", "medecin")
        medecin_id = request.GET.get("medecin_id")
        if medecin_id:
            qs = qs.filter(medecin_id=medecin_id)
        return JsonResponse([serialize_consultation(c) for c in qs], safe=False)

    if request.method == "POST":
        data = read_json(request)
        if data is None:
            return JsonResponse({"error": "JSON invalide"}, status=400)
        return save_consultation(Consultation(), data)

    if request.method == "PUT" and pk:
        data = read_json(request)
        if data is None:
            return JsonResponse({"error": "JSON invalide"}, status=400)
        try:
            consultation = Consultation.objects.get(pk=pk)
        except Consultation.DoesNotExist:
            return JsonResponse({"error": "Consultation introuvable"}, status=404)
        response = save_consultation(consultation, data)
        response.status_code = 200
        return response

    if request.method == "DELETE" and pk:
        try:
            Consultation.objects.get(pk=pk).delete()
        except Consultation.DoesNotExist:
            return JsonResponse({"error": "Consultation introuvable"}, status=404)
        return JsonResponse({"deleted": True})

    return JsonResponse({"error": "Methode non autorisee"}, status=405)
