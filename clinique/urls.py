from django.contrib import admin
from django.urls import include, path
from consultations.views import consultations_api, consultation_from_rendezvous_api, consultation_terminer_api
from medecins.views import medecins_api
from patients.views import patients_api
from rendezvous.views import rendezvous_api, rendezvous_verifier_api, rendezvous_action_api
from salles.views import salles_api, salles_disponibles_api

from . import frontend_views


def crud(prefix, module):
    return [
        path("", frontend_views.crud_list, {"role": prefix, "module": module}, name=f"{prefix}_{module}_list"),
        path("nouveau/", frontend_views.crud_create, {"role": prefix, "module": module}, name=f"{prefix}_{module}_create"),
        path("<int:pk>/modifier/", frontend_views.crud_edit, {"role": prefix, "module": module}, name=f"{prefix}_{module}_edit"),
        path("<int:pk>/supprimer/", frontend_views.crud_delete, {"role": prefix, "module": module}, name=f"{prefix}_{module}_delete"),
    ]


urlpatterns = [
    path("api/chatbot/", include("chatbot.urls")),
    path("api/location-bureaux/", include("location_bureaux.urls")),
    path("api/accounts/", include("accounts.urls")),
    path("api/patients/", patients_api, name="api_patients"),
    path("api/patients/<int:pk>/", patients_api, name="api_patient_detail"),
    path("api/medecins/", medecins_api, name="api_medecins"),
    path("api/medecins/<int:pk>/", medecins_api, name="api_medecin_detail"),
    path("api/rendezvous/verifier/", rendezvous_verifier_api, name="api_rendezvous_verifier"),
    path("api/rendezvous/", rendezvous_api, name="api_rendezvous"),
    path("api/rendezvous/<int:pk>/<str:action>/", rendezvous_action_api, name="api_rendezvous_action"),
    path("api/rendezvous/<int:pk>/", rendezvous_api, name="api_rendezvous_detail"),
    path("api/salles/disponibles/", salles_disponibles_api, name="api_salles_disponibles"),
    path("api/salles/", salles_api, name="api_salles"),
    path("api/salles/<int:pk>/", salles_api, name="api_salle_detail"),
    path("api/consultations/", consultations_api, name="api_consultations"),
    path("api/consultations/from-rendezvous/<int:rdv_id>/", consultation_from_rendezvous_api, name="api_consultation_from_rendezvous"),
    path("api/consultations/<int:pk>/terminer/", consultation_terminer_api, name="api_consultation_terminer"),
    path("api/consultations/<int:pk>/", consultations_api, name="api_consultation_detail"),

    path("", frontend_views.login_page, name="home"),
    path("login/", frontend_views.login_page, name="login_page"),
    path("logout/", frontend_views.logout_page, name="logout_page"),
    path("dashboard/", frontend_views.dashboard, name="dashboard"),
    path("admin-dashboard/", frontend_views.admin_dashboard, name="admin_dashboard"),
    path("admin-dashboard/patients/", include(crud("admin", "patients"))),
    path("admin-dashboard/medecins/", include(crud("admin", "medecins"))),
    path("admin-dashboard/rendezvous/", include(crud("admin", "rendezvous"))),
    path("admin-dashboard/consultations/", include(crud("admin", "consultations"))),
    path("reception/", frontend_views.reception_dashboard, name="reception_dashboard"),
    path("reception/patients/", include(crud("reception", "reception_patients"))),
    path("reception/rendezvous/", include(crud("reception", "reception_rendezvous"))),
    path("medecin-dashboard/", frontend_views.medecin_dashboard, name="medecin_dashboard"),
    path("medecin-dashboard/patients/", include(crud("medecin", "medecin_patients"))),
    path("medecin-dashboard/rendezvous/", include(crud("medecin", "medecin_rendezvous"))),
    path("medecin-dashboard/consultations/", include(crud("medecin", "medecin_consultations"))),
    path("admin/", admin.site.urls),
]
