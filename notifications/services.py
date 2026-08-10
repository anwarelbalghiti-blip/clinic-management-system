import html
import json
from datetime import timedelta
from urllib import error, request

from django.conf import settings
from django.utils import timezone


TYPE_RDV_CREATION_PATIENT = "rdv_creation_patient"
TYPE_RDV_CREATION_MEDECIN = "rdv_creation_medecin"
TYPE_RDV_RAPPEL_PATIENT_24H = "rdv_rappel_patient_24h"


def _format_datetime(value):
    return timezone.localtime(value).strftime("%d/%m/%Y a %H:%M")


def _safe(value, default="-"):
    value = "" if value is None else str(value).strip()
    return value or default


def _specialite_label(medecin):
    if hasattr(medecin, "get_specialite_display"):
        return medecin.get_specialite_display()
    return _safe(getattr(medecin, "specialite", ""))


def _rdv_lines(rdv):
    patient = rdv.patient
    medecin = rdv.medecin
    salle = rdv.salle
    lines = [
        ("Patient", f"{patient.prenom} {patient.nom}"),
        ("Medecin", f"Dr {medecin.prenom} {medecin.nom}"),
        ("Specialite", _specialite_label(medecin)),
        ("Date et heure", _format_datetime(rdv.date_heure)),
        ("Duree", f"{rdv.duree_minutes} minutes"),
        ("Motif", rdv.motif),
        ("Salle", salle.nom if salle else "Non renseignee"),
    ]
    return [(label, _safe(value)) for label, value in lines]


def _rdv_details_text(rdv):
    return "\n".join(f"- {label} : {value}" for label, value in _rdv_lines(rdv))


def _rdv_details_html(rdv):
    rows = "\n".join(
        f"<tr><th>{html.escape(label)}</th><td>{html.escape(value)}</td></tr>"
        for label, value in _rdv_lines(rdv)
    )
    return f"""
    <table style="border-collapse:collapse;width:100%;max-width:640px">
      {rows}
    </table>
    """


def _html_email(title, intro, rdv, outro):
    return f"""
    <div style="font-family:Arial,sans-serif;line-height:1.6;color:#111827">
      <h2 style="margin:0 0 12px;color:#1f2937">{html.escape(title)}</h2>
      <p>{html.escape(intro)}</p>
      {_rdv_details_html(rdv)}
      <p>{html.escape(outro)}</p>
    </div>
    """


def send_email(*, to_email, subject, message, html_message=None, notification_type=None, rendezvous=None, user=None):
    to_email = (to_email or "").strip()
    dry_run = getattr(settings, "NOTIFICATIONS_DRY_RUN", True)
    api_key = getattr(settings, "SENDGRID_API_KEY", "")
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

    if not api_key or not from_email:
        result["error"] = "Configuration SendGrid manquante: SENDGRID_API_KEY ou DEFAULT_FROM_EMAIL."
        return result

    content = [{"type": "text/plain", "value": message}]
    if html_message:
        content.append({"type": "text/html", "value": html_message})

    payload = {
        "personalizations": [{"to": [{"email": to_email}]}],
        "from": {"email": from_email},
        "subject": subject,
        "content": content,
    }

    req = request.Request(
        "https://api.sendgrid.com/v3/mail/send",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with request.urlopen(req, timeout=20) as response:
            result["sent"] = 200 <= response.status < 300
            return result
    except error.HTTPError as exc:
        details = exc.read().decode("utf-8", errors="replace")
        result["error"] = f"HTTP {exc.code}: {details}"
    except Exception as exc:
        result["error"] = str(exc)
    return result


def send_rdv_created_notifications(rdv, *, user=None):
    details = _rdv_details_text(rdv)
    rdv_date = _format_datetime(rdv.date_heure)

    patient_subject = f"Confirmation rendez-vous - {rdv_date}"
    patient_intro = "Votre rendez-vous a ete cree avec succes."
    patient_outro = "Merci de vous presenter quelques minutes avant l'heure prevue."
    patient_message = (
        f"Bonjour {rdv.patient.prenom} {rdv.patient.nom},\n\n"
        f"{patient_intro}\n\n"
        f"Informations du rendez-vous :\n{details}\n\n"
        f"{patient_outro}"
    )

    medecin_subject = f"Nouveau rendez-vous - {rdv_date}"
    medecin_intro = "Un nouveau rendez-vous a ete ajoute a votre planning."
    medecin_outro = "Merci de consulter votre interface medecin pour le suivi du dossier."
    medecin_message = (
        f"Bonjour Dr {rdv.medecin.prenom} {rdv.medecin.nom},\n\n"
        f"{medecin_intro}\n\n"
        f"Informations du rendez-vous :\n{details}\n\n"
        f"{medecin_outro}"
    )

    return [
        send_email(
            to_email=rdv.patient.email,
            subject=patient_subject,
            message=patient_message,
            html_message=_html_email(patient_subject, patient_intro, rdv, patient_outro),
            notification_type=TYPE_RDV_CREATION_PATIENT,
            rendezvous=rdv,
            user=user,
        ),
        send_email(
            to_email=rdv.medecin.email,
            subject=medecin_subject,
            message=medecin_message,
            html_message=_html_email(medecin_subject, medecin_intro, rdv, medecin_outro),
            notification_type=TYPE_RDV_CREATION_MEDECIN,
            rendezvous=rdv,
            user=user,
        ),
    ]


def send_patient_24h_reminder(rdv):
    details = _rdv_details_text(rdv)
    subject = f"Rappel rendez-vous dans 24h - {_format_datetime(rdv.date_heure)}"
    intro = "Nous vous rappelons votre rendez-vous prevu dans environ 24h."
    outro = "Merci de vous presenter quelques minutes avant l'heure prevue."
    message = (
        f"Bonjour {rdv.patient.prenom} {rdv.patient.nom},\n\n"
        f"{intro}\n\n"
        f"Informations du rendez-vous :\n{details}\n\n"
        f"{outro}"
    )
    return send_email(
        to_email=rdv.patient.email,
        subject=subject,
        message=message,
        html_message=_html_email(subject, intro, rdv, outro),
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


def print_notification_results(results):
    for result in results:
        status = "OK" if result.get("sent") else ("DRY_RUN" if result.get("dry_run") else "ERROR")
        print(
            f"[NOTIFICATION] {status} | type={result.get('type')} | to={result.get('to')} | "
            f"subject={result.get('subject')} | error={result.get('error')}"
        )