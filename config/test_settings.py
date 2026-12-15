"""Isolated checks and tests never connect to a deployment database."""
import os
import secrets

os.environ.pop("RENDER", None)
os.environ.pop("SCHOOLAID_DEMO", None)
os.environ["DJANGO_SECRET_KEY"] = secrets.token_urlsafe(64)
os.environ["DB_BACKEND"] = "sqlite"
os.environ["DJANGO_ENV"] = "development"

from .settings import *                   

DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
