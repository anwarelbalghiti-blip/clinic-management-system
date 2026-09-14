import json
from datetime import datetime
from decimal import Decimal
from json import JSONDecodeError
from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from accounts.access import role_for_user, scoped_queryset
from rendezvous.models import RendezVous
from .models import Consultation, Ordonnance


def read_json(request):
    try:
        return json.loads(request.body.decode("utf-8")) if request.body else {}
    except (JSONDecodeError, UnicodeDecodeError):
        return None


def parse_datetime(value):
    if not value:
        return timezone.now()
    parsed = datetime.fromisoformat(value)
    if timezone.is_naive(parsed):
        parsed = timezone.make_aware(parsed, timezone.get_current_timezone())
    return parsed


def parse_decimal(value):
    return Decimal(str(value).replace(",", ".")) if value not in ("", None) else None


def serialize_ordonnance(consultation):
    ordonnance = getattr(consultation, "ordonnance", None)
    if not ordonnance:
        return None
    return {"id": ordonnance.id, "instructions_generales": ordonnance.instructions_generales}


def serialize_consultation(c):
    return {
        "id": c.id, "patient": c.patient_id, "patient_nom": str(c.patient),
        "medecin": c.medecin_id, "medecin_nom": str(c.medecin), "rendezvous": c.rendezvous_id,
        "rendezvous_statut": c.rendezvous.statut if c.rendezvous_id else "",
        "date_consultation": c.date_consultation.isoformat(),
        "date_fin_consultation": c.date_fin_consultation.isoformat() if c.date_fin_consultation else "",
        "motif": c.motif, "symptomes": c.symptomes, "examen_clinique": c.examen_clinique,
        "diagnostic": c.diagnostic, "tension_arterielle": c.tension_arterielle,
        "temperature": str(c.temperature or ""), "poids": str(c.poids or ""),
        "traitement": c.traitement, "recommandations": c.recommandations, "notes": c.notes,
        "terminee": c.terminee,
        "ordonnance": serialize_ordonnance(c),
    }


def fill_consultation(c, data):
    c.symptomes = data.get("symptomes", c.symptomes or "")
    c.examen_clinique = data.get("examen_clinique", c.examen_clinique or "")
    c.diagnostic = data.get("diagnostic", c.diagnostic or "")
    c.tension_arterielle = data.get("tension_arterielle", c.tension_arterielle or "")
    if "temperature" in data:
        c.temperature = parse_decimal(data.get("temperature"))
    if "poids" in data:
        c.poids = parse_decimal(data.get("poids"))
    c.traitement = data.get("traitement", c.traitement or "")
    c.recommandations = data.get("recommandations", c.recommandations or "")
    c.notes = data.get("notes", c.notes or "")


def consultation_is_finalized(consultation):
    return consultation.terminee or (
        consultation.rendezvous_id and consultation.rendezvous.statut == RendezVous.STATUT_TERMINE
    )


def save_consultation(c, data):
    if c.pk and consultation_is_finalized(c):
        return JsonResponse({"error": "Cette consultation terminee est en lecture seule."}, status=400)
    required = ["patient", "medecin", "date_consultation", "motif"]
    missing = [field for field in required if not data.get(field)]
    if missing:
        return JsonResponse({"error": f"Champs obligatoires manquants: {', '.join(missing)}"}, status=400)
    c.patient_id = data["patient"]
    c.medecin_id = data["medecin"]
    c.rendezvous_id = data.get("rendezvous") or c.rendezvous_id
    c.date_consultation = parse_datetime(data["date_consultation"])
    c.motif = data["motif"]
    fill_consultation(c, data)
    c.save()
    return JsonResponse(serialize_consultation(c), status=201)


def doctor_can_assign_consultation(request, data):
    """Keep doctors bound to their own practitioner record on direct writes."""
    if role_for_user(request.user) != "medecin":
        return True
    return str(data.get("medecin")) == str(request.user.fiche_medecin.pk)


@csrf_exempt
def consultations_api(request, pk=None):
    if request.method == "GET":
        qs = scoped_queryset(
            Consultation.objects.select_related("patient", "medecin", "rendezvous").prefetch_related("ordonnance"),
            request.user,
        )
        medecin_id = request.GET.get("medecin_id")
        patient_id = request.GET.get("patient_id")
        if medecin_id:
            qs = qs.filter(medecin_id=medecin_id)
        if patient_id:
            qs = qs.filter(patient_id=patient_id)
        if pk:
            try:
                return JsonResponse(serialize_consultation(qs.get(pk=pk)))
            except Consultation.DoesNotExist:
                return JsonResponse({"error": "Consultation introuvable"}, status=404)
        return JsonResponse([serialize_consultation(c) for c in qs], safe=False)
    if request.method == "POST":
        if role_for_user(request.user) == "medecin":
            return JsonResponse(
                {"error": "Le medecin doit demarrer une consultation depuis un rendez-vous valide."},
                status=403,
            )
        data = read_json(request)
        if data is None:
            return JsonResponse({"error": "JSON invalide"}, status=400)
        if not doctor_can_assign_consultation(request, data):
            return JsonResponse({"error": "Acces refuse pour ce medecin."}, status=403)
        return save_consultation(Consultation(), data)
    if request.method == "PUT" and pk:
        data = read_json(request)
        if data is None:
            return JsonResponse({"error": "JSON invalide"}, status=400)
        try:
            c = scoped_queryset(Consultation.objects.select_related("rendezvous"), request.user).get(pk=pk)
        except Consultation.DoesNotExist:
            return JsonResponse({"error": "Consultation introuvable"}, status=404)
        if not doctor_can_assign_consultation(request, data):
            return JsonResponse({"error": "Acces refuse pour ce medecin."}, status=403)
        response = save_consultation(c, data)
        if response.status_code < 400:
            response.status_code = 200
        return response
    if request.method == "DELETE" and pk:
        try:
            c = scoped_queryset(Consultation.objects.select_related("rendezvous"), request.user).get(pk=pk)
        except Consultation.DoesNotExist:
            return JsonResponse({"error": "Consultation introuvable"}, status=404)
        if consultation_is_finalized(c):
            return JsonResponse({"error": "Cette consultation terminee ne peut pas etre supprimee."}, status=400)
        c.delete()
        return JsonResponse({"deleted": True})
    return JsonResponse({"error": "Methode non autorisee"}, status=405)


@csrf_exempt
@transaction.atomic
def consultation_from_rendezvous_api(request, rdv_id):
    if request.method != "POST":
        return JsonResponse({"error": "Methode non autorisee"}, status=405)
    try:
        rdv = scoped_queryset(
            RendezVous.objects.select_for_update().select_related("patient", "medecin"),
            request.user,
        ).get(pk=rdv_id)
    except RendezVous.DoesNotExist:
        return JsonResponse({"error": "Rendez-vous introuvable."}, status=404)
    if rdv.statut not in (RendezVous.STATUT_PATIENT_ARRIVE, RendezVous.STATUT_EN_CONSULTATION):
        return JsonResponse({"error": "La consultation peut commencer seulement apres l'arrivee du patient."}, status=400)
    if rdv.archived:
        return JsonResponse({"error": "Ce rendez-vous est archive et en lecture seule."}, status=400)
    with transaction.atomic():
        if rdv.statut == RendezVous.STATUT_EN_CONSULTATION:
            c = Consultation.objects.filter(rendezvous=rdv).first()
            if not c:
                return JsonResponse({"error": "Consultation en cours introuvable pour ce rendez-vous."}, status=400)
            if c.terminee:
                return JsonResponse({"error": "Cette consultation est deja terminee."}, status=400)
            return JsonResponse(serialize_consultation(c), status=200)
        c, created = Consultation.objects.get_or_create(
            rendezvous=rdv,
            defaults={"patient": rdv.patient, "medecin": rdv.medecin, "date_consultation": timezone.now(), "motif": rdv.motif},
        )
        if c.terminee:
            return JsonResponse({"error": "Cette consultation est deja terminee."}, status=400)
        rdv.statut = RendezVous.STATUT_EN_CONSULTATION
        rdv.save(update_fields=["statut", "date_modification"])
    return JsonResponse(serialize_consultation(c), status=201 if created else 200)


@csrf_exempt
def consultation_terminer_api(request, pk):
    if request.method not in ["POST", "PUT"]:
        return JsonResponse({"error": "Methode non autorisee"}, status=405)
    data = read_json(request)
    if data is None:
        return JsonResponse({"error": "JSON invalide"}, status=400)
    try:
        c = scoped_queryset(
            Consultation.objects.select_related("rendezvous", "patient", "medecin"),
            request.user,
        ).get(pk=pk)
    except Consultation.DoesNotExist:
        return JsonResponse({"error": "Consultation introuvable"}, status=404)
    with transaction.atomic():
        if consultation_is_finalized(c):
            return JsonResponse({"error": "Cette consultation est deja terminee."}, status=400)
        fill_consultation(c, data)
        c.terminee = True
        c.date_fin_consultation = timezone.now()
        c.save()
        ordonnance_text = data.get("ordonnance", "") or data.get("instructions_generales", "")
        if ordonnance_text:
            ordonnance, _ = Ordonnance.objects.get_or_create(consultation=c)
            ordonnance.instructions_generales = ordonnance_text
            ordonnance.save()
        if c.rendezvous_id:
            c.rendezvous.statut = RendezVous.STATUT_TERMINE
            c.rendezvous.save(update_fields=["statut", "date_modification"])
    return JsonResponse(serialize_consultation(c), status=200)
