from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from chat.models import Conversation, Message

from .helpers import make_room, make_user


class UnreadTests(TestCase):
    def setUp(self):
        self.ali = make_user("ali")
        self.ahmed = make_user("ahmed")
        self.room = make_room("General", creator=self.ali, members=[self.ali, self.ahmed])
        # Pretend Ali last read an hour ago.
        self.room.memberships.filter(user=self.ali).update(
            last_read_at=timezone.now() - timedelta(hours=1)
        )

    def test_new_room_message_counts_as_unread(self):
        Message.objects.create(room=self.room, sender=self.ahmed, body="naya")
        self.assertEqual(self.room.unread_count_for(self.ali), 1)

    def test_own_message_is_not_unread(self):
        Message.objects.create(room=self.room, sender=self.ali, body="mera")
        self.assertEqual(self.room.unread_count_for(self.ali), 0)

    def test_opening_room_clears_unread(self):
        Message.objects.create(room=self.room, sender=self.ahmed, body="naya")
        self.client.force_login(self.ali)
        self.client.get(reverse("room_detail", args=[self.room.slug]))
        self.assertEqual(self.room.unread_count_for(self.ali), 0)

    def test_history_before_joining_is_not_unread(self):
        fatima = make_user("fatima")
        Message.objects.create(room=self.room, sender=self.ahmed, body="purana")
        self.client.force_login(fatima)
        self.client.post(reverse("room_join", args=[self.room.slug]))
        self.assertEqual(self.room.unread_count_for(fatima), 0)

    def test_non_member_has_no_unread(self):
        bilal = make_user("bilal")
        Message.objects.create(room=self.room, sender=self.ahmed, body="naya")
        self.assertEqual(self.room.unread_count_for(bilal), 0)

    def test_unread_badge_shows_on_home(self):
        Message.objects.create(room=self.room, sender=self.ahmed, body="naya")
        self.client.force_login(self.ali)
        response = self.client.get(reverse("home"))
        self.assertContains(response, "1 unread")

    def test_dm_unread_and_clear_on_open(self):
        conversation, _ = Conversation.between(self.ali, self.ahmed)
        conversation.last_read_at_one = timezone.now() - timedelta(hours=1)
        conversation.last_read_at_two = timezone.now() - timedelta(hours=1)
        conversation.save()
        Message.objects.create(conversation=conversation, sender=self.ahmed, body="dm")
        self.assertEqual(conversation.unread_count_for(self.ali), 1)
        self.assertEqual(conversation.unread_count_for(self.ahmed), 0)
        self.client.force_login(self.ali)
        self.client.get(reverse("conversation_detail", args=[conversation.pk]))
        conversation.refresh_from_db()
        self.assertEqual(conversation.unread_count_for(self.ali), 0)

    def test_dm_unread_badge_shows_in_list(self):
        conversation, _ = Conversation.between(self.ali, self.ahmed)
        conversation.last_read_at_one = timezone.now() - timedelta(hours=1)
        conversation.save()
        Message.objects.create(conversation=conversation, sender=self.ahmed, body="dm")
        self.client.force_login(self.ali)
        response = self.client.get(reverse("conversation_list"))
        self.assertContains(response, "1 unread")
