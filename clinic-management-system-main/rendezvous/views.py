from datetime import datetime

from django.db import transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from accounts.access import scoped_queryset
from consultations.models import Consultation

from .models import RendezVous
from .serializers import RendezVousSerializer
from .services import find_rdv_conflict, get_available_salles, medecin_is_available


def first_error(errors):
    if isinstance(errors, dict):
        for value in errors.values():
            if isinstance(value, list) and value:
                return str(value[0])
            if isinstance(value, dict):
                return first_error(value)
            return str(value)
    return str(errors)


def parse_datetime_param(value):
    if not value:
        return None
    parsed = datetime.fromisoformat(value)
    if timezone.is_naive(parsed):
        parsed = timezone.make_aware(parsed, timezone.get_current_timezone())
    return parsed


def safe_send_rdv_created_notifications(rendezvous, user=None):
    try:
        from notifications.services import print_notification_results, send_rdv_created_notifications

        results = send_rdv_created_notifications(rendezvous, user=user)
        print_notification_results(results)
    except Exception as exc:
        # La creation du rendez-vous ne doit pas echouer si l'envoi mail est indisponible.
        print(f"[NOTIFICATION] ERROR | exception={exc}")


def consultation_history_payload(rendezvous_items, user, now):
    """Add each patient's existing consultation history to appointment responses.

    A finished appointment is archived by ``RendezVous.is_archived``; no duplicate
    archive record is created. Doctors receive only records in their existing
    scoped queryset. Receptionists receive the count but not clinical reports.
    """
    items = list(rendezvous_items)
    patient_ids = {item.patient_id for item in items}
    consultations_by_patient = {patient_id: [] for patient_id in patient_ids}

    if patient_ids:
        consultations = scoped_queryset(
            Consultation.objects.select_related("medecin").prefetch_related("ordonnance"),
            user,
        ).filter(patient_id__in=patient_ids)
        for consultation in consultations:
            consultations_by_patient[consultation.patient_id].append(consultation)

    is_receptionist = getattr(getattr(user, "profil_clinique", None), "role", None) == "reception"
    payload = []
    for rendezvous in items:
        data = RendezVousSerializer(rendezvous, context={"now": now}).data
        history = consultations_by_patient.get(rendezvous.patient_id, [])
        if rendezvous.is_archived(now):
            data["consultation_count"] = len(history)
        if rendezvous.is_archived(now) and not is_receptionist:
            data["consultation_history"] = [
                {
                    "id": consultation.id,
                    "date_consultation": consultation.date_consultation.isoformat(),
                    "date_fin_consultation": consultation.date_fin_consultation.isoformat() if consultation.date_fin_consultation else "",
                    "medecin_nom": str(consultation.medecin),
                    "motif": consultation.motif,
                    "diagnostic": consultation.diagnostic,
                    "traitement": consultation.traitement,
                    "recommandations": consultation.recommandations,
                    "compte_rendu": consultation.examen_clinique,
                    "notes": consultation.notes,
                }
                for consultation in history
            ]
        payload.append(data)
    return payload


@api_view(["GET", "POST", "PUT", "DELETE"])
def rendezvous_api(request, pk=None):
    if request.method == "GET":
        qs = scoped_queryset(
            RendezVous.objects.select_related("patient", "medecin", "salle"),
            request.user,
        )
        medecin_id = request.GET.get("medecin_id")
        if medecin_id:
            qs = qs.filter(medecin_id=medecin_id)

        if pk:
            try:
                rdv = qs.get(pk=pk)
            except RendezVous.DoesNotExist:
                return Response({"error": "Rendez-vous introuvable."}, status=status.HTTP_404_NOT_FOUND)
            return Response(consultation_history_payload([rdv], request.user, timezone.now())[0])

        now = timezone.now()
        archive_filter = request.GET.get("archived")
        if archive_filter not in (None, "true", "false"):
            return Response({"error": "archived doit valoir true ou false."}, status=400)
        if archive_filter is not None:
            qs = [rdv for rdv in qs if rdv.is_archived(now) == (archive_filter == "true")]
        if request.GET.get("filter") == "actifs":
            qs = [rdv for rdv in qs if not rdv.is_archived(now) and rdv.statut not in (
                RendezVous.STATUT_TERMINE, RendezVous.STATUT_ANNULE, RendezVous.STATUT_ABSENT,
            )]
        return Response(consultation_history_payload(qs, request.user, now))

    if request.method == "POST":
        serializer = RendezVousSerializer(data=request.data)
        if serializer.is_valid():
            rdv = serializer.save()
            safe_send_rdv_created_notifications(rdv, user=request.user if request.user.is_authenticated else None)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response({"error": first_error(serializer.errors), "fields": serializer.errors}, status=status.HTTP_400_BAD_REQUEST)

    try:
        rdv = scoped_queryset(RendezVous.objects.all(), request.user).get(pk=pk)
    except RendezVous.DoesNotExist:
        return Response({"error": "Rendez-vous introuvable."}, status=status.HTTP_404_NOT_FOUND)

    if request.method == "PUT":
        serializer = RendezVousSerializer(rdv, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response({"error": first_error(serializer.errors), "fields": serializer.errors}, status=status.HTTP_400_BAD_REQUEST)

    if request.method == "DELETE":
        if rdv.archived:
            return Response({"error": "Ce rendez-vous est archive et en lecture seule."}, status=400)
        rdv.delete()
        return Response({"deleted": True})

    return Response({"error": "Methode non autorisee."}, status=status.HTTP_405_METHOD_NOT_ALLOWED)


@api_view(["GET"])
def rendezvous_verifier_api(request):
    from medecins.models import Medecin

    date_heure = parse_datetime_param(request.GET.get("date_heure"))
    duree_minutes = int(request.GET.get("duree_minutes") or 30)
    medecin_id = request.GET.get("medecin")
    patient_id = request.GET.get("patient")
    salle_id = request.GET.get("salle")
    type_salle_requis = request.GET.get("type_salle_requis")
    exclude_rdv_id = request.GET.get("exclude_rdv_id")

    if not date_heure:
        return Response({"available": False, "error": "Date et heure obligatoires."}, status=status.HTTP_400_BAD_REQUEST)

    if medecin_id:
        try:
            medecin = Medecin.objects.get(pk=medecin_id)
        except Medecin.DoesNotExist:
            return Response({"available": False, "error": "Medecin introuvable."}, status=status.HTTP_404_NOT_FOUND)
        if not medecin_is_available(medecin, date_heure, duree_minutes):
            return Response({"available": False, "error": "Le medecin n'est pas disponible a cette heure."})

        conflict = find_rdv_conflict(
            medecin_id=medecin_id,
            date_heure=date_heure,
            duree_minutes=duree_minutes,
            exclude_pk=exclude_rdv_id,
        )
        if conflict:
            return Response({"available": False, "error": "Le medecin est deja occupe sur ce creneau."})

    if patient_id:
        conflict = find_rdv_conflict(
            patient_id=patient_id,
            date_heure=date_heure,
            duree_minutes=duree_minutes,
            exclude_pk=exclude_rdv_id,
        )
        if conflict:
            return Response({"available": False, "error": "Le patient possede deja un rendez-vous a cette heure."})

    if salle_id:
        from salles.models import Salle

        try:
            salle = Salle.objects.get(pk=salle_id)
        except Salle.DoesNotExist:
            return Response({"available": False, "error": "Salle introuvable."}, status=status.HTTP_404_NOT_FOUND)

        if salle.etat != Salle.ETAT_DISPONIBLE:
            return Response({"available": False, "error": "Cette salle n'est pas disponible."})
        if type_salle_requis and salle.type_salle != type_salle_requis:
            return Response({"available": False, "error": "Cette salle n'est pas compatible avec le type de rendez-vous."})

        conflict = find_rdv_conflict(
            salle_id=salle_id,
            date_heure=date_heure,
            duree_minutes=duree_minutes,
            exclude_pk=exclude_rdv_id,
        )
        if conflict:
            return Response({"available": False, "error": "Cette salle est deja reservee sur ce creneau."})

    salles = get_available_salles(
        date_heure=date_heure,
        duree_minutes=duree_minutes,
        type_salle_requis=type_salle_requis,
        exclude_rdv_id=exclude_rdv_id,
    )
    if not salles.exists():
        return Response({"available": False, "error": "Aucune salle disponible pour ce creneau."})

    return Response({"available": True, "error": "", "salles_count": salles.count()})


@api_view(["POST"])
@transaction.atomic
def rendezvous_action_api(request, pk, action):
    try:
        rdv = scoped_queryset(
            RendezVous.objects.select_for_update(of=("self",)).select_related("patient", "medecin", "salle"),
            request.user,
        ).get(pk=pk)
    except RendezVous.DoesNotExist:
        return Response({"error": "Rendez-vous introuvable."}, status=status.HTTP_404_NOT_FOUND)

    if rdv.archived:
        return Response({"error": "Ce rendez-vous est archive et en lecture seule."}, status=400)

    if action == "confirmer":
        if rdv.statut != RendezVous.STATUT_PLANIFIE:
            return Response({"error": "Seul un rendez-vous planifie peut etre confirme."}, status=status.HTTP_400_BAD_REQUEST)
        rdv.statut = RendezVous.STATUT_CONFIRME
    elif action == "patient-arrive":
        if rdv.statut not in [RendezVous.STATUT_PLANIFIE, RendezVous.STATUT_CONFIRME]:
            return Response({"error": "L'arrivee patient est possible uniquement pour un rendez-vous planifie ou confirme."}, status=status.HTTP_400_BAD_REQUEST)
        rdv.statut = RendezVous.STATUT_PATIENT_ARRIVE
    elif action == "annuler":
        if rdv.statut in [RendezVous.STATUT_TERMINE, RendezVous.STATUT_EN_CONSULTATION]:
            return Response({"error": "Impossible d'annuler un rendez-vous deja en consultation ou termine."}, status=status.HTTP_400_BAD_REQUEST)
        rdv.statut = RendezVous.STATUT_ANNULE
    elif action == "absent":
        if rdv.statut not in [RendezVous.STATUT_PLANIFIE, RendezVous.STATUT_CONFIRME, RendezVous.STATUT_PATIENT_ARRIVE]:
            return Response({"error": "Impossible de marquer ce rendez-vous comme absent."}, status=status.HTTP_400_BAD_REQUEST)
        rdv.statut = RendezVous.STATUT_ABSENT
    else:
        return Response({"error": "Action rendez-vous inconnue."}, status=status.HTTP_404_NOT_FOUND)

    rdv.save(update_fields=["statut", "date_modification"])
    return Response(RendezVousSerializer(rdv).data)
