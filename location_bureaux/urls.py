from django.urls import path

from .views import bureaux_api, bureaux_disponibles_api, contrat_pdf_api, dashboard_api, locations_api, paiements_api


urlpatterns = [
    path("dashboard/", dashboard_api, name="api_location_bureaux_dashboard"),
    path("bureaux-disponibles/", bureaux_disponibles_api, name="api_location_bureaux_bureaux_disponibles"),
    path("bureaux/", bureaux_api, name="api_location_bureaux_bureaux"),
    path("bureaux/<int:pk>/", bureaux_api, name="api_location_bureaux_bureau_detail"),
    path("locations/", locations_api, name="api_location_bureaux_locations"),
    path("locations/<int:pk>/", locations_api, name="api_location_bureaux_location_detail"),
    path("paiements/", paiements_api, name="api_location_bureaux_paiements"),
    path("paiements/<int:pk>/", paiements_api, name="api_location_bureaux_paiement_detail"),
    path("locations/<int:pk>/pdf/", contrat_pdf_api, name="api_location_bureaux_contrat_pdf"),
]