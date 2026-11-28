"""
Batch 7: Celery app (background e-mails, push notifications, audit log, clean-up).

    celery -A school_attendance worker -l info      # runs the tasks
    celery -A school_attendance beat -l info        # runs the daily clean-up

Without CELERY_BROKER_URL / REDIS_URL every task runs immediately inside the
request (CELERY_TASK_ALWAYS_EAGER), exactly like before batch 7.
"""
import os

from celery import Celery

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'school_attendance.settings')

app = Celery('school_attendance')
app.config_from_object('django.conf:settings', namespace='CELERY')
app.conf.imports = ('school_attendance.tasks',)
