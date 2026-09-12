# Generated manually for appointment notification journal.

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("rendezvous", "0003_rendezvous_type_salle_requis_and_more"),
    ]

    operations = [
        migrations.CreateModel(
            name="NotificationLog",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("canal", models.CharField(default="email", max_length=20)),
                ("type_notification", models.CharField(choices=[("rdv_creation_patient", "Creation RDV - patient"), ("rdv_creation_medecin", "Creation RDV - medecin"), ("rdv_rappel_patient_24h", "Rappel RDV patient 24h")], max_length=50)),
                ("destinataire", models.EmailField(blank=True, max_length=254)),
                ("sujet", models.CharField(max_length=255)),
                ("message", models.TextField()),
                ("statut", models.CharField(choices=[("sent", "Envoyee"), ("failed", "Echec"), ("dry_run", "Simulation"), ("provider_missing", "Provider manquant")], max_length=30)),
                ("provider", models.CharField(default="sendgrid", max_length=50)),
                ("provider_message_id", models.CharField(blank=True, max_length=255)),
                ("erreur", models.TextField(blank=True)),
                ("date_creation", models.DateTimeField(auto_now_add=True)),
                ("cree_par", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="notification_logs", to=settings.AUTH_USER_MODEL)),
                ("rendezvous", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="notification_logs", to="rendezvous.rendezvous")),
            ],
            options={
                "verbose_name": "Notification",
                "verbose_name_plural": "Notifications",
                "ordering": ["-date_creation"],
            },
        ),
        migrations.AddIndex(model_name="notificationlog", index=models.Index(fields=["type_notification", "statut"], name="notificatio_type_no_f4687d_idx")),
        migrations.AddIndex(model_name="notificationlog", index=models.Index(fields=["rendezvous", "type_notification"], name="notificatio_rendezv_2955df_idx")),
        migrations.AddIndex(model_name="notificationlog", index=models.Index(fields=["date_creation"], name="notificatio_date_cr_4076c9_idx")),
    ]