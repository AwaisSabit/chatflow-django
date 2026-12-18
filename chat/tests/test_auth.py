from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .helpers import PASSWORD, make_user

User = get_user_model()


class AuthTests(TestCase):
    def test_home_redirects_anonymous_to_login(self):
        response = self.client.get(reverse("home"))
        self.assertRedirects(response, f"{reverse('login')}?next=/")

    def test_room_list_requires_login(self):
        response = self.client.get(reverse("room_list"))
        self.assertEqual(response.status_code, 302)

    def test_register_creates_account_and_logs_in(self):
        response = self.client.post(
            reverse("register"),
            {
                "username": "ali",
                "email": "ali@example.com",
                "password1": "a-strong-pass-987",
                "password2": "a-strong-pass-987",
            },
        )
        self.assertRedirects(response, reverse("home"))
        self.assertTrue(User.objects.filter(username="ali").exists())
        self.assertEqual(int(self.client.session["_auth_user_id"]), User.objects.get(username="ali").pk)

    def test_register_rejects_mismatched_passwords(self):
        response = self.client.post(
            reverse("register"),
            {"username": "ali", "password1": "a-strong-pass-987", "password2": "different-pass-987"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username="ali").exists())

    def test_register_rejects_duplicate_username(self):
        make_user("ali")
        response = self.client.post(
            reverse("register"),
            {"username": "ali", "password1": "a-strong-pass-987", "password2": "a-strong-pass-987"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(User.objects.filter(username="ali").count(), 1)

    def test_login_with_correct_password(self):
        make_user("fatima")
        response = self.client.post(
            reverse("login"), {"username": "fatima", "password": PASSWORD}
        )
        self.assertRedirects(response, reverse("home"))

    def test_login_with_wrong_password_fails(self):
        make_user("fatima")
        response = self.client.post(
            reverse("login"), {"username": "fatima", "password": "wrong-password"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_logout_clears_session(self):
        user = make_user("ahmed")
        self.client.force_login(user)
        response = self.client.post(reverse("logout"))
        self.assertRedirects(response, reverse("login"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_logged_in_user_is_sent_home_from_register(self):
        self.client.force_login(make_user("bilal"))
        response = self.client.get(reverse("register"))
        self.assertRedirects(response, reverse("home"))
