from django import forms

from .models import Patient, validate_cin


class PatientForm(forms.ModelForm):
    class Meta:
        model = Patient
        fields = "__all__"
        labels = {
            "numero_identite": "CIN",
        }
        widgets = {
            "date_naissance": forms.DateInput(attrs={"type": "date"}),
            "adresse": forms.Textarea(attrs={"rows": 3}),
            "allergies": forms.Textarea(attrs={"rows": 3}),
            "antecedents": forms.Textarea(attrs={"rows": 3}),
            "traitements_en_cours": forms.Textarea(attrs={"rows": 3}),
        }

    def clean_numero_identite(self):
        return validate_cin(self.cleaned_data.get("numero_identite"))