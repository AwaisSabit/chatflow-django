from django.contrib.auth import authenticate, get_user_model
from django.core.management import call_command
from django.test import TestCase

from chat.models import Conversation, Message, Room

User = get_user_model()


class SeedDemoTests(TestCase):
    def test_seed_creates_users_rooms_and_messages(self):
        call_command("seed_demo")
        self.assertEqual(User.objects.count(), 5)
        self.assertEqual(Room.objects.count(), 3)
        self.assertGreaterEqual(Message.objects.count(), 10)
        self.assertEqual(Conversation.objects.count(), 1)

    def test_demo_login_works(self):
        call_command("seed_demo")
        self.assertIsNotNone(authenticate(username="ali", password="demo12345"))
        self.assertIsNotNone(authenticate(username="fatima", password="demo12345"))

    def test_seed_is_idempotent(self):
        call_command("seed_demo")
        counts = (User.objects.count(), Room.objects.count(), Message.objects.count())
        call_command("seed_demo")
        self.assertEqual(
            counts, (User.objects.count(), Room.objects.count(), Message.objects.count())
        )

    def test_demo_rooms_have_members(self):
        call_command("seed_demo")
        general = Room.objects.get(slug="general")
        self.assertEqual(general.members.count(), 5)
