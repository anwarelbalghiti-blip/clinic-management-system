from datetime import timedelta

from django.db import models


class RendezVous(models.Model):
    STATUT_PLANIFIE = "planifie"
    STATUT_CONFIRME = "confirme"
    STATUT_ANNULE = "annule"
    STATUT_PATIENT_ARRIVE = "patient_arrive"
    STATUT_EN_CONSULTATION = "en_consultation"
    STATUT_TERMINE = "termine"
    STATUT_ABSENT = "absent"

    STATUT_CHOICES = [
        (STATUT_PLANIFIE, "Planifie"),
        (STATUT_CONFIRME, "Confirme"),
        (STATUT_ANNULE, "Annule"),
        (STATUT_PATIENT_ARRIVE, "Patient arrive"),
        (STATUT_EN_CONSULTATION, "En consultation"),
        (STATUT_TERMINE, "Termine"),
        (STATUT_ABSENT, "Patient absent"),
    ]

    TYPE_CONSULTATION = "consultation"
    TYPE_URGENCE = "urgence"
    TYPE_IMAGERIE = "imagerie"
    TYPE_BLOC_OPERATOIRE = "bloc_operatoire"
    TYPE_SOINS = "soins"

    TYPE_SALLE_CHOICES = [
        (TYPE_CONSULTATION, "Salle de consultation"),
        (TYPE_URGENCE, "Salle d'urgence"),
        (TYPE_IMAGERIE, "Salle d'imagerie"),
        (TYPE_BLOC_OPERATOIRE, "Bloc operatoire"),
        (TYPE_SOINS, "Salle de soins"),
    ]

    patient = models.ForeignKey(
        "patients.Patient",
        on_delete=models.CASCADE,
        related_name="rendezvous",
    )
    medecin = models.ForeignKey(
        "medecins.Medecin",
        on_delete=models.PROTECT,
        related_name="rendezvous",
    )
    salle = models.ForeignKey(
        "salles.Salle",
        on_delete=models.PROTECT,
        related_name="rendezvous",
        null=True,
        blank=True,
    )
    type_salle_requis = models.CharField(
        max_length=30,
        choices=TYPE_SALLE_CHOICES,
        default=TYPE_CONSULTATION,
    )
    date_heure = models.DateTimeField()
    duree_minutes = models.PositiveIntegerField(default=30)
    motif = models.CharField(max_length=255)
    statut = models.CharField(max_length=20, choices=STATUT_CHOICES, default=STATUT_PLANIFIE)
    notes = models.TextField(blank=True)
    date_creation = models.DateTimeField(auto_now_add=True)
    date_modification = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["date_heure"]
        verbose_name = "Rendez-vous"
        verbose_name_plural = "Rendez-vous"
        indexes = [
            models.Index(fields=["date_heure"]),
            models.Index(fields=["statut"]),
            models.Index(fields=["medecin", "date_heure"]),
            models.Index(fields=["patient", "date_heure"]),
            models.Index(fields=["salle", "date_heure"]),
        ]

    def __str__(self):
        return f"{self.patient} avec {self.medecin} le {self.date_heure:%d/%m/%Y %H:%M}"

    @property
    def scheduled_end(self):
        return self.date_heure + timedelta(minutes=self.duree_minutes)

    def is_archived(self, at=None):
        """A rendez-vous enters the medical archive only after completion.

        The planned time is informational: an early or late patient arrival must
        not make a still-open consultation inaccessible to the doctor.
        """
        return self.statut == self.STATUT_TERMINE

    @property
    def archived(self):
        return self.is_archived()
