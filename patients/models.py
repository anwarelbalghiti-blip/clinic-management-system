import re

from django.core.exceptions import ValidationError
from django.db import models


CIN_PATTERN = re.compile(r"^(?=.*[A-Z])(?=(?:.*\d){2,})[A-Z0-9]+$")


def normalize_cin(value):
    return (value or "").strip().upper()


def validate_cin(value):
    cin = normalize_cin(value)
    if not cin:
        raise ValidationError("CIN obligatoire.")
    if not CIN_PATTERN.match(cin):
        raise ValidationError("Le CIN doit contenir au moins une lettre alphabetique et au moins deux chiffres.")
    return cin


class Patient(models.Model):
    SEXE_MASCULIN = "M"
    SEXE_FEMININ = "F"
    SEXE_AUTRE = "A"

    SEXE_CHOICES = [
        (SEXE_MASCULIN, "Masculin"),
        (SEXE_FEMININ, "Feminin"),
        (SEXE_AUTRE, "Autre"),
    ]

    GROUPE_A_POSITIF = "A+"
    GROUPE_A_NEGATIF = "A-"
    GROUPE_B_POSITIF = "B+"
    GROUPE_B_NEGATIF = "B-"
    GROUPE_AB_POSITIF = "AB+"
    GROUPE_AB_NEGATIF = "AB-"
    GROUPE_O_POSITIF = "O+"
    GROUPE_O_NEGATIF = "O-"

    GROUPE_SANGUIN_CHOICES = [
        ("", "Non renseigne"),
        (GROUPE_A_POSITIF, "A+"),
        (GROUPE_A_NEGATIF, "A-"),
        (GROUPE_B_POSITIF, "B+"),
        (GROUPE_B_NEGATIF, "B-"),
        (GROUPE_AB_POSITIF, "AB+"),
        (GROUPE_AB_NEGATIF, "AB-"),
        (GROUPE_O_POSITIF, "O+"),
        (GROUPE_O_NEGATIF, "O-"),
    ]

    nom = models.CharField(max_length=100)
    prenom = models.CharField(max_length=100)
    date_naissance = models.DateField()
    sexe = models.CharField(max_length=1, choices=SEXE_CHOICES)
    telephone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    adresse = models.TextField(blank=True)
    numero_identite = models.CharField("CIN", max_length=80, blank=False, unique=True, null=True)
    groupe_sanguin = models.CharField(max_length=5, choices=GROUPE_SANGUIN_CHOICES, blank=True)
    allergies = models.TextField(blank=True)
    antecedents = models.TextField(blank=True)
    traitements_en_cours = models.TextField(blank=True)
    contact_urgence_nom = models.CharField(max_length=150, blank=True)
    contact_urgence_telephone = models.CharField(max_length=30, blank=True)
    actif = models.BooleanField(default=True)
    date_creation = models.DateTimeField(auto_now_add=True)
    date_modification = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["nom", "prenom"]
        verbose_name = "Patient"
        verbose_name_plural = "Patients"

    def clean(self):
        super().clean()
        self.numero_identite = validate_cin(self.numero_identite)

    def save(self, *args, **kwargs):
        self.numero_identite = validate_cin(self.numero_identite)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.prenom} {self.nom}"