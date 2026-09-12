from django.core.management.base import BaseCommand

from salles.models import Salle


class Command(BaseCommand):
    help = "Cree des salles hospitalieres de base si elles n'existent pas."

    def handle(self, *args, **options):
        salles = [
            {"nom": "Consultation 01", "type_salle": Salle.TYPE_CONSULTATION, "capacite": 2},
            {"nom": "Consultation 02", "type_salle": Salle.TYPE_CONSULTATION, "capacite": 2},
            {"nom": "Urgence 01", "type_salle": Salle.TYPE_URGENCE, "capacite": 4},
            {"nom": "Imagerie 01", "type_salle": Salle.TYPE_IMAGERIE, "capacite": 2},
            {"nom": "Bloc 01", "type_salle": Salle.TYPE_BLOC_OPERATOIRE, "capacite": 6},
            {"nom": "Soins 01", "type_salle": Salle.TYPE_SOINS, "capacite": 3},
        ]

        created = 0
        for data in salles:
            _, was_created = Salle.objects.get_or_create(
                nom=data["nom"],
                defaults={
                    "type_salle": data["type_salle"],
                    "capacite": data["capacite"],
                    "etat": Salle.ETAT_DISPONIBLE,
                },
            )
            if was_created:
                created += 1

        self.stdout.write(self.style.SUCCESS(f"Salles ajoutees: {created}"))