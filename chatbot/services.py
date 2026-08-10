import re
from datetime import datetime, time, timedelta

from django.db.models import Q
from django.utils import timezone
from django.utils.dateparse import parse_date

from accounts.models import ProfilUtilisateur
from medecins.models import Medecin
from patients.models import Patient
from rendezvous.models import RendezVous
from salles.models import Salle


ROLE_ADMIN = ProfilUtilisateur.ROLE_ADMIN
ROLE_MEDECIN = ProfilUtilisateur.ROLE_MEDECIN
ROLE_RECEPTION = ProfilUtilisateur.ROLE_RECEPTION

STOP_WORDS = {
    "je", "j", "veux", "voudrais", "besoin", "svp", "stp", "merci", "donne", "moi",
    "montre", "affiche", "voir", "trouve", "trouver", "cherche", "chercher", "recherche",
    "sur", "de", "du", "des", "le", "la", "les", "un", "une", "a", "au", "aux", "avec",
    "pour", "dans", "patient", "patients", "medecin", "medecins", "docteur", "doctor",
    "dr", "rendez", "vous", "rendezvous", "rdv", "planning", "consultation", "consultations",
    "salle", "salles", "cin", "bghit", "chno", "wach", "kayen", "kayn", "liya", "dyal", "lina",
}


def _role(user):
    if user.is_superuser:
        return ROLE_ADMIN
    profile = getattr(user, "profil_clinique", None)
    return profile.role if profile else ""


def _doctor_profile(user):
    return getattr(user, "fiche_medecin", None)


def _allowed(user, roles):
    return _role(user) in roles


def _forbidden():
    return {"success": False, "function": "rbac_denied", "reply": "Votre role ne permet pas cette recherche.", "arguments": {}}


def _normalize(text):
    text = (text or "").lower()
    for src, dst in {"Ã©": "e", "Ã¨": "e", "Ãª": "e", "Ã ": "a", "Ã¢": "a", "Ã§": "c", "Ã¹": "u", "Ã»": "u", "-": " ", "'": " "}.items():
        text = text.replace(src, dst)
    return re.sub(r"\s+", " ", text).strip()


def _has(text, *words):
    clean = _normalize(text)
    return any(word in clean for word in words)


def _extract_query(message):
    words = []
    for raw in re.findall(r"[A-Za-z0-9_@.]+", message or ""):
        clean = _normalize(raw)
        if clean in STOP_WORDS or len(clean) < 2:
            continue
        words.append(raw.strip())
    return " ".join(words).strip()


def _extract_date(message):
    clean = _normalize(message)
    today = timezone.localdate()
    if "apres demain" in clean:
        return today + timedelta(days=2)
    if "demain" in clean or "ghda" in clean:
        return today + timedelta(days=1)
    if "aujourd" in clean or "lyom" in clean:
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
    match = re.search(r"\b(\d+)\b", message or "")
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
        qs = qs.filter(
            Q(nom__icontains=query)
            | Q(prenom__icontains=query)
            | Q(numero_identite__icontains=query.upper())
            | Q(telephone__icontains=query)
            | Q(email__icontains=query)
        )
    return qs.order_by("nom", "prenom")


def _format_patient_with_rdv(user, patient):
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

    lines.append("Rendez-vous:")
    for rdv in rdvs:
        salle = rdv.salle.nom if rdv.salle_id else "Sans salle"
        lines.append(
            f"- {_dt(rdv.date_heure)} | Medecin: {rdv.medecin} | Salle: {salle} | "
            f"Statut: {rdv.get_statut_display()} | Motif: {rdv.motif}"
        )
    return "\n".join(lines)


def _format_patients_with_rdvs(user, qs):
    patients = list(qs[:5])
    if not patients:
        return "Aucun patient trouve avec cette recherche."
    parts = []
    for patient in patients:
        parts.append(_format_patient_with_rdv(user, patient))
    return "\n\n".join(parts)


def _format_medecins(qs):
    medecins = list(qs[:8])
    if not medecins:
        return "Aucun medecin trouve avec cette recherche."
    lines = ["Medecins trouves :"]
    for m in medecins:
        state = "actif" if m.actif else "inactif"
        lines.append(f"- Dr {m.prenom} {m.nom} | {m.get_specialite_display()} | {state}")
    return "\n".join(lines)


def _format_rdv(qs):
    rdvs = list(qs[:10])
    if not rdvs:
        return "Aucun rendez-vous trouve avec cette recherche."
    lines = ["Rendez-vous trouves :"]
    for r in rdvs:
        salle = r.salle.nom if r.salle_id else "Sans salle"
        lines.append(f"- {_dt(r.date_heure)} | Patient: {r.patient} | Medecin: {r.medecin} | Salle: {salle} | {r.get_statut_display()} | {r.motif}")
    return "\n".join(lines)


def search_patient(user, query):
    if not _allowed(user, [ROLE_ADMIN, ROLE_RECEPTION, ROLE_MEDECIN]):
        return _forbidden()
    if len((query or "").strip()) < 2:
        return {"success": False, "function": "search_patient", "reply": "Ecrivez le nom, prenom, CIN, telephone ou email du patient.", "arguments": {"query": query}}
    qs = _find_patients(user, query)
    return {"success": True, "function": "search_patient", "reply": _format_patients_with_rdvs(user, qs), "arguments": {"query": query}}


def search_medecin(user, query):
    if not _allowed(user, [ROLE_ADMIN, ROLE_RECEPTION]):
        return _forbidden()
    query = (query or "").strip()
    qs = Medecin.objects.all().order_by("nom", "prenom")
    if query:
        qs = qs.filter(
            Q(nom__icontains=query)
            | Q(prenom__icontains=query)
            | Q(email__icontains=query)
            | Q(telephone__icontains=query)
            | Q(specialite__icontains=query)
        )
    return {"success": True, "function": "search_medecin", "reply": _format_medecins(qs), "arguments": {"query": query}}


def search_rendezvous(user, query=None, requested_date=None):
    if not _allowed(user, [ROLE_ADMIN, ROLE_RECEPTION, ROLE_MEDECIN]):
        return _forbidden()

    qs = _rdv_queryset_for_user(user)
    if requested_date:
        start = timezone.make_aware(datetime.combine(requested_date, time.min))
        end = timezone.make_aware(datetime.combine(requested_date, time.max))
        qs = qs.filter(date_heure__gte=start, date_heure__lte=end)

    query = (query or "").strip()
    if query:
        qs = qs.filter(
            Q(patient__nom__icontains=query)
            | Q(patient__prenom__icontains=query)
            | Q(patient__numero_identite__icontains=query.upper())
            | Q(medecin__nom__icontains=query)
            | Q(medecin__prenom__icontains=query)
            | Q(salle__nom__icontains=query)
            | Q(motif__icontains=query)
            | Q(statut__icontains=query)
        )
    return {"success": True, "function": "search_rendezvous", "reply": _format_rdv(qs.order_by("date_heure")), "arguments": {"query": query, "date": requested_date.isoformat() if requested_date else ""}}


def get_available_rooms(user):
    if not _allowed(user, [ROLE_ADMIN, ROLE_RECEPTION, ROLE_MEDECIN]):
        return _forbidden()
    qs = Salle.objects.filter(etat=Salle.ETAT_DISPONIBLE).order_by("nom")[:20]
    if not qs:
        reply = "Aucune salle disponible actuellement."
    else:
        lines = ["Salles disponibles :"]
        for s in qs:
            lines.append(f"- {s.nom} | {s.get_type_salle_display()} | capacite {s.capacite}")
        reply = "\n".join(lines)
    return {"success": True, "function": "get_available_rooms", "reply": reply, "arguments": {}}


def cancel_appointment(user, rendezvous_id):
    if not _allowed(user, [ROLE_ADMIN, ROLE_RECEPTION]):
        return _forbidden()
    if not rendezvous_id:
        return {"success": False, "function": "cancel_appointment", "reply": "Donnez le numero du rendez-vous a annuler.", "arguments": {}}
    rdv = RendezVous.objects.filter(pk=rendezvous_id).first()
    if not rdv:
        return {"success": False, "function": "cancel_appointment", "reply": "Aucun rendez-vous trouve avec ce numero.", "arguments": {"rendezvous_id": rendezvous_id}}
    rdv.statut = RendezVous.STATUT_ANNULE
    rdv.save(update_fields=["statut", "date_modification"])
    return {"success": True, "function": "cancel_appointment", "reply": f"Le rendez-vous de {rdv.patient} a ete annule.", "arguments": {"rendezvous_id": rendezvous_id}}


def get_summary(user):
    today = timezone.localdate()
    if _role(user) == ROLE_MEDECIN:
        count = _rdv_queryset_for_user(user).filter(date_heure__date=today).count()
        reply = f"Aujourd'hui, vous avez {count} rendez-vous."
    else:
        reply = f"Aujourd'hui: {RendezVous.objects.filter(date_heure__date=today).count()} rendez-vous, {Patient.objects.count()} patients, {Medecin.objects.filter(actif=True).count()} medecins actifs, {Salle.objects.filter(etat=Salle.ETAT_DISPONIBLE).count()} salles disponibles."
    return {"success": True, "function": "get_summary", "reply": reply, "arguments": {}}


def handle_chat_message(user, message):
    text = (message or "").strip()
    clean = _normalize(text)
    query = _extract_query(text)
    requested_date = _extract_date(text)

    if not text:
        return {"success": False, "function": "empty_message", "reply": "Ecrivez votre recherche.", "arguments": {}}

    if _has(clean, "annul", "supprim", "cancel"):
        return cancel_appointment(user, _first_id(text))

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

    # Recherche libre: un simple nom comme "Ahmed" retourne patient + rendez-vous + salle.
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

    return {
        "success": True,
        "function": "not_found",
        "reply": "Je n'ai rien trouve avec cette recherche. Essayez avec le nom complet, le CIN, le nom du medecin ou une date.",
        "arguments": {"query": free_query},
    }