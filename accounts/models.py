from django.conf import settings
from django.db import models


class ProfilUtilisateur(models.Model):
    ROLE_ADMIN = "admin"
    ROLE_MEDECIN = "medecin"
    ROLE_RECEPTION = "reception"

    ROLE_CHOICES = [
        (ROLE_ADMIN, "Administrateur"),
        (ROLE_MEDECIN, "Medecin"),
        (ROLE_RECEPTION, "Receptionniste"),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profil_clinique",
    )
    role = models.CharField(max_length=30, choices=ROLE_CHOICES, default=ROLE_RECEPTION)
    telephone = models.CharField(max_length=30, blank=True)
    adresse = models.TextField(blank=True)
    actif = models.BooleanField(default=True)
    date_creation = models.DateTimeField(auto_now_add=True)
    date_modification = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Profil utilisateur"
        verbose_name_plural = "Profils utilisateurs"

    def __str__(self):
        return f"{self.user.get_full_name() or self.user.username} - {self.get_role_display()}"
