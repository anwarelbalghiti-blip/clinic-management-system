from django.core.management.base import BaseCommand

from notifications.services import print_notification_results, send_email


class Command(BaseCommand):
    help = "Teste l'envoi SendGrid vers une adresse e-mail."

    def add_arguments(self, parser):
        parser.add_argument("email", help="Adresse destinataire pour le test.")

    def handle(self, *args, **options):
        result = send_email(
            to_email=options["email"],
            subject="Test notification clinique",
            message="Ceci est un test d'envoi SendGrid depuis Django.",
            notification_type="test_sendgrid",
        )
        print_notification_results([result])
        if result.get("sent") or result.get("dry_run"):
            self.stdout.write(self.style.SUCCESS("Test termine. Regarde aussi la boite mail/spam."))
        else:
            self.stdout.write(self.style.ERROR(f"Echec: {result.get('error')}"))