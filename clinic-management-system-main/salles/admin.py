from django.contrib import admin

from .models import Salle


@admin.register(Salle)
class SalleAdmin(admin.ModelAdmin):
    list_display = ("nom", "type_salle", "capacite", "etat")
    list_filter = ("type_salle", "etat")
    search_fields = ("nom", "notes")
    ordering = ("nom",)