from datetime import timedelta

from django.utils import timezone

from salles.models import Salle


BLOCKING_STATUSES = ["planifie", "confirme"]


def normalize_datetime(value):
    if timezone.is_naive(value):
        return timezone.make_aware(value, timezone.get_current_timezone())
    return value


def interval_end(date_heure, duree_minutes):
    return normalize_datetime(date_heure) + timedelta(minutes=int(duree_minutes or 30))


def intervals_overlap(start_a, end_a, start_b, end_b):
    return start_a < end_b and start_b < end_a


def medecin_is_available(medecin, date_heure, duree_minutes=30):
    start = normalize_datetime(date_heure)
    end = interval_end(start, duree_minutes)

    working_days = {
        int(day.strip())
        for day in (medecin.jours_travail or "").split(",")
        if day.strip().isdigit()
    }
    if working_days and start.weekday() not in working_days:
        return False

    if start.date() != end.date():
        return False

    return medecin.heure_debut_travail <= start.time() and end.time() <= medecin.heure_fin_travail


def find_rdv_conflict(*, medecin_id=None, patient_id=None, salle_id=None, date_heure=None, duree_minutes=30, exclude_pk=None):
    from .models import RendezVous

    start = normalize_datetime(date_heure)
    end = interval_end(start, duree_minutes)

    qs = RendezVous.objects.filter(date_heure__date=start.date(), statut__in=BLOCKING_STATUSES)
    if exclude_pk:
        qs = qs.exclude(pk=exclude_pk)
    if medecin_id:
        qs = qs.filter(medecin_id=medecin_id)
    if patient_id:
        qs = qs.filter(patient_id=patient_id)
    if salle_id:
        qs = qs.filter(salle_id=salle_id)

    for rdv in qs:
        rdv_start = normalize_datetime(rdv.date_heure)
        rdv_end = interval_end(rdv_start, rdv.duree_minutes)
        if intervals_overlap(start, end, rdv_start, rdv_end):
            return rdv

    return None


def get_available_salles(*, date_heure, duree_minutes=30, type_salle_requis=None, exclude_rdv_id=None):
    salles = Salle.objects.filter(etat=Salle.ETAT_DISPONIBLE)
    if type_salle_requis:
        salles = salles.filter(type_salle=type_salle_requis)

    available_ids = []
    for salle in salles:
        conflict = find_rdv_conflict(
            salle_id=salle.id,
            date_heure=date_heure,
            duree_minutes=duree_minutes,
            exclude_pk=exclude_rdv_id,
        )
        if conflict is None:
            available_ids.append(salle.id)

    return Salle.objects.filter(id__in=available_ids).order_by("nom")