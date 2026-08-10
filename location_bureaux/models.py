from django.db import models


class Bureau(models.Model):
    NOM_CONSULTATION_GENERALE = "Bureau Consultation Generale"
    NOM_CARDIOLOGIE = "Bureau Cardiologie"
    NOM_DERMATOLOGIE = "Bureau Dermatologie"
    NOM_PEDIATRIE = "Bureau Pediatrie"
    NOM_GYNECOLOGIE = "Bureau Gynecologie"
    NOM_ORL = "Bureau ORL"
    NOM_OPHTALMOLOGIE = "Bureau Ophtalmologie"
    NOM_PSYCHOLOGIE = "Bureau Psychologie"
    NOM_KINESITHERAPIE = "Bureau Kinesitherapie"
    NOM_MEDECINE_INTERNE = "Bureau Medecine Interne"
    NOM_ADMINISTRATIF = "Bureau Administratif"
    NOM_POLYVALENT = "Bureau Polyvalent"

    NOM_CHOICES = [
        (NOM_CONSULTATION_GENERALE, "Bureau Consultation Generale"),
        (NOM_CARDIOLOGIE, "Bureau Cardiologie"),
        (NOM_DERMATOLOGIE, "Bureau Dermatologie"),
        (NOM_PEDIATRIE, "Bureau Pediatrie"),
        (NOM_GYNECOLOGIE, "Bureau Gynecologie"),
        (NOM_ORL, "Bureau ORL"),
        (NOM_OPHTALMOLOGIE, "Bureau Ophtalmologie"),
        (NOM_PSYCHOLOGIE, "Bureau Psychologie"),
        (NOM_KINESITHERAPIE, "Bureau Kinesitherapie"),
        (NOM_MEDECINE_INTERNE, "Bureau Medecine Interne"),
        (NOM_ADMINISTRATIF, "Bureau Administratif"),
        (NOM_POLYVALENT, "Bureau Polyvalent"),
    ]
    TYPE_CONSULTATION = "consultation"
    TYPE_ADMINISTRATIF = "administratif"
    TYPE_POLYVALENT = "polyvalent"
    TYPE_SPECIALISE = "specialise"

    TYPE_CHOICES = [
        (TYPE_CONSULTATION, "Bureau de consultation"),
        (TYPE_ADMINISTRATIF, "Bureau administratif"),
        (TYPE_POLYVALENT, "Bureau polyvalent"),
        (TYPE_SPECIALISE, "Bureau specialise"),
    ]

    ETAT_DISPONIBLE = "disponible"
    ETAT_RESERVE = "reserve"
    ETAT_OCCUPE = "occupe"
    ETAT_MAINTENANCE = "maintenance"

    ETAT_CHOICES = [
        (ETAT_DISPONIBLE, "Disponible"),
        (ETAT_RESERVE, "Reserve"),
        (ETAT_OCCUPE, "Occupe"),
        (ETAT_MAINTENANCE, "Maintenance"),
    ]

    nom = models.CharField(max_length=120, choices=NOM_CHOICES, default=NOM_CONSULTATION_GENERALE)
    numero = models.CharField(max_length=40, unique=True)
    etage = models.CharField(max_length=40, blank=True)
    superficie = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    type = models.CharField(max_length=30, choices=TYPE_CHOICES, default=TYPE_CONSULTATION)
    prix_mensuel = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    etat = models.CharField(max_length=30, choices=ETAT_CHOICES, default=ETAT_DISPONIBLE)
    description = models.TextField(blank=True)
    date_creation = models.DateTimeField(auto_now_add=True)
    date_modification = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["numero", "nom"]
        verbose_name = "Bureau"
        verbose_name_plural = "Bureaux"

    def __str__(self):
        return f"{self.nom} ({self.numero})"


class LocationBureau(models.Model):
    STATUT_ACTIF = "actif"
    STATUT_TERMINE = "termine"
    STATUT_ANNULE = "annule"

    STATUT_CHOICES = [
        (STATUT_ACTIF, "Actif"),
        (STATUT_TERMINE, "Termine"),
        (STATUT_ANNULE, "Annule"),
    ]

    medecin = models.ForeignKey("medecins.Medecin", on_delete=models.PROTECT, related_name="locations_bureaux")
    bureau = models.ForeignKey(Bureau, on_delete=models.PROTECT, related_name="contrats_location")
    date_debut = models.DateField()
    date_fin = models.DateField()
    montant_mensuel = models.DecimalField(max_digits=10, decimal_places=2)
    caution = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    statut = models.CharField(max_length=20, choices=STATUT_CHOICES, default=STATUT_ACTIF)
    observations = models.TextField(blank=True)
    date_creation = models.DateTimeField(auto_now_add=True)
    date_modification = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-date_debut"]
        verbose_name = "Contrat de location"
        verbose_name_plural = "Contrats de location"

    def __str__(self):
        return f"{self.medecin} - {self.bureau}"


class PaiementLocation(models.Model):
    STATUT_PAYE = "paye"
    STATUT_ATTENTE = "en_attente"
    STATUT_RETARD = "retard"

    STATUT_CHOICES = [
        (STATUT_PAYE, "Paye"),
        (STATUT_ATTENTE, "En attente"),
        (STATUT_RETARD, "Retard"),
    ]

    MODE_ESPECES = "especes"
    MODE_VIREMENT = "virement"
    MODE_CHEQUE = "cheque"
    MODE_CARTE = "carte"

    MODE_CHOICES = [
        (MODE_ESPECES, "Especes"),
        (MODE_VIREMENT, "Virement"),
        (MODE_CHEQUE, "Cheque"),
        (MODE_CARTE, "Carte"),
    ]

    contrat = models.ForeignKey(LocationBureau, on_delete=models.CASCADE, related_name="paiements")
    mois = models.DateField(help_text="Utiliser le premier jour du mois concerne.")
    montant = models.DecimalField(max_digits=10, decimal_places=2)
    date_paiement = models.DateField(null=True, blank=True)
    mode_paiement = models.CharField(max_length=20, choices=MODE_CHOICES, default=MODE_VIREMENT)
    statut = models.CharField(max_length=20, choices=STATUT_CHOICES, default=STATUT_ATTENTE)
    date_creation = models.DateTimeField(auto_now_add=True)
    date_modification = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-mois"]
        verbose_name = "Paiement de location"
        verbose_name_plural = "Paiements de location"
        constraints = [
            models.UniqueConstraint(fields=["contrat", "mois"], name="unique_paiement_location_par_mois")
        ]

    def __str__(self):
        return f"{self.contrat} - {self.mois:%m/%Y}"