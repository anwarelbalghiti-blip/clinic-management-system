from decimal import Decimal, InvalidOperation

from rest_framework import serializers

from .models import Bureau, LocationBureau, PaiementLocation


BUREAU_NOM_ALIASES = {
    "Bureau consultation": Bureau.NOM_CONSULTATION_GENERALE,
    "Bureau Consultation": Bureau.NOM_CONSULTATION_GENERALE,
    "Bureau de consultation": Bureau.NOM_CONSULTATION_GENERALE,
    "Bureau Consultation Generale": Bureau.NOM_CONSULTATION_GENERALE,
    "Bureau Consultation GÃ©nÃ©rale": Bureau.NOM_CONSULTATION_GENERALE,
    "Bureau Cardiologie": Bureau.NOM_CARDIOLOGIE,
    "Bureau Dermatologie": Bureau.NOM_DERMATOLOGIE,
    "Bureau Pediatrie": Bureau.NOM_PEDIATRIE,
    "Bureau PÃ©diatrie": Bureau.NOM_PEDIATRIE,
    "Bureau Gynecologie": Bureau.NOM_GYNECOLOGIE,
    "Bureau GynÃ©cologie": Bureau.NOM_GYNECOLOGIE,
    "Bureau ORL": Bureau.NOM_ORL,
    "Bureau Ophtalmologie": Bureau.NOM_OPHTALMOLOGIE,
    "Bureau Psychologie": Bureau.NOM_PSYCHOLOGIE,
    "Bureau Kinesitherapie": Bureau.NOM_KINESITHERAPIE,
    "Bureau KinÃ©sithÃ©rapie": Bureau.NOM_KINESITHERAPIE,
    "Bureau Medecine Interne": Bureau.NOM_MEDECINE_INTERNE,
    "Bureau MÃ©decine Interne": Bureau.NOM_MEDECINE_INTERNE,
    "Bureau Administratif": Bureau.NOM_ADMINISTRATIF,
    "Bureau Polyvalent": Bureau.NOM_POLYVALENT,
}


def normalize_decimal(value):
    if value in (None, ""):
        return value
    if isinstance(value, str):
        value = value.strip().replace(" ", "").replace(",", ".")
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise serializers.ValidationError("Valeur numerique invalide.")


class BureauSerializer(serializers.ModelSerializer):
    nom = serializers.CharField()
    type_label = serializers.CharField(source="get_type_display", read_only=True)
    etat_label = serializers.CharField(source="get_etat_display", read_only=True)

    class Meta:
        model = Bureau
        fields = ["id", "nom", "numero", "etage", "superficie", "type", "type_label", "prix_mensuel", "etat", "etat_label", "description"]

    def validate_nom(self, value):
        cleaned = (value or "").strip()
        normalized = BUREAU_NOM_ALIASES.get(cleaned)
        if normalized:
            return normalized
        valid_names = {choice[0] for choice in Bureau.NOM_CHOICES}
        if cleaned in valid_names:
            return cleaned
        raise serializers.ValidationError("Nom de bureau invalide. Choisissez un nom dans la liste.")

    def validate_superficie(self, value):
        value = normalize_decimal(value)
        if value < 0:
            raise serializers.ValidationError("La superficie ne peut pas etre negative.")
        return value

    def validate_prix_mensuel(self, value):
        value = normalize_decimal(value)
        if value < 0:
            raise serializers.ValidationError("Le prix mensuel ne peut pas etre negatif.")
        return value


class LocationBureauSerializer(serializers.ModelSerializer):
    medecin_label = serializers.CharField(source="medecin.__str__", read_only=True)
    bureau_label = serializers.CharField(source="bureau.__str__", read_only=True)
    statut_label = serializers.CharField(source="get_statut_display", read_only=True)

    class Meta:
        model = LocationBureau
        fields = [
            "id", "medecin", "medecin_label", "bureau", "bureau_label", "date_debut", "date_fin",
            "montant_mensuel", "caution", "statut", "statut_label", "observations",
        ]

    def validate_montant_mensuel(self, value):
        value = normalize_decimal(value)
        if value <= 0:
            raise serializers.ValidationError("Le montant mensuel doit etre positif.")
        return value

    def validate_caution(self, value):
        value = normalize_decimal(value)
        if value < 0:
            raise serializers.ValidationError("La caution ne peut pas etre negative.")
        return value

    def validate(self, attrs):
        instance = self.instance
        medecin = attrs.get("medecin", getattr(instance, "medecin", None))
        bureau = attrs.get("bureau", getattr(instance, "bureau", None))
        statut = attrs.get("statut", getattr(instance, "statut", LocationBureau.STATUT_ACTIF))
        date_debut = attrs.get("date_debut", getattr(instance, "date_debut", None))
        date_fin = attrs.get("date_fin", getattr(instance, "date_fin", None))

        if date_debut and date_fin and date_fin <= date_debut:
            raise serializers.ValidationError("La date de fin doit etre superieure a la date de debut.")

        if statut != LocationBureau.STATUT_ACTIF:
            return attrs

        if bureau and bureau.etat == Bureau.ETAT_MAINTENANCE:
            raise serializers.ValidationError("Un bureau en maintenance n'est pas louable.")

        if bureau and date_debut and date_fin:
            bureau_conflicts = LocationBureau.objects.filter(
                bureau=bureau,
                statut=LocationBureau.STATUT_ACTIF,
                date_debut__lt=date_fin,
                date_fin__gt=date_debut,
            )
            if instance:
                bureau_conflicts = bureau_conflicts.exclude(pk=instance.pk)
            if bureau_conflicts.exists():
                raise serializers.ValidationError("Ce bureau est deja loue sur cette periode.")

        if medecin and date_debut and date_fin:
            medecin_conflicts = LocationBureau.objects.filter(
                medecin=medecin,
                statut=LocationBureau.STATUT_ACTIF,
                date_debut__lt=date_fin,
                date_fin__gt=date_debut,
            )
            if instance:
                medecin_conflicts = medecin_conflicts.exclude(pk=instance.pk)
            if medecin_conflicts.exists():
                raise serializers.ValidationError("Ce medecin possede deja un bureau loue sur cette periode.")

        return attrs


class PaiementLocationSerializer(serializers.ModelSerializer):
    contrat_label = serializers.CharField(source="contrat.__str__", read_only=True)
    medecin_label = serializers.CharField(source="contrat.medecin.__str__", read_only=True)
    bureau_label = serializers.CharField(source="contrat.bureau.__str__", read_only=True)
    mode_paiement_label = serializers.CharField(source="get_mode_paiement_display", read_only=True)
    statut_label = serializers.CharField(source="get_statut_display", read_only=True)

    class Meta:
        model = PaiementLocation
        fields = [
            "id", "contrat", "contrat_label", "medecin_label", "bureau_label", "mois", "montant",
            "date_paiement", "mode_paiement", "mode_paiement_label", "statut", "statut_label",
        ]

    def validate_montant(self, value):
        value = normalize_decimal(value)
        if value <= 0:
            raise serializers.ValidationError("Le montant doit etre positif.")
        return value