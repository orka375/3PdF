"""Isolated test configuration; production continues to require PostgreSQL."""
import os

os.environ.setdefault("PDF3_SECRET_KEY", "test-only-not-for-deployment")
from .settings import *  # noqa: E402,F403

DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
ALLOWED_HOSTS = ["testserver", "localhost", "127.0.0.1"]
