from django.core.management.base import BaseCommand

from notifications.services import send_due_24h_patient_reminders


class Command(BaseCommand):
    help = "Envoie les rappels e-mail aux patients pour les rendez-vous dans environ 24h."

    def handle(self, *args, **options):
        count = send_due_24h_patient_reminders()
        self.stdout.write(self.style.SUCCESS(f"{count} rappel(s) 24h traite(s)."))