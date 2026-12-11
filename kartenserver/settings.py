import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
SECRET_KEY = os.environ["PDF3_SECRET_KEY"]
DEBUG = os.environ.get("PDF3_DEBUG") == "1"
DEV_VIEWS = DEBUG and os.environ.get("PDF3_DEV_VIEWS") == "1"
ALLOWED_HOSTS = os.environ.get("PDF3_HOSTS", "localhost,127.0.0.1").split(",")
ROOT_URLCONF = "kartenserver.urls"
INSTALLED_APPS = ["django.contrib.admin", "django.contrib.auth", "django.contrib.contenttypes",
                  "django.contrib.sessions", "django.contrib.messages", "django.contrib.staticfiles", "kartenserver"]
MIDDLEWARE = ["django.middleware.security.SecurityMiddleware", "django.contrib.sessions.middleware.SessionMiddleware",
              "django.middleware.common.CommonMiddleware", "django.middleware.csrf.CsrfViewMiddleware",
              "django.contrib.auth.middleware.AuthenticationMiddleware", "django.contrib.messages.middleware.MessageMiddleware",
              "django.middleware.clickjacking.XFrameOptionsMiddleware"]
TEMPLATES = [{"BACKEND": "django.template.backends.django.DjangoTemplates", "APP_DIRS": True,
              "OPTIONS": {"context_processors": ["django.template.context_processors.request",
                          "django.contrib.auth.context_processors.auth", "django.contrib.messages.context_processors.messages"]}}]
DATABASES = {"default": {"ENGINE": "django.db.backends.postgresql",
                         "NAME": os.environ.get("PDF3_DB_NAME", "3pdf"),
                         "USER": os.environ.get("PDF3_DB_USER", "3pdf"),
                         "PASSWORD": os.environ.get("PDF3_DB_PASSWORD", ""),
                         "HOST": os.environ.get("PDF3_DB_HOST", "127.0.0.1"),
                         "PORT": os.environ.get("PDF3_DB_PORT", "5432")}}
STATIC_URL = "/static/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
LANGUAGE_CODE = "de-ch"
TIME_ZONE = "Europe/Zurich"
USE_TZ = True
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = not DEBUG
LOGIN_REDIRECT_URL = "/"
WSGI_APPLICATION = "kartenserver.wsgi.application"
STATIC_ROOT = BASE_DIR / "staticfiles"
# Private storage: never expose this directory as a public media/static URL.
PDF3_SHARE_ROOT = Path(os.environ.get('PDF3_SHARE_ROOT', str(BASE_DIR / '.local' / 'shared-files')))
PDF3_SHARE_MAX_FILE_BYTES = 50 * 1024 * 1024
