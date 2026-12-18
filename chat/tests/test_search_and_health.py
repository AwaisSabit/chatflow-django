from django.test import TestCase
from django.urls import reverse

from .helpers import make_room, make_user


class SearchAndHealthTests(TestCase):
    def setUp(self):
        self.ali = make_user("ali")
        make_user("fatima")
        make_user("ahmed")
        make_room("Python Help", creator=self.ali, members=[self.ali])
        make_room("Lahore Foodies", creator=self.ali, members=[self.ali])
        self.client.force_login(self.ali)

    def test_room_search_by_name(self):
        response = self.client.get(reverse("room_list"), {"q": "python"})
        self.assertContains(response, "Python Help")
        self.assertNotContains(response, "Lahore Foodies")

    def test_room_search_no_match(self):
        response = self.client.get(reverse("room_list"), {"q": "cricket"})
        self.assertContains(response, "No rooms yet")

    def test_people_search(self):
        response = self.client.get(reverse("people_list"), {"q": "fat"})
        self.assertContains(response, "fatima")
        self.assertNotContains(response, "ahmed")

    def test_healthz_is_public_json(self):
        self.client.logout()
        response = self.client.get(reverse("healthz"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")
