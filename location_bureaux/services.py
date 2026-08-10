from django.utils import timezone

from notifications.services import send_email


def send_contrat_created_email(location):
    medecin = location.medecin
    if not medecin.email:
        return {"sent": False, "dry_run": False, "error": "Email medecin manquant."}
    subject = f"Contrat de location bureau - {location.bureau.nom}"
    message = (
        f"Bonjour Dr {medecin.prenom} {medecin.nom},\n\n"
        f"Votre contrat de location de bureau a ete cree.\n\n"
        f"Bureau : {location.bureau.nom} ({location.bureau.numero})\n"
        f"Periode : {location.date_debut:%d/%m/%Y} au {location.date_fin:%d/%m/%Y}\n"
        f"Montant mensuel : {location.montant_mensuel} MAD\n"
        f"Caution : {location.caution} MAD\n\n"
        "Merci de consulter votre interface medecin pour le suivi."
    )
    return send_email(
        to_email=medecin.email,
        subject=subject,
        message=message,
        notification_type="location_bureau_contrat_creation",
    )


def location_dashboard_stats():
    from .models import Bureau, LocationBureau, PaiementLocation

    today = timezone.localdate()
    return {
        "bureaux_disponibles": Bureau.objects.filter(etat=Bureau.ETAT_DISPONIBLE).count(),
        "bureaux_occupes": Bureau.objects.filter(etat=Bureau.ETAT_OCCUPE).count(),
        "contrats_actifs": LocationBureau.objects.filter(statut=LocationBureau.STATUT_ACTIF).count(),
        "revenus_mensuels": str(sum(c.montant_mensuel for c in LocationBureau.objects.filter(statut=LocationBureau.STATUT_ACTIF))),
        "paiements_retard": PaiementLocation.objects.filter(statut=PaiementLocation.STATUT_RETARD).count(),
        "date": today.isoformat(),
    }