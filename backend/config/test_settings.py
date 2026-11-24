import os
os.environ.setdefault('DJANGO_SECRET_KEY', 'test-only-not-used-for-deployment')
from .settings import *  # noqa: F403
if not os.environ.get('TEST_POSTGRES'):
    DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:'}}
ALLOWED_HOSTS = ['testserver', 'localhost', '127.0.0.1']
PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']
