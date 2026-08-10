from django.contrib.auth import get_user_model
from django.test import TestCase

from accounts.models import ProfilUtilisateur
from .services import handle_chat_message


class ChatbotRBACTests(TestCase):
    def test_unknown_message_returns_help_for_valid_user(self):
        User = get_user_model()
        user = User.objects.create_user(username="admin@test.local", email="admin@test.local", password="pass")
        ProfilUtilisateur.objects.create(user=user, role=ProfilUtilisateur.ROLE_ADMIN)

        result = handle_chat_message(user, "bonjour")

        self.assertTrue(result["success"])
        self.assertEqual(result["function"], "help")