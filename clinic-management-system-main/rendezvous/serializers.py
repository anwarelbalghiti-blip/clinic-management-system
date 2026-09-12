from rest_framework import serializers
from salles.models import Salle

from .models import RendezVous
from .services import find_rdv_conflict, medecin_is_available


class RendezVousSerializer(serializers.ModelSerializer):
    archived = serializers.SerializerMethodField()
    scheduled_end = serializers.DateTimeField(read_only=True)
    patient_nom = serializers.SerializerMethodField()
    medecin_nom = serializers.SerializerMethodField()
    salle_nom = serializers.CharField(source="salle.nom", read_only=True)
    type_salle_requis_label = serializers.CharField(source="get_type_salle_requis_display", read_only=True)
    statut_label = serializers.CharField(source="get_statut_display", read_only=True)

    class Meta:
        model = RendezVous
        fields = [
            "id",
            "archived",
            "scheduled_end",
            "patient",
            "patient_nom",
            "medecin",
            "medecin_nom",
            "salle",
            "salle_nom",
            "type_salle_requis",
            "type_salle_requis_label",
            "date_heure",
            "duree_minutes",
            "motif",
            "statut",
            "statut_label",
            "notes",
        ]

    def get_patient_nom(self, obj):
        return str(obj.patient)

    def get_archived(self, obj):
        return obj.is_archived(self.context.get("now"))

    def get_medecin_nom(self, obj):
        return str(obj.medecin)

    def validate(self, attrs):
        instance = self.instance
        if instance and instance.archived:
            raise serializers.ValidationError("Ce rendez-vous est archive et en lecture seule.")

        requested_status = attrs.get("statut")
        current_status = getattr(instance, "statut", None)
        if (
            requested_status in {
                RendezVous.STATUT_PATIENT_ARRIVE,
                RendezVous.STATUT_EN_CONSULTATION,
            }
            and requested_status != current_status
        ):
            raise serializers.ValidationError(
                {"statut": "Utilisez l'action d'arrivee du patient ou le demarrage de consultation."}
            )
        patient = attrs.get("patient", getattr(instance, "patient", None))
        medecin = attrs.get("medecin", getattr(instance, "medecin", None))
        salle = attrs.get("salle", getattr(instance, "salle", None))
        type_salle_requis = attrs.get("type_salle_requis", getattr(instance, "type_salle_requis", RendezVous.TYPE_CONSULTATION))
        date_heure = attrs.get("date_heure", getattr(instance, "date_heure", None))
        duree_minutes = attrs.get("duree_minutes", getattr(instance, "duree_minutes", 30))

        if not patient:
            raise serializers.ValidationError({"patient": "Patient obligatoire."})
        if not medecin:
            raise serializers.ValidationError({"medecin": "Medecin obligatoire."})
        if not salle:
            raise serializers.ValidationError({"salle": "Salle obligatoire."})
        if not date_heure:
            raise serializers.ValidationError({"date_heure": "Date et heure obligatoires."})
        if int(duree_minutes or 0) <= 0:
            raise serializers.ValidationError({"duree_minutes": "La duree doit etre positive."})

        if not medecin_is_available(medecin, date_heure, duree_minutes):
            raise serializers.ValidationError({"date_heure": "Le medecin n'est pas disponible a cette heure."})

        if salle.etat != Salle.ETAT_DISPONIBLE:
            raise serializers.ValidationError({"salle": "Cette salle n'est pas disponible."})

        if salle.type_salle != type_salle_requis:
            raise serializers.ValidationError({"salle": "Cette salle n'est pas compatible avec le type de rendez-vous."})

        exclude_pk = instance.pk if instance else None

        medecin_conflict = find_rdv_conflict(
            medecin_id=medecin.id,
            date_heure=date_heure,
            duree_minutes=duree_minutes,
            exclude_pk=exclude_pk,
        )
        if medecin_conflict:
            raise serializers.ValidationError({"date_heure": "Le medecin est deja occupe sur ce creneau."})

        patient_conflict = find_rdv_conflict(
            patient_id=patient.id,
            date_heure=date_heure,
            duree_minutes=duree_minutes,
            exclude_pk=exclude_pk,
        )
        if patient_conflict:
            raise serializers.ValidationError({"patient": "Le patient possede deja un rendez-vous a cette heure."})

        salle_conflict = find_rdv_conflict(
            salle_id=salle.id,
            date_heure=date_heure,
            duree_minutes=duree_minutes,
            exclude_pk=exclude_pk,
        )
        if salle_conflict:
            raise serializers.ValidationError({"salle": "Cette salle est deja reservee sur ce creneau."})

        return attrs
