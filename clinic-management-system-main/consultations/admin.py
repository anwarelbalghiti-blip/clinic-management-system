from django.contrib import admin

from .models import Consultation, LigneOrdonnance, Ordonnance


class LigneOrdonnanceInline(admin.TabularInline):
    model = LigneOrdonnance
    extra = 1


@admin.register(Consultation)
class ConsultationAdmin(admin.ModelAdmin):
    list_display = ("patient", "medecin", "date_consultation", "motif", "prochain_controle")
    list_filter = ("date_consultation", "medecin")
    search_fields = ("patient__nom", "patient__prenom", "medecin__nom", "medecin__prenom", "motif", "diagnostic")
    date_hierarchy = "date_consultation"
    ordering = ("-date_consultation",)

    def has_change_permission(self, request, obj=None):
        return super().has_change_permission(request, obj) and not (obj and obj.terminee)

    def has_delete_permission(self, request, obj=None):
        return super().has_delete_permission(request, obj) and not (obj and obj.terminee)


@admin.register(Ordonnance)
class OrdonnanceAdmin(admin.ModelAdmin):
    list_display = ("consultation", "date_prescription")
    search_fields = ("consultation__patient__nom", "consultation__patient__prenom")
    inlines = [LigneOrdonnanceInline]


@admin.register(LigneOrdonnance)
class LigneOrdonnanceAdmin(admin.ModelAdmin):
    list_display = ("ordonnance", "medicament", "dosage", "frequence", "duree")
    search_fields = ("medicament", "dosage")
