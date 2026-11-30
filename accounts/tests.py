"""Тесты авторизации, регистрации и профиля."""
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import Profile


class AuthTests(TestCase):
    def test_profile_is_created_automatically(self):
        user = User.objects.create_user("user1", password="pass12345")
        self.assertTrue(Profile.objects.filter(user=user).exists())
        self.assertEqual(user.profile.role, Profile.Role.AUDITOR)

    def test_superuser_gets_admin_role(self):
        user = User.objects.create_superuser("root", password="pass12345")
        self.assertEqual(user.profile.role, Profile.Role.ADMIN)

    def test_login_page_renders(self):
        response = self.client.get(reverse("accounts:login"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Вход в систему")

    def test_login_redirects_to_dashboard(self):
        User.objects.create_user("operator", password="pass12345")
        response = self.client.post(reverse("accounts:login"),
                                    {"username": "operator", "password": "pass12345"})
        self.assertRedirects(response, reverse("inventory:dashboard"))

    def test_wrong_password_shows_error(self):
        User.objects.create_user("operator", password="pass12345")
        response = self.client.post(reverse("accounts:login"),
                                    {"username": "operator", "password": "bad"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Неверный логин или пароль")

    def test_registration_creates_user_with_role(self):
        response = self.client.post(reverse("accounts:register"), {
            "username": "newbie",
            "first_name": "Иван",
            "last_name": "Тестов",
            "email": "newbie@example.com",
            "role": Profile.Role.OPERATOR,
            "position": "Оператор АЗС",
            "password1": "strongpass123",
            "password2": "strongpass123",
        })
        self.assertEqual(response.status_code, 302)
        user = User.objects.get(username="newbie")
        self.assertEqual(user.profile.role, Profile.Role.OPERATOR)
        self.assertEqual(user.profile.position, "Оператор АЗС")
        # после регистрации пользователь авторизован
        self.assertEqual(self.client.get(reverse("inventory:dashboard")).status_code, 200)

    def test_registration_rejects_weak_password(self):
        response = self.client.post(reverse("accounts:register"), {
            "username": "weak",
            "first_name": "Иван",
            "last_name": "Тестов",
            "email": "weak@example.com",
            "role": Profile.Role.AUDITOR,
            "password1": "123",
            "password2": "123",
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username="weak").exists())

    def test_logout_requires_post(self):
        user = User.objects.create_user("operator", password="pass12345")
        self.client.force_login(user)
        self.assertEqual(self.client.get(reverse("accounts:logout")).status_code, 405)
        response = self.client.post(reverse("accounts:logout"))
        self.assertRedirects(response, reverse("accounts:login"))

    def test_profile_update(self):
        user = User.objects.create_user("operator", password="pass12345")
        self.client.force_login(user)
        response = self.client.post(reverse("accounts:profile"), {
            "email": "op@example.com", "phone": "+7 900 111-22-33",
            "position": "Старший оператор",
        })
        self.assertRedirects(response, reverse("accounts:profile"))
        user.refresh_from_db()
        self.assertEqual(user.email, "op@example.com")
        self.assertEqual(user.profile.position, "Старший оператор")
