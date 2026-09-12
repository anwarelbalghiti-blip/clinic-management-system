from django.db import models


class Consultation(models.Model):
    patient = models.ForeignKey(
        "patients.Patient",
        on_delete=models.CASCADE,
        related_name="consultations",
    )
    medecin = models.ForeignKey(
        "medecins.Medecin",
        on_delete=models.PROTECT,
        related_name="consultations",
    )
    rendezvous = models.OneToOneField(
        "rendezvous.RendezVous",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="consultation",
    )
    date_consultation = models.DateTimeField()
    date_fin_consultation = models.DateTimeField(null=True, blank=True)
    motif = models.CharField(max_length=255)
    symptomes = models.TextField(blank=True)
    examen_clinique = models.TextField(blank=True)
    diagnostic = models.TextField(blank=True)
    tension_arterielle = models.CharField(max_length=20, blank=True)
    temperature = models.DecimalField(max_digits=4, decimal_places=1, null=True, blank=True)
    poids = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    traitement = models.TextField(blank=True)
    recommandations = models.TextField(blank=True)
    notes = models.TextField(blank=True)
    terminee = models.BooleanField(default=False)
    prochain_controle = models.DateField(null=True, blank=True)
    date_creation = models.DateTimeField(auto_now_add=True)
    date_modification = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-date_consultation"]
        verbose_name = "Consultation"
        verbose_name_plural = "Consultations"

    def __str__(self):
        return f"Consultation {self.patient} - {self.date_consultation:%d/%m/%Y}"


class Ordonnance(models.Model):
    consultation = models.OneToOneField(
        Consultation,
        on_delete=models.CASCADE,
        related_name="ordonnance",
    )
    date_prescription = models.DateField(auto_now_add=True)
    instructions_generales = models.TextField(blank=True)

    class Meta:
        verbose_name = "Ordonnance"
        verbose_name_plural = "Ordonnances"

    def __str__(self):
        return f"Ordonnance de {self.consultation.patient} - {self.date_prescription:%d/%m/%Y}"


class LigneOrdonnance(models.Model):
    ordonnance = models.ForeignKey(
        Ordonnance,
        on_delete=models.CASCADE,
        related_name="lignes",
    )
    medicament = models.CharField(max_length=150)
    dosage = models.CharField(max_length=100)
    frequence = models.CharField(max_length=100)
    duree = models.CharField(max_length=100)
    instructions = models.TextField(blank=True)

    class Meta:
        verbose_name = "Ligne d'ordonnance"
        verbose_name_plural = "Lignes d'ordonnance"

    def __str__(self):
        return f"{self.medicament} - {self.dosage}"
