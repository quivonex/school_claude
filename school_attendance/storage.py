"""
Reusable file storage service (AWS S3). Nothing is stored on the local disk.

Every FileField / ImageField in the project uses Django's default storage,
which settings.py points at S3. So `instance.photo.url`, DRF FileField output
and `request.build_absolute_uri(instance.photo.url)` all return S3 URLs
automatically. Nothing changes in the apps.

URL mode (one switch for the whole project, set in .env):
    S3_FILE_URL_MODE=temp   -> pre-signed temporary URL (expires after
                               S3_TEMP_URL_EXPIRE_SECONDS). Bucket stays private. DEFAULT
    S3_FILE_URL_MODE=main   -> plain permanent URL (bucket/objects or CloudFront
                               via AWS_S3_CUSTOM_DOMAIN must be publicly readable)

Helpers for code that needs to work with files directly:

    from school_attendance.storage import file_url, upload_file, save_bytes, read_file_bytes, \
        read_image_cv2, delete_file, file_exists

    file_url(student.student_photo)               # URL in the configured mode
    file_url(student.student_photo, temp=True)    # force a temporary URL
    file_url(student.student_photo, temp=False)   # force the main URL
    name = upload_file(request.FILES['doc'], 'documents/report.pdf')
    name = save_bytes('reports/r1.pdf', pdf_bytes)
    data = read_file_bytes(teacher.teacher_photo)
    img  = read_image_cv2(teacher.teacher_photo)  # numpy BGR image, like cv2.imread()

FILE_STORAGE=local switches to the local file system (tests / offline dev only).
"""
from functools import lru_cache

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage


def is_s3():
    return getattr(settings, 'FILE_STORAGE', 's3') == 's3'


def _name(file_or_name):
    """Accepts a FieldFile (model.photo), a stored name/key (str) or None."""
    if not file_or_name:
        return None
    return file_or_name if isinstance(file_or_name, str) else getattr(file_or_name, 'name', None)


@lru_cache(maxsize=2)
def _s3_storage(signed):
    from storages.backends.s3 import S3Storage
    return S3Storage(querystring_auth=signed)


def file_url(file_or_name, temp=None, expire=None, request=None):
    """
    URL of a stored file.
    temp=None follows S3_FILE_URL_MODE. temp=True / False forces temporary / main URL.
    expire = seconds a temporary URL stays valid (default S3_TEMP_URL_EXPIRE_SECONDS).
    """
    name = _name(file_or_name)
    if not name:
        return None
    if is_s3():
        if temp is None:
            temp = settings.S3_FILE_URL_MODE == 'temp'
        if temp:
            return _s3_storage(True).url(name, expire=expire or settings.AWS_QUERYSTRING_EXPIRE)
        return _s3_storage(False).url(name)
    url = default_storage.url(name)
    return request.build_absolute_uri(url) if request else url


def upload_file(file_obj, path):
    """Save an uploaded/opened file under `path`. Returns the stored name (may get a suffix)."""
    return default_storage.save(path, file_obj)


def save_bytes(path, data):
    """Save raw bytes (generated PDF, QR image, ...). Returns the stored name."""
    return default_storage.save(path, ContentFile(data))


def read_file_bytes(file_or_name):
    name = _name(file_or_name)
    if not name:
        return None
    with default_storage.open(name, 'rb') as fh:
        return fh.read()


def read_image_cv2(file_or_name):
    """Drop-in replacement for cv2.imread(path): returns a BGR numpy array or None."""
    import cv2
    import numpy as np

    data = read_file_bytes(file_or_name)
    if not data:
        return None
    return cv2.imdecode(np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_COLOR)


def file_exists(file_or_name):
    name = _name(file_or_name)
    return bool(name) and default_storage.exists(name)


def delete_file(file_or_name):
    name = _name(file_or_name)
    if name and default_storage.exists(name):
        default_storage.delete(name)
