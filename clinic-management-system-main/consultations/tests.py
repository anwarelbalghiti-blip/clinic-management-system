from datetime import datetime, timedelta, timezone as datetime_timezone
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import ProfilUtilisateur
from medecins.models import Medecin
from patients.models import Patient
from rendezvous.models import RendezVous
from salles.models import Salle

from .models import Consultation


@override_settings(USE_TZ=True, TIME_ZONE="Africa/Casablanca")
class ConsultationOwnershipTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.doctor_user = User.objects.create_user(username="doctor-one", password="test-password")
        cls.other_doctor_user = User.objects.create_user(username="doctor-two", password="test-password")
        cls.admin_user = User.objects.create_superuser(username="clinic-admin", password="test-password")
        ProfilUtilisateur.objects.create(user=cls.doctor_user, role=ProfilUtilisateur.ROLE_MEDECIN)
        ProfilUtilisateur.objects.create(user=cls.other_doctor_user, role=ProfilUtilisateur.ROLE_MEDECIN)
        cls.doctor = Medecin.objects.create(
            user=cls.doctor_user, nom="Owner", prenom="Doctor", specialite="generaliste", numero_ordre="OWN123",
        )
        cls.other_doctor = Medecin.objects.create(
            user=cls.other_doctor_user, nom="Other", prenom="Doctor", specialite="generaliste", numero_ordre="OTHER123",
        )
        cls.patient = Patient.objects.create(
            nom="Owner", prenom="Patient", date_naissance="1990-01-01", sexe="M", numero_identite="OWNPAT123",
        )
        cls.other_patient = Patient.objects.create(
            nom="Other", prenom="Patient", date_naissance="1990-01-01", sexe="F", numero_identite="OTHERPAT123",
        )
        cls.room = Salle.objects.create(nom="Ownership room")
        moment = timezone.now() - timedelta(minutes=5)
        cls.own_rdv = RendezVous.objects.create(
            patient=cls.patient, medecin=cls.doctor, salle=cls.room, date_heure=moment,
            motif="Own appointment", statut=RendezVous.STATUT_PATIENT_ARRIVE,
        )
        cls.other_rdv = RendezVous.objects.create(
            patient=cls.other_patient, medecin=cls.other_doctor, salle=cls.room, date_heure=moment + timedelta(hours=1),
            motif="Other appointment", statut=RendezVous.STATUT_PATIENT_ARRIVE,
        )
        cls.own_consultation = Consultation.objects.create(
            patient=cls.patient, medecin=cls.doctor, rendezvous=cls.own_rdv,
            date_consultation=moment, motif="Own consultation",
        )
        cls.other_consultation = Consultation.objects.create(
            patient=cls.other_patient, medecin=cls.other_doctor, rendezvous=cls.other_rdv,
            date_consultation=moment, motif="Other consultation",
        )

    def test_doctor_can_list_and_read_only_own_records(self):
        self.client.force_login(self.doctor_user)
        appointments = self.client.get(reverse("api_rendezvous"))
        consultations = self.client.get(reverse("api_consultations"))
        detail = self.client.get(reverse("api_consultation_detail", args=[self.own_consultation.pk]))
        self.assertEqual(appointments.status_code, 200)
        self.assertEqual([row["id"] for row in appointments.json()], [self.own_rdv.pk])
        self.assertEqual(consultations.status_code, 200)
        self.assertEqual([row["id"] for row in consultations.json()], [self.own_consultation.pk])
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.json()["id"], self.own_consultation.pk)

    def test_doctor_cannot_read_or_write_another_doctors_records(self):
        self.client.force_login(self.doctor_user)
        self.assertEqual(self.client.get(reverse("api_rendezvous_detail", args=[self.other_rdv.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("api_consultation_detail", args=[self.other_consultation.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("api_rendezvous_action", args=[self.other_rdv.pk, "patient-arrive"])).status_code, 404)
        self.assertEqual(
            self.client.post(reverse("api_consultation_from_rendezvous", args=[self.other_rdv.pk])).status_code,
            404,
        )
        response = self.client.post(
            reverse("api_consultation_terminer", args=[self.other_consultation.pk]),
            {"diagnostic": "Unauthorized"}, content_type="application/json",
        )
        self.assertEqual(response.status_code, 404)
        self.other_rdv.refresh_from_db()
        self.other_consultation.refresh_from_db()
        self.assertEqual(self.other_rdv.statut, RendezVous.STATUT_PATIENT_ARRIVE)
        self.assertEqual(self.other_consultation.diagnostic, "")

    def test_admin_retains_access_to_all_records(self):
        self.client.force_login(self.admin_user)
        appointments = self.client.get(reverse("api_rendezvous"))
        consultations = self.client.get(reverse("api_consultations"))
        self.assertEqual(appointments.status_code, 200)
        self.assertEqual({row["id"] for row in appointments.json()}, {self.own_rdv.pk, self.other_rdv.pk})
        self.assertEqual(consultations.status_code, 200)
        self.assertEqual({row["id"] for row in consultations.json()}, {self.own_consultation.pk, self.other_consultation.pk})

    def test_finished_consultation_cannot_be_updated_or_deleted(self):
        self.own_consultation.terminee = True
        self.own_consultation.save(update_fields=["terminee"])
        self.own_rdv.statut = RendezVous.STATUT_TERMINE
        self.own_rdv.save(update_fields=["statut", "date_modification"])
        self.client.force_login(self.admin_user)

        update = self.client.put(
            reverse("api_consultation_detail", args=[self.own_consultation.pk]),
            {"patient": self.patient.pk, "medecin": self.doctor.pk, "date_consultation": timezone.now().isoformat(), "motif": "Changed"},
            content_type="application/json",
        )
        delete = self.client.delete(reverse("api_consultation_detail", args=[self.own_consultation.pk]))

        self.assertEqual(update.status_code, 400)
        self.assertEqual(delete.status_code, 400)
        self.assertTrue(Consultation.objects.filter(pk=self.own_consultation.pk).exists())

    def test_doctor_complete_appointment_to_archive_workflow(self):
        patient = Patient.objects.create(
            nom="Workflow", prenom="Patient", date_naissance="1991-01-01", sexe="F", numero_identite="FLOW123",
        )
        rendezvous = RendezVous.objects.create(
            patient=patient, medecin=self.doctor, salle=self.room,
            date_heure=timezone.now() - timedelta(minutes=10), motif="Controle annuel",
            statut=RendezVous.STATUT_PLANIFIE,
        )

        self.client.force_login(self.admin_user)
        self.assertEqual(
            self.client.post(reverse("api_rendezvous_action", args=[rendezvous.pk, "confirmer"])).status_code,
            200,
        )
        self.client.force_login(self.doctor_user)
        self.assertEqual(
            self.client.post(reverse("api_rendezvous_action", args=[rendezvous.pk, "patient-arrive"])).status_code,
            200,
        )
        started = self.client.post(reverse("api_consultation_from_rendezvous", args=[rendezvous.pk]))
        self.assertEqual(started.status_code, 201)
        self.assertEqual(started.json()["rendezvous_statut"], RendezVous.STATUT_EN_CONSULTATION)

        finished = self.client.post(
            reverse("api_consultation_terminer", args=[started.json()["id"]]),
            {
                "symptomes": "Fatigue",
                "examen_clinique": "Examen clinique complet sans anomalie.",
                "diagnostic": "Etat stable",
                "traitement": "Repos",
                "recommandations": "Controle annuel",
                "notes": "Patient informe.",
            },
            content_type="application/json",
        )
        self.assertEqual(finished.status_code, 200)
        self.assertTrue(finished.json()["terminee"])
        self.assertTrue(finished.json()["date_fin_consultation"])

        rendezvous.refresh_from_db()
        self.assertEqual(rendezvous.statut, RendezVous.STATUT_TERMINE)
        archive = self.client.get(reverse("api_rendezvous"), {"archived": "true"})
        self.assertEqual(archive.status_code, 200)
        item = next(row for row in archive.json() if row["id"] == rendezvous.pk)
        self.assertEqual(item["consultation_count"], 1)
        self.assertEqual(item["consultation_history"][0]["diagnostic"], "Etat stable")
        self.assertEqual(item["consultation_history"][0]["notes"], "Patient informe.")

        self.assertEqual(
            self.client.put(
                reverse("api_consultation_detail", args=[started.json()["id"]]),
                {"patient": patient.pk, "medecin": self.doctor.pk, "date_consultation": timezone.now().isoformat(), "motif": "Modification"},
                content_type="application/json",
            ).status_code,
            400,
        )
        self.assertEqual(self.client.delete(reverse("api_consultation_detail", args=[started.json()["id"]])).status_code, 403)

    def test_doctor_cannot_assign_a_direct_consultation_to_another_doctor(self):
        self.client.force_login(self.doctor_user)
        response = self.client.post(reverse("api_consultations"), {
            "patient": self.other_patient.pk,
            "medecin": self.other_doctor.pk,
            "date_consultation": timezone.now().isoformat(),
            "motif": "Unauthorized direct write",
        }, content_type="application/json")
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Consultation.objects.filter(motif="Unauthorized direct write").exists())


@override_settings(USE_TZ=True, TIME_ZONE="Africa/Casablanca", NOTIFICATIONS_DRY_RUN=True)
class ConsultationStartTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.patient = Patient.objects.create(
            nom="Test", prenom="Patient", date_naissance="1990-01-01",
            sexe="M", numero_identite="TEST123",
        )
        cls.medecin = Medecin.objects.create(
            nom="Test", prenom="Medecin", specialite="generaliste",
            numero_ordre="TEST123", jours_travail="0,1,2,3,4,5,6",
        )
        cls.salle = Salle.objects.create(nom="Test consultation")

    def setUp(self):
        self.now = timezone.make_aware(datetime(2030, 1, 14, 10), timezone.get_default_timezone())
        clock = patch("consultations.views.timezone.now", return_value=self.now)
        clock.start()
        self.addCleanup(clock.stop)
        admin = get_user_model().objects.create_superuser(username="consultation-test-admin", password="test-password")
        self.client.force_login(admin)

    def appointment(self, start, statut=RendezVous.STATUT_PATIENT_ARRIVE):
        return RendezVous.objects.create(
            patient=self.patient, medecin=self.medecin, salle=self.salle,
            date_heure=start, motif="Controle", statut=statut,
        )

    def start(self, rdv):
        return self.client.post(reverse("api_consultation_from_rendezvous", args=[rdv.pk]))

    def action(self, rdv, action):
        return self.client.post(reverse("api_rendezvous_action", args=[rdv.pk, action]))

    def assert_rejected_unchanged(self, rdv):
        previous_status, previous_modified = rdv.statut, rdv.date_modification
        response = self.start(rdv)
        self.assertEqual(response.status_code, 400)
        rdv.refresh_from_db()
        self.assertEqual(rdv.statut, previous_status)
        self.assertEqual(rdv.date_modification, previous_modified)
        self.assertFalse(Consultation.objects.filter(rendezvous=rdv).exists())

    def test_tomorrow_planned_is_rejected(self):
        self.assert_rejected_unchanged(self.appointment(self.now + timedelta(days=1), "planifie"))

    def test_tomorrow_arrived_can_start_now(self):
        self.assertEqual(self.start(self.appointment(self.now + timedelta(days=1))).status_code, 201)

    def test_arrived_patient_can_start_before_planned_time(self):
        self.assertEqual(self.start(self.appointment(self.now + timedelta(minutes=30))).status_code, 201)

    def test_exact_start_is_allowed_with_different_timezone_offsets(self):
        rdv = self.appointment(self.now.astimezone(datetime_timezone.utc))
        self.assertEqual(self.start(rdv).status_code, 201)
        rdv.refresh_from_db()
        self.assertEqual(rdv.statut, RendezVous.STATUT_EN_CONSULTATION)
        consultation = Consultation.objects.get(rendezvous=rdv)
        self.assertEqual(consultation.date_consultation, self.now)
        self.assertEqual(consultation.patient, self.patient)
        self.assertEqual(consultation.medecin, self.medecin)

    def test_past_appointment_starts_and_finishes(self):
        rdv = self.appointment(self.now - timedelta(minutes=1))
        response = self.start(rdv)
        self.assertEqual(response.status_code, 201)
        response = self.client.post(
            reverse("api_consultation_terminer", args=[response.json()["id"]]),
            {"diagnostic": "Controle normal", "ordonnance": "Repos"}, content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        rdv.refresh_from_db()
        self.assertEqual(rdv.statut, RendezVous.STATUT_TERMINE)
        self.assertEqual(Consultation.objects.get(rendezvous=rdv).diagnostic, "Controle normal")

    def test_start_response_preserves_timezone(self):
        rdv = self.appointment(self.now)
        response = self.start(rdv)
        parsed = datetime.fromisoformat(response.json()["date_consultation"])
        self.assertIsNotNone(parsed.utcoffset())
        self.assertEqual(parsed, self.now)

    def test_finalized_consultation_cannot_be_reopened(self):
        for state in (RendezVous.STATUT_PATIENT_ARRIVE, RendezVous.STATUT_EN_CONSULTATION):
            rdv = self.appointment(self.now, state)
            Consultation.objects.create(
                rendezvous=rdv, patient=self.patient, medecin=self.medecin,
                date_consultation=self.now, motif=rdv.motif, terminee=True,
            )
            self.assertEqual(self.start(rdv).status_code, 400)
            rdv.refresh_from_db()
            self.assertEqual(rdv.statut, state)

    def test_existing_consultation_is_reused(self):
        rdv = self.appointment(self.now - timedelta(minutes=1))
        consultation = Consultation.objects.create(
            rendezvous=rdv, patient=self.patient, medecin=self.medecin,
            date_consultation=rdv.date_heure, motif=rdv.motif, diagnostic="Existing",
        )
        response = self.start(rdv)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["id"], consultation.pk)
        consultation.refresh_from_db()
        self.assertEqual(consultation.diagnostic, "Existing")
        self.assertEqual(Consultation.objects.filter(rendezvous=rdv).count(), 1)
        rdv.refresh_from_db()
        self.assertEqual(rdv.statut, RendezVous.STATUT_EN_CONSULTATION)
        self.assertEqual(self.start(rdv).status_code, 200)

    def test_arrival_requirement_is_preserved(self):
        for status in ("planifie", "confirme", "annule", "absent", "termine", "en_consultation"):
            with self.subTest(status=status):
                self.assert_rejected_unchanged(self.appointment(self.now, status))

    def test_future_arrival_allows_early_start_via_api(self):
        # Real API creation and DB reads, isolated from development data.
        response = self.client.post(reverse("api_rendezvous"), {
            "patient": self.patient.pk, "medecin": self.medecin.pk,
            "salle": self.salle.pk, "motif": "Controle",
            # datetime-local input uses the configured application timezone.
            "date_heure": (self.now + timedelta(days=1)).replace(tzinfo=None).isoformat(),
        }, content_type="application/json")
        self.assertEqual(response.status_code, 201, response.content)
        rdv = RendezVous.objects.get(pk=response.json()["id"])
        self.assertEqual(rdv.statut, RendezVous.STATUT_PLANIFIE)
        self.assertEqual(rdv.date_heure, self.now + timedelta(days=1))
        self.assert_rejected_unchanged(rdv)
        self.assertEqual(self.action(rdv, "patient-arrive").status_code, 200)
        rdv.refresh_from_db()
        self.assertEqual(rdv.statut, RendezVous.STATUT_PATIENT_ARRIVE)
        self.assertEqual(self.start(rdv).status_code, 201)
        rdv.refresh_from_db()
        self.assertEqual(rdv.statut, RendezVous.STATUT_EN_CONSULTATION)
        self.assertEqual(Consultation.objects.get(rendezvous=rdv).date_consultation, self.now)
        self.assertEqual(self.start(rdv).status_code, 200)

    def test_future_planned_appointment_remains_cancellable(self):
        rdv = self.appointment(self.now + timedelta(days=1), "planifie")
        self.assert_rejected_unchanged(rdv)
        self.assertEqual(self.action(rdv, "annuler").status_code, 200)
        rdv.refresh_from_db()
        self.assertEqual(rdv.statut, RendezVous.STATUT_ANNULE)

    def test_cancellation_still_rejects_in_progress_and_finished(self):
        for status in (RendezVous.STATUT_EN_CONSULTATION, RendezVous.STATUT_TERMINE):
            with self.subTest(status=status):
                rdv = self.appointment(self.now - timedelta(days=1), status)
                self.assertEqual(self.action(rdv, "annuler").status_code, 400)
                rdv.refresh_from_db()
                self.assertEqual(rdv.statut, status)

    def test_arrival_and_start_at_or_after_scheduled_time(self):
        for offset in (timedelta(), timedelta(minutes=-1)):
            with self.subTest(offset=offset):
                rdv = self.appointment(self.now + offset, "planifie")
                self.assertEqual(self.action(rdv, "patient-arrive").status_code, 200)
                rdv.refresh_from_db()
                self.assertEqual(rdv.statut, "patient_arrive")
                self.assertEqual(self.start(rdv).status_code, 201)
                rdv.refresh_from_db()
                self.assertEqual(rdv.statut, "en_consultation")

    def test_direct_api_cannot_set_future_arrival_or_consultation(self):
        rdv = self.appointment(self.now + timedelta(days=1), "planifie")
        for status in ("patient_arrive", "en_consultation"):
            with self.subTest(status=status):
                payload = {
                    "patient": self.patient.pk, "medecin": self.medecin.pk,
                    "salle": self.salle.pk, "motif": rdv.motif,
                    "date_heure": rdv.date_heure.isoformat(), "statut": status,
                }
                response = self.client.put(reverse("api_rendezvous_detail", args=[rdv.pk]),
                                           payload, content_type="application/json")
                self.assertEqual(response.status_code, 400)
                rdv.refresh_from_db()
                self.assertEqual(rdv.statut, "planifie")
                response = self.client.post(reverse("api_rendezvous"), payload,
                                            content_type="application/json")
                self.assertEqual(response.status_code, 400)
                self.assertEqual(RendezVous.objects.count(), 1)
                self.assertFalse(Consultation.objects.exists())

    def test_reading_existing_statuses_does_not_rewrite_them(self):
        for status, _ in RendezVous.STATUT_CHOICES:
            with self.subTest(status=status):
                rdv = self.appointment(self.now + timedelta(days=1), status)
                modified = rdv.date_modification
                response = self.client.get(reverse("api_rendezvous_detail", args=[rdv.pk]))
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json()["statut"], status)
                rdv.refresh_from_db()
                self.assertEqual(rdv.statut, status)
                self.assertEqual(rdv.date_modification, modified)

    def test_form_rejects_future_consultation_status(self):
        from rendezvous.forms import RendezVousForm

        for status in ("patient_arrive", "en_consultation"):
            with self.subTest(status=status):
                form = RendezVousForm(data={
                    "patient": self.patient.pk, "medecin": self.medecin.pk,
                    "salle": self.salle.pk, "motif": "Controle",
                    "date_heure": (self.now + timedelta(days=1)).isoformat(),
                    "statut": status, "duree_minutes": 30,
                    "type_salle_requis": "consultation",
                })
                self.assertFalse(form.is_valid())
                self.assertIn("statut", form.errors)
                self.assertFalse(RendezVous.objects.exists())
