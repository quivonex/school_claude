# Batch 7: load the Celery app with Django (so @shared_task uses it). The project still
# starts if celery is not installed yet; tasks then run inside the request.
try:
    from .celery import app as celery_app
except ImportError:  # pragma: no cover - celery missing
    celery_app = None

__all__ = ('celery_app',)
