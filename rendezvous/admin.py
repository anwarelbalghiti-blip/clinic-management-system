from django.contrib import admin

from .models import RendezVous


@admin.register(RendezVous)
class RendezVousAdmin(admin.ModelAdmin):
    list_display = ("patient", "medecin", "date_heure", "duree_minutes", "statut", "motif")
    list_filter = ("statut", "date_heure", "medecin")
    search_fields = ("patient__nom", "patient__prenom", "medecin__nom", "medecin__prenom", "motif")
    date_hierarchy = "date_heure"
    ordering = ("date_heure",)
