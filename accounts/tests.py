from django.test import TestCase
from django.urls import reverse

from .models import User


class AuthTests(TestCase):
    def test_registration_creates_student_with_profile_and_hashed_password(self):
        resp = self.client.post(reverse("accounts:register"), {
            "username": "newstu", "first_name": "New", "last_name": "Student", "email": "new@example.com",
            "student_id": "S-100", "department": "CS", "phone": "0300", "password1": "Str0ng!Pass#9", "password2": "Str0ng!Pass#9"})
        self.assertRedirects(resp, reverse("dashboard:redirect"), fetch_redirect_response=False)
        user = User.objects.get(username="newstu")
        self.assertEqual(user.role, "student")
        self.assertNotEqual(user.password, "Str0ng!Pass#9")
        self.assertTrue(user.password.startswith(("pbkdf2_", "argon2", "bcrypt")))
        self.assertEqual(user.profile.student_id, "S-100")

    def test_weak_password_and_duplicate_email_rejected(self):
        User.objects.create_user("a", "dup@example.com", "Str0ng!Pass#9")
        resp = self.client.post(reverse("accounts:register"), {
            "username": "b", "first_name": "B", "last_name": "B", "email": "DUP@example.com",
            "password1": "12345678", "password2": "12345678"})
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(User.objects.filter(username="b").exists())

    def test_cannot_self_register_as_admin(self):
        self.client.post(reverse("accounts:register"), {
            "username": "sneaky", "first_name": "S", "last_name": "S", "email": "s@example.com", "role": "admin",
            "is_superuser": "on", "password1": "Str0ng!Pass#9", "password2": "Str0ng!Pass#9"})
        user = User.objects.get(username="sneaky")
        self.assertEqual(user.role, "student")
        self.assertFalse(user.is_superuser)

    def test_login_logout_and_invalid_login(self):
        User.objects.create_user("stu", "stu@example.com", "Str0ng!Pass#9")
        bad = self.client.post(reverse("accounts:login"), {"username": "stu", "password": "wrong"})
        self.assertEqual(bad.status_code, 200)
        self.assertContains(bad, "Please enter a correct")
        ok = self.client.post(reverse("accounts:login"), {"username": "stu", "password": "Str0ng!Pass#9"})
        self.assertEqual(ok.status_code, 302)
        self.assertEqual(self.client.get(reverse("dashboard:student")).status_code, 200)
        self.client.post(reverse("accounts:logout"))
        self.assertEqual(self.client.get(reverse("dashboard:student")).status_code, 302)

    def test_logout_requires_post(self):
        User.objects.create_user("stu", "stu@example.com", "Str0ng!Pass#9")
        self.client.login(username="stu", password="Str0ng!Pass#9")
        self.assertEqual(self.client.get(reverse("accounts:logout")).status_code, 405)

    def test_student_cannot_open_admin_pages(self):
        User.objects.create_user("stu", "stu@example.com", "Str0ng!Pass#9")
        self.client.login(username="stu", password="Str0ng!Pass#9")
        for name in ("admin_panel:dashboard", "admin_panel:students", "admin_panel:claims", "admin_panel:analytics",
                     "admin_panel:handovers", "admin_panel:notifications"):
            self.assertEqual(self.client.get(reverse(name)).status_code, 403, name)
        self.assertEqual(self.client.get(reverse("admin_panel:items", args=["lost"])).status_code, 403)

    def test_anonymous_redirected_to_login(self):
        resp = self.client.get(reverse("admin_panel:dashboard"))
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/accounts/login/", resp["Location"])

    def test_profile_update(self):
        u = User.objects.create_user("stu", "stu@example.com", "Str0ng!Pass#9")
        self.client.login(username="stu", password="Str0ng!Pass#9")
        resp = self.client.post(reverse("accounts:profile"), {
            "u-first_name": "Sam", "u-last_name": "L", "u-email": "stu@example.com",
            "p-student_id": "X-1", "p-department": "Math", "p-phone": "", "p-bio": "hi"})
        self.assertEqual(resp.status_code, 302)
        u.refresh_from_db()
        self.assertEqual(u.first_name, "Sam")
        self.assertEqual(u.profile.department, "Math")
