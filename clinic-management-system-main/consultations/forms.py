from django import forms
from .models import Consultation


class ConsultationForm(forms.ModelForm):
    class Meta:
        model = Consultation
        exclude = ("terminee",)
        widgets = {
            "date_consultation": forms.DateTimeInput(attrs={"type": "datetime-local"}),
            "date_fin_consultation": forms.DateTimeInput(attrs={"type": "datetime-local"}),
            "prochain_controle": forms.DateInput(attrs={"type": "date"}),
            "symptomes": forms.Textarea(attrs={"rows": 3}),
            "examen_clinique": forms.Textarea(attrs={"rows": 3}),
            "diagnostic": forms.Textarea(attrs={"rows": 3}),
            "traitement": forms.Textarea(attrs={"rows": 3}),
            "recommandations": forms.Textarea(attrs={"rows": 3}),
            "notes": forms.Textarea(attrs={"rows": 3}),
        }
