from django import forms

from .models import Salle


class SalleForm(forms.ModelForm):
    class Meta:
        model = Salle
        fields = "__all__"
        widgets = {
            "notes": forms.Textarea(attrs={"rows": 3}),
        }