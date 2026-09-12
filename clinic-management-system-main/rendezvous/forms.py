from django import forms
from .models import RendezVous
from .services import find_rdv_conflict, medecin_is_available


class RendezVousForm(forms.ModelForm):
    class Meta:
        model = RendezVous
        fields = "__all__"
        widgets = {
            "date_heure": forms.DateTimeInput(attrs={"type": "datetime-local"}),
            "notes": forms.Textarea(attrs={"rows": 3}),
        }

    def clean(self):
        cleaned_data = super().clean()
        if self.instance.pk and self.instance.archived:
            raise forms.ValidationError("Ce rendez-vous est archive et en lecture seule.")
        requested_status = cleaned_data.get("statut")
        if (
            requested_status in {
                RendezVous.STATUT_PATIENT_ARRIVE,
                RendezVous.STATUT_EN_CONSULTATION,
            }
            and requested_status != self.instance.statut
        ):
            self.add_error(
                "statut",
                "Utilisez l'action d'arrivee du patient ou le demarrage de consultation.",
            )
        patient = cleaned_data.get("patient")
        medecin = cleaned_data.get("medecin")
        salle = cleaned_data.get("salle")
        type_salle_requis = cleaned_data.get("type_salle_requis")
        date_heure = cleaned_data.get("date_heure")
        duree_minutes = cleaned_data.get("duree_minutes") or 30

        if not date_heure:
            return cleaned_data

        if medecin:
            if not medecin_is_available(medecin, date_heure, duree_minutes):
                self.add_error("date_heure", "Le medecin n'est pas disponible a cette heure.")
            conflict = find_rdv_conflict(
                medecin_id=medecin.id,
                date_heure=date_heure,
                duree_minutes=duree_minutes,
                exclude_pk=self.instance.pk if self.instance else None,
            )
            if conflict:
                self.add_error("date_heure", "Le medecin est deja occupe sur ce creneau.")

        if patient:
            conflict = find_rdv_conflict(
                patient_id=patient.id,
                date_heure=date_heure,
                duree_minutes=duree_minutes,
                exclude_pk=self.instance.pk if self.instance else None,
            )
            if conflict:
                self.add_error("patient", "Le patient possede deja un rendez-vous a cette heure.")

        if salle:
            if salle.etat != "disponible":
                self.add_error("salle", "Cette salle n'est pas disponible.")
            if type_salle_requis and salle.type_salle != type_salle_requis:
                self.add_error("salle", "Cette salle n'est pas compatible avec le type de rendez-vous.")
            conflict = find_rdv_conflict(
                salle_id=salle.id,
                date_heure=date_heure,
                duree_minutes=duree_minutes,
                exclude_pk=self.instance.pk if self.instance else None,
            )
            if conflict:
                self.add_error("salle", "Cette salle est deja reservee sur ce creneau.")

        return cleaned_data
