import re
import unicodedata
from datetime import datetime, time, timedelta

from django.db.models import Q
from django.utils import timezone
from django.utils.dateparse import parse_date

from accounts.models import ProfilUtilisateur
from medecins.models import Medecin
from patients.models import Patient
from rendezvous.models import RendezVous
from salles.models import Salle

from .context import (
    append_conversation_turn,
    clear_pending_action,
    current_consultation,
    current_patient_name,
    get_pending_action,
    remember_consultation_context,
    remember_patient_context,
    set_pending_action,
)
from .llm import LLMUnavailable, generate_llm_reply
from .tools import execute_appointment_action, execute_chatbot_tool



ROLE_ADMIN = ProfilUtilisateur.ROLE_ADMIN
ROLE_MEDECIN = ProfilUtilisateur.ROLE_MEDECIN
ROLE_RECEPTION = ProfilUtilisateur.ROLE_RECEPTION

STOP_WORDS = {
    "je", "j", "veux", "voudrais", "besoin", "svp", "stp", "merci", "donne", "moi",
    "montre", "affiche", "voir", "trouve", "trouver", "cherche", "chercher", "recherche",
    "sur", "de", "du", "des", "le", "la", "les", "un", "une", "a", "au", "aux", "avec",
    "pour", "dans", "patient", "patients", "medecin", "medecins", "docteur", "doctor",
    "dr", "rendez", "vous", "rendezvous", "rdv", "planning", "consultation", "consultations",
    "salle", "salles", "cin",
    "bghit", "chno", "wach", "kayen", "kayn", "liya", "dyal", "lina", "had", "hada",
}

PRECISE_QUERY_STOP_WORDS = STOP_WORDS | {
    "donnez", "seulement", "uniquement", "juste", "infos", "info", "information",
    "date", "heure", "telephone", "tel", "phone", "numero", "cin", "medecin",
    "docteur", "doctor", "rendez-vous", "rendezvous", "rdvs", "son", "sa", "ses",
    "ce", "cette", "celui", "celle", "personne", "et", "prochain", "prochaine",
    "consultation", "consultations", "derniere", "dernier", "fait", "faite", "motif",
    "raison", "diagnostic", "traitement", "ordonnance", "prescription",
    "quel", "quelle", "quels", "quelles", "qui", "est", "sont", "etait", "ete",
    "dossier", "medical", "medicaux",
}

CONFIRM_WORDS = {"oui", "yes", "confirm", "confirme", "confirmer", "ok", "daccord", "d'accord"}
CANCEL_WORDS = {"non", "no", "annule", "annuler", "stop", "abandonne"}


def _role(user):
    if user.is_superuser:
        return ROLE_ADMIN
    profile = getattr(user, "profil_clinique", None)
    return profile.role if profile else ""


def _doctor_profile(user):
    return getattr(user, "fiche_medecin", None)


def _allowed(user, roles):
    return _role(user) in roles


def _forbidden(action="cette action"):
    return {
        "success": False,
        "function": "rbac_denied",
        "reply": f"Acces refuse: votre role ne permet pas {action}.",
        "arguments": {},
    }


def _normalize(text):
    text = (text or "").lower()
    text = "".join(
        char for char in unicodedata.normalize("NFKD", text)
        if not unicodedata.combining(char)
    )
    replacements = {
        "??": "e", "??": "e", "??": "e", "??": "a", "??": "a", "??": "c", "??": "u", "??": "u",
        "????????": "e", "????????": "e", "????????": "e", "????????": "a", "????????": "a", "????????": "c",
        "-": " ", "'": " ",
    }
    for src, dst in replacements.items():
        text = text.replace(src, dst)
    return re.sub(r"\s+", " ", text).strip()


def _has(text, *words):
    clean = _normalize(text)
    return any(word in clean for word in words)


def _extract_query(message):
    words = []
    for raw in re.findall(r"[A-Za-z0-9_@.]+", _normalize(message)):
        clean = _normalize(raw)
        if clean in STOP_WORDS or len(clean) < 2:
            continue
        words.append(raw.strip())
    return " ".join(words).strip()


def _extract_precise_entity_query(message):
    words = []
    for raw in re.findall(r"[A-Za-z0-9_@.]+", _normalize(message)):
        clean = _normalize(raw)
        if clean in PRECISE_QUERY_STOP_WORDS or len(clean) < 2:
            continue
        words.append(raw.strip())
    return " ".join(words).strip()


def _has_context_reference(message):
    clean = _normalize(message)
    return bool(re.search(r"\b(son|sa|ses)\b", clean)) or any(
        phrase in clean
        for phrase in ["ce patient", "cette patiente", "cette personne", "celui ci", "celle ci"]
    )


def _is_confirmation(clean):
    normalized = clean.replace("'", "")
    return normalized in CONFIRM_WORDS


def _is_refusal(clean):
    normalized = clean.replace("'", "")
    return normalized in CANCEL_WORDS


def _extract_date(message):
    clean = _normalize(message)
    today = timezone.localdate()
    if "apres demain" in clean:
        return today + timedelta(days=2)
    if "demain" in clean or "ghda" in clean:
        return today + timedelta(days=1)
    if "aujourd" in clean or "lyom" in clean or "today" in clean:
        return today

    iso = re.search(r"\b(20\d{2}-\d{2}-\d{2})\b", message or "")
    if iso:
        return parse_date(iso.group(1))

    fr = re.search(r"\b(\d{1,2})/(\d{1,2})/(20\d{2})\b", message or "")
    if fr:
        day, month, year = map(int, fr.groups())
        try:
            return timezone.datetime(year, month, day).date()
        except ValueError:
            return None
    return None


def _first_id(message):
    match = re.search(r"\b(?:id|numero|n)\s*[:#-]?\s*(\d+)\b|\b(\d+)\b", message or "", re.I)
    if not match:
        return None
    return int(match.group(1) or match.group(2))


def _appointment_id_for_action(message):
    match = re.search(r"\b(?:id|numero|n)\s*[:#-]?\s*(\d+)\b", message or "", re.I)
    if match:
        return int(match.group(1))
    match = re.search(r"\b(?:rendez[-\s]?vous|rdv)\s+(\d+)\b", _normalize(message))
    return int(match.group(1)) if match else None


def _dt(value):
    return timezone.localtime(value).strftime("%d/%m/%Y a %H:%M") if value else ""


def _rdv_queryset_for_user(user):
    qs = RendezVous.objects.select_related("patient", "medecin", "salle")
    if _role(user) == ROLE_MEDECIN:
        medecin = _doctor_profile(user)
        return qs.filter(medecin=medecin) if medecin else qs.none()
    return qs


def _patient_queryset_for_user(user):
    qs = Patient.objects.all()
    if _role(user) == ROLE_MEDECIN:
        medecin = _doctor_profile(user)
        return qs.filter(rendezvous__medecin=medecin).distinct() if medecin else qs.none()
    return qs


def _find_patients(user, query):
    query = (query or "").strip()
    qs = _patient_queryset_for_user(user)
    if query:
        parts = [p for p in query.split() if len(p) >= 2]
        q_filter = Q()
        for part in parts or [query]:
            q_filter |= (
                Q(nom__icontains=part)
                | Q(prenom__icontains=part)
                | Q(numero_identite__icontains=part.upper())
                | Q(telephone__icontains=part)
                | Q(email__icontains=part)
            )
        qs = qs.filter(q_filter)
    return qs.order_by("nom", "prenom")


def _format_patient_with_rdv(user, patient):
    role = _role(user)
    lines = [f"Patient: {patient.prenom} {patient.nom}"]
    if patient.numero_identite:
        lines.append(f"CIN: {patient.numero_identite}")
    if patient.telephone:
        lines.append(f"Telephone: {patient.telephone}")
    if patient.email:
        lines.append(f"Email: {patient.email}")

    rdvs = _rdv_queryset_for_user(user).filter(patient=patient).order_by("-date_heure")[:5]
    if not rdvs:
        lines.append("Rendez-vous: aucun rendez-vous trouve pour ce patient.")
        return "\n".join(lines)

    lines.append("Rendez-vous recents/prochains:")
    for rdv in rdvs:
        salle = rdv.salle.nom if rdv.salle_id else "Sans salle"
        detail = f"- ID {rdv.id} | {_dt(rdv.date_heure)} | Medecin: {rdv.medecin} | Salle: {salle} | Statut: {rdv.get_statut_display()}"
        if role in [ROLE_ADMIN, ROLE_MEDECIN]:
            detail += f" | Motif: {rdv.motif}"
        lines.append(detail)
    return "\n".join(lines)


def _format_patients_with_rdvs(user, qs):
    patients = list(qs[:5])
    if not patients:
        return "Aucun patient trouve avec cette recherche."
    return "\n\n".join(_format_patient_with_rdv(user, patient) for patient in patients)


def _format_medecins(qs):
    medecins = list(qs[:8])
    if not medecins:
        return "Aucun medecin trouve avec cette recherche."
    lines = ["Medecins trouves:"]
    for m in medecins:
        state = "actif" if m.actif else "inactif"
        lines.append(f"- Dr {m.prenom} {m.nom} | {m.get_specialite_display()} | {state}")
    return "\n".join(lines)


def _format_rdv(qs):
    rdvs = list(qs[:10])
    if not rdvs:
        return "Aucun rendez-vous trouve avec cette recherche."
    lines = ["Rendez-vous trouves:"]
    for r in rdvs:
        salle = r.salle.nom if r.salle_id else "Sans salle"
        lines.append(f"- ID {r.id} | {_dt(r.date_heure)} | Patient: {r.patient} | Medecin: {r.medecin} | Salle: {salle} | {r.get_statut_display()} | {r.motif}")
    return "\n".join(lines)


def search_patient(user, query):
    if not _allowed(user, [ROLE_ADMIN, ROLE_RECEPTION, ROLE_MEDECIN]):
        return _forbidden("la recherche patient")
    if len((query or "").strip()) < 2:
        return {"success": False, "function": "search_patient", "reply": "Ecrivez le nom, prenom, CIN, telephone ou email du patient.", "arguments": {"query": query}}
    qs = _find_patients(user, query)
    return {"success": True, "function": "search_patient", "reply": _format_patients_with_rdvs(user, qs), "arguments": {"query": query}}


def search_medecin(user, query):
    if not _allowed(user, [ROLE_ADMIN, ROLE_RECEPTION]):
        return _forbidden("la recherche medecin")
    query = (query or "").strip()
    qs = Medecin.objects.all().order_by("nom", "prenom")
    if query:
        qs = qs.filter(Q(nom__icontains=query) | Q(prenom__icontains=query) | Q(email__icontains=query) | Q(telephone__icontains=query) | Q(specialite__icontains=query))
    return {"success": True, "function": "search_medecin", "reply": _format_medecins(qs), "arguments": {"query": query}}


def search_rendezvous(user, query=None, requested_date=None):
    if not _allowed(user, [ROLE_ADMIN, ROLE_RECEPTION, ROLE_MEDECIN]):
        return _forbidden("la recherche rendez-vous")
    qs = _rdv_queryset_for_user(user)
    if requested_date:
        start = timezone.make_aware(datetime.combine(requested_date, time.min))
        end = timezone.make_aware(datetime.combine(requested_date, time.max))
        qs = qs.filter(date_heure__gte=start, date_heure__lte=end)
    query = (query or "").strip()
    if query:
        qs = qs.filter(Q(patient__nom__icontains=query) | Q(patient__prenom__icontains=query) | Q(patient__numero_identite__icontains=query.upper()) | Q(medecin__nom__icontains=query) | Q(medecin__prenom__icontains=query) | Q(salle__nom__icontains=query) | Q(motif__icontains=query) | Q(statut__icontains=query))
    return {"success": True, "function": "search_rendezvous", "reply": _format_rdv(qs.order_by("date_heure")), "arguments": {"query": query, "date": requested_date.isoformat() if requested_date else ""}}


def get_available_rooms(user):
    if not _allowed(user, [ROLE_ADMIN, ROLE_RECEPTION, ROLE_MEDECIN]):
        return _forbidden("la consultation des salles")
    qs = Salle.objects.filter(etat=Salle.ETAT_DISPONIBLE).order_by("nom")[:20]
    if not qs:
        reply = "Aucune salle disponible actuellement."
    else:
        lines = ["Salles disponibles:"]
        for s in qs:
            lines.append(f"- {s.nom} | {s.get_type_salle_display()} | capacite {s.capacite}")
        reply = "\n".join(lines)
    return {"success": True, "function": "get_available_rooms", "reply": reply, "arguments": {}}




def cancel_appointment(user, rendezvous_id, confirmed=False):
    if not _allowed(user, [ROLE_ADMIN, ROLE_RECEPTION]):
        return _forbidden("l'annulation de rendez-vous")
    if not rendezvous_id:
        return {"success": False, "function": "cancel_appointment", "reply": "Donnez l'ID du rendez-vous a annuler. Exemple: annuler rendez-vous ID 12 confirmer annulation", "arguments": {}}
    rdv = RendezVous.objects.select_related("patient").filter(pk=rendezvous_id).first()
    if not rdv:
        return {"success": False, "function": "cancel_appointment", "reply": "Aucun rendez-vous trouve avec cet ID.", "arguments": {"rendezvous_id": rendezvous_id}}
    if not confirmed:
        return {"success": False, "function": "cancel_appointment_confirmation_required", "reply": f"Confirmation necessaire: pour annuler le rendez-vous ID {rdv.id} de {rdv.patient}, ecrivez: annuler rendez-vous ID {rdv.id} confirmer annulation", "arguments": {"rendezvous_id": rendezvous_id}}
    rdv.statut = RendezVous.STATUT_ANNULE
    rdv.save(update_fields=["statut", "date_modification"])
    return {"success": True, "function": "cancel_appointment", "reply": f"Le rendez-vous ID {rdv.id} de {rdv.patient} a ete annule.", "arguments": {"rendezvous_id": rendezvous_id}}


def get_summary(user):
    today = timezone.localdate()
    if _role(user) == ROLE_MEDECIN:
        count = _rdv_queryset_for_user(user).filter(date_heure__date=today).count()
        consultations = _patient_queryset_for_user(user).count()
        reply = f"Aujourd'hui, vous avez {count} rendez-vous. Patients accessibles: {consultations}."
    elif _role(user) == ROLE_RECEPTION:
        reply = f"Aujourd'hui: {RendezVous.objects.filter(date_heure__date=today).count()} rendez-vous, {Patient.objects.count()} patients, {Salle.objects.filter(etat=Salle.ETAT_DISPONIBLE).count()} salles disponibles."
    else:
        reply = f"Aujourd'hui: {RendezVous.objects.filter(date_heure__date=today).count()} rendez-vous, {Patient.objects.count()} patients, {Medecin.objects.filter(actif=True).count()} medecins actifs, {Salle.objects.filter(etat=Salle.ETAT_DISPONIBLE).count()} salles disponibles."
    return {"success": True, "function": "get_summary", "reply": reply, "arguments": {}}


def get_help(user):
    role = _role(user)
    common = [
        "Exemples:",
        "- chercher patient Ahmed",
        "- planning aujourd'hui",
        "- rendez-vous Ahmed",
        "- salles disponibles",
    ]
    if role in [ROLE_ADMIN, ROLE_RECEPTION]:
        common.append("- annuler rendez-vous ID 12 confirmer annulation")
    if role == ROLE_ADMIN:
        common.append("- chercher medecin cardiologie")
    return {"success": True, "function": "help", "reply": "\n".join(common), "arguments": {"role": role}}


def get_llm_fallback(user, message):
    try:
        return generate_llm_reply(user, message)
    except LLMUnavailable:
        return None


def _appointment_datetime_text(appointment):
    date_time = appointment.get("date_time") or {}
    date = date_time.get("date")
    hour = date_time.get("time")
    if date and hour:
        return f"{date} a {hour}"
    return date or hour or "date non disponible"


def _extract_after(pattern, text):
    match = re.search(pattern, text or "", re.I)
    return match.group(1).strip(" ?.!,;:") if match else ""


def _extract_patient_for_action(text):
    value = _extract_after(
        r"(?:pour|de|du|patient)\s+(.+?)(?:\s+avec\s+|\s+du\s+\d{1,2}/|\s+le\s+\d{1,2}/|\s+\d{1,2}/|\s+demain|\s+aujourd|\s+a\s+\d|\s+\d{1,2}h|$)",
        text,
    )
    return value or ""


def _extract_doctor_for_action(text):
    value = _extract_after(r"(?:avec\s+(?:dr\.?\s*)?|dr\.?\s+)(.+?)(?:\s+demain|\s+aujourd|\s+a\s+\d|\s+\d{1,2}h|\s+motif|$)", text)
    return value or ""


def _extract_motif_for_action(text):
    return _extract_after(r"(?:motif|raison)\s*[:\-]?\s*(.+)$", text)


def _extract_date_for_action(text):
    if _has(text, "apres demain"):
        return ""
    if _has(text, "demain"):
        return "tomorrow"
    if _has(text, "aujourd"):
        return "today"
    iso = re.search(r"\b(20\d{2}-\d{2}-\d{2})\b", text or "")
    if iso:
        return iso.group(1)
    fr = re.search(r"\b(\d{1,2}/\d{1,2}/20\d{2})\b", text or "")
    return fr.group(1) if fr else ""


def _extract_time_for_action(text):
    match = re.search(r"\b(\d{1,2})(?:h|:)(\d{2})?\b", _normalize(text))
    if not match:
        return ""
    return f"{int(match.group(1)):02d}:{int(match.group(2) or 0):02d}"


def _is_next_appointment_request(clean):
    return _has(clean, "prochain", "prochaine")


def _pending_action_reply(prepared):
    if prepared.get("requires_confirmation"):
        return prepared.get("message", "Confirmez-vous cette action ?")
    return prepared.get("message", "Action impossible.")


def _execution_reply(result):
    if not result.get("success"):
        return result.get("message", "Action impossible.")
    appointment = result.get("appointment") or {}
    date_time = appointment.get("date_time") or {}
    if result.get("action") == "cancel_appointment":
        return f"Rendez-vous ID {appointment.get('id')} annule."
    if result.get("action") == "create_appointment":
        return f"Rendez-vous cree pour {appointment.get('patient')} le {date_time.get('date')} a {date_time.get('time')}."
    if result.get("action") == "update_appointment":
        return f"Rendez-vous ID {appointment.get('id')} modifie: {date_time.get('date')} a {date_time.get('time')}."
    return result.get("message", "Action effectuee.")


def _prepare_action_response(user, prepared, action_name):
    if prepared.get("requires_confirmation") and prepared.get("action"):
        set_pending_action(user, prepared["action"])
    return {
        "success": bool(prepared.get("success")),
        "function": action_name if prepared.get("success") else prepared.get("error", action_name),
        "reply": _pending_action_reply(prepared),
        "arguments": {
            "action": action_name,
            "requires_confirmation": bool(prepared.get("requires_confirmation")),
            "target": prepared.get("summary", {}),
        },
    }


def _handle_pending_action_confirmation(user, text, clean):
    pending = get_pending_action(user)
    if _is_refusal(clean) and pending:
        clear_pending_action(user)
        return {
            "success": True,
            "function": "pending_action_cancelled",
            "reply": "Action annulee.",
            "arguments": {"action": pending.get("type")},
        }
    if _is_confirmation(clean):
        if not pending:
            return {
                "success": False,
                "function": "no_pending_action",
                "reply": "Aucune action en attente a confirmer.",
                "arguments": {},
            }
        result = execute_appointment_action(user, pending)
        clear_pending_action(user)
        return {
            "success": bool(result.get("success")),
            "function": "appointment_action_executed" if result.get("success") else result.get("error", "appointment_action_failed"),
            "reply": _execution_reply(result),
            "arguments": {"action": pending.get("type"), "result": result},
        }
    return None


def _handle_appointment_action_request(user, text, clean):
    if _has(clean, "annul", "supprim", "cancel"):
        patient_name = _extract_patient_for_action(text) or current_patient_name(user)
        if not patient_name and (_has_context_reference(text) or _is_next_appointment_request(clean)):
            return {
                "success": False,
                "function": "context_missing",
                "reply": "Precisez le nom du patient pour que je puisse identifier le rendez-vous.",
                "arguments": {},
            }
        prepared = execute_chatbot_tool(
            "prepare_cancel_appointment",
            {
                "patient_name": patient_name,
                "appointment_id": _appointment_id_for_action(text),
                "doctor_name": _extract_doctor_for_action(text),
                "new_date": _extract_date_for_action(text),
                "new_time": _extract_time_for_action(text),
                "next": _is_next_appointment_request(clean),
            },
            user,
            user_message=text,
        )
        return _prepare_action_response(user, prepared, "prepare_cancel_appointment")

    if _has(clean, "cree", "creer", "prends", "prendre", "planifie", "planifier"):
        patient_name = _extract_patient_for_action(text) or current_patient_name(user)
        prepared = execute_chatbot_tool(
            "prepare_create_appointment",
            {
                "patient_name": patient_name,
                "doctor_name": _extract_doctor_for_action(text),
                "date": _extract_date_for_action(text),
                "time": _extract_time_for_action(text),
                "motif": _extract_motif_for_action(text),
            },
            user,
            user_message=text,
        )
        return _prepare_action_response(user, prepared, "prepare_create_appointment")

    if _has(clean, "change", "modifier", "modifie", "deplace", "deplacer", "reprogramme", "reprogrammer"):
        patient_name = _extract_patient_for_action(text) or current_patient_name(user)
        if not patient_name and (_has_context_reference(text) or _is_next_appointment_request(clean)):
            return {
                "success": False,
                "function": "context_missing",
                "reply": "Precisez le nom du patient pour que je puisse identifier le rendez-vous.",
                "arguments": {},
            }
        prepared = execute_chatbot_tool(
            "prepare_update_appointment",
            {
                "patient_name": patient_name,
                "appointment_id": _appointment_id_for_action(text),
                "doctor_name": _extract_doctor_for_action(text),
                "date": _extract_date_for_action(text),
                "time": _extract_time_for_action(text),
                "next": _is_next_appointment_request(clean),
            },
            user,
            user_message=text,
        )
        return _prepare_action_response(user, prepared, "prepare_update_appointment")

    return None


def _format_precise_patient_tool_result(result, intent):
    patients = result.get("patients") or []
    if not patients:
        return "Aucun patient accessible trouve avec cette recherche."
    if len(patients) > 1:
        names = ", ".join(patient.get("name", "Patient") for patient in patients)
        return f"Plusieurs patients trouves: {names}. Precisez le patient."

    patient = patients[0]
    name = patient.get("name") or "Ce patient"

    if intent == "phone":
        phone = patient.get("phone") or "non renseigne"
        return f"Telephone de {name}: {phone}."

    if intent == "cin":
        cin = patient.get("cin") or "non renseigne"
        return f"CIN de {name}: {cin}."

    appointments = patient.get("appointments") or []
    if intent == "date":
        if not appointments:
            return f"Aucun rendez-vous trouve pour {name}."
        dates = ", ".join(_appointment_datetime_text(appointment) for appointment in appointments)
        return f"Rendez-vous de {name}: {dates}."

    if intent == "doctor":
        doctors = []
        for appointment in appointments:
            doctor = appointment.get("doctor")
            if doctor and doctor not in doctors:
                doctors.append(doctor)
        if not doctors:
            return f"Aucun medecin trouve pour {name}."
        return f"Medecin de {name}: {', '.join(doctors)}."

    if intent == "appointments":
        if not appointments:
            return f"Aucun rendez-vous trouve pour {name}."
        lines = [f"Rendez-vous de {name}:"]
        for appointment in appointments:
            details = [_appointment_datetime_text(appointment)]
            if appointment.get("doctor"):
                details.append(appointment["doctor"])
            if appointment.get("room"):
                details.append(f"Salle: {appointment['room']}")
            if appointment.get("status"):
                details.append(appointment["status"])
            lines.append("- " + " | ".join(details))
        return "\n".join(lines)

    return f"Patient trouve: {name}."


def _precise_patient_tool_response(user, text, clean):
    if not _has(clean, "patient", "rendez", "rdv", "telephone", "tel", "phone", "cin", "medecin", "docteur", "doctor"):
        return None
    if _has(clean, "chercher", "cherche", "recherche") and _has(clean, "medecin", "docteur", "doctor"):
        return None

    entity_query = _extract_precise_entity_query(text)
    if not entity_query and _has_context_reference(text):
        entity_query = current_patient_name(user)
        if not entity_query:
            return {
                "success": False,
                "function": "context_missing",
                "reply": "Precisez le nom du patient pour que je puisse repondre.",
                "arguments": {},
            }
    if not entity_query:
        return None

    intent = "patient"
    fields = ["name"]
    appointment_fields = []

    if _has(clean, "telephone", "tel", "phone"):
        intent = "phone"
        fields = ["name", "phone"]
    elif re.search(r"\bcin\b", clean):
        intent = "cin"
        fields = ["name", "cin"]
    elif _has(clean, "medecin", "docteur", "doctor"):
        intent = "doctor"
        fields = ["name", "appointments"]
        appointment_fields = ["doctor"]
    elif _has(clean, "date", "heure"):
        intent = "date"
        fields = ["name", "appointments"]
        appointment_fields = ["date_time"]
    elif _has(clean, "rendez", "rdv", "planning"):
        intent = "appointments"
        fields = ["name", "appointments"]
        appointment_fields = ["date_time", "doctor", "room", "status"]

    tool_args = {"name": entity_query, "fields": fields}
    if appointment_fields:
        tool_args["appointment_fields"] = appointment_fields

    result = execute_chatbot_tool("search_patient", tool_args, user, user_message=text)
    if not result.get("success"):
        return {
            "success": False,
            "function": result.get("error", "tool_error"),
            "reply": result.get("message", "Recherche impossible."),
            "arguments": {"tool": "search_patient", "intent": intent},
        }

    if result.get("count") == 1:
        remember_patient_context(user, result.get("patients", [{}])[0].get("name"))

    return {
        "success": True,
        "function": "tool_precise_response",
        "reply": _format_precise_patient_tool_result(result, intent),
        "arguments": {"tool": "search_patient", "intent": intent},
    }


def _format_medical_value(value):
    return value if value not in ("", None) else "Cette information n'est pas disponible dans le dossier."


def _format_consultation_tool_result(result, intent):
    if not result.get("success"):
        return result.get("message", "Acces refuse.")

    if result.get("patients") and result.get("count", 0) > 1:
        names = ", ".join(patient.get("name", "Patient") for patient in result["patients"])
        return f"Plusieurs patients trouves: {names}. Precisez le patient."

    consultations = result.get("consultations") or []
    patient = result.get("patient") or current_consultation_name(result) or "ce patient"
    if not consultations:
        return f"Aucune consultation trouvee pour {patient}."

    consultation = consultations[0]
    remember_summary = {
        "patient": result.get("patient") or consultation.get("patient") or patient,
        "date": (consultation.get("date_time") or {}).get("date", ""),
        "time": (consultation.get("date_time") or {}).get("time", ""),
        "doctor": consultation.get("doctor", ""),
        "motif": consultation.get("motif", ""),
    }

    if intent == "list":
        lines = [f"Consultations de {patient}:"]
        for item in consultations:
            details = []
            if item.get("date_time"):
                details.append(_appointment_datetime_text(item))
            if item.get("doctor"):
                details.append(item["doctor"])
            if item.get("motif"):
                details.append(f"Motif: {item['motif']}")
            lines.append("- " + " | ".join(details))
        return "\n".join(lines), remember_summary

    if intent == "date":
        return f"Derniere consultation de {patient}: {_appointment_datetime_text(consultation)}.", remember_summary
    if intent == "doctor":
        return f"Medecin de la derniere consultation: {_format_medical_value(consultation.get('doctor'))}.", remember_summary
    if intent == "motif":
        return f"Motif de la derniere consultation: {_format_medical_value(consultation.get('motif'))}.", remember_summary
    if intent == "diagnosis":
        return f"Diagnostic: {_format_medical_value(consultation.get('diagnosis'))}.", remember_summary
    if intent == "treatment":
        return f"Traitement: {_format_medical_value(consultation.get('treatment'))}.", remember_summary
    if intent == "prescription":
        prescription = consultation.get("prescription")
        if not prescription:
            return "Aucune ordonnance trouvee pour cette consultation.", remember_summary
        meds = prescription.get("medications") or []
        if not meds and not prescription.get("instructions"):
            return "Cette ordonnance ne contient pas de detail disponible.", remember_summary
        parts = []
        if prescription.get("instructions"):
            parts.append(prescription["instructions"])
        for med in meds:
            parts.append(f"{med.get('name')} {med.get('dosage')} {med.get('frequency')} {med.get('duration')}".strip())
        return "Ordonnance: " + "; ".join(parts) + ".", remember_summary

    return f"Derniere consultation de {patient}: {_appointment_datetime_text(consultation)}.", remember_summary


def _format_medical_record_tool_result(result):
    if not result.get("success"):
        return result.get("message", "Acces refuse.")

    if result.get("patients") and result.get("count", 0) > 1:
        names = ", ".join(patient.get("name", "Patient") for patient in result["patients"])
        return f"Plusieurs patients trouves: {names}. Precisez le patient."

    records = result.get("records") or []
    if not records:
        return "Aucun patient accessible trouve avec cette recherche."

    record = records[0]
    name = record.get("patient") or "ce patient"
    lines = [f"Dossier medical de {name}:"]
    labels = [
        ("blood_type", "Groupe sanguin"),
        ("allergies", "Allergies"),
        ("history", "Antecedents"),
        ("current_treatments", "Traitements en cours"),
    ]
    has_value = False
    for key, label in labels:
        if key in record:
            value = record.get(key)
            if value not in ("", None):
                has_value = True
            lines.append(f"- {label}: {_format_medical_value(value)}")
    if not has_value:
        lines.append("Aucune information medicale renseignee dans le dossier.")
    return "\n".join(lines)


def current_consultation_name(result):
    consultation = result.get("consultations", [{}])[0] if result.get("consultations") else {}
    return consultation.get("patient", "")


def _medical_intent(clean):
    if _has(clean, "dossier", "medical", "medicaux"):
        return "medical_record"
    if _has(clean, "ordonnance", "prescription", "medicament"):
        return "prescription"
    if _has(clean, "diagnostic", "diagnostique"):
        return "diagnosis"
    if _has(clean, "traitement", "traitements"):
        return "treatment"
    if _has(clean, "motif", "raison"):
        return "motif"
    if _has(clean, "medecin", "docteur", "doctor", "qui"):
        return "doctor"
    if _has(clean, "date", "heure", "derniere", "dernier"):
        return "date"
    return "list"


def _medical_tool_response(user, text, clean):
    if not _has(clean, "consultation", "consultations", "diagnostic", "traitement", "ordonnance", "prescription", "motif", "dossier", "medical", "medicaux"):
        consultation_context = current_consultation(user)
        if not consultation_context or not _has(clean, "qui", "motif", "raison", "medecin", "docteur", "doctor"):
            return None

    entity_query = _extract_precise_entity_query(text)
    if not entity_query and _has_context_reference(text):
        entity_query = current_patient_name(user)
    if not entity_query:
        consultation_context = current_consultation(user)
        entity_query = consultation_context.get("patient") or current_patient_name(user)
    if not entity_query:
        return {
            "success": False,
            "function": "context_missing",
            "reply": "Precisez le nom du patient pour consulter les donnees medicales.",
            "arguments": {},
        }

    intent = _medical_intent(clean)
    if intent == "medical_record":
        result = execute_chatbot_tool(
            "get_patient_medical_record",
            {"name": entity_query},
            user,
            user_message=text,
        )
        if result.get("success") and result.get("count") == 1:
            remember_patient_context(user, result.get("records", [{}])[0].get("patient"))
        return {
            "success": bool(result.get("success")),
            "function": "medical_tool_response" if result.get("success") else result.get("error", "medical_tool_error"),
            "reply": _format_medical_record_tool_result(result),
            "arguments": {"tool": "get_patient_medical_record", "intent": intent},
        }

    fields = ["date_time", "doctor", "motif"]
    if intent == "date":
        fields = ["date_time"]
    elif intent == "doctor":
        fields = ["doctor"]
    elif intent == "motif":
        fields = ["motif"]
    elif intent == "diagnosis":
        fields = ["diagnosis"]
    elif intent == "treatment":
        fields = ["treatment"]
    elif intent == "prescription":
        fields = ["prescription"]

    result = execute_chatbot_tool(
        "get_patient_consultations",
        {"name": entity_query, "latest": intent != "list", "fields": fields},
        user,
        user_message=text,
    )
    if not result.get("success"):
        return {
            "success": False,
            "function": result.get("error", "medical_tool_error"),
            "reply": result.get("message", "Recherche medicale impossible."),
            "arguments": {"tool": "get_patient_consultations", "intent": intent},
        }

    formatted = _format_consultation_tool_result(result, intent)
    if isinstance(formatted, tuple):
        reply, consultation_summary = formatted
        if result.get("count") == 1:
            remember_consultation_context(user, consultation_summary)
    else:
        reply = formatted

    return {
        "success": True,
        "function": "medical_tool_response",
        "reply": reply,
        "arguments": {"tool": "get_patient_consultations", "intent": intent},
    }


def _handle_rule_based_message(user, text, clean, query, requested_date):
    medical_result = _medical_tool_response(user, text, clean)
    if medical_result:
        return medical_result

    precise_result = _precise_patient_tool_response(user, text, clean)
    if precise_result:
        return precise_result


    if _has(clean, "salle", "bloc", "urgence", "imagerie"):
        return get_available_rooms(user)

    if _has(clean, "resume", "stat", "activite", "dashboard", "combien"):
        return get_summary(user)

    if _has(clean, "rendez", "rdv", "planning", "creneau", "consultation", "programme"):
        if query:
            patient_qs = _find_patients(user, query)
            if patient_qs.exists():
                return {"success": True, "function": "patient_rendezvous", "reply": _format_patients_with_rdvs(user, patient_qs), "arguments": {"query": query}}
        return search_rendezvous(user, query=query, requested_date=requested_date)

    if _has(clean, "medecin", "docteur", "doctor", "specialite", "dr "):
        return search_medecin(user, query)

    if _has(clean, "patient", "cin", "malade", "dossier"):
        return search_patient(user, query)

    free_query = query or text
    patient_result = search_patient(user, free_query)
    if "Aucun patient" not in patient_result["reply"]:
        return patient_result

    if _role(user) in [ROLE_ADMIN, ROLE_RECEPTION]:
        medecin_result = search_medecin(user, free_query)
        if "Aucun medecin" not in medecin_result["reply"]:
            return medecin_result

    rdv_result = search_rendezvous(user, query=free_query, requested_date=requested_date)
    if "Aucun rendez-vous" not in rdv_result["reply"]:
        return rdv_result

    return {"success": True, "function": "not_found", "reply": "Je n'ai rien trouve. Essayez avec nom patient, CIN, medecin, date ou ecrivez: aide.", "arguments": {"query": free_query}}


def handle_chat_message(user, message):
    text = (message or "").strip()
    clean = _normalize(text)
    query = _extract_query(text)
    requested_date = _extract_date(text)

    if not text:
        result = {"success": False, "function": "empty_message", "reply": "Ecrivez votre recherche.", "arguments": {}}
        append_conversation_turn(user, text, result["reply"])
        return result

    if _has(clean, "aide", "help", "comment", "exemple"):
        result = get_help(user)
        append_conversation_turn(user, text, result["reply"])
        return result

    result = _handle_pending_action_confirmation(user, text, clean)
    if result:
        append_conversation_turn(user, text, result["reply"])
        return result

    result = _handle_appointment_action_request(user, text, clean)
    if result:
        append_conversation_turn(user, text, result["reply"])
        return result

    llm_result = get_llm_fallback(user, text)
    if llm_result:
        append_conversation_turn(user, text, llm_result["reply"])
        return llm_result

    result = _handle_rule_based_message(user, text, clean, query, requested_date)
    append_conversation_turn(user, text, result["reply"])
    return result
