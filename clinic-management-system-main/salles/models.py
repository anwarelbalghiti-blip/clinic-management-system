from django.db import models


class Salle(models.Model):
    TYPE_CONSULTATION = "consultation"
    TYPE_URGENCE = "urgence"
    TYPE_IMAGERIE = "imagerie"
    TYPE_BLOC_OPERATOIRE = "bloc_operatoire"
    TYPE_SOINS = "soins"

    TYPE_CHOICES = [
        (TYPE_CONSULTATION, "Salle de consultation"),
        (TYPE_URGENCE, "Salle d'urgence"),
        (TYPE_IMAGERIE, "Salle d'imagerie"),
        (TYPE_BLOC_OPERATOIRE, "Bloc operatoire"),
        (TYPE_SOINS, "Salle de soins"),
    ]

    ETAT_DISPONIBLE = "disponible"
    ETAT_OCCUPEE = "occupee"
    ETAT_MAINTENANCE = "maintenance"
    ETAT_FERMEE = "fermee"

    ETAT_CHOICES = [
        (ETAT_DISPONIBLE, "Disponible"),
        (ETAT_OCCUPEE, "Occupee"),
        (ETAT_MAINTENANCE, "En maintenance"),
        (ETAT_FERMEE, "Fermee"),
    ]

    nom = models.CharField(max_length=100, unique=True)
    type_salle = models.CharField(max_length=30, choices=TYPE_CHOICES, default=TYPE_CONSULTATION)
    capacite = models.PositiveIntegerField(default=1)
    etat = models.CharField(max_length=30, choices=ETAT_CHOICES, default=ETAT_DISPONIBLE)
    notes = models.TextField(blank=True)
    date_creation = models.DateTimeField(auto_now_add=True)
    date_modification = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["nom"]
        verbose_name = "Salle"
        verbose_name_plural = "Salles"

    def __str__(self):
        return f"{self.nom} - {self.get_type_salle_display()}"