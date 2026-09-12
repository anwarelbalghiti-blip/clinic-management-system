from django.contrib import admin

from .models import RendezVous


@admin.register(RendezVous)
class RendezVousAdmin(admin.ModelAdmin):
    list_display = ("patient", "medecin", "date_heure", "duree_minutes", "statut", "motif")
    list_filter = ("statut", "date_heure", "medecin")
    search_fields = ("patient__nom", "patient__prenom", "medecin__nom", "medecin__prenom", "motif")
    date_hierarchy = "date_heure"
    ordering = ("date_heure",)

    def has_change_permission(self, request, obj=None):
        return super().has_change_permission(request, obj) and not (obj and obj.archived)

    def has_delete_permission(self, request, obj=None):
        # Disable bulk deletion as it cannot enforce per-object archive protection.
        return obj is not None and not obj.archived and super().has_delete_permission(request, obj)
