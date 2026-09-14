import difflib
import re
import unicodedata
import logging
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
    get_conversation_context,
    save_conversation_context,
    clear_pending_action,
    current_consultation,
    current_patient_name,
    get_pending_action,
    remember_consultation_context,
    remember_patient_context,
    set_pending_action,
)
from .llm import LLMUnavailable, generate_llm_reply
from .language import normalize_request
from .tools import execute_appointment_action, execute_chatbot_tool



ROLE_ADMIN = ProfilUtilisateur.ROLE_ADMIN
ROLE_MEDECIN = ProfilUtilisateur.ROLE_MEDECIN
ROLE_RECEPTION = ProfilUtilisateur.ROLE_RECEPTION

STOP_WORDS = {
    "donner", "consulter", "obtenir", "afficher", "lister", "liste",
    "je", "j", "veux", "voudrais", "besoin", "svp", "stp", "merci", "donne", "moi",
    "montre", "affiche", "voir", "trouve", "trouver", "cherche", "chercher", "recherche",
    "sur", "de", "du", "des", "le", "la", "les", "un", "une", "a", "au", "aux", "avec", "tout", "tous", "toute", "toutes",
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
    "dossier", "medical", "medicaux", "comment", "trouver", "peux", "pouvez", "vous", "tu", "il", "elle", "a", "eu", "avoir", "connaitre",
    "combien", "fois", "visite", "visites", "venu", "venue", "vient", "derniere", "dernier", "quand", "passage",
}

CONFIRM_WORDS = {"oui", "yes", "confirm", "confirme", "confirmer", "ok", "daccord", "d'accord"}
CANCEL_WORDS = {"non", "no", "annule", "annuler", "stop", "abandonne"}

# Only command vocabulary is corrected.  Patient and doctor names are deliberately
# left untouched: silently rewriting an identity would be unsafe in a clinic app.
INTENT_WORD_CORRECTIONS = {
    "medcin": "medecin", "medecine": "medecin", "docteur": "docteur",
    "randevou": "rendezvous", "randezvous": "rendezvous", "rondvou": "rendezvous",
    "rondv": "rdv", "rendezvou": "rendezvous", "rendezvous": "rendezvous",
    "patsien": "patient", "patiant": "patient", "patiens": "patients",
    "dosier": "dossier", "dossie": "dossier", "consultion": "consultation",
    "consutation": "consultation", "salle": "salle", "sal": "salle",
    "quombien": "combien", "combiens": "combien", "3ndo": "ont", "3ndou": "ont",
}
INTENT_WORDS = tuple({
    "patient", "patients", "medecin", "docteur", "rendezvous", "rdv", "planning",
    "dossier", "consultation", "consultations", "salle", "salles", "disponible",
    "combien", "diagnostic", "traitement", "ordonnance", "allergies", "annuler",
    "creer", "modifier", "resume",
})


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
    # Correct only known assistant-command vocabulary. Names never go through
    # fuzzy correction, so an identity is never guessed or silently changed.
    def correct_word(match):
        word = match.group(0)
        replacement = INTENT_WORD_CORRECTIONS.get(word)
        if replacement:
            return replacement
        if len(word) < 5:
            return word
        candidate = difflib.get_close_matches(word, INTENT_WORDS, n=1, cutoff=0.84)
        return candidate[0] if candidate else word

    text = re.sub(r"\b[a-z0-9]+\b", correct_word, text)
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
    normalized = clean.replace("'", "").strip(" !?.")
    return normalized in CONFIRM_WORDS


def _is_refusal(clean):
    normalized = clean.replace("'", "").strip(" !?.")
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
        try:
            return parse_date(iso.group(1))
        except ValueError:
            return None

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


def get_available_rooms(user, message=""):
    result = execute_chatbot_tool("get_available_rooms", {}, user, user_message=message)
    if not result.get("success"):
        return {"success": False, "function": "get_available_rooms", "reply": result.get("message", "Recherche impossible."), "arguments": {}}
    moment = result["date_time"]
    lines = [f"Salles disponibles le {moment['date']} a {moment['time']} pour {result['duration_minutes']} minutes:"]
    lines.extend(f"- {room['name']} | {room['type']} | capacite {room['capacity']}" for room in result["rooms"])
    if not result["rooms"]:
        lines.append("Aucune salle disponible sur ce creneau.")
    return {"success": True, "function": "get_available_rooms", "reply": "\n".join(lines), "arguments": {}}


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
    except LLMUnavailable as exc:
        # The rule-based assistant remains available when the optional LLM is
        # unavailable, but the reason must stay observable to operators.
        logging.getLogger(__name__).warning("Chatbot LLM fallback unavailable: %s", exc)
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


def _patient_visit_summary_response(user, text, clean):
    asks_visit_summary = _has(clean, "combien", "fois", "visite", "venu", "venue", "dernier passage", "derniere visite")
    if not asks_visit_summary:
        return None
    patient_name = _extract_precise_entity_query(text)
    if not patient_name and _has_context_reference(text):
        patient_name = current_patient_name(user)
    if not patient_name:
        return {
            "success": False,
            "function": "context_missing",
            "reply": "Precisez le nom du patient pour consulter ses rendez-vous et ses visites.",
            "arguments": {},
        }
    result = execute_chatbot_tool("get_patient_visit_summary", {"name": patient_name}, user, user_message=text)
    if not result.get("success"):
        return {
            "success": False,
            "function": result.get("error", "visit_summary_error"),
            "reply": result.get("message", "Recherche impossible."),
            "arguments": {"tool": "get_patient_visit_summary"},
        }
    if result.get("count") == 0:
        reply = "Aucun patient accessible trouve avec cette recherche."
    elif result.get("count") > 1:
        reply = "Plusieurs patients trouves: " + ", ".join(item.get("name", "Patient") for item in result.get("patients", [])) + ". Precisez le patient."
    else:
        latest = result.get("latest_visit")
        latest_text = _appointment_datetime_text(latest) if latest else "aucune visite enregistree"
        lines = [
            f"Suivi des rendez-vous de {result.get('patient')}:",
            f"- Rendez-vous enregistres: {result.get('appointments_total', 0)}",
            f"- Visites effectuees: {result.get('visits_total', 0)}",
            f"- Derniere visite: {latest_text}",
            "- Rendez-vous:",
        ]
        for appointment in result.get("appointments", []):
            details = [_appointment_datetime_text(appointment), appointment.get("doctor") or "Medecin non renseigne"]
            if appointment.get("room"):
                details.append(f"Salle: {appointment['room']}")
            if appointment.get("status"):
                details.append(appointment["status"])
            lines.append("  - " + " | ".join(details))
        if result.get("has_more"):
            lines.append("Affichage des 20 derniers rendez-vous. Precisez une periode pour affiner.")
        reply = "\n".join(lines)
    return {
        "success": True,
        "function": "patient_visit_summary",
        "reply": reply,
        "arguments": {"tool": "get_patient_visit_summary"},
    }


def _patients_with_appointments_response(user, clean):
    is_patient_appointment_list = _has(clean, "patient", "patients") and _has(clean, "rendez", "rdv") and (
        _has(clean, "tous", "liste", "lister", "affiche", "donne", "montre", "qui", "ont", "avec", "ya", "kayn")
    )
    if not is_patient_appointment_list:
        return None
    result = execute_chatbot_tool("list_patients_with_appointments", {}, user)
    if not result.get("success"):
        return {
            "success": False,
            "function": result.get("error", "patient_appointment_list_error"),
            "reply": result.get("message", "Recherche impossible."),
            "arguments": {"tool": "list_patients_with_appointments"},
        }
    patients = result.get("patients") or []
    if not patients:
        reply = "Aucun patient avec rendez-vous accessible."
    else:
        lines = [f"Patients avec rendez-vous : {result.get('total', len(patients))} resultat(s)."]
        for patient in patients:
            first = patient.get("first_appointment") or {}
            date = first.get("date") if isinstance(first, dict) else ""
            hour = first.get("time") if isinstance(first, dict) else ""
            lines.append(f"- {patient.get('name')} | {patient.get('appointment_count')} rendez-vous | Premier rendez-vous: {date} {hour}".rstrip())
        if result.get("has_more"):
            lines.append(f"Affichage des {result.get('count')} premiers patients sur {result.get('total')}.")
        reply = "\n".join(lines)
    return {
        "success": True,
        "function": "patients_with_appointments",
        "reply": reply,
        "arguments": {"tool": "list_patients_with_appointments"},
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
        if result.get("has_more"):
            lines.append(f"Affichage de {len(consultations)} sur {result['total']} consultations. Precisez une recherche pour affiner les resultats.")
        return "\n".join(lines), remember_summary

    if intent == "details":
        labels = {"diagnosis": "Diagnostic", "treatment": "Traitement", "motif": "Motif", "symptoms": "Symptomes", "recommendations": "Recommandations"}
        return "\n".join(f"{label}: {_format_medical_value(consultation[field])}" for field, label in labels.items() if field in consultation), remember_summary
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


def _format_medical_records_list(result):
    if not result.get("success"):
        return result.get("message", "Consultation des dossiers impossible.")
    records = result.get("records") or []
    if not records:
        return "Aucun dossier medical accessible."

    lines = [f"Dossiers medicaux accessibles : {result.get('total', len(records))} resultat(s)."]
    for record in records:
        lines.extend(
            [
                f"\n{record.get('patient', 'Patient')}",
                f"- Date de naissance : {_format_medical_value(record.get('birth_date'))}",
                f"- Groupe sanguin : {_format_medical_value(record.get('blood_type'))}",
                f"- Allergies : {_format_medical_value(record.get('allergies'))}",
                f"- Antecedents : {_format_medical_value(record.get('history'))}",
                f"- Traitements en cours : {_format_medical_value(record.get('current_treatments'))}",
                f"- Consultations : {record.get('consultation_count', 0)} | Derniere consultation : {_format_medical_value(record.get('latest_consultation_date'))}",
            ]
        )
    if result.get("has_more"):
        lines.append(f"\nAffichage des {result.get('count', len(records))} premiers dossiers sur {result.get('total')}. Precisez un nom pour affiner.")
    return "\n".join(lines)


def _format_complete_medical_record(record_result, consultations_result):
    """Format one patient's stored record together with the full consultation history."""
    summary = _format_medical_record_tool_result(record_result)
    if record_result.get("count") != 1 or not consultations_result.get("success"):
        return summary

    consultations = consultations_result.get("consultations") or []
    if not consultations:
        return f"{summary}\n\nHistorique des consultations : aucune consultation enregistree."

    lines = [summary, f"\nHistorique des consultations : {consultations_result.get('total', len(consultations))} consultation(s)."]
    labels = [
        ("doctor", "Medecin"),
        ("motif", "Motif"),
        ("symptoms", "Symptomes"),
        ("clinical_exam", "Compte rendu"),
        ("diagnosis", "Diagnostic"),
        ("treatment", "Traitement"),
        ("recommendations", "Recommandations"),
        ("next_control", "Prochain controle"),
    ]
    for index, consultation in enumerate(consultations, start=1):
        lines.append(f"\nConsultation {index} - {_appointment_datetime_text(consultation)}")
        for key, label in labels:
            if key in consultation:
                lines.append(f"- {label} : {_format_medical_value(consultation.get(key))}")
    if consultations_result.get("has_more"):
        lines.append(f"\nAffichage des {len(consultations)} premieres consultations sur {consultations_result.get('total')}. ")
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

    intent = _medical_intent(clean)
    all_records_request = intent == "medical_record" and bool(
        re.search(r"\b(tous|toutes|liste|lister)\b", clean)
        or "dossiers patients" in clean
        or "tous les dossiers" in clean
    )
    if all_records_request:
        result = execute_chatbot_tool("list_patient_medical_records", {}, user, user_message=text)
        return {
            "success": bool(result.get("success")),
            "function": "medical_records_list" if result.get("success") else result.get("error", "medical_tool_error"),
            "reply": _format_medical_records_list(result),
            "arguments": {"tool": "list_patient_medical_records"},
        }

    entity_query = _extract_precise_entity_query(text)
    if not entity_query and _has_context_reference(text):
        entity_query = current_patient_name(user)
    if not entity_query:
        consultation_context = current_consultation(user)
        entity_query = current_patient_name(user) or consultation_context.get("patient")
    if not entity_query:
        context = get_conversation_context(user)
        context["pending_medical_question"] = text
        save_conversation_context(user, context)
        return {
            "success": False,
            "function": "context_missing",
            "reply": "Precisez le nom du patient pour consulter les donnees medicales.",
            "arguments": {},
        }

    requested_details = [field for word, field in (("diagnostic", "diagnosis"), ("traitement", "treatment"), ("motif", "motif"), ("symptome", "symptoms"), ("recommandation", "recommendations")) if word in clean]
    intent = "details" if len(requested_details) > 1 else intent
    if intent == "medical_record":
        result = execute_chatbot_tool(
            "get_patient_medical_record",
            {"name": entity_query},
            user,
            user_message=text,
        )
        if result.get("success") and result.get("count") == 1:
            remember_patient_context(user, result.get("records", [{}])[0].get("patient"))
        consultations_result = {"success": False}
        if result.get("success") and result.get("count") == 1:
            consultations_result = execute_chatbot_tool(
                "get_patient_consultations",
                {
                    "name": entity_query,
                    "latest": False,
                    "fields": [
                        "date_time", "doctor", "motif", "symptoms", "clinical_exam",
                        "diagnosis", "treatment", "recommendations", "next_control",
                    ],
                },
                user,
                user_message=text,
            )
        return {
            "success": bool(result.get("success")),
            "function": "medical_tool_response" if result.get("success") else result.get("error", "medical_tool_error"),
            "reply": _format_complete_medical_record(result, consultations_result),
            "arguments": {"tool": "get_patient_medical_record", "intent": intent},
        }

    fields = ["date_time", "doctor", "motif"]
    if intent == "details":
        fields = requested_details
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
    if result.get("patients") and result.get("count", 0) > 1:
        context = get_conversation_context(user)
        question = {"list": "consultations", "date": "date derniere consultation", "doctor": "medecin consultation", "motif": "motif consultation", "diagnosis": "diagnostic", "treatment": "traitement", "prescription": "ordonnance"}.get(intent, "diagnostic et traitement")
        context["pending_medical_question"] = question
        save_conversation_context(user, context)

    if not result.get("success"):
        return {
            "success": False,
            "function": result.get("error", "medical_tool_error"),
            "reply": result.get("message", "Recherche medicale impossible."),
            "arguments": {"tool": "get_patient_consultations", "intent": intent},
        }

    remember_patient_context(user, result.get("patient"))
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

    if _has(clean, "combien") and _has(clean, "patient", "patients"):
        return get_summary(user)

    patients_with_appointments = _patients_with_appointments_response(user, clean)
    if patients_with_appointments:
        return patients_with_appointments

    visit_summary = _patient_visit_summary_response(user, text, clean)
    if visit_summary:
        return visit_summary

    # A request such as "les rendez-vous du medecin Saad" must be resolved
    # against appointment doctors, never as a search for a patient named Saad.
    is_appointment_request = _has(clean, "rendez", "rdv", "planning", "creneau", "programme")
    is_doctor_request = _has(clean, "medecin", "docteur", "doctor") or bool(re.search(r"\bdr\.?\s+", clean))
    if is_appointment_request and is_doctor_request:
        doctor_query = _extract_precise_entity_query(text)
        if not doctor_query:
            return {
                "success": False,
                "function": "doctor_name_missing",
                "reply": "Precisez le nom du medecin pour afficher ses rendez-vous.",
                "arguments": {},
            }
        result = search_rendezvous(user, query=doctor_query, requested_date=requested_date)
        result["function"] = "doctor_appointments"
        return result

    precise_result = _precise_patient_tool_response(user, text, clean)
    if precise_result:
        return precise_result


    if _has(clean, "salle", "bloc", "urgence", "imagerie"):
        return get_available_rooms(user, text)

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

    return {"success": False, "function": "clarification_needed", "reply": "Que souhaitez-vous rechercher ? Precisez par exemple : chercher patient Hamza, planning aujourd'hui, ou consultations de Hamza.", "arguments": {}}


def _appointment_list_response(user, clean, requested_date):
    """Recognize explicit collection requests before patient lookup or the LLM."""
    words = set(re.findall(r"[a-z0-9]+", clean))
    archived = bool(words & {"archive", "archives", "termine", "termines"})
    appointment = bool(re.search(r"\brendez\s+vous\b|\brdv\b|\brendezvous\b", clean))
    listing = bool(words & {"tous", "tout", "toutes", "liste", "lister"})
    if not (archived or (appointment and listing)):
        return None
    if not _allowed(user, [ROLE_ADMIN, ROLE_RECEPTION, ROLE_MEDECIN]):
        return _forbidden("la consultation des rendez-vous")
    ignored = STOP_WORDS | {"donnez", "affichez", "montrez", "liste", "lister", "afficher", "consulter", "obtenir", "archive", "archives", "termine", "termines", "mes", "nos", "les", "ensemble", "rendez", "vous"}
    remainder = [word for word in re.findall(r"[a-z0-9]+", clean) if word not in ignored]
    # Let the normal date parser handle dated requests without treating the date as a name.
    if requested_date:
        remainder = [word for word in remainder if not word.isdigit() and word not in {"aujourd", "hui", "demain", "apres"}]
    qs = _rdv_queryset_for_user(user)
    if archived:
        qs = qs.filter(statut=RendezVous.STATUT_TERMINE)
    if requested_date:
        qs = qs.filter(date_heure__date=requested_date)
    for word in remainder:
        qs = qs.filter(Q(patient__nom__icontains=word) | Q(patient__prenom__icontains=word) | Q(patient__numero_identite__icontains=word) | Q(medecin__nom__icontains=word) | Q(medecin__prenom__icontains=word))
    total = qs.count()
    title = "Rendez-vous archives" if archived else "Rendez-vous"
    rows = list(qs.order_by("date_heure", "pk")[:100])
    lines = [f"{title}: {total} resultat(s)."]
    for rdv in rows:
        lines.append(f"- ID {rdv.id} | {_dt(rdv.date_heure)} | Patient: {rdv.patient} | Medecin: {rdv.medecin} | Salle: {rdv.salle or 'Sans salle'} | {rdv.get_statut_display()}")
    if total > len(rows):
        lines.append(f"Affichage des {len(rows)} premiers sur {total}. Precisez une date ou un patient pour affiner.")
    if not total:
        lines.append("Aucun rendez-vous archive correspondant." if archived else "Aucun rendez-vous correspondant.")
    return {"success": True, "function": "list_archived_appointments" if archived else "list_appointments", "reply": "\n".join(lines), "arguments": {"total": total, "returned": len(rows), "archived": archived}}


def handle_chat_message(user, message):
    text = normalize_request(message or "")
    clean = _normalize(text)
    query = _extract_query(text)
    requested_date = _extract_date(text)

    if clean.strip(" !?.") in {"bonjour", "salut", "bonsoir", "coucou", "hello", "hi", "hey", "merci", "merci beaucoup"}:
        result = {"success": True, "function": "greeting", "reply": "Bonjour. Je peux rechercher un patient, consulter le planning ou preparer un rendez-vous. Precisez votre demande." if "merci" not in clean else "Avec plaisir. Avez-vous une autre question ?", "arguments": {}}
        append_conversation_turn(user, message, result["reply"])
        return result

    if not text:
        result = {"success": False, "function": "empty_message", "reply": "Ecrivez votre recherche.", "arguments": {}}
        append_conversation_turn(user, message, result["reply"])
        return result

    if clean.strip(" ?.!") in {"aide", "help", "exemples", "exemple", "comment ca marche", "que peux tu faire"}:
        result = get_help(user)
        append_conversation_turn(user, message, result["reply"])
        return result

    context = get_conversation_context(user)
    pending_question = context.pop("pending_medical_question", None)
    if pending_question:
        save_conversation_context(user, context)
        # A short name answer completes the last clarification, not a new global search.
        name = re.sub(r"^(?:de|du|pour|patient|patiente|le patient|la patiente)\s+", "", clean).strip(" .!?")
        new_request = re.search(r"\b(aide|help|annuler|supprimer|creer|modifier|planning|rendez|rdv|resume|archive|archives|salles|bonjour|merci|non|stop|oui|diagnostic|traitement|consultations|dossier)\b", name)
        if name and len(name.split()) <= 5 and not new_request:
            completed = f"{pending_question.rstrip(' ?.!')} de {name}"
            result = _medical_tool_response(user, completed, _normalize(completed))
            if result:
                append_conversation_turn(user, message, result["reply"])
                return result

    result = _handle_pending_action_confirmation(user, text, clean)
    if result:
        append_conversation_turn(user, message, result["reply"])
        return result

    result = _handle_appointment_action_request(user, text, clean)
    if result:
        append_conversation_turn(user, message, result["reply"])
        return result

    result = _appointment_list_response(user, clean, requested_date)
    if result:
        append_conversation_turn(user, message, result["reply"])
        return result

    # Medical answers must come from Django data and must preserve the current
    # patient context.  Running this before the optional LLM prevents a vague
    # follow-up (for example, "toutes les consultations") from losing the
    # patient selected in the preceding request.
    result = _medical_tool_response(user, text, clean)
    if result:
        append_conversation_turn(user, message, result["reply"])
        return result

    result = _handle_rule_based_message(user, text, clean, query, requested_date)
    # Explicit clinic commands use deterministic Django queries first.  This
    # avoids needless LLM latency/cost and never lets a model choose data.
    if result.get("function") != "clarification_needed":
        append_conversation_turn(user, message, result["reply"])
        return result

    llm_result = get_llm_fallback(user, text)
    if llm_result:
        append_conversation_turn(user, message, llm_result["reply"])
        return llm_result

    append_conversation_turn(user, message, result["reply"])
    return result
