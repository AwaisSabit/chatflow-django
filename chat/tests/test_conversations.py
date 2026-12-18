from django.test import TestCase
from django.urls import reverse

from chat.models import Conversation, Message

from .helpers import make_user


class ConversationTests(TestCase):
    def setUp(self):
        self.ali = make_user("ali")
        self.fatima = make_user("fatima")
        self.bilal = make_user("bilal")
        self.client.force_login(self.ali)

    def test_start_conversation_creates_pair(self):
        response = self.client.post(reverse("conversation_start", args=["fatima"]))
        conversation = Conversation.objects.get()
        self.assertRedirects(
            response, reverse("conversation_detail", args=[conversation.pk])
        )
        self.assertTrue(conversation.is_participant(self.ali))
        self.assertTrue(conversation.is_participant(self.fatima))

    def test_starting_twice_reuses_same_conversation(self):
        self.client.post(reverse("conversation_start", args=["fatima"]))
        self.client.post(reverse("conversation_start", args=["fatima"]))
        self.assertEqual(Conversation.objects.count(), 1)

    def test_pair_is_same_from_either_side(self):
        first, _ = Conversation.between(self.ali, self.fatima)
        second, created = Conversation.between(self.fatima, self.ali)
        self.assertEqual(first.pk, second.pk)
        self.assertFalse(created)

    def test_cannot_message_yourself(self):
        response = self.client.post(reverse("conversation_start", args=["ali"]))
        self.assertEqual(response.status_code, 404)
        self.assertEqual(Conversation.objects.count(), 0)

    def test_cannot_message_unknown_user(self):
        response = self.client.post(reverse("conversation_start", args=["ghost"]))
        self.assertEqual(response.status_code, 404)

    def test_participant_sees_history(self):
        conversation, _ = Conversation.between(self.ali, self.fatima)
        Message.objects.create(
            conversation=conversation, sender=self.fatima, body="Kal milte hain"
        )
        response = self.client.get(
            reverse("conversation_detail", args=[conversation.pk])
        )
        self.assertContains(response, "Kal milte hain")

    def test_third_party_cannot_open_conversation(self):
        conversation, _ = Conversation.between(self.ali, self.fatima)
        self.client.force_login(self.bilal)
        response = self.client.get(
            reverse("conversation_detail", args=[conversation.pk])
        )
        self.assertEqual(response.status_code, 404)

    def test_other_user_helper(self):
        conversation, _ = Conversation.between(self.ali, self.fatima)
        self.assertEqual(conversation.other_user(self.ali), self.fatima)
        self.assertEqual(conversation.other_user(self.fatima), self.ali)

    def test_people_list_excludes_self(self):
        response = self.client.get(reverse("people_list"))
        self.assertContains(response, "fatima")
        self.assertContains(response, "bilal")
        self.assertNotContains(response, "<strong>ali</strong>")

    def test_conversation_list_shows_last_message(self):
        conversation, _ = Conversation.between(self.ali, self.fatima)
        Message.objects.create(
            conversation=conversation, sender=self.fatima, body="Aakhri message"
        )
        response = self.client.get(reverse("conversation_list"))
        self.assertContains(response, "fatima")
        self.assertContains(response, "Aakhri message")

    def test_conversation_list_hides_others_conversations(self):
        Conversation.between(self.fatima, self.bilal)
        response = self.client.get(reverse("conversation_list"))
        self.assertNotContains(response, "bilal")
