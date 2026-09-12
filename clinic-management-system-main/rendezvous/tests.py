from datetime import datetime, timedelta, timezone as datetime_timezone
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from consultations.models import Consultation, Ordonnance
from medecins.models import Medecin
from patients.models import Patient
from salles.models import Salle

from .forms import RendezVousForm
from .models import RendezVous
from .serializers import RendezVousSerializer


@override_settings(USE_TZ=True, TIME_ZONE="Africa/Casablanca")
class AppointmentArchiveTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.patient = Patient.objects.create(
            nom="Archive", prenom="Patient", date_naissance="1990-01-01",
            sexe="M", numero_identite="ARCH123",
        )
        cls.doctor = Medecin.objects.create(
            nom="Archive", prenom="Doctor", specialite="generaliste", numero_ordre="ARCH123",
        )
        cls.room = Salle.objects.create(nom="Archive test")

    def setUp(self):
        self.now = timezone.make_aware(datetime(2030, 1, 14, 10), timezone.get_default_timezone())
        clock = patch("django.utils.timezone.now", return_value=self.now)
        self.clock = clock.start()
        self.addCleanup(clock.stop)
        admin = get_user_model().objects.create_superuser(username="archive-test-admin", password="test-password")
        self.client.force_login(admin)

    def appointment(self, minutes_ago=10, statut="planifie", duration=30):
        return RendezVous.objects.create(
            patient=self.patient, medecin=self.doctor, salle=self.room,
            date_heure=self.now - timedelta(minutes=minutes_ago),
            duree_minutes=duration, motif="Archive test", statut=statut,
        )

    def archived_ids(self):
        response = self.client.get(reverse("api_rendezvous"), {"archived": "true"})
        self.assertEqual(response.status_code, 200)
        return [row["id"] for row in response.json()]

    def test_only_finished_appointments_are_archived(self):
        for statut, expected in (("planifie", False), ("termine", True), ("en_consultation", False)):
            with self.subTest(statut=statut):
                rdv = self.appointment(minutes_ago=-60, statut=statut)
                self.assertEqual(rdv.archived, expected)
                self.assertEqual(RendezVousSerializer(rdv).data["archived"], expected)
        self.assertEqual(len(self.archived_ids()), 1)

    def test_open_appointment_remains_active_after_scheduled_end(self):
        rdv = self.appointment(minutes_ago=10, duration=45)
        self.assertFalse(rdv.is_archived(self.now))
        self.assertFalse(rdv.is_archived(self.now + timedelta(days=1)))

    def test_scheduled_end_does_not_archive_without_consultation_completion(self):
        rdv = self.appointment(minutes_ago=10)
        modified = rdv.date_modification
        self.assertNotIn(rdv.pk, self.archived_ids())
        self.clock.return_value = self.now + timedelta(days=1)
        self.assertNotIn(rdv.pk, self.archived_ids())
        rdv.refresh_from_db()
        self.assertEqual(rdv.statut, "planifie")
        self.assertEqual(rdv.date_modification, modified)

    def test_finished_appointment_archived_before_scheduled_end(self):
        rdv = self.appointment(statut="termine")
        self.assertGreater(rdv.scheduled_end, self.now)
        self.assertIn(rdv.pk, self.archived_ids())

    def test_manual_consultation_finish_archives_immediately(self):
        rdv = self.appointment(statut="en_consultation")
        consultation = Consultation.objects.create(
            patient=self.patient, medecin=self.doctor, rendezvous=rdv,
            date_consultation=rdv.date_heure, motif="Controle",
        )
        response = self.client.post(reverse("api_consultation_terminer", args=[consultation.pk]),
                                    {"diagnostic": "Normal", "ordonnance": "Repos"},
                                    content_type="application/json")
        self.assertEqual(response.status_code, 200)
        rdv.refresh_from_db()
        self.assertEqual(rdv.statut, "termine")
        self.assertIn(rdv.pk, self.archived_ids())
        consultation.refresh_from_db()
        self.assertEqual(consultation.diagnostic, "Normal")
        self.assertEqual(consultation.ordonnance.instructions_generales, "Repos")

    def test_archive_exposes_patient_consultation_count_and_history(self):
        rdv = self.appointment(statut="termine")
        Consultation.objects.create(
            patient=self.patient, medecin=self.doctor, rendezvous=rdv,
            date_consultation=rdv.date_heure, motif="Controle", diagnostic="Stable",
            examen_clinique="Examen normal", traitement="Repos", recommandations="Revoir si besoin",
        )
        Consultation.objects.create(
            patient=self.patient, medecin=self.doctor,
            date_consultation=rdv.date_heure - timedelta(days=30), motif="Suivi", diagnostic="Ameliore",
        )

        response = self.client.get(reverse("api_rendezvous"), {"archived": "true"})

        self.assertEqual(response.status_code, 200)
        archive = response.json()[0]
        self.assertEqual(archive["consultation_count"], 2)
        self.assertEqual(len(archive["consultation_history"]), 2)
        self.assertEqual(archive["consultation_history"][0]["medecin_nom"], str(self.doctor))
        self.assertIn("compte_rendu", archive["consultation_history"][0])

    def test_active_and_archive_filters_are_separate_and_scoped(self):
        future = self.appointment(minutes_ago=-60)
        active = self.appointment()
        late = self.appointment(minutes_ago=60)
        finished = self.appointment(statut="termine")
        other_doctor = Medecin.objects.create(nom="Other", prenom="Doctor", numero_ordre="OTHER123")
        other = self.appointment(minutes_ago=60)
        other.medecin = other_doctor
        other.save()
        response = self.client.get(reverse("api_rendezvous"), {"filter": "actifs"})
        self.assertEqual({row["id"] for row in response.json()}, {future.pk, active.pk, late.pk, other.pk})
        response = self.client.get(reverse("api_rendezvous"), {
            "archived": "true", "medecin_id": self.doctor.pk,
        })
        self.assertEqual({row["id"] for row in response.json()}, {finished.pk})
        self.assertTrue(all(row["archived"] for row in response.json()))

    def test_archive_does_not_delete_or_change_medical_records(self):
        rdv = self.appointment(minutes_ago=60, statut="termine")
        consultation = Consultation.objects.create(
            patient=self.patient, medecin=self.doctor, rendezvous=rdv,
            date_consultation=rdv.date_heure, motif="Original", diagnostic="Preserve",
        )
        prescription = Ordonnance.objects.create(consultation=consultation, instructions_generales="Preserve")
        for _ in range(2):
            self.assertIn(rdv.pk, self.archived_ids())
        self.assertEqual(RendezVous.objects.count(), 1)
        self.assertEqual(Patient.objects.count(), 1)
        self.assertEqual(Consultation.objects.count(), 1)
        self.assertEqual(Ordonnance.objects.count(), 1)
        consultation.refresh_from_db()
        prescription.refresh_from_db()
        self.assertEqual(consultation.diagnostic, "Preserve")
        self.assertEqual(prescription.instructions_generales, "Preserve")
        self.assertEqual(consultation.rendezvous_id, rdv.pk)

    def test_archived_planning_rejects_edits_deletion_and_actions(self):
        rdv = self.appointment(minutes_ago=60, statut="termine")
        detail = reverse("api_rendezvous_detail", args=[rdv.pk])
        payload = dict(RendezVousSerializer(rdv).data)
        payload.update(date_heure=(self.now + timedelta(days=1)).isoformat(), archived=False)
        self.assertEqual(self.client.put(detail, payload, content_type="application/json").status_code, 400)
        self.assertEqual(self.client.delete(detail).status_code, 400)
        for action in ("confirmer", "patient-arrive", "absent", "annuler"):
            with self.subTest(action=action):
                self.assertEqual(self.client.post(reverse("api_rendezvous_action", args=[rdv.pk, action])).status_code, 400)
        rdv.refresh_from_db()
        self.assertEqual(rdv.statut, "termine")
        self.assertTrue(rdv.archived)
        form = RendezVousForm(data=payload, instance=rdv)
        self.assertFalse(form.is_valid())
        self.assertIn("__all__", form.errors)

    def test_late_arrived_patient_can_start_new_consultation(self):
        rdv = self.appointment(minutes_ago=60, statut="patient_arrive")
        response = self.client.post(reverse("api_consultation_from_rendezvous", args=[rdv.pk]))
        self.assertEqual(response.status_code, 201)
        self.assertTrue(Consultation.objects.filter(rendezvous=rdv).exists())
        rdv.refresh_from_db()
        self.assertEqual(rdv.statut, "en_consultation")

    def test_overrunning_consultation_can_still_be_completed(self):
        rdv = self.appointment(minutes_ago=60, statut="en_consultation")
        consultation = Consultation.objects.create(
            patient=self.patient, medecin=self.doctor, rendezvous=rdv,
            date_consultation=rdv.date_heure, motif="Overrun",
        )
        self.assertFalse(rdv.archived)
        response = self.client.post(reverse("api_consultation_terminer", args=[consultation.pk]),
                                    {"diagnostic": "Saved after scheduled end"}, content_type="application/json")
        self.assertEqual(response.status_code, 200)
        consultation.refresh_from_db()
        self.assertEqual(consultation.diagnostic, "Saved after scheduled end")

    def test_chatbot_can_cancel_an_open_late_appointment(self):
        from chatbot.tools import appointment_action_snapshot, execute_appointment_action, prepare_cancel_appointment

        user = get_user_model().objects.create_superuser(username="archive-admin", password="test")
        rdv = self.appointment(minutes_ago=60)
        result = prepare_cancel_appointment(user, {"appointment_id": rdv.pk})
        self.assertTrue(result["success"])
        result = execute_appointment_action(user, {
            "type": "cancel_appointment", "appointment_id": rdv.pk,
            "target": appointment_action_snapshot(rdv),
        })
        self.assertTrue(result["success"])
        rdv.refresh_from_db()
        self.assertEqual(rdv.statut, "annule")
