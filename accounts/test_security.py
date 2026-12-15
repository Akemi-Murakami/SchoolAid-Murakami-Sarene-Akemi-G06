import os
import importlib.util
import secrets
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory, gettempdir
from unittest.mock import patch

from PIL import Image
from django.core.exceptions import ImproperlyConfigured, ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from .forms import ProfilePhotoField
from .models import LoginWindow, Role
from .tests import make_user


class ProductionTests(SimpleTestCase):
    def settings(self, **overrides):
        values = {
            "RENDER": "true", "DJANGO_ENV": "development", "DJANGO_SECRET_KEY": secrets.token_urlsafe(64),
            "DJANGO_ALLOWED_HOSTS": "school.example", "CSRF_TRUSTED_ORIGINS": "https://school.example",
            "DJANGO_DEBUG": "True", "DB_BACKEND": "postgresql", "DB_USER": "test", "DB_HOST": "db.invalid",
            "DB_PASSWORD": secrets.token_urlsafe(), "PRIVATE_MEDIA_ROOT": str(Path(gettempdir()) / "private"),
        }
        with patch.dict(os.environ, {**values, **overrides}, clear=True), patch("dotenv.load_dotenv"):
            spec = importlib.util.find_spec("config.settings")
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            return vars(module)

    def test_render_enforces_security(self):
        config = self.settings()
        self.assertFalse(config["DEBUG"])
        for name in ("SECURE_SSL_REDIRECT", "SESSION_COOKIE_SECURE", "CSRF_COOKIE_SECURE", "SESSION_COOKIE_HTTPONLY"):
            self.assertTrue(config[name])
        self.assertEqual(config["SESSION_COOKIE_AGE"], 1800)
        self.assertEqual(config["DATABASES"]["default"]["ENGINE"], "django.db.backends.postgresql")

    def test_render_hostname_without_custom_domain(self):
        host = "schoolaid-test.onrender.com"
        config = self.settings(RENDER_EXTERNAL_HOSTNAME=host, DJANGO_ALLOWED_HOSTS="", CSRF_TRUSTED_ORIGINS="")
        self.assertEqual(config["ALLOWED_HOSTS"], [host])
        self.assertEqual(config["CSRF_TRUSTED_ORIGINS"], [f"https://{host}"])

    def test_unsafe_production_settings_fail_early(self):
        for name, value in (("DB_BACKEND", "sqlite"), ("DB_HOST", ""), ("DB_SSLMODE", "disable"),
                            ("DJANGO_SECRET_KEY", "short"), ("DJANGO_ALLOWED_HOSTS", "*"),
                            ("PRIVATE_MEDIA_ROOT", "static/"), ("CSRF_TRUSTED_ORIGINS", "http://school.example")):
            with self.subTest(name=name), self.assertRaises(ImproperlyConfigured):
                self.settings(**{name: value})


class PrivacyTests(TestCase):
    def test_throttle_shared_by_login_and_admin(self):
        data = {"username": "nobody@example.test", "password": secrets.token_urlsafe()}
        with patch("django.contrib.auth.forms.authenticate", return_value=None):
            for _ in range(8):
                self.assertEqual(self.client.post(reverse("login"), data).status_code, 200)
        for name in ("login", "admin:login"):
            self.assertContains(self.client.post(reverse(name), data), "Too many login attempts", status_code=429)
        self.assertNotIn(data["username"], str(list(LoginWindow.objects.values())))

    def test_photos_private_and_reencoded(self):
        user = make_user(role=Role.STUDENT)
        self.client.force_login(user)
        data = BytesIO()
        Image.new("RGB", (16, 16)).save(data, format="PNG")
        photo = SimpleUploadedFile("private.png", data.getvalue() + b"private metadata", content_type="image/png")
        with TemporaryDirectory() as media, override_settings(MEDIA_ROOT=media):
            result = self.client.post(reverse("profile_edit"), {
                "email": user.email, "full_name": user.full_name, "profile_photo": photo,
            })
            self.assertRedirects(result, reverse("profile"))
            response = self.client.get(reverse("profile_photo"))
            self.assertEqual(response["Content-Type"], "image/jpeg")
            self.assertIn("no-store", response["Cache-Control"])
            self.assertNotIn(b"private metadata", b"".join(response.streaming_content))
            response.close()
            self.client.force_login(make_user("second@example.test", Role.STUDENT))
            self.assertEqual(self.client.get(reverse("profile_photo"), {"id": user.pk}).status_code, 404)

    def test_invalid_photo_types_and_sizes(self):
        for content in (b"<svg/>", b"a" * (2 * 1024 * 1024 + 1)):
            with self.assertRaisesMessage(ValidationError, "Choose a"):
                ProfilePhotoField().clean(SimpleUploadedFile("bad.png", content))
