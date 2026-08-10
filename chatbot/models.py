from django.conf import settings
from django.db import models


class ChatbotLog(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="chatbot_logs",
    )
    role = models.CharField(max_length=40, blank=True)
    message = models.TextField()
    function_name = models.CharField(max_length=100, blank=True)
    arguments = models.JSONField(default=dict, blank=True)
    reply = models.TextField(blank=True)
    success = models.BooleanField(default=False)
    error = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Journal chatbot"
        verbose_name_plural = "Journal chatbot"

    def __str__(self):
        return f"{self.created_at:%d/%m/%Y %H:%M} - {self.role or 'role inconnu'} - {self.function_name or 'message'}"