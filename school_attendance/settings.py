"""
Django settings for school_attendance project.

Secrets and machine specific values are read from environment variables
(see .env.example in the project root). The defaults below are for local
development only.
"""

import os
from datetime import timedelta

from django.core.exceptions import ImproperlyConfigured
from pathlib import Path

import pymysql

pymysql.version_info = (1, 4, 6, 'final', 0)
pymysql.install_as_MySQLdb()

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# Load variables from <project>/.env if present (copy .env.example to .env).
try:
    from dotenv import load_dotenv
    load_dotenv(BASE_DIR / '.env')
except ImportError:  # python-dotenv not installed: use real environment variables
    pass


def env(name, default=None):
    return os.environ.get(name, default)


def env_bool(name, default=False):
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in ('1', 'true', 'yes', 'on')


def env_list(name, default=''):
    return [item.strip() for item in os.environ.get(name, default).split(',') if item.strip()]


# SECURITY WARNING: set DJANGO_SECRET_KEY in production. It also signs the JWTs.
SECRET_KEY = env(
    'DJANGO_SECRET_KEY',
    'django-insecure-dev-only-change-me-)s5oqj(53=l8-rkq_q8!_4d*ct5xoyk9)5&nvgud',
)
GOOGLE_MAPS_API_KEY = os.environ.get(
    "GOOGLE_MAPS_API_KEY",
    ""
)

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = env_bool('DJANGO_DEBUG', True)

ALLOWED_HOSTS = env_list('DJANGO_ALLOWED_HOSTS', '*')
CORS_ALLOW_ALL_ORIGINS = env_bool('CORS_ALLOW_ALL_ORIGINS', True)
CORS_ALLOWED_ORIGINS = env_list('CORS_ALLOWED_ORIGINS', '')


# Application definition

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'corsheaders',
    'rest_framework',
    'rest_framework_simplejwt',
    'rest_framework_simplejwt.token_blacklist',
    'drf_spectacular',  # batch 7: Swagger / OpenAPI
    'accounts',
    'school_profile',
    'school_classroom',
    'school_class_teacher',
    'school_brochure',
    'teachar_attendance',
    'school_leave_calendar',
    'student_addmission',
    'student_profile',
    'student_attendance',
    'teachar_student_leave_app',
    'school_homework',
    'school_contact_us',
    'update_app',
    'school_emergency_numbers',
    'bus',
    'items',
    'marksheet',
    'library',
    'Daily_Teacher',
    'superuser',
    'staff',
    'state',
    'feeStucture',
    'college',
    'competitive_exam',   # batch 9
    'sports_management',  # batch 9
]

# One login table for every role (super admin, admin, teacher, student, staff, driver).
AUTH_USER_MODEL = 'accounts.User'

MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    # Batch 7: one audit row per API call (written after the request's transaction ends)
    'accounts.compliance.AuditLogMiddleware',
    # Batch 7: Aadhaar numbers masked in replies (XXXXXXXX1234) unless admin / super admin
    'accounts.compliance.PersonalDataMaskMiddleware',
    # Batch 6: opt-in pagination (page / page_size). Listed BEFORE SchoolScopeMiddleware so it
    # sees the reply after other schools' rows were removed.
    'school_attendance.utils.OptInPaginationMiddleware',
    # Batch 3: drops other schools' rows from replies; rolls back + 403 for writes that touch another school
    'accounts.utils.SchoolScopeMiddleware',
]

ROOT_URLCONF = 'school_attendance.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [os.path.join(BASE_DIR, 'templates')],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'school_attendance.wsgi.application'


# Database
DATABASES = {
    'default': {
        'ENGINE': env('DB_ENGINE', 'django.db.backends.mysql'),
        'NAME': env('DB_NAME', 'demo_school'),
        'HOST': env('DB_HOST', 'localhost'),
        'PORT': env('DB_PORT', '3306'),
        'USER': env('DB_USER', 'root'),
        'PASSWORD': env('DB_PASSWORD', 'root'),
    }
}


# Django REST framework + JWT
#
# Batch 2: every API needs "Authorization: Bearer <access_token>".
# Public endpoints opt out explicitly in their view with:
#     permission_classes = [AllowAny]
#     authentication_classes = [OptionalJWTAuthentication]   (accounts.utils)
# The full list of public endpoints is in BATCH_2.md.
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        # Batch 5: JWT + revocation check (log out everywhere / password reset)
        'accounts.utils.VersionedJWTAuthentication',
    ),
    # Batch 5: unexpected crashes -> JSON 500 with a reference id (details only in the log)
    'EXCEPTION_HANDLER': 'school_attendance.utils.api_exception_handler',
    'DEFAULT_PERMISSION_CLASSES': (
        'rest_framework.permissions.IsAuthenticated',
        # Batch 3: role table (accounts/access_policy.py) + school/self body checks
        'accounts.utils.RolePolicyPermission',
    ),
    # Batch 7: Swagger / OpenAPI schema
    'DEFAULT_SCHEMA_CLASS': 'drf_spectacular.openapi.AutoSchema',
}

SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=int(env('JWT_ACCESS_MINUTES', '60'))),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=int(env('JWT_REFRESH_DAYS', '1'))),
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': True,
    'UPDATE_LAST_LOGIN': True,
    'ALGORITHM': 'HS256',
    'SIGNING_KEY': env('JWT_SIGNING_KEY', SECRET_KEY),
    'AUTH_HEADER_TYPES': ('Bearer',),
    'USER_ID_FIELD': 'id',
    'USER_ID_CLAIM': 'user_id',
}


# Password validation (applied to /auth/change-password/)
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]


# Internationalization
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Asia/Kolkata'
USE_I18N = True
USE_TZ = True


# Static files (served from the app server / web server, not S3)
STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'


# Uploaded files -> AWS S3 (see school_attendance/storage.py)
#
#   FILE_STORAGE=s3     all FileField/ImageField uploads go to S3 (default)
#   FILE_STORAGE=local  local disk, only for tests / offline development
#
#   S3_FILE_URL_MODE=temp  responses contain pre-signed temporary URLs (default)
#   S3_FILE_URL_MODE=main  responses contain the plain permanent URL
FILE_STORAGE = env('FILE_STORAGE', 's3').lower()
S3_FILE_URL_MODE = env('S3_FILE_URL_MODE', 'temp').lower()
if S3_FILE_URL_MODE not in ('temp', 'main'):
    raise ImproperlyConfigured("S3_FILE_URL_MODE must be 'temp' or 'main'.")

AWS_ACCESS_KEY_ID = env('AWS_ACCESS_KEY_ID') or None           # leave empty to use an IAM role
AWS_SECRET_ACCESS_KEY = env('AWS_SECRET_ACCESS_KEY') or None
AWS_STORAGE_BUCKET_NAME = env('AWS_STORAGE_BUCKET_NAME', '')
AWS_S3_REGION_NAME = env('AWS_S3_REGION_NAME', 'ap-south-1')
AWS_S3_CUSTOM_DOMAIN = env('AWS_S3_CUSTOM_DOMAIN') or None   # e.g. CloudFront domain for main URLs
AWS_LOCATION = env('AWS_LOCATION', 'media')                  # key prefix inside the bucket
AWS_QUERYSTRING_AUTH = S3_FILE_URL_MODE == 'temp'            # signed URLs on/off
AWS_QUERYSTRING_EXPIRE = int(env('S3_TEMP_URL_EXPIRE_SECONDS', '3600'))
AWS_S3_FILE_OVERWRITE = False                                # never overwrite an existing upload
AWS_DEFAULT_ACL = None                                       # bucket policy decides access
AWS_S3_SIGNATURE_VERSION = 's3v4'

if FILE_STORAGE == 's3':
    if not AWS_STORAGE_BUCKET_NAME:
        raise ImproperlyConfigured(
            'AWS_STORAGE_BUCKET_NAME is not set. Fill in the AWS_* values in .env '
            '(or set FILE_STORAGE=local for offline development).'
        )
    DEFAULT_FILE_BACKEND = 'storages.backends.s3.S3Storage'
elif FILE_STORAGE == 'local':
    DEFAULT_FILE_BACKEND = 'django.core.files.storage.FileSystemStorage'
else:
    raise ImproperlyConfigured("FILE_STORAGE must be 's3' or 'local'.")

STORAGES = {
    'default': {'BACKEND': DEFAULT_FILE_BACKEND},
    'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
}
MEDIA_URL = '/media/'           # only used when FILE_STORAGE=local
MEDIA_ROOT = BASE_DIR / 'media'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'


# Email (set these in the environment; never commit real credentials)
EMAIL_BACKEND = env('EMAIL_BACKEND', 'django.core.mail.backends.smtp.EmailBackend')
EMAIL_HOST = env('EMAIL_HOST', 'smtp.gmail.com')
EMAIL_PORT = int(env('EMAIL_PORT', '587'))
EMAIL_USE_TLS = env_bool('EMAIL_USE_TLS', True)
EMAIL_HOST_USER = env('EMAIL_HOST_USER', '')
EMAIL_HOST_PASSWORD = env('EMAIL_HOST_PASSWORD', '')


# ---------------------------------------------------------------------------
# Batch 5: security settings
# ---------------------------------------------------------------------------
# Rate limits per IP (per user when logged in). Used by accounts.utils.SettingsScopedThrottle.
API_THROTTLE_RATES = {
    'login': env('THROTTLE_LOGIN', '20/min'),   # all login endpoints
    'otp': env('THROTTLE_OTP', '10/min'),       # forgot / reset password, brochure OTP
}
# Login lockout: this many wrong passwords -> the username is locked for N minutes.
LOGIN_MAX_FAILED = int(env('LOGIN_MAX_FAILED', '5'))
LOGIN_LOCK_MINUTES = int(env('LOGIN_LOCK_MINUTES', '15'))
# Forgot-password e-mail OTP
OTP_LENGTH = 6
OTP_TTL_MINUTES = int(env('OTP_TTL_MINUTES', '10'))
OTP_MAX_PER_HOUR = int(env('OTP_MAX_PER_HOUR', '3'))
OTP_MAX_ATTEMPTS = int(env('OTP_MAX_ATTEMPTS', '5'))
DEFAULT_FROM_EMAIL = env('DEFAULT_FROM_EMAIL', EMAIL_HOST_USER or 'no-reply@localhost')

# Cache (rate-limit counters, lockouts). Batch 7: Redis when REDIS_URL is set, so every
# server shares the same counters; per process otherwise (single server / dev).
REDIS_URL = env('REDIS_URL', '')
if REDIS_URL:
    CACHES = {'default': {'BACKEND': 'django.core.cache.backends.redis.RedisCache', 'LOCATION': REDIS_URL,
                          'KEY_PREFIX': 'school', 'TIMEOUT': 300}}
else:
    CACHES = {
        'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache', 'LOCATION': 'school-backend'},
    }

# Logging: console. LOG_LEVEL=DEBUG shows the old print() output (masked).
LOG_LEVEL = env('LOG_LEVEL', 'INFO').upper()
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'standard': {'format': '%(asctime)s %(levelname)s %(name)s: %(message)s'},
    },
    'handlers': {
        'console': {'class': 'logging.StreamHandler', 'formatter': 'standard'},
    },
    'root': {'handlers': ['console'], 'level': 'WARNING'},
    'loggers': {
        'school': {'handlers': ['console'], 'level': LOG_LEVEL, 'propagate': False},
        'django.request': {'handlers': ['console'], 'level': 'ERROR', 'propagate': False},
    },
}



# ---------------------------------------------------------------------------
# Batch 7: background tasks, audit log, DPDP, Swagger, production
# ---------------------------------------------------------------------------
# Celery. Without a broker every task (e-mail, push, audit row) runs inside the request, as before.
CELERY_BROKER_URL = env('CELERY_BROKER_URL', REDIS_URL)
CELERY_RESULT_BACKEND = env('CELERY_RESULT_BACKEND', '') or None
CELERY_TASK_ALWAYS_EAGER = not CELERY_BROKER_URL
CELERY_TASK_EAGER_PROPAGATES = True
CELERY_TASK_ACKS_LATE = True
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
CELERY_TASK_IGNORE_RESULT = True
CELERY_TIMEZONE = TIME_ZONE
CELERY_BEAT_SCHEDULE = {
    'purge-expired-data': {'task': 'school.purge_expired_data', 'schedule': 24 * 60 * 60},
}

# Audit log (accounts_audit_log). Bodies are never stored.
AUDIT_LOG_ENABLED = env_bool('AUDIT_LOG_ENABLED', True)
AUDIT_LOG_METHODS = tuple(env_list('AUDIT_LOG_METHODS', 'GET,POST,PUT,PATCH,DELETE'))
AUDIT_LOG_SKIP_PATHS = ('/health/', '/static/', '/media/', '/api/docs/', '/api/schema/')
AUDIT_LOG_RETENTION_DAYS = int(env('AUDIT_LOG_RETENTION_DAYS', '365'))  # CERT-In: at least 180

# Behind a load balancer / nginx: real client IP and HTTPS from X-Forwarded-* headers.
TRUST_PROXY_HEADERS = env_bool('TRUST_PROXY_HEADERS', False)
if TRUST_PROXY_HEADERS:
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    REST_FRAMEWORK['NUM_PROXIES'] = int(env('NUM_PROXIES', '1'))  # throttles use the real client IP

# DPDP: Aadhaar encrypted at rest (school_attendance/fields.py) and masked in replies.
FIELD_ENCRYPTION_KEY = env('FIELD_ENCRYPTION_KEY', '')
MASKED_RESPONSE_FIELDS = ('aadhar_card_number', 'aadhar_no', 'parent_aadhar')
PRIVACY_POLICY_VERSION = env('PRIVACY_POLICY_VERSION', '1.0')

# Swagger UI at /api/docs/ (schema at /api/schema/). On by default only with DEBUG.
API_DOCS_ENABLED = env_bool('API_DOCS_ENABLED', DEBUG)
SPECTACULAR_SETTINGS = {
    'TITLE': 'School Backend API',
    'VERSION': '1.0.0',
    'DESCRIPTION': 'All endpoints need a JWT (Authorize: Bearer <access_token> from /api/v1/auth/login/) '
                   'except the public list in BATCH_2.md.',
    'SERVE_INCLUDE_SCHEMA': False,
    'PREPROCESSING_HOOKS': ['school_attendance.health.only_api_v1'],
    'DISABLE_ERRORS_AND_WARNINGS': True,  # old views have no serializer_class; the schema still builds
}

# Production hardening (only when DEBUG is off).
CSRF_TRUSTED_ORIGINS = env_list('CSRF_TRUSTED_ORIGINS', '')
if not DEBUG:
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_REFERRER_POLICY = 'same-origin'
    SECURE_SSL_REDIRECT = env_bool('SECURE_SSL_REDIRECT', False)  # usually done by the load balancer
    SECURE_HSTS_SECONDS = int(env('SECURE_HSTS_SECONDS', '0'))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = SECURE_HSTS_SECONDS > 0
