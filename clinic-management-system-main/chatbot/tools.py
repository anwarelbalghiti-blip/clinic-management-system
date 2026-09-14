import re
import unicodedata
from datetime import datetime, time, timedelta

from django.db import transaction
from django.db.models import Count, Min, Q
from django.utils import timezone
from django.utils.dateparse import parse_date

from accounts.models import ProfilUtilisateur
from consultations.models import Consultation, LigneOrdonnance, Ordonnance
from medecins.models import Medecin
from patients.models import Patient
from rendezvous.models import RendezVous
from rendezvous.serializers import RendezVousSerializer
from rendezvous.views import first_error, safe_send_rdv_created_notifications
from salles.models import Salle



ROLE_ADMIN = ProfilUtilisateur.ROLE_ADMIN
ROLE_MEDECIN = ProfilUtilisateur.ROLE_MEDECIN
ROLE_RECEPTION = ProfilUtilisateur.ROLE_RECEPTION

PATIENT_FIELDS = {"name", "cin", "phone", "email", "appointments"}
APPOINTMENT_FIELDS = {"date_time", "patient", "doctor", "room", "status"}
CONSULTATION_FIELDS = {
    "date_time", "patient", "doctor", "motif", "symptoms", "clinical_exam",
    "diagnosis", "blood_pressure", "temperature", "weight", "treatment",
    "recommendations", "next_control", "prescription",
}
MEDICAL_RECORD_FIELDS = {"blood_type", "allergies", "history", "current_treatments"}
CANCEL_BLOCKED_STATUS_REASONS = {
    RendezVous.STATUT_EN_CONSULTATION: "Impossible d'annuler un rendez-vous deja en consultation.",
    RendezVous.STATUT_TERMINE: "Impossible d'annuler un rendez-vous termine.",
    RendezVous.STATUT_ANNULE: "Ce rendez-vous est deja annule.",
}


def role_for_user(user):
    if user.is_superuser:
        return ROLE_ADMIN
    profile = getattr(user, "profil_clinique", None)
    return profile.role if profile else ""


def doctor_profile(user):
    return getattr(user, "fiche_medecin", None)


def allowed(user, roles):
    return role_for_user(user) in roles


def forbidden(action):
    return {
        "success": False,
        "error": "permission_denied",
        "message": f"Acces refuse: votre role ne permet pas {action}.",
    }


def action_forbidden(action):
    return {
        "success": False,
        "error": "permission_denied",
        "message": f"Acces refuse: votre role ne permet pas {action}.",
    }


def normalize_query(value):
    return (value or "").strip()


def normalize_text(value):
    text = (value or "").lower()
    return "".join(
        char for char in unicodedata.normalize("NFKD", text)
        if not unicodedata.combining(char)
    )


def parse_tool_date(value):
    if not value:
        return None
    if value == "today":
        return timezone.localdate()
    if value == "tomorrow":
        return timezone.localdate() + timezone.timedelta(days=1)
    fr = re.match(r"^(\d{1,2})/(\d{1,2})/(20\d{2})$", str(value).strip())
    if fr:
        day, month, year = map(int, fr.groups())
        try:
            return timezone.datetime(year, month, day).date()
        except ValueError:
            return None
    parsed = parse_date(str(value))
    return parsed


def date_window(value):
    parsed = parse_tool_date(value)
    if not parsed:
        return None
    start = timezone.make_aware(datetime.combine(parsed, time.min))
    end = timezone.make_aware(datetime.combine(parsed, time.max))
    return start, end


def parse_action_date(date_value=None, message=None):
    text = normalize_text(message)
    if "apres demain" in text:
        return timezone.localdate() + timedelta(days=2)
    if "demain" in text or "tomorrow" in text:
        return timezone.localdate() + timedelta(days=1)
    if "aujourd" in text or "today" in text:
        return timezone.localdate()
    if date_value:
        return parse_tool_date(date_value)
    iso = re.search(r"\b(20\d{2}-\d{2}-\d{2})\b", message or "")
    if iso:
        return parse_tool_date(iso.group(1))
    fr = re.search(r"\b(\d{1,2})/(\d{1,2})/(20\d{2})\b", message or "")
    if fr:
        day, month, year = map(int, fr.groups())
        try:
            return timezone.datetime(year, month, day).date()
        except ValueError:
            return None
    return None


def parse_action_datetime(date_value=None, time_value=None, message=None):
    if date_value and time_value:
        parsed_date = parse_tool_date(date_value)
        try:
            parsed_time = datetime.strptime(str(time_value), "%H:%M").time()
        except ValueError:
            return None
        return timezone.make_aware(datetime.combine(parsed_date, parsed_time)) if parsed_date else None

    text = normalize_text(message)
    target_date = parse_action_date(date_value, message)
    time_match = re.search(r"\b(\d{1,2})(?:h|:)(\d{2})?\b", text)
    if target_date and time_match:
        hour = int(time_match.group(1))
        minute = int(time_match.group(2) or 0)
        if hour > 23 or minute > 59:
            return None
        return timezone.make_aware(datetime.combine(target_date, time(hour, minute)))
    return None


def parse_time_from_message(message):
    match = re.search(r"\b(\d{1,2})(?:h|:)(\d{2})?\b", normalize_text(message))
    if not match:
        return None
    hour = int(match.group(1))
    minute = int(match.group(2) or 0)
    if hour > 23 or minute > 59:
        return None
    return time(hour, minute)


def patient_queryset_for_user(user):
    qs = Patient.objects.filter(actif=True)
    if role_for_user(user) == ROLE_MEDECIN:
        medecin = doctor_profile(user)
        return qs.filter(rendezvous__medecin=medecin).distinct() if medecin else qs.none()
    return qs


def appointment_queryset_for_user(user):
    qs = RendezVous.objects.select_related("patient", "medecin", "salle")
    if role_for_user(user) == ROLE_MEDECIN:
        medecin = doctor_profile(user)
        return qs.filter(medecin=medecin) if medecin else qs.none()
    return qs


def appointment_action_queryset_for_user(user):
    if allowed(user, [ROLE_ADMIN, ROLE_RECEPTION]):
        return RendezVous.objects.select_related("patient", "medecin", "salle")
    return RendezVous.objects.none()


def can_write_appointments(user):
    return allowed(user, [ROLE_ADMIN, ROLE_RECEPTION])


def medical_patient_queryset_for_user(user):
    if not allowed(user, [ROLE_ADMIN, ROLE_MEDECIN]):
        return Patient.objects.none()
    qs = Patient.objects.filter(actif=True)
    if role_for_user(user) == ROLE_MEDECIN:
        medecin = doctor_profile(user)
        return qs.filter(consultations__medecin=medecin).distinct() if medecin else qs.none()
    return qs


def consultation_queryset_for_user(user):
    if not allowed(user, [ROLE_ADMIN, ROLE_MEDECIN]):
        return Consultation.objects.none()
    qs = Consultation.objects.select_related("patient", "medecin", "rendezvous").prefetch_related("ordonnance__lignes")
    if role_for_user(user) == ROLE_MEDECIN:
        medecin = doctor_profile(user)
        return qs.filter(medecin=medecin) if medecin else qs.none()
    return qs


def wants_any(message, words):
    clean = normalize_text(message)
    return any(word in clean for word in words)


def patient_fields_for_message(requested_fields, message):
    clean = normalize_text(message)
    fields = {field for field in requested_fields or [] if field in PATIENT_FIELDS}
    if wants_any(message, ["telephone", "tel", "phone"]):
        return ["name", "phone"]
    if re.search(r"\bcin\b", clean):
        return ["name", "cin"]
    if wants_any(message, ["date", "heure", "planning", "rendez-vous", "rdv", "medecin", "docteur", "doctor"]):
        return ["name", "appointments"]
    return sorted(fields or {"name"})


def appointment_fields_for_message(requested_fields, message):
    fields = {field for field in requested_fields or [] if field in APPOINTMENT_FIELDS}
    if wants_any(message, ["date", "heure"]):
        fields = {"date_time"}
    elif wants_any(message, ["medecin", "docteur", "doctor"]):
        fields = {"doctor"}
    elif wants_any(message, ["salle", "room"]):
        fields = {"room"}
    return sorted(fields or {"date_time", "patient", "doctor", "room", "status"})


def consultation_fields_for_message(requested_fields, message):
    fields = {field for field in requested_fields or [] if field in CONSULTATION_FIELDS}
    requested = set()
    for names, field in [(["diagnostic", "diagnostique"], "diagnosis"), (["traitement"], "treatment"), (["motif", "raison"], "motif"), (["ordonnance", "prescription", "medicament"], "prescription"), (["symptome"], "symptoms"), (["recommandation"], "recommendations")]:
        if wants_any(message, names):
            requested.add(field)
    if wants_any(message, ["date", "heure"]):
        requested.add("date_time")
    if wants_any(message, ["medecin", "docteur", "doctor", "qui"]):
        requested.add("doctor")
    if requested:
        return sorted(requested)
    if wants_any(message, ["derniere", "dernier", "prochaine"]):
        return ["date_time"]
    return sorted(fields or {"date_time", "doctor", "motif"})


def medical_record_fields_for_message(requested_fields, message):
    fields = {field for field in requested_fields or [] if field in MEDICAL_RECORD_FIELDS}
    if wants_any(message, ["allergie", "allergies"]):
        return ["allergies"]
    if wants_any(message, ["antecedent", "antecedents", "historique"]):
        return ["history"]
    if wants_any(message, ["traitement", "traitements"]):
        return ["current_treatments"]
    if wants_any(message, ["groupe sanguin", "sang"]):
        return ["blood_type"]
    return sorted(fields or MEDICAL_RECORD_FIELDS)


def format_datetime(value):
    local = timezone.localtime(value)
    return {
        "iso": local.isoformat(),
        "date": local.strftime("%d/%m/%Y"),
        "time": local.strftime("%H:%M"),
    }


def patient_display(patient):
    return f"{patient.prenom} {patient.nom}".strip()


def doctor_display(medecin):
    return f"Dr {medecin.prenom} {medecin.nom}".strip()


def build_patient_filter(args):
    filters = Q()
    for key in ["query", "name"]:
        value = normalize_query(args.get(key))
        if value:
            for part in value.split():
                if len(part) >= 2:
                    filters &= Q(nom__icontains=part) | Q(prenom__icontains=part)
    cin = normalize_query(args.get("cin"))
    phone = normalize_query(args.get("phone"))
    email = normalize_query(args.get("email"))
    if cin:
        filters |= Q(numero_identite__icontains=cin.upper())
    if phone:
        filters |= Q(telephone__icontains=phone)
    if email:
        filters |= Q(email__icontains=email)
    return filters


def serialize_appointment(rdv, fields):
    data = {}
    if "date_time" in fields:
        data["date_time"] = format_datetime(rdv.date_heure)
    if "patient" in fields:
        data["patient"] = patient_display(rdv.patient)
    if "doctor" in fields:
        data["doctor"] = doctor_display(rdv.medecin)
        data["doctor_specialty"] = rdv.medecin.get_specialite_display()
    if "room" in fields:
        data["room"] = rdv.salle.nom if rdv.salle_id else None
    if "status" in fields:
        data["status"] = rdv.get_statut_display()
    return data


def find_medical_patients(user, args):
    filters = build_patient_filter(args)
    if not filters:
        return []
    return list(medical_patient_queryset_for_user(user).filter(filters).order_by("nom", "prenom")[:5])


def serialize_prescription(consultation):
    ordonnance = getattr(consultation, "ordonnance", None)
    if not ordonnance:
        return None
    return {
        "date": ordonnance.date_prescription.isoformat(),
        "instructions": ordonnance.instructions_generales,
        "medications": [
            {
                "name": line.medicament,
                "dosage": line.dosage,
                "frequency": line.frequence,
                "duration": line.duree,
                "instructions": line.instructions,
            }
            for line in ordonnance.lignes.all()
        ],
    }


def serialize_consultation(consultation, fields):
    data = {}
    if "date_time" in fields:
        data["date_time"] = format_datetime(consultation.date_consultation)
    if "patient" in fields:
        data["patient"] = patient_display(consultation.patient)
    if "doctor" in fields:
        data["doctor"] = doctor_display(consultation.medecin)
        data["doctor_specialty"] = consultation.medecin.get_specialite_display()
    if "motif" in fields:
        data["motif"] = consultation.motif
    if "symptoms" in fields:
        data["symptoms"] = consultation.symptomes
    if "clinical_exam" in fields:
        data["clinical_exam"] = consultation.examen_clinique
    if "diagnosis" in fields:
        data["diagnosis"] = consultation.diagnostic
    if "blood_pressure" in fields:
        data["blood_pressure"] = consultation.tension_arterielle
    if "temperature" in fields:
        data["temperature"] = str(consultation.temperature or "")
    if "weight" in fields:
        data["weight"] = str(consultation.poids or "")
    if "treatment" in fields:
        data["treatment"] = consultation.traitement
    if "recommendations" in fields:
        data["recommendations"] = consultation.recommandations
    if "next_control" in fields:
        data["next_control"] = consultation.prochain_controle.isoformat() if consultation.prochain_controle else ""
    if "prescription" in fields:
        data["prescription"] = serialize_prescription(consultation)
    return data


def tool_search_patient(user, args, user_message=""):
    if not allowed(user, [ROLE_ADMIN, ROLE_RECEPTION, ROLE_MEDECIN]):
        return forbidden("la recherche patient")

    fields = patient_fields_for_message(args.get("fields"), user_message)
    filters = build_patient_filter(args)
    if not filters:
        return {
            "success": False,
            "error": "missing_query",
            "message": "Donnez un nom, CIN, telephone ou email de patient.",
        }

    patients = []
    patient_matches = patient_queryset_for_user(user).filter(filters).order_by("nom", "prenom")
    for patient in patient_matches[:20]:
        item = {"name": patient_display(patient)}
        if "cin" in fields:
            item["cin"] = patient.numero_identite
        if "phone" in fields:
            item["phone"] = patient.telephone
        if "email" in fields:
            item["email"] = patient.email
        if "appointments" in fields:
            appointment_fields = appointment_fields_for_message(args.get("appointment_fields"), user_message)
            appointments = appointment_queryset_for_user(user).filter(patient=patient).order_by("-date_heure")[:5]
            item["appointments"] = [
                serialize_appointment(rdv, appointment_fields)
                for rdv in appointments
            ]
        patients.append(item)

    return {
        "success": True,
        "tool": "search_patient",
        "count": len(patients),
        "total": patient_matches.count(),
        "has_more": patient_matches.count() > len(patients),
        "patients": patients,
    }


def tool_search_doctor(user, args, user_message=""):
    if not allowed(user, [ROLE_ADMIN, ROLE_RECEPTION]):
        return forbidden("la recherche medecin")

    query = normalize_query(args.get("query") or args.get("name") or args.get("specialty"))
    qs = Medecin.objects.all().order_by("nom", "prenom")
    if query:
        qs = qs.filter(
            Q(nom__icontains=query)
            | Q(prenom__icontains=query)
            | Q(specialite__icontains=query)
        )

    doctors = [
        {
            "name": doctor_display(medecin),
            "specialty": medecin.get_specialite_display(),
            "active": medecin.actif,
        }
        for medecin in qs[:50]
    ]
    return {"success": True, "tool": "search_doctor", "count": len(doctors), "total": qs.count(), "has_more": qs.count() > len(doctors), "doctors": doctors}


def tool_search_appointments(user, args, user_message=""):
    if not allowed(user, [ROLE_ADMIN, ROLE_RECEPTION, ROLE_MEDECIN]):
        return forbidden("la recherche rendez-vous")

    fields = appointment_fields_for_message(args.get("fields"), user_message)
    qs = appointment_queryset_for_user(user)

    patient_name = normalize_query(args.get("patient_name"))
    doctor_name = normalize_query(args.get("doctor_name"))
    status = normalize_query(args.get("status"))
    window = date_window(args.get("date"))

    if patient_name:
        for part in patient_name.split():
            qs = qs.filter(Q(patient__nom__icontains=part) | Q(patient__prenom__icontains=part))
    if doctor_name:
        for part in doctor_name.split():
            qs = qs.filter(Q(medecin__nom__icontains=part) | Q(medecin__prenom__icontains=part))
    if status:
        qs = qs.filter(statut__icontains=status)
    if window:
        qs = qs.filter(date_heure__gte=window[0], date_heure__lte=window[1])

    appointments = [serialize_appointment(rdv, fields) for rdv in qs.order_by("date_heure")[:100]]
    return {
        "success": True,
        "tool": "search_appointments",
        "count": len(appointments),
        "appointments": appointments,
    }


def tool_get_today_summary(user, args=None, user_message=""):
    if not allowed(user, [ROLE_ADMIN, ROLE_RECEPTION, ROLE_MEDECIN]):
        return forbidden("le resume du jour")

    today = timezone.localdate()
    appointments = appointment_queryset_for_user(user).filter(date_heure__date=today).count()
    data = {"date": today.isoformat(), "appointments_today": appointments}
    if role_for_user(user) == ROLE_MEDECIN:
        data["accessible_patients"] = patient_queryset_for_user(user).count()
    elif role_for_user(user) == ROLE_RECEPTION:
        data["patients"] = Patient.objects.filter(actif=True).count()
        data["available_rooms"] = Salle.objects.filter(etat=Salle.ETAT_DISPONIBLE).count()
    else:
        data["patients"] = Patient.objects.filter(actif=True).count()
        data["active_doctors"] = Medecin.objects.filter(actif=True).count()
        data["available_rooms"] = Salle.objects.filter(etat=Salle.ETAT_DISPONIBLE).count()
    return {"success": True, "tool": "get_today_summary", "summary": data}


def tool_get_available_rooms(user, args=None, user_message=""):
    if not allowed(user, [ROLE_ADMIN, ROLE_RECEPTION, ROLE_MEDECIN]):
        return forbidden("la consultation des salles")

    from rendezvous.services import get_available_salles
    args = args or {}
    start = parse_action_datetime(args.get("date"), args.get("time"), user_message)
    if start is None:
        if re.search(r"\b\d{1,2}[:h]\d{0,2}|\b\d{4}-\d{2}-\d{2}|demain", user_message, re.I):
            return {"success": False, "message": "Precisez une date et une heure valides pour verifier les salles."}
        start = timezone.now()
    try:
        duration = int(args.get("duration_minutes", 30))
        if not 1 <= duration <= 1440:
            raise ValueError
    except (ValueError, TypeError):
        return {"success": False, "message": "La duree doit etre comprise entre 1 et 1440 minutes."}
    rooms = [{"name": room.nom, "type": room.get_type_salle_display(), "capacity": room.capacite}
             for room in get_available_salles(date_heure=start, duree_minutes=duration)]
    return {"success": True, "tool": "get_available_rooms", "count": len(rooms), "rooms": rooms,
            "date_time": format_datetime(start), "duration_minutes": duration}





def tool_get_patient_medical_record(user, args, user_message=""):
    if not allowed(user, [ROLE_ADMIN, ROLE_MEDECIN]):
        return forbidden("la consultation du dossier medical")

    patients = find_medical_patients(user, args)
    if not patients:
        return {"success": True, "tool": "get_patient_medical_record", "count": 0, "patients": []}
    if len(patients) > 1:
        return {"success": True, "tool": "get_patient_medical_record", "count": len(patients), "patients": [{"name": patient_display(p)} for p in patients]}

    patient = patients[0]
    fields = medical_record_fields_for_message(args.get("fields"), user_message)
    record = {"patient": patient_display(patient)}
    if "blood_type" in fields:
        record["blood_type"] = patient.groupe_sanguin
    if "allergies" in fields:
        record["allergies"] = patient.allergies
    if "history" in fields:
        record["history"] = patient.antecedents
    if "current_treatments" in fields:
        record["current_treatments"] = patient.traitements_en_cours
    return {"success": True, "tool": "get_patient_medical_record", "count": 1, "records": [record]}


def tool_list_patient_medical_records(user, args=None, user_message=""):
    """Return a bounded list of medical records within the user's clinical scope."""
    if not allowed(user, [ROLE_ADMIN, ROLE_MEDECIN]):
        return forbidden("la consultation des dossiers medicaux")

    args = args or {}
    try:
        limit = int(args.get("limit", 20))
    except (TypeError, ValueError):
        limit = 20
    limit = max(1, min(limit, 50))

    patients = medical_patient_queryset_for_user(user).order_by("nom", "prenom")
    total = patients.count()
    records = []
    for patient in patients[:limit]:
        consultations = consultation_queryset_for_user(user).filter(patient=patient)
        latest = consultations.order_by("-date_consultation").first()
        records.append(
            {
                "patient": patient_display(patient),
                "birth_date": patient.date_naissance.isoformat() if patient.date_naissance else "",
                "blood_type": patient.groupe_sanguin,
                "allergies": patient.allergies,
                "history": patient.antecedents,
                "current_treatments": patient.traitements_en_cours,
                "consultation_count": consultations.count(),
                "latest_consultation_date": latest.date_consultation.isoformat() if latest else "",
            }
        )
    return {
        "success": True,
        "tool": "list_patient_medical_records",
        "count": len(records),
        "total": total,
        "has_more": total > len(records),
        "records": records,
    }


def tool_get_patient_visit_summary(user, args, user_message=""):
    """Administrative visit history: no diagnosis or consultation content is exposed."""
    if not allowed(user, [ROLE_ADMIN, ROLE_RECEPTION, ROLE_MEDECIN]):
        return forbidden("la consultation des rendez-vous patient")

    patients = list(patient_queryset_for_user(user).filter(build_patient_filter(args)).order_by("nom", "prenom")[:20])
    if not patients:
        return {"success": True, "tool": "get_patient_visit_summary", "count": 0, "patients": []}
    if len(patients) > 1:
        return {
            "success": True,
            "tool": "get_patient_visit_summary",
            "count": len(patients),
            "patients": [{"name": patient_display(patient)} for patient in patients],
        }

    patient = patients[0]
    appointments = appointment_queryset_for_user(user).filter(patient=patient).order_by("-date_heure")
    attended_statuses = [RendezVous.STATUT_PATIENT_ARRIVE, RendezVous.STATUT_EN_CONSULTATION, RendezVous.STATUT_TERMINE]
    visits = appointments.filter(statut__in=attended_statuses)
    latest_visit = visits.first()
    return {
        "success": True,
        "tool": "get_patient_visit_summary",
        "count": 1,
        "patient": patient_display(patient),
        "appointments_total": appointments.count(),
        "visits_total": visits.count(),
        "latest_visit": serialize_appointment(latest_visit, ["date_time", "doctor", "room", "status"]) if latest_visit else None,
        "appointments": [serialize_appointment(appointment, ["date_time", "doctor", "room", "status"]) for appointment in appointments[:20]],
        "has_more": appointments.count() > 20,
    }


def tool_list_patients_with_appointments(user, args=None, user_message=""):
    """List patients that have non-cancelled appointments in the user's scope."""
    if not allowed(user, [ROLE_ADMIN, ROLE_RECEPTION, ROLE_MEDECIN]):
        return forbidden("la consultation des patients avec rendez-vous")

    rows = (
        appointment_queryset_for_user(user)
        .exclude(statut__in=[RendezVous.STATUT_ANNULE, RendezVous.STATUT_ABSENT])
        .values("patient_id", "patient__prenom", "patient__nom")
        .annotate(appointment_count=Count("id"), latest_appointment=Min("date_heure"))
        .order_by("patient__nom", "patient__prenom")
    )
    total = rows.count()
    patients = [
        {
            "name": f"{row['patient__prenom']} {row['patient__nom']}".strip(),
            "appointment_count": row["appointment_count"],
            "first_appointment": format_datetime(row["latest_appointment"]),
        }
        for row in rows[:50]
    ]
    return {
        "success": True,
        "tool": "list_patients_with_appointments",
        "count": len(patients),
        "total": total,
        "has_more": total > len(patients),
        "patients": patients,
    }


def tool_get_patient_consultations(user, args, user_message=""):
    if not allowed(user, [ROLE_ADMIN, ROLE_MEDECIN]):
        return forbidden("la consultation des donnees medicales")

    patients = find_medical_patients(user, args)
    if not patients:
        return {"success": True, "tool": "get_patient_consultations", "count": 0, "patients": []}
    if len(patients) > 1:
        return {"success": True, "tool": "get_patient_consultations", "count": len(patients), "patients": [{"name": patient_display(p)} for p in patients]}

    patient = patients[0]
    fields = consultation_fields_for_message(args.get("fields"), user_message)
    qs = consultation_queryset_for_user(user).filter(patient=patient)
    total = qs.count()
    if args.get("latest"):
        qs = qs.order_by("-date_consultation")[:1]
    else:
        qs = qs.order_by("-date_consultation")[:100]
    consultations = [serialize_consultation(consultation, fields) for consultation in qs]
    return {
        "success": True,
        "tool": "get_patient_consultations",
        "count": len(consultations),
        "patient": patient_display(patient),
        "total": total,
        "has_more": not args.get("latest") and total > len(consultations),
        "consultations": consultations,
    }


def tool_get_consultation_details(user, args, user_message=""):
    if not allowed(user, [ROLE_ADMIN, ROLE_MEDECIN]):
        return forbidden("la consultation des donnees medicales")

    consultation_id = args.get("consultation_id")
    qs = consultation_queryset_for_user(user)
    if consultation_id:
        consultation = qs.filter(pk=consultation_id).first()
    else:
        patients = find_medical_patients(user, args)
        if len(patients) != 1:
            return {"success": True, "tool": "get_consultation_details", "count": len(patients), "patients": [{"name": patient_display(p)} for p in patients]}
        consultation = qs.filter(patient=patients[0]).order_by("-date_consultation").first()
    if not consultation:
        return {"success": True, "tool": "get_consultation_details", "count": 0, "consultations": []}
    fields = consultation_fields_for_message(args.get("fields"), user_message)
    return {
        "success": True,
        "tool": "get_consultation_details",
        "count": 1,
        "consultations": [serialize_consultation(consultation, fields)],
    }


def tool_get_patient_prescriptions(user, args, user_message=""):
    args = {**args, "fields": ["date_time", "doctor", "prescription"]}
    return tool_get_patient_consultations(user, args, user_message=user_message)


def tool_get_patient_treatments(user, args, user_message=""):
    args = {**args, "fields": ["date_time", "treatment"]}
    return tool_get_patient_consultations(user, args, user_message=user_message)


def serialize_action_appointment(rdv):
    return {
        "id": rdv.id,
        "patient": patient_display(rdv.patient),
        "doctor": doctor_display(rdv.medecin),
        "date_time": format_datetime(rdv.date_heure),
        "room": rdv.salle.nom if rdv.salle_id else "",
        "status": rdv.get_statut_display(),
        "motif": rdv.motif,
    }


def appointment_action_snapshot(rdv):
    return {
        "appointment_id": rdv.id,
        "patient_id": rdv.patient_id,
        "doctor_id": rdv.medecin_id,
        "room_id": rdv.salle_id,
        "date_heure": rdv.date_heure.isoformat(),
        "status": rdv.statut,
    }


def appointment_snapshot_matches(rdv, snapshot):
    if not isinstance(snapshot, dict):
        return True
    return (
        snapshot.get("appointment_id") == rdv.id
        and snapshot.get("patient_id") == rdv.patient_id
        and snapshot.get("doctor_id") == rdv.medecin_id
        and snapshot.get("room_id") == rdv.salle_id
        and snapshot.get("date_heure") == rdv.date_heure.isoformat()
        and snapshot.get("status") == rdv.statut
    )


def filter_action_appointment_datetime(qs, args, user_message):
    date_time = parse_action_datetime(args.get("date"), args.get("time"), user_message)
    if date_time:
        return qs.filter(date_heure__gte=date_time, date_heure__lt=date_time + timedelta(minutes=1))

    target_date = parse_action_date(args.get("date"), user_message)
    if target_date:
        start = timezone.make_aware(datetime.combine(target_date, time.min))
        end = timezone.make_aware(datetime.combine(target_date, time.max))
        return qs.filter(date_heure__gte=start, date_heure__lte=end)
    return qs


def appointment_list_message(prefix, appointments):
    lines = [prefix]
    for index, rdv in enumerate(appointments, start=1):
        date_time = format_datetime(rdv.date_heure)
        lines.append(
            f"{index}. ID {rdv.id} | {date_time['date']} a {date_time['time']} | "
            f"{doctor_display(rdv.medecin)} | {rdv.get_statut_display()}"
        )
    return "\n".join(lines)


def has_action_locator(args, user_message):
    return bool(
        args.get("appointment_id")
        or args.get("rendezvous_id")
        or normalize_query(args.get("patient_name") or args.get("patient") or args.get("name"))
        or normalize_query(args.get("doctor_name") or args.get("doctor"))
        or parse_action_date(args.get("date"), user_message)
    )


def find_action_appointments(user, args, user_message=""):
    qs = appointment_action_queryset_for_user(user)
    appointment_id = args.get("appointment_id") or args.get("rendezvous_id")
    if appointment_id:
        return list(qs.filter(pk=appointment_id)[:1])

    patient_name = normalize_query(args.get("patient_name") or args.get("patient") or args.get("name"))
    doctor_name = normalize_query(args.get("doctor_name") or args.get("doctor"))
    if patient_name:
        patient_filter = Q()
        for part in patient_name.split():
            if len(part) >= 2:
                patient_filter |= Q(patient__nom__icontains=part) | Q(patient__prenom__icontains=part)
        qs = qs.filter(patient_filter or (Q(patient__nom__icontains=patient_name) | Q(patient__prenom__icontains=patient_name)))
    if doctor_name:
        doctor_filter = Q()
        for part in doctor_name.split():
            if len(part) >= 2 and part.lower() not in {"dr", "docteur", "doctor"}:
                doctor_filter |= Q(medecin__nom__icontains=part) | Q(medecin__prenom__icontains=part)
        qs = qs.filter(doctor_filter or (Q(medecin__nom__icontains=doctor_name) | Q(medecin__prenom__icontains=doctor_name)))
    qs = filter_action_appointment_datetime(qs, args, user_message)
    if args.get("next"):
        qs = qs.filter(date_heure__gte=timezone.now()).exclude(statut=RendezVous.STATUT_ANNULE)
        return list(qs.order_by("date_heure")[:1])
    return list(qs.order_by("date_heure")[:5])


def prepare_cancel_appointment(user, args, user_message=""):
    if not can_write_appointments(user):
        return action_forbidden("l'annulation de rendez-vous")
    entity_locator = bool(
        args.get("appointment_id")
        or args.get("rendezvous_id")
        or normalize_query(args.get("patient_name") or args.get("patient") or args.get("name"))
        or normalize_query(args.get("doctor_name") or args.get("doctor"))
    )
    if args.get("next") and not entity_locator:
        return {"success": False, "error": "missing_fields", "message": "Precisez le patient, l'ID ou le medecin du prochain rendez-vous a annuler."}
    if not has_action_locator(args, user_message) and not args.get("next"):
        return {"success": False, "error": "missing_fields", "message": "Precisez le patient, l'ID, le medecin ou la date du rendez-vous a annuler."}

    matches = find_action_appointments(user, args, user_message=user_message)
    if not matches:
        return {"success": False, "error": "not_found", "message": "Aucun rendez-vous annulable trouve."}
    if len(matches) > 1:
        return {
            "success": False,
            "error": "ambiguous",
            "message": appointment_list_message("Plusieurs rendez-vous correspondent. Precisez lequel annuler:", matches),
            "appointments": [serialize_action_appointment(rdv) for rdv in matches],
        }
    rdv = matches[0]
    if rdv.statut in CANCEL_BLOCKED_STATUS_REASONS:
        return {"success": False, "error": "not_cancellable", "message": CANCEL_BLOCKED_STATUS_REASONS[rdv.statut]}
    if rdv.archived:
        return {"success": False, "error": "not_cancellable", "message": "Ce rendez-vous est archive et en lecture seule."}
    return {
        "success": True,
        "requires_confirmation": True,
        "action": {
            "type": "cancel_appointment",
            "appointment_id": rdv.id,
            "target": appointment_action_snapshot(rdv),
        },
        "summary": serialize_action_appointment(rdv),
        "message": f"Je vais annuler le rendez-vous ID {rdv.id} de {patient_display(rdv.patient)} le {format_datetime(rdv.date_heure)['date']} a {format_datetime(rdv.date_heure)['time']}. Confirmez-vous ?",
    }


def resolve_patient(user, value):
    value = normalize_query(value)
    if not value:
        return None, "Patient obligatoire."
    filters = Q()
    for part in value.split():
        if len(part) >= 2:
            filters |= Q(nom__icontains=part) | Q(prenom__icontains=part)
    matches = list(Patient.objects.filter(filters or (Q(nom__icontains=value) | Q(prenom__icontains=value)), actif=True)[:5])
    if len(matches) != 1:
        return None, "Patient introuvable ou ambigu."
    return matches[0], ""


def resolve_doctor(value):
    value = normalize_query(value)
    if not value:
        return None, "Medecin obligatoire."
    filters = Q()
    for part in value.split():
        if len(part) >= 2 and part.lower() not in {"dr", "docteur", "doctor"}:
            filters |= Q(nom__icontains=part) | Q(prenom__icontains=part)
    matches = list(Medecin.objects.filter(filters or (Q(nom__icontains=value) | Q(prenom__icontains=value)), actif=True)[:5])
    if len(matches) != 1:
        return None, "Medecin introuvable ou ambigu."
    return matches[0], ""


def resolve_room(value, date_heure=None, duree_minutes=30, type_salle_requis=RendezVous.TYPE_CONSULTATION, exclude_pk=None):
    if value:
        filters = Q(nom__icontains=value)
        if str(value).isdigit():
            filters |= Q(id=int(value))
        rooms = Salle.objects.filter(filters, etat=Salle.ETAT_DISPONIBLE)
    else:
        from rendezvous.services import get_available_salles

        rooms = get_available_salles(
            date_heure=date_heure,
            duree_minutes=duree_minutes,
            type_salle_requis=type_salle_requis,
            exclude_rdv_id=exclude_pk,
        )
    room = rooms.first()
    if not room:
        return None, "Aucune salle disponible pour ce creneau."
    return room, ""


def validate_appointment_payload(payload, instance=None):
    serializer = RendezVousSerializer(instance, data=payload)
    if not serializer.is_valid():
        return None, first_error(serializer.errors)
    return serializer, ""


def prepare_create_appointment(user, args, user_message=""):
    if not can_write_appointments(user):
        return action_forbidden("la creation de rendez-vous")

    missing = []
    patient_name = args.get("patient_name") or args.get("patient")
    doctor_name = args.get("doctor_name") or args.get("doctor")
    date_heure = parse_action_datetime(args.get("date"), args.get("time"), user_message)
    motif = normalize_query(args.get("motif"))
    if not patient_name:
        missing.append("patient")
    if not doctor_name:
        missing.append("medecin")
    if not date_heure:
        missing.append("date_heure")
    if not motif:
        missing.append("motif")
    if missing:
        return {"success": False, "error": "missing_fields", "message": "Informations manquantes: " + ", ".join(missing)}

    patient, error = resolve_patient(user, patient_name)
    if error:
        return {"success": False, "error": "invalid_patient", "message": error}
    medecin, error = resolve_doctor(doctor_name)
    if error:
        return {"success": False, "error": "invalid_doctor", "message": error}
    duree_minutes = int(args.get("duree_minutes") or 30)
    type_salle_requis = args.get("type_salle_requis") or RendezVous.TYPE_CONSULTATION
    salle, error = resolve_room(args.get("room") or args.get("salle"), date_heure, duree_minutes, type_salle_requis)
    if error:
        return {"success": False, "error": "invalid_room", "message": error}

    payload = {
        "patient": patient.id,
        "medecin": medecin.id,
        "salle": salle.id,
        "type_salle_requis": type_salle_requis,
        "date_heure": date_heure.isoformat(),
        "duree_minutes": duree_minutes,
        "motif": motif,
        "statut": RendezVous.STATUT_PLANIFIE,
        "notes": normalize_query(args.get("notes")),
    }
    serializer, error = validate_appointment_payload(payload)
    if error:
        return {"success": False, "error": "validation_error", "message": error}
    summary = {
        "patient": patient_display(patient),
        "doctor": doctor_display(medecin),
        "date_time": format_datetime(date_heure),
        "room": salle.nom,
        "motif": motif,
    }
    return {
        "success": True,
        "requires_confirmation": True,
        "action": {"type": "create_appointment", "payload": payload},
        "summary": summary,
        "message": f"Je vais creer un rendez-vous pour {summary['patient']} avec {summary['doctor']} le {summary['date_time']['date']} a {summary['date_time']['time']} pour: {motif}. Confirmez-vous ?",
    }


def prepare_update_appointment(user, args, user_message=""):
    if not can_write_appointments(user):
        return action_forbidden("la modification de rendez-vous")
    if not has_action_locator(args, "") and not args.get("next"):
        return {"success": False, "error": "missing_fields", "message": "Precisez le patient, l'ID ou le medecin du rendez-vous a modifier."}

    matches = find_action_appointments(user, args, user_message=user_message)
    if not matches:
        return {"success": False, "error": "not_found", "message": "Aucun rendez-vous modifiable trouve."}
    if len(matches) > 1:
        return {
            "success": False,
            "error": "ambiguous",
            "message": appointment_list_message("Plusieurs rendez-vous correspondent. Precisez lequel modifier:", matches),
            "appointments": [serialize_action_appointment(rdv) for rdv in matches],
        }
    rdv = matches[0]
    new_date_heure = parse_action_datetime(args.get("new_date") or args.get("date"), args.get("new_time") or args.get("time"), user_message)
    if not new_date_heure and (args.get("new_time") or args.get("time") or parse_time_from_message(user_message)):
        new_time = parse_time_from_message(args.get("new_time") or args.get("time") or user_message)
        if new_time:
            current_date = timezone.localtime(rdv.date_heure).date()
            new_date_heure = timezone.make_aware(datetime.combine(current_date, new_time))
    if not new_date_heure:
        return {"success": False, "error": "missing_fields", "message": "Nouvelle date/heure obligatoire."}

    payload = {
        "patient": rdv.patient_id,
        "medecin": rdv.medecin_id,
        "salle": rdv.salle_id,
        "type_salle_requis": rdv.type_salle_requis,
        "date_heure": new_date_heure.isoformat(),
        "duree_minutes": rdv.duree_minutes,
        "motif": args.get("motif") or rdv.motif,
        "statut": rdv.statut,
        "notes": rdv.notes,
    }
    serializer, error = validate_appointment_payload(payload, instance=rdv)
    if error:
        return {"success": False, "error": "validation_error", "message": error}

    old_dt = format_datetime(rdv.date_heure)
    new_dt = format_datetime(new_date_heure)
    return {
        "success": True,
        "requires_confirmation": True,
        "action": {
            "type": "update_appointment",
            "appointment_id": rdv.id,
            "target": appointment_action_snapshot(rdv),
            "payload": payload,
        },
        "summary": {
            "appointment": serialize_action_appointment(rdv),
            "new_date_time": new_dt,
        },
        "message": f"Je vais deplacer le rendez-vous ID {rdv.id} de {patient_display(rdv.patient)} du {old_dt['date']} a {old_dt['time']} vers le {new_dt['date']} a {new_dt['time']}. Confirmez-vous ?",
    }


@transaction.atomic
def execute_appointment_action(user, action):
    action_type = action.get("type")
    if action_type == "cancel_appointment":
        if not can_write_appointments(user):
            return action_forbidden("l'annulation de rendez-vous")
        rdv = appointment_action_queryset_for_user(user).select_for_update(of=("self",)).filter(pk=action.get("appointment_id")).first()
        if not rdv:
            return {"success": False, "error": "not_found", "message": "Rendez-vous introuvable."}
        if not appointment_snapshot_matches(rdv, action.get("target")):
            return {"success": False, "error": "stale_action", "message": "Le rendez-vous a change depuis la demande. Relancez l'action."}
        if rdv.statut in CANCEL_BLOCKED_STATUS_REASONS:
            return {"success": False, "error": "not_cancellable", "message": CANCEL_BLOCKED_STATUS_REASONS[rdv.statut]}
        if rdv.archived:
            return {"success": False, "error": "not_cancellable", "message": "Ce rendez-vous est archive et en lecture seule."}
        rdv.statut = RendezVous.STATUT_ANNULE
        rdv.save(update_fields=["statut", "date_modification"])
        return {"success": True, "action": action_type, "appointment": serialize_action_appointment(rdv), "message": "Rendez-vous annule."}

    if action_type == "create_appointment":
        if not can_write_appointments(user):
            return action_forbidden("la creation de rendez-vous")
        serializer, error = validate_appointment_payload(action.get("payload") or {})
        if error:
            return {"success": False, "error": "validation_error", "message": error}
        rdv = serializer.save()
        safe_send_rdv_created_notifications(rdv, user=user)
        return {"success": True, "action": action_type, "appointment": serialize_action_appointment(rdv), "message": "Rendez-vous cree."}

    if action_type == "update_appointment":
        if not can_write_appointments(user):
            return action_forbidden("la modification de rendez-vous")
        rdv = appointment_action_queryset_for_user(user).select_for_update(of=("self",)).filter(pk=action.get("appointment_id")).first()
        if not rdv:
            return {"success": False, "error": "not_found", "message": "Rendez-vous introuvable."}
        if not appointment_snapshot_matches(rdv, action.get("target")):
            return {"success": False, "error": "stale_action", "message": "Le rendez-vous a change depuis la demande. Relancez l'action."}
        serializer, error = validate_appointment_payload(action.get("payload") or {}, instance=rdv)
        if error:
            return {"success": False, "error": "validation_error", "message": error}
        rdv = serializer.save()
        return {"success": True, "action": action_type, "appointment": serialize_action_appointment(rdv), "message": "Rendez-vous modifie."}

    return {"success": False, "error": "unknown_action", "message": "Action inconnue."}


TOOL_FUNCTIONS = {
    "search_patient": tool_search_patient,
    "search_doctor": tool_search_doctor,
    "search_appointments": tool_search_appointments,
    "get_patient_visit_summary": tool_get_patient_visit_summary,
    "list_patients_with_appointments": tool_list_patients_with_appointments,
    "get_today_summary": tool_get_today_summary,
    "get_available_rooms": tool_get_available_rooms,
    "get_patient_medical_record": tool_get_patient_medical_record,
    "list_patient_medical_records": tool_list_patient_medical_records,
    "get_patient_consultations": tool_get_patient_consultations,
    "get_consultation_details": tool_get_consultation_details,
    "get_patient_prescriptions": tool_get_patient_prescriptions,
    "get_patient_treatments": tool_get_patient_treatments,
    "prepare_cancel_appointment": prepare_cancel_appointment,
    "prepare_create_appointment": prepare_create_appointment,
    "prepare_update_appointment": prepare_update_appointment,
}


def execute_chatbot_tool(name, args, user, user_message=""):
    tool = TOOL_FUNCTIONS.get(name)
    if not tool:
        return {"success": False, "error": "unknown_tool", "message": "Outil chatbot inconnu."}
    if not isinstance(args, dict):
        return {"success": False, "error": "invalid_arguments", "message": "Arguments outil invalides."}
    try:
        return tool(user, args, user_message=user_message)
    except (ValueError, TypeError, OverflowError):
        return {"success": False, "error": "invalid_arguments", "message": "Informations invalides. Precisez le nom, la date et les valeurs demandees."}


def chatbot_tool_definitions():
    return [
        {
            "type": "function",
            "function": {
                "name": "search_patient",
                "description": "Search active patients visible to the authenticated user. Return only requested patient fields.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string"},
                        "name": {"type": "string"},
                        "cin": {"type": "string"},
                        "phone": {"type": "string"},
                        "email": {"type": "string"},
                        "fields": {
                            "type": "array",
                            "items": {"type": "string", "enum": sorted(PATIENT_FIELDS)},
                        },
                        "appointment_fields": {
                            "type": "array",
                            "items": {"type": "string", "enum": sorted(APPOINTMENT_FIELDS)},
                        },
                    },
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "search_doctor",
                "description": "Search doctors by name or specialty. Allowed for admin and reception roles.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string"},
                        "name": {"type": "string"},
                        "specialty": {"type": "string"},
                    },
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "search_appointments",
                "description": "Search appointments visible to the authenticated user with doctor scoping enforced by Django.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "patient_name": {"type": "string"},
                        "doctor_name": {"type": "string"},
                        "date": {"type": "string", "description": "YYYY-MM-DD, today, or tomorrow."},
                        "status": {"type": "string"},
                        "fields": {
                            "type": "array",
                            "items": {"type": "string", "enum": sorted(APPOINTMENT_FIELDS)},
                        },
                    },
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "get_today_summary",
                "description": "Get a minimal structured summary for today for the authenticated user's role.",
                "parameters": {"type": "object", "properties": {}},
            },
        },
        {
            "type": "function",
            "function": {
                "name": "get_available_rooms",
                "description": "List currently available clinic rooms.",
                "parameters": {"type": "object", "properties": {"date": {"type": "string"}, "time": {"type": "string"}, "duration_minutes": {"type": "integer", "minimum": 1, "maximum": 1440}}},
            },
        },
        {
            "type": "function",
            "function": {
                "name": "get_patient_medical_record",
                "description": "Read minimal patient medical-record fields stored on Patient. Admin and authorized doctors only.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string"},
                        "name": {"type": "string"},
                        "cin": {"type": "string"},
                        "fields": {
                            "type": "array",
                            "items": {"type": "string", "enum": sorted(MEDICAL_RECORD_FIELDS)},
                        },
                    },
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "get_patient_consultations",
                "description": "Read consultations for one patient visible to admin or the authorized doctor.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string"},
                        "name": {"type": "string"},
                        "cin": {"type": "string"},
                        "latest": {"type": "boolean"},
                        "fields": {
                            "type": "array",
                            "items": {"type": "string", "enum": sorted(CONSULTATION_FIELDS)},
                        },
                    },
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "get_patient_visit_summary",
                "description": "Return administrative appointment and attendance summary for one patient within the authenticated user's scope. Does not return medical consultation content.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "query": {"type": "string"},
                        "cin": {"type": "string"},
                    },
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "list_patients_with_appointments",
                "description": "List patients with non-cancelled appointments visible to the authenticated user, without medical consultation data.",
                "parameters": {"type": "object", "properties": {}},
            },
        },
        {
            "type": "function",
            "function": {
                "name": "list_patient_medical_records",
                "description": "List bounded medical-record summaries visible to the admin or authorized doctor, including dates and stored medical fields.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "limit": {"type": "integer", "minimum": 1, "maximum": 50},
                    },
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "get_consultation_details",
                "description": "Read one consultation by id, or the latest consultation for a patient, with Django authorization.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "consultation_id": {"type": "integer"},
                        "query": {"type": "string"},
                        "name": {"type": "string"},
                        "cin": {"type": "string"},
                        "fields": {
                            "type": "array",
                            "items": {"type": "string", "enum": sorted(CONSULTATION_FIELDS)},
                        },
                    },
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "get_patient_prescriptions",
                "description": "Read prescriptions/ordonnances attached to authorized patient consultations.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string"},
                        "name": {"type": "string"},
                        "cin": {"type": "string"},
                        "latest": {"type": "boolean"},
                    },
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "get_patient_treatments",
                "description": "Read treatments recorded in authorized patient consultations.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string"},
                        "name": {"type": "string"},
                        "cin": {"type": "string"},
                        "latest": {"type": "boolean"},
                    },
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "prepare_cancel_appointment",
                "description": "Prepare appointment cancellation. Never executes directly; returns a confirmation request.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "appointment_id": {"type": "integer"},
                        "patient_name": {"type": "string"},
                        "doctor_name": {"type": "string"},
                        "date": {"type": "string"},
                    },
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "prepare_create_appointment",
                "description": "Prepare appointment creation. Never creates directly; returns a confirmation request.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "patient_name": {"type": "string"},
                        "doctor_name": {"type": "string"},
                        "date": {"type": "string"},
                        "time": {"type": "string"},
                        "room": {"type": "string"},
                        "type_salle_requis": {"type": "string"},
                        "duree_minutes": {"type": "integer"},
                        "motif": {"type": "string"},
                        "notes": {"type": "string"},
                    },
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "prepare_update_appointment",
                "description": "Prepare appointment rescheduling. Never updates directly; returns a confirmation request.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "appointment_id": {"type": "integer"},
                        "patient_name": {"type": "string"},
                        "doctor_name": {"type": "string"},
                        "date": {"type": "string"},
                        "new_date": {"type": "string"},
                        "new_time": {"type": "string"},
                        "time": {"type": "string"},
                        "motif": {"type": "string"},
                    },
                },
            },
        },
    ]
