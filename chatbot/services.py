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

try:
    from location_bureaux.models import Bureau, LocationBureau, PaiementLocation
except Exception:
    Bureau = LocationBureau = PaiementLocation = None


ROLE_ADMIN = ProfilUtilisateur.ROLE_ADMIN
ROLE_MEDECIN = ProfilUtilisateur.ROLE_MEDECIN
ROLE_RECEPTION = ProfilUtilisateur.ROLE_RECEPTION

STOP_WORDS = {
    "je", "j", "veux", "voudrais", "besoin", "svp", "stp", "merci", "donne", "moi",
    "montre", "affiche", "voir", "trouve", "trouver", "cherche", "chercher", "recherche",
    "sur", "de", "du", "des", "le", "la", "les", "un", "une", "a", "au", "aux", "avec",
    "pour", "dans", "patient", "patients", "medecin", "medecins", "docteur", "doctor",
    "dr", "rendez", "vous", "rendezvous", "rdv", "planning", "consultation", "consultations",
    "salle", "salles", "bureau", "bureaux", "location", "contrat", "paiement", "cin",
    "bghit", "chno", "wach", "kayen", "kayn", "liya", "dyal", "lina", "had", "hada",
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


def _forbidden(action="cette action"):
    return {
        "success": False,
        "function": "rbac_denied",
        "reply": f"Acces refuse: votre role ne permet pas {action}.",
        "arguments": {},
    }


def _normalize(text):
    text = (text or "").lower()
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


def search_location_bureaux(user, query=""):
    if Bureau is None or LocationBureau is None:
        return {"success": False, "function": "search_location_bureaux", "reply": "Module location bureaux non disponible.", "arguments": {}}
    if not _allowed(user, [ROLE_ADMIN, ROLE_MEDECIN]):
        return _forbidden("la consultation de location des bureaux")

    role = _role(user)
    query = (query or "").strip()
    if role == ROLE_MEDECIN:
        medecin = _doctor_profile(user)
        contrats = LocationBureau.objects.select_related("bureau", "medecin").filter(medecin=medecin).order_by("-date_debut")
        if not contrats:
            reply = "Aucun contrat de location trouve pour votre compte medecin."
        else:
            lines = ["Votre location bureau:"]
            for c in contrats[:5]:
                lines.append(f"- {c.bureau.nom} ({c.bureau.numero}) | {c.date_debut:%d/%m/%Y} -> {c.date_fin:%d/%m/%Y} | {c.montant_mensuel} MAD | {c.get_statut_display()}")
            reply = "\n".join(lines)
        return {"success": True, "function": "search_location_bureaux", "reply": reply, "arguments": {"scope": "medecin"}}

    bureaux = Bureau.objects.all().order_by("numero", "nom")
    if query:
        bureaux = bureaux.filter(Q(nom__icontains=query) | Q(numero__icontains=query) | Q(etage__icontains=query) | Q(type__icontains=query))
    lines = ["Bureaux de location:"]
    for b in bureaux[:10]:
        lines.append(f"- {b.nom} ({b.numero}) | {b.get_etat_display()} | {b.prix_mensuel} MAD/mois")
    if len(lines) == 1:
        lines.append("Aucun bureau trouve.")
    return {"success": True, "function": "search_location_bureaux", "reply": "\n".join(lines), "arguments": {"query": query}}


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
        if Bureau and LocationBureau:
            reply += f" Bureaux: {Bureau.objects.count()} total, {LocationBureau.objects.filter(statut=LocationBureau.STATUT_ACTIF).count()} contrats actifs."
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
        common.extend(["- chercher medecin cardiologie", "- bureaux disponibles"])
    if role == ROLE_MEDECIN:
        common.append("- mon bureau")
    return {"success": True, "function": "help", "reply": "\n".join(common), "arguments": {"role": role}}


def handle_chat_message(user, message):
    text = (message or "").strip()
    clean = _normalize(text)
    query = _extract_query(text)
    requested_date = _extract_date(text)

    if not text:
        return {"success": False, "function": "empty_message", "reply": "Ecrivez votre recherche.", "arguments": {}}

    if _has(clean, "aide", "help", "comment", "exemple"):
        return get_help(user)

    if _has(clean, "annul", "supprim", "cancel"):
        confirmed = "confirmer annulation" in clean or "confirmation" in clean
        return cancel_appointment(user, _first_id(text), confirmed=confirmed)

    if _has(clean, "bureau", "bureaux", "location", "contrat", "paiement"):
        return search_location_bureaux(user, query)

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
