from school_attendance.utils import debug_log  # batch 5
import os

import firebase_admin
from firebase_admin import credentials, messaging

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

FIREBASE_CRED_PATH = os.environ.get(
    "FIREBASE_CRED_PATH",
    os.path.join(BASE_DIR, "superuser", "firebase-service-account.json"),
)


def _ensure_firebase_app():
    """
    Initialise the Firebase Admin SDK on first use (not at import time), so the
    project and its tests still start when the credentials file is absent.
    Returns True when Firebase is ready.
    """
    if firebase_admin._apps:
        return True
    if not os.path.exists(FIREBASE_CRED_PATH):
        debug_log(f"Firebase credentials not found at {FIREBASE_CRED_PATH}; push notification skipped.")
        return False
    firebase_admin.initialize_app(credentials.Certificate(FIREBASE_CRED_PATH))
    return True


def send_push_notification(token, title, body):
    """
    Batch 7: sent by the Celery worker when one is configured (returns 'queued:<id>'),
    otherwise right away as before (returns the Firebase message id or None).
    """
    from school_attendance.tasks import run_task, send_push_task

    return run_task(send_push_task, token, title, body)


def send_push_now(token, title, body):
    """Sends a push notification with both notification and data payloads."""
    if not _ensure_firebase_app():
        return None

    message = messaging.Message(
        notification=messaging.Notification(
            title=title,
            body=body
        ),
        data={  # 🔥 Include data payload for reliable delivery
            "title": title,
            "message": body  # Ensure this key matches your Android app's logic
        },
        token=token
    )

    try:
        response = messaging.send(message)
        debug_log(f"Notification sent successfully: {response}")
        return response  # Firebase Message ID
    except Exception as e:
        debug_log(f"Error sending notification: {str(e)}")
        return None
