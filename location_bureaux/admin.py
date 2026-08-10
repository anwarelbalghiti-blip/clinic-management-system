from django.contrib import admin

from .models import Bureau, LocationBureau, PaiementLocation


@admin.register(Bureau)
class BureauAdmin(admin.ModelAdmin):
    list_display = ("numero", "nom", "etage", "type", "prix_mensuel", "etat")
    list_filter = ("etat", "type", "etage")
    search_fields = ("nom", "numero", "description")


@admin.register(LocationBureau)
class LocationBureauAdmin(admin.ModelAdmin):
    list_display = ("medecin", "bureau", "date_debut", "date_fin", "montant_mensuel", "statut")
    list_filter = ("statut", "date_debut", "date_fin")
    search_fields = ("medecin__nom", "medecin__prenom", "bureau__nom", "bureau__numero")


@admin.register(PaiementLocation)
class PaiementLocationAdmin(admin.ModelAdmin):
    list_display = ("contrat", "mois", "montant", "date_paiement", "mode_paiement", "statut")
    list_filter = ("statut", "mode_paiement", "mois")
    search_fields = ("contrat__medecin__nom", "contrat__medecin__prenom", "contrat__bureau__nom")