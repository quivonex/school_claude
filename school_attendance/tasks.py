"""
Batch 7: background tasks.

Call them with run_task(task, *args): queued on Celery when a broker is
configured, otherwise run right away (same behaviour as before batch 7).
If the broker is down the task also runs right away, so nothing is lost.
"""
import logging
from datetime import timedelta

from django.conf import settings
from django.utils import timezone

logger = logging.getLogger('school')

try:
    from celery import shared_task
except ImportError:  # celery not installed
    def shared_task(*dargs, **dkwargs):
        def wrap(func):
            return func
        return wrap(dargs[0]) if dargs and callable(dargs[0]) else wrap


def run_task(task, *args, **kwargs):
    """Returns the task result when run now, or 'queued:<id>' when sent to Celery."""
    if getattr(settings, 'CELERY_TASK_ALWAYS_EAGER', True) or not hasattr(task, 'delay'):
        return task(*args, **kwargs)
    try:
        return f'queued:{task.delay(*args, **kwargs).id}'
    except Exception as exc:  # noqa: BLE001 - broker unreachable: do the work now
        logger.warning('Celery broker unavailable (%s); running %s in the request.', exc,
                       getattr(task, 'name', task))
        return task(*args, **kwargs)


@shared_task(name='school.send_email', autoretry_for=(OSError,), retry_backoff=True, max_retries=3)
def send_email_task(subject, body, to, from_email=None, attachment_path=None):
    import os

    from django.core.mail import EmailMessage

    email = EmailMessage(subject=subject, body=body, to=list(to),
                         from_email=from_email or settings.DEFAULT_FROM_EMAIL)
    if attachment_path and os.path.exists(attachment_path):
        email.attach_file(attachment_path)
    return email.send()


@shared_task(name='school.send_push')
def send_push_task(token, title, body):
    from superuser.firebase_utils import send_push_now

    return send_push_now(token, title, body)


@shared_task(name='school.write_audit_log')
def write_audit_log_task(entry):
    from accounts.models import AuditLog

    AuditLog.objects.create(**entry)


@shared_task(name='school.purge_expired_data')
def purge_expired_data_task():
    """Daily: old OTP codes and audit rows past AUDIT_LOG_RETENTION_DAYS."""
    from accounts.models import AuditLog, PasswordResetOTP
    from school_brochure.models import EmailOTP

    now = timezone.now()
    removed = {
        'password_reset_otps': PasswordResetOTP.objects.filter(created_at__lt=now - timedelta(days=1)).delete()[0],
        'email_otps': EmailOTP.objects.filter(created_at__lt=now - timedelta(days=1)).delete()[0],
        'audit_logs': AuditLog.all_objects.filter(
            created_at__lt=now - timedelta(days=settings.AUDIT_LOG_RETENTION_DAYS)).delete()[0],
    }
    logger.info('purge_expired_data: %s', removed)
    return removed
