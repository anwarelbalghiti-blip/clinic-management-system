from django.contrib import admin

from .models import Patient


@admin.register(Patient)
class PatientAdmin(admin.ModelAdmin):
    list_display = ("nom", "prenom", "date_naissance", "sexe", "telephone", "actif")
    list_filter = ("sexe", "actif", "groupe_sanguin")
    search_fields = ("nom", "prenom", "telephone", "email", "numero_identite")
    ordering = ("nom", "prenom")
