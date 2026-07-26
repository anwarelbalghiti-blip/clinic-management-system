from datetime import time

from django.conf import settings
from django.db import models


class Medecin(models.Model):
    SPECIALITE_GENERALISTE = "generaliste"
    SPECIALITE_CARDIOLOGIE = "cardiologie"
    SPECIALITE_DERMATOLOGIE = "dermatologie"
    SPECIALITE_GYNECOLOGIE = "gynecologie"
    SPECIALITE_PEDIATRIE = "pediatrie"
    SPECIALITE_NEUROLOGIE = "neurologie"
    SPECIALITE_ORL = "orl"
    SPECIALITE_OPHTALMOLOGIE = "ophtalmologie"
    SPECIALITE_PSYCHIATRIE = "psychiatrie"
    SPECIALITE_RADIOLOGIE = "radiologie"
    SPECIALITE_CHIRURGIE = "chirurgie"
    SPECIALITE_ORTHOPEDIE = "orthopedie"
    SPECIALITE_UROLOGIE = "urologie"
    SPECIALITE_GASTRO = "gastro_enterologie"
    SPECIALITE_ENDOCRINOLOGIE = "endocrinologie"
    SPECIALITE_PNEUMOLOGIE = "pneumologie"
    SPECIALITE_RHUMATOLOGIE = "rhumatologie"
    SPECIALITE_NEPHROLOGIE = "nephrologie"
    SPECIALITE_HEMATOLOGIE = "hematologie"
    SPECIALITE_ONCOLOGIE = "oncologie"
    SPECIALITE_ANESTHESIE = "anesthesie"
    SPECIALITE_URGENCES = "urgences"
    SPECIALITE_DENTISTE = "dentiste"
    SPECIALITE_KINESITHERAPIE = "kinesitherapie"

    SPECIALITE_CHOICES = [
        (SPECIALITE_GENERALISTE, "Medecine generale"),
        (SPECIALITE_CARDIOLOGIE, "Cardiologie"),
        (SPECIALITE_DERMATOLOGIE, "Dermatologie"),
        (SPECIALITE_GYNECOLOGIE, "Gynecologie"),
        (SPECIALITE_PEDIATRIE, "Pediatrie"),
        (SPECIALITE_NEUROLOGIE, "Neurologie"),
        (SPECIALITE_ORL, "ORL"),
        (SPECIALITE_OPHTALMOLOGIE, "Ophtalmologie"),
        (SPECIALITE_PSYCHIATRIE, "Psychiatrie"),
        (SPECIALITE_RADIOLOGIE, "Radiologie"),
        (SPECIALITE_CHIRURGIE, "Chirurgie"),
        (SPECIALITE_ORTHOPEDIE, "Orthopedie"),
        (SPECIALITE_UROLOGIE, "Urologie"),
        (SPECIALITE_GASTRO, "Gastro-enterologie"),
        (SPECIALITE_ENDOCRINOLOGIE, "Endocrinologie"),
        (SPECIALITE_PNEUMOLOGIE, "Pneumologie"),
        (SPECIALITE_RHUMATOLOGIE, "Rhumatologie"),
        (SPECIALITE_NEPHROLOGIE, "Nephrologie"),
        (SPECIALITE_HEMATOLOGIE, "Hematologie"),
        (SPECIALITE_ONCOLOGIE, "Oncologie"),
        (SPECIALITE_ANESTHESIE, "Anesthesie"),
        (SPECIALITE_URGENCES, "Urgences"),
        (SPECIALITE_DENTISTE, "Dentiste"),
        (SPECIALITE_KINESITHERAPIE, "Kinesitherapie"),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="fiche_medecin",
    )
    nom = models.CharField(max_length=100)
    prenom = models.CharField(max_length=100)
    specialite = models.CharField(max_length=80, choices=SPECIALITE_CHOICES)
    numero_ordre = models.CharField(max_length=80, unique=True)
    telephone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    adresse_cabinet = models.TextField(blank=True)
    heure_debut_travail = models.TimeField(default=time(8, 0))
    heure_fin_travail = models.TimeField(default=time(18, 0))
    jours_travail = models.CharField(
        max_length=20,
        default="0,1,2,3,4",
        help_text="Jours de travail au format Python weekday: 0=lundi, 6=dimanche. Exemple: 0,1,2,3,4",
    )
    actif = models.BooleanField(default=True)
    date_creation = models.DateTimeField(auto_now_add=True)
    date_modification = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["nom", "prenom"]
        verbose_name = "Medecin"
        verbose_name_plural = "Medecins"

    def __str__(self):
        return f"Dr {self.prenom} {self.nom} - {self.get_specialite_display()}"