"""
Settings used ONLY by the test suite in scripts/.

    python scripts/run_tests.py            (recommended)
    python manage.py test scripts --settings=scripts.test_settings

- SQLite in memory, so MySQL is not needed to run the tests.
- Migrations are disabled: tables are built straight from the models, so the
  tests do not depend on the migration files you regenerate locally.
"""
import os
import tempfile

# Tests never touch AWS: build the settings with local storage, then swap in
# Django's in-memory storage below.
os.environ['FILE_STORAGE'] = 'local'

from school_attendance.settings import *  # noqa: E402,F401,F403

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': ':memory:',
    }
}


class DisableMigrations:
    def __contains__(self, item):
        return True

    def __getitem__(self, item):
        return None


MIGRATION_MODULES = DisableMigrations()

# Fast hashing for tests only.
PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']

MEDIA_ROOT = tempfile.mkdtemp(prefix='school_test_media_')
STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.InMemoryStorage'},
    'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
}
EMAIL_BACKEND = 'django.core.mail.backends.locmem.EmailBackend'
DEBUG = False

# Batch 5: rate limits high enough for the test suite (throttle tests override them),
# quiet logs, a fresh cache for throttle counters.
API_THROTTLE_RATES = {'login': '100000/min', 'otp': '100000/min'}
LOGGING['loggers']['school']['level'] = 'CRITICAL'  # noqa: F405
CACHES = {'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache', 'LOCATION': 'tests'}}


# Batch 7: tasks run inside the request, a fixed test-only encryption key, no Swagger URLs.
CELERY_BROKER_URL = ''
CELERY_TASK_ALWAYS_EAGER = True
FIELD_ENCRYPTION_KEY = 'dGVzdC1vbmx5LWtleS10ZXN0LW9ubHkta2V5LXRlc3Qtb25seS1rZXktdGVzdC1vbmx5LWtleS0xMjM0NTY3OA=='
API_DOCS_ENABLED = False
TRUST_PROXY_HEADERS = False
