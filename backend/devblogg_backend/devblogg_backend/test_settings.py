"""Isolated test database and email delivery. Never connects to the project MySQL database."""
import os

for key in ('SECRET_KEY', 'DB_NAME', 'DB_USER', 'DB_PASSWORD', 'DB_HOST', 'DB_PORT'):
    os.environ.setdefault(key, 'local-test-only-' + key * 6)

from .settings import *  # noqa: F403,E402

DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:'}}
EMAIL_BACKEND = 'django.core.mail.backends.locmem.EmailBackend'
PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']
ACCOUNT_EMAIL_VERIFICATION = 'none'
FRONTEND_URL = 'http://localhost:3000'
CSRF_TRUSTED_ORIGINS = [FRONTEND_URL]
for provider, options in SOCIALACCOUNT_PROVIDERS.items():
    options['APP'] = {'client_id': provider, 'secret': 'fixture', 'key': ''}
