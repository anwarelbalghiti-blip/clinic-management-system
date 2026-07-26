from django.contrib import admin
from django.core.exceptions import ValidationError
from django.db import transaction

from .forms import MedecinForm
from .models import Medecin
from .services import sync_medecin_user


@admin.register(Medecin)
class MedecinAdmin(admin.ModelAdmin):
    form = MedecinForm
    list_display = ("nom", "prenom", "specialite", "numero_ordre", "telephone", "email", "user", "actif")
    list_filter = ("specialite", "actif")
    search_fields = ("nom", "prenom", "specialite", "numero_ordre", "telephone", "email", "user__username")
    ordering = ("nom", "prenom")

    def save_model(self, request, obj, form, change):
        password = form.cleaned_data.get("password") or None
        with transaction.atomic():
            super().save_model(request, obj, form, change)
            _, errors = sync_medecin_user(obj, password=password, require_password=not change or obj.user_id is None)
            if errors:
                raise ValidationError(errors)