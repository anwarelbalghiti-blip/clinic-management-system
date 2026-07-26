from datetime import timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone


TYPE_RDV_CREATION_PATIENT = "rdv_creation_patient"
TYPE_RDV_CREATION_MEDECIN = "rdv_creation_medecin"
TYPE_RDV_RAPPEL_PATIENT_24H = "rdv_rappel_patient_24h"


def _format_datetime(value):
    return timezone.localtime(value).strftime("%d/%m/%Y a %H:%M")


def _rdv_details(rdv):
    patient = rdv.patient
    medecin = rdv.medecin
    salle = rdv.salle
    lignes = [
        f"Patient : {patient.prenom} {patient.nom}",
        f"Medecin : Dr {medecin.prenom} {medecin.nom}",
        f"Specialite : {medecin.get_specialite_display() if hasattr(medecin, 'get_specialite_display') else medecin.specialite}",
        f"Date et heure : {_format_datetime(rdv.date_heure)}",
        f"Duree : {rdv.duree_minutes} minutes",
        f"Motif : {rdv.motif}",
    ]
    if salle:
        lignes.append(f"Salle : {salle.nom}")
    return "\n".join(lignes)


def send_email(*, to_email, subject, message, notification_type=None, rendezvous=None, user=None):
    to_email = (to_email or "").strip()
    dry_run = getattr(settings, "NOTIFICATIONS_DRY_RUN", True)
    from_email = getattr(settings, "DEFAULT_FROM_EMAIL", "")

    result = {
        "to": to_email,
        "subject": subject,
        "type": notification_type,
        "sent": False,
        "dry_run": dry_run,
        "error": "",
    }

    if not to_email:
        result["error"] = "Adresse e-mail manquante."
        return result

    if dry_run:
        return result

    if not from_email or not getattr(settings, "EMAIL_HOST_USER", "") or not getattr(settings, "EMAIL_HOST_PASSWORD", ""):
        result["error"] = "Configuration Gmail SMTP manquante: EMAIL_HOST_USER ou EMAIL_HOST_PASSWORD."
        return result

    try:
        sent_count = send_mail(
            subject=subject,
            message=message,
            from_email=from_email,
            recipient_list=[to_email],
            fail_silently=False,
        )
        result["sent"] = bool(sent_count)
        if not sent_count:
            result["error"] = "Django n'a envoye aucun e-mail."
    except Exception as exc:
        result["error"] = str(exc)
    return result


def send_rdv_created_notifications(rdv, *, user=None):
    details = _rdv_details(rdv)

    patient_subject = "Confirmation de votre rendez-vous"
    patient_message = (
        f"Bonjour {rdv.patient.prenom} {rdv.patient.nom},\n\n"
        "Votre rendez-vous a ete cree avec succes.\n\n"
        f"{details}\n\n"
        "Merci de vous presenter quelques minutes avant l'heure prevue."
    )

    medecin_subject = "Nouveau rendez-vous ajoute a votre planning"
    medecin_message = (
        f"Bonjour Dr {rdv.medecin.prenom} {rdv.medecin.nom},\n\n"
        "Un nouveau rendez-vous a ete ajoute a votre planning.\n\n"
        f"{details}"
    )

    return [
        send_email(
            to_email=rdv.patient.email,
            subject=patient_subject,
            message=patient_message,
            notification_type=TYPE_RDV_CREATION_PATIENT,
            rendezvous=rdv,
            user=user,
        ),
        send_email(
            to_email=rdv.medecin.email,
            subject=medecin_subject,
            message=medecin_message,
            notification_type=TYPE_RDV_CREATION_MEDECIN,
            rendezvous=rdv,
            user=user,
        ),
    ]


def send_patient_24h_reminder(rdv):
    subject = "Rappel de rendez-vous dans 24h"
    message = (
        f"Bonjour {rdv.patient.prenom} {rdv.patient.nom},\n\n"
        "Nous vous rappelons votre rendez-vous prevu dans environ 24h.\n\n"
        f"{_rdv_details(rdv)}\n\n"
        "Merci de vous presenter quelques minutes avant l'heure prevue."
    )
    return send_email(
        to_email=rdv.patient.email,
        subject=subject,
        message=message,
        notification_type=TYPE_RDV_RAPPEL_PATIENT_24H,
        rendezvous=rdv,
    )


def send_due_24h_patient_reminders():
    from rendezvous.models import RendezVous

    now = timezone.now()
    start = now + timedelta(hours=23, minutes=30)
    end = now + timedelta(hours=24, minutes=30)

    rendezvous = RendezVous.objects.select_related("patient", "medecin", "salle").filter(
        date_heure__gte=start,
        date_heure__lte=end,
        statut__in=[RendezVous.STATUT_PLANIFIE, RendezVous.STATUT_CONFIRME],
    )

    sent = 0
    for rdv in rendezvous:
        result = send_patient_24h_reminder(rdv)
        if result.get("sent") or result.get("dry_run"):
            sent += 1
    return sent