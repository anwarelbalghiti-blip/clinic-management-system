from django import forms

from .models import Medecin
from .services import validate_medecin_account_data


class MedecinForm(forms.ModelForm):
    password = forms.CharField(
        label="Mot de passe du compte medecin",
        required=False,
        widget=forms.PasswordInput(render_value=False),
        help_text="Obligatoire a la creation. Laisser vide en modification pour garder l'ancien mot de passe.",
    )

    class Meta:
        model = Medecin
        fields = "__all__"
        widgets = {
            "adresse_cabinet": forms.Textarea(attrs={"rows": 3}),
        }

    def clean(self):
        cleaned_data = super().clean()
        probe = self.instance
        probe.nom = cleaned_data.get("nom") or ""
        probe.prenom = cleaned_data.get("prenom") or ""
        probe.email = cleaned_data.get("email") or ""
        probe.telephone = cleaned_data.get("telephone") or ""
        probe.actif = cleaned_data.get("actif", True)

        errors = validate_medecin_account_data(
            probe,
            password=cleaned_data.get("password"),
            require_password=not bool(probe.user_id),
        )
        for field, message in errors.items():
            self.add_error(field if field in self.fields else None, message)
        return cleaned_data