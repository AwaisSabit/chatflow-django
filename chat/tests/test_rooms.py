from django.test import TestCase
from django.urls import reverse

from chat.models import Membership, Message, Room

from .helpers import make_room, make_user


class RoomTests(TestCase):
    def setUp(self):
        self.ali = make_user("ali")
        self.ahmed = make_user("ahmed")
        self.fatima = make_user("fatima")
        self.client.force_login(self.ali)

    def test_create_room_makes_creator_a_member(self):
        response = self.client.post(
            reverse("room_create"), {"name": "Python Help", "description": "Coding"}
        )
        room = Room.objects.get(name="Python Help")
        self.assertRedirects(response, reverse("room_detail", args=[room.slug]))
        self.assertTrue(room.memberships.filter(user=self.ali).exists())
        self.assertEqual(room.slug, "python-help")

    def test_duplicate_room_names_get_unique_slugs(self):
        make_room("General", creator=self.ali)
        second = make_room("General", creator=self.ahmed)
        self.assertEqual(second.slug, "general-2")

    def test_room_list_shows_member_count_and_last_message(self):
        room = make_room("General", creator=self.ali, members=[self.ali, self.ahmed])
        Message.objects.create(room=room, sender=self.ahmed, body="Salaam sab ko")
        response = self.client.get(reverse("room_list"))
        self.assertContains(response, "General")
        self.assertContains(response, "2 members")
        self.assertContains(response, "Salaam sab ko")

    def test_member_can_open_room_and_see_history(self):
        room = make_room("General", creator=self.ali, members=[self.ali, self.ahmed])
        Message.objects.create(room=room, sender=self.ahmed, body="Pehla message")
        Message.objects.create(room=room, sender=self.ali, body="Dusra message")
        response = self.client.get(reverse("room_detail", args=[room.slug]))
        self.assertEqual(response.status_code, 200)
        content = response.content.decode()
        self.assertLess(content.index("Pehla message"), content.index("Dusra message"))

    def test_non_member_is_redirected_away_from_room(self):
        room = make_room("Private", creator=self.ahmed, members=[self.ahmed])
        response = self.client.get(reverse("room_detail", args=[room.slug]))
        self.assertRedirects(response, reverse("room_list"))

    def test_join_room(self):
        room = make_room("General", creator=self.ahmed, members=[self.ahmed])
        response = self.client.post(reverse("room_join", args=[room.slug]))
        self.assertRedirects(response, reverse("room_detail", args=[room.slug]))
        self.assertTrue(room.memberships.filter(user=self.ali).exists())

    def test_joining_twice_keeps_one_membership(self):
        room = make_room("General", creator=self.ahmed, members=[self.ahmed, self.ali])
        self.client.post(reverse("room_join", args=[room.slug]))
        self.assertEqual(room.memberships.filter(user=self.ali).count(), 1)

    def test_leave_room(self):
        room = make_room("General", creator=self.ali, members=[self.ali, self.ahmed])
        response = self.client.post(reverse("room_leave", args=[room.slug]))
        self.assertRedirects(response, reverse("room_list"))
        self.assertFalse(room.memberships.filter(user=self.ali).exists())

    def test_join_requires_post(self):
        room = make_room("General", creator=self.ahmed, members=[self.ahmed])
        response = self.client.get(reverse("room_join", args=[room.slug]))
        self.assertEqual(response.status_code, 405)

    def test_unknown_room_is_404(self):
        response = self.client.get(reverse("room_detail", args=["no-such-room"]))
        self.assertEqual(response.status_code, 404)

    def test_home_lists_my_rooms_only(self):
        make_room("Mine", creator=self.ali, members=[self.ali])
        make_room("Theirs", creator=self.ahmed, members=[self.ahmed])
        response = self.client.get(reverse("home"))
        self.assertContains(response, "Mine")
        self.assertNotContains(response, "Theirs")

    def test_message_must_have_exactly_one_target(self):
        from django.db import IntegrityError, transaction

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Message.objects.create(sender=self.ali, body="nowhere")

    def test_membership_is_unique_per_user_and_room(self):
        from django.db import IntegrityError, transaction

        room = make_room("General", creator=self.ali, members=[self.ali])
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Membership.objects.create(room=room, user=self.ali)
