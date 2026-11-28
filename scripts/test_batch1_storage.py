"""
Batch 1 - S3 file storage service (school_attendance/storage.py).

The S3 tests use dummy credentials: generating (pre-signed) URLs happens
offline, so no AWS account or network access is needed.
"""
import io

from django.test import SimpleTestCase, TestCase, override_settings
from PIL import Image

from school_attendance import storage
from school_class_teacher.models import teacherProfile
from school_class_teacher.serializers import TeacherProfileSerializer

S3_SETTINGS = dict(
    FILE_STORAGE='s3',
    AWS_ACCESS_KEY_ID='AKIAIOSFODNN7EXAMPLE',
    AWS_SECRET_ACCESS_KEY='wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY',
    AWS_STORAGE_BUCKET_NAME='school-test-bucket',
    AWS_S3_REGION_NAME='ap-south-1',
    AWS_S3_CUSTOM_DOMAIN=None,
    AWS_LOCATION='media',
    AWS_QUERYSTRING_EXPIRE=600,
    AWS_S3_SIGNATURE_VERSION='s3v4',
    STORAGES={
        'default': {'BACKEND': 'storages.backends.s3.S3Storage'},
        'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
    },
)


def png_bytes():
    buf = io.BytesIO()
    Image.new('RGB', (8, 6), (255, 0, 0)).save(buf, format='PNG')
    return buf.getvalue()


class StorageHelpersTests(SimpleTestCase):
    """Helpers against the in-memory storage used by the test settings."""

    def test_save_read_delete_roundtrip(self):
        name = storage.save_bytes('tests/hello.txt', b'hello')
        self.assertTrue(storage.file_exists(name))
        self.assertEqual(storage.read_file_bytes(name), b'hello')
        storage.delete_file(name)
        self.assertFalse(storage.file_exists(name))

    def test_files_are_never_overwritten(self):
        first = storage.save_bytes('tests/same.txt', b'1')
        second = storage.save_bytes('tests/same.txt', b'2')
        self.assertNotEqual(first, second)

    def test_read_image_cv2_replaces_imread(self):
        name = storage.save_bytes('tests/red.png', png_bytes())
        img = storage.read_image_cv2(name)
        self.assertEqual(img.shape, (6, 8, 3))
        self.assertEqual(list(img[0, 0]), [0, 0, 255])  # BGR, like cv2.imread

    def test_empty_values(self):
        self.assertIsNone(storage.file_url(None))
        self.assertIsNone(storage.file_url(''))
        self.assertIsNone(storage.read_file_bytes(None))


class S3UrlModeTests(TestCase):

    def setUp(self):
        storage._s3_storage.cache_clear()

    def tearDown(self):
        storage._s3_storage.cache_clear()

    @override_settings(S3_FILE_URL_MODE='temp', AWS_QUERYSTRING_AUTH=True, **S3_SETTINGS)
    def test_temp_mode_returns_presigned_url(self):
        url = storage.file_url('photos/a.png')
        self.assertIn('school-test-bucket', url)
        self.assertIn('media/photos/a.png', url)
        self.assertIn('X-Amz-Signature=', url)
        self.assertIn('X-Amz-Expires=600', url)

    @override_settings(S3_FILE_URL_MODE='main', AWS_QUERYSTRING_AUTH=False, **S3_SETTINGS)
    def test_main_mode_returns_plain_url(self):
        url = storage.file_url('photos/a.png')
        self.assertTrue(url.endswith('media/photos/a.png'), url)
        self.assertNotIn('X-Amz-Signature', url)

    @override_settings(S3_FILE_URL_MODE='main', AWS_QUERYSTRING_AUTH=False, **S3_SETTINGS)
    def test_force_temp_url_even_in_main_mode(self):
        self.assertIn('X-Amz-Signature=', storage.file_url('photos/a.png', temp=True, expire=60))
        self.assertIn('X-Amz-Expires=60', storage.file_url('photos/a.png', temp=True, expire=60))

    @override_settings(S3_FILE_URL_MODE='temp', AWS_QUERYSTRING_AUTH=True, **S3_SETTINGS)
    def test_api_responses_contain_temp_urls(self):
        """Model FileFields use the default (S3) storage, so serializers return signed URLs."""
        teacher = teacherProfile(first_name='A', last_name='B', date_of_birth='1990-01-01')
        teacher.teacher_photo.name = 'school_attendance/teacher_profile/photo/t1.png'
        data = TeacherProfileSerializer(teacher).data
        self.assertIn('X-Amz-Signature=', data['teacher_photo'])

    @override_settings(S3_FILE_URL_MODE='main', AWS_QUERYSTRING_AUTH=False, **S3_SETTINGS)
    def test_api_responses_contain_main_urls(self):
        teacher = teacherProfile(first_name='A', last_name='B', date_of_birth='1990-01-01')
        teacher.teacher_photo.name = 'school_attendance/teacher_profile/photo/t1.png'
        data = TeacherProfileSerializer(teacher).data
        self.assertNotIn('X-Amz-Signature', data['teacher_photo'])
        self.assertTrue(data['teacher_photo'].endswith('t1.png'))
