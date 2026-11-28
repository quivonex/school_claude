"""
Batch 7: health checks for the load balancer / Kubernetes / uptime monitor (no login).

    GET /health/        200 while the process is up (liveness)
    GET /health/ready/  200 when the database, cache and task broker answer, else 503 (readiness)
"""
import time

from django.conf import settings
from django.core.cache import cache
from django.db import connection
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .fields import encryption_enabled


class HealthView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = []

    def get(self, request):
        return Response({'status': 'ok'})


def _check(func):
    started = time.monotonic()
    try:
        func()
        return {'ok': True, 'ms': int((time.monotonic() - started) * 1000)}
    except Exception as exc:  # noqa: BLE001 - report, never crash
        return {'ok': False, 'error': exc.__class__.__name__}


def _database():
    with connection.cursor() as cursor:
        cursor.execute('SELECT 1')
        cursor.fetchone()


def _cache():
    cache.set('health:ping', '1', 10)
    if cache.get('health:ping') != '1':
        raise RuntimeError('cache read failed')


def _broker():
    from school_attendance import celery_app

    if celery_app is None:
        raise RuntimeError('celery is not installed')
    with celery_app.connection_for_write() as conn:
        conn.ensure_connection(max_retries=1, timeout=2)


class ReadinessView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = []

    def get(self, request):
        checks = {'database': _check(_database), 'cache': _check(_cache)}
        if not getattr(settings, 'CELERY_TASK_ALWAYS_EAGER', True):
            checks['broker'] = _check(_broker)
        ready = all(c['ok'] for c in checks.values())
        return Response({
            'status': 'ok' if ready else 'unavailable',
            'checks': checks,
            'background_tasks': 'inline' if getattr(settings, 'CELERY_TASK_ALWAYS_EAGER', True) else 'celery',
            'field_encryption': encryption_enabled(),
        }, status=200 if ready else 503)


def only_api_v1(endpoints, **kwargs):
    """drf-spectacular hook: document each API once, under /api/v1/ (old URLs are the same views)."""
    return [endpoint for endpoint in endpoints if endpoint[0].startswith('/api/v1/')]
