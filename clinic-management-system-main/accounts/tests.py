from django.apps import apps
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from chatbot.tools import TOOL_FUNCTIONS, chatbot_tool_definitions
from medecins.models import Medecin

from .models import ProfilUtilisateur


class FeatureRemovalTests(TestCase):
    def test_login_and_core_menus_still_work_for_all_roles(self):
        for role in ("admin", "medecin", "reception"):
            with self.subTest(role=role):
                user = get_user_model().objects.create_user(
                    username=role, email=f"{role}@example.test", password="test-password",
                )
                ProfilUtilisateur.objects.create(user=user, role=role)
                doctor = None
                if role == "medecin":
                    doctor = Medecin.objects.create(user=user, nom="Test", prenom="Doctor", numero_ordre="TEST123")
                response = self.client.post(reverse("api_login"), {
                    "email": user.email, "password": "test-password",
                }, content_type="application/json")
                self.assertEqual(response.status_code, 200)
                data = response.json()
                self.assertEqual(data["role"], role)
                self.assertNotIn("Location bureaux", data["menu"])
                self.assertIn("Patients", data["menu"])
                self.assertIn("Planning" if doctor else "Rendez-vous", data["menu"])
                self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)
                if doctor:
                    self.assertEqual(data["medecin_id"], doctor.pk)
                session = self.client.get(reverse("api_session"))
                self.assertEqual(session.status_code, 200)
                self.assertEqual(session.json()["id"], user.pk)
                self.assertEqual(session.json()["role"], role)
                self.client.logout()

    def test_removed_endpoints_are_unavailable_and_core_endpoints_remain(self):
        for endpoint in ("dashboard/", "bureaux/", "bureaux-disponibles/", "locations/", "paiements/", "locations/1/pdf/"):
            with self.subTest(endpoint=endpoint):
                self.assertEqual(self.client.get(f"/api/location-bureaux/{endpoint}").status_code, 404)
        for name in ("api_patients", "api_medecins", "api_salles", "api_rendezvous", "api_consultations"):
            with self.subTest(name=name):
                self.assertEqual(self.client.get(reverse(name)).status_code, 401)

    def test_removed_models_and_tools_are_not_registered(self):
        self.assertFalse(apps.is_installed("location_bureaux"))
        self.assertFalse(any(model._meta.app_label == "location_bureaux" for model in apps.get_models()))
        names = {entry["function"]["name"] for entry in chatbot_tool_definitions()}
        self.assertNotIn("get_office_information", names)
        self.assertNotIn("get_office_information", TOOL_FUNCTIONS)
        for name in ("get_available_rooms", "get_patient_consultations", "prepare_cancel_appointment"):
            self.assertIn(name, names)
            self.assertIn(name, TOOL_FUNCTIONS)
