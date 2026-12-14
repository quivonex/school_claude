"""
Batch 7 - background tasks, health checks, /api/v1/, audit log, Aadhaar encryption + masking,
DPDP (consent, my data, data deletion), Swagger schema.
"""
from datetime import timedelta
from io import StringIO

from django.core import mail
from django.core.exceptions import ImproperlyConfigured
from django.core.management import call_command
from django.db import connection
from django.test import TestCase, override_settings
from django.urls import get_resolver
from django.utils import timezone

from accounts.compliance import drop_masked_echo, mask_data
from accounts.models import AuditLog, ConsentRecord, DataErasureRequest, PasswordResetOTP, User
from school_attendance import fields
from school_attendance.tasks import purge_expired_data_task, run_task
from student_profile.models import StudentProfile

from .helpers import BaseAPITestCase, make_admin, make_school, make_student, make_superadmin, make_teacher
from .test_batch2_auth_required import all_routes


def raw_value(model, field, pk):
    with connection.cursor() as cursor:
        cursor.execute(f'SELECT {field} FROM {model._meta.db_table} WHERE id = %s', [pk])
        return cursor.fetchone()[0]


class BackgroundTaskTests(TestCase):

    class FakeTask:
        name = 'fake'

        def __init__(self, fail=False):
            self.fail = fail

        def __call__(self, value):
            return value * 2

        def delay(self, value):
            if self.fail:
                raise ConnectionError('broker down')
            return type('Result', (), {'id': 'abc'})()

    def test_without_broker_tasks_run_in_the_request(self):
        self.assertEqual(run_task(self.FakeTask(), 2), 4)

    @override_settings(CELERY_TASK_ALWAYS_EAGER=False)
    def test_with_broker_tasks_are_queued(self):
        self.assertEqual(run_task(self.FakeTask(), 2), 'queued:abc')

    @override_settings(CELERY_TASK_ALWAYS_EAGER=False)
    def test_broker_down_runs_task_now(self):
        self.assertEqual(run_task(self.FakeTask(fail=True), 2), 4)

    def test_password_reset_email_still_sent(self):
        make_admin(make_school(), username='mailadm', password='Admin@12345')
        res = self.client.post('/auth/password/forgot/', {'username': 'mailadm'}, content_type='application/json')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        self.assertRegex(mail.outbox[0].body, r'(?i)(reset code|reset OTP)')

    def test_push_without_firebase_is_skipped(self):
        from superuser.firebase_utils import send_push_notification
        self.assertIsNone(send_push_notification('token', 'title', 'body'))

    def test_purge_expired_data(self):
        user = make_admin(make_school(), username='purge', password='Admin@12345')
        otp = PasswordResetOTP.objects.create(user=user, code_hash='x', sent_to='a@b.c',
                                              expires_at=timezone.now())
        PasswordResetOTP.objects.filter(pk=otp.pk).update(created_at=timezone.now() - timedelta(days=3))
        old = AuditLog.objects.create(method='POST', path='/x/', status_code=200)
        AuditLog.all_objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=4000))
        new = AuditLog.objects.create(method='POST', path='/y/', status_code=200)
        purge_expired_data_task()
        self.assertFalse(PasswordResetOTP.objects.filter(pk=otp.pk).exists())
        self.assertFalse(AuditLog.all_objects.filter(pk=old.pk).exists())
        self.assertTrue(AuditLog.all_objects.filter(pk=new.pk).exists())


class HealthTests(TestCase):

    def test_liveness_without_token(self):
        res = self.client.get('/health/')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()['status'], 'ok')

    def test_readiness_checks_database_and_cache(self):
        res = self.client.get('/health/ready/')
        self.assertEqual(res.status_code, 200, res.json())
        body = res.json()
        self.assertTrue(body['checks']['database']['ok'])
        self.assertTrue(body['checks']['cache']['ok'])
        self.assertTrue(body['field_encryption'])

    def test_health_is_not_audited(self):
        self.client.get('/health/')
        self.client.post('/health/')
        self.assertFalse(AuditLog.all_objects.filter(path__startswith='/health/').exists())


class ApiV1Tests(BaseAPITestCase):

    def test_every_url_is_also_under_api_v1(self):
        routes = {p for p, _ in all_routes()}
        legacy = {p for p in routes if not p.startswith(('api/', 'admin/', 'health/', 'media/', 'static/'))}
        v1 = {p[len('api/v1/'):] for p in routes if p.startswith('api/v1/')}
        self.assertGreater(len(legacy), 200)
        self.assertEqual(sorted(legacy - v1), [])
        self.assertEqual(sorted(v1 - legacy), [])

    def test_v1_uses_the_same_login_and_role_table(self):
        school = make_school()
        make_admin(school, username='v1adm', password='Admin@12345')
        make_teacher(school, username='v1t', password='Teach@12345')
        body = {'school': school.id, 'academic_year': '2026-2027', 'standard': '8', 'division': 'B',
                'total_students': 10}
        res = self.client.post('/api/v1/auth/login/', {'username': 'v1t', 'password': 'Teach@12345', 'role': 'TEACHER'}, format='json')
        self.assertEqual(res.status_code, 200)
        self.auth(res.data['data']['access_token'])
        self.assertEqual(self.client.post('/api/v1/school_class/create_classroom/', body, format='json').status_code,
                         403)
        self.login_as('v1adm', 'Admin@12345')
        self.assertEqual(self.client.post('/api/v1/school_class/create_classroom/', body, format='json').status_code,
                         201)

    def test_v1_needs_token(self):
        self.assertEqual(self.client.post('/api/v1/school_class/create_classroom/', {}, format='json').status_code,
                         401)


class AuditLogTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.a, self.b = make_school(), make_school()
        make_admin(self.a, username='auda', password='Admin@12345')
        make_admin(self.b, username='audb', password='Admin@12345')
        make_teacher(self.a, username='audt', password='Teach@12345')

    def test_api_call_is_logged_without_body(self):
        self.login_as('auda', 'Admin@12345')
        self.client.post('/student_prof/student_retrieveall/', {'school_id': self.a.id}, format='json',
                         HTTP_USER_AGENT='pytest')
        row = AuditLog.all_objects.filter(path='/student_prof/student_retrieveall/').first()
        self.assertIsNotNone(row)
        self.assertEqual((row.username, row.role, row.school_id, row.status_code, row.user_agent),
                         ('auda', 'ADMIN', self.a.id, 200, 'pytest'))
        self.assertNotIn('password', [f.name for f in AuditLog._meta.fields])

    def test_failed_login_is_logged_with_attempted_username(self):
        self.client.post('/auth/login/', {'username': 'auda', 'password': 'wrong', 'role': 'ADMIN'}, format='json')
        row = AuditLog.all_objects.filter(path='/auth/login/').first()
        self.assertEqual(row.username, 'auda')
        self.assertIsNone(row.user_id)
        self.assertGreaterEqual(row.status_code, 400)

    def test_admin_sees_only_own_school(self):
        self.login_as('audb', 'Admin@12345')
        self.client.post('/student_prof/student_retrieveall/', {'school_id': self.b.id}, format='json')
        self.login_as('auda', 'Admin@12345')
        res = self.client.get('/auth/audit-logs/')
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.data['data'])
        self.assertEqual({r['school'] for r in res.data['data']}, {self.a.id})

    def test_teacher_cannot_read_audit_log(self):
        self.login_as('audt', 'Teach@12345')
        self.assertEqual(self.client.get('/auth/audit-logs/').status_code, 403)


class AadhaarEncryptionTests(TestCase):

    def setUp(self):
        self.student = make_student(make_school(), username='enc1', aadhar='123456789012')

    def test_stored_encrypted_read_plain(self):
        self.assertTrue(raw_value(StudentProfile, 'aadhar_card_number', self.student.pk).startswith('enc1:'))
        self.student.refresh_from_db()
        self.assertEqual(self.student.aadhar_card_number, '123456789012')

    def test_lookups_still_work(self):
        self.assertTrue(StudentProfile.objects.filter(aadhar_card_number='123456789012').exists())
        self.assertEqual(list(StudentProfile.objects.values_list('aadhar_card_number', flat=True)), ['123456789012'])

    def test_old_plain_rows_are_readable_and_command_encrypts_them(self):
        with connection.cursor() as cursor:
            cursor.execute(f'UPDATE {StudentProfile._meta.db_table} SET aadhar_card_number = %s WHERE id = %s',
                           ['999988887777', self.student.pk])
        self.student.refresh_from_db()
        self.assertEqual(self.student.aadhar_card_number, '999988887777')
        call_command('encrypt_personal_data', stdout=StringIO())
        self.assertTrue(raw_value(StudentProfile, 'aadhar_card_number', self.student.pk).startswith('enc1:'))
        self.student.refresh_from_db()
        self.assertEqual(self.student.aadhar_card_number, '999988887777')

    def test_without_key(self):
        token = fields.encrypt_value('123412341234')
        with override_settings(FIELD_ENCRYPTION_KEY=''):
            self.assertEqual(fields.encrypt_value('123412341234'), '123412341234')
            with self.assertRaises(ImproperlyConfigured):
                fields.decrypt_value(token)

    def test_still_12_digits_only(self):
        field = StudentProfile._meta.get_field('aadhar_card_number')
        from django.core.exceptions import ValidationError
        with self.assertRaises(ValidationError):
            field.run_validators('1234567890123')


class AadhaarMaskingTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.school = make_school()
        make_admin(self.school, username='maska', password='Admin@12345')
        make_teacher(self.school, username='maskt', password='Teach@12345')
        self.student = make_student(self.school, username='masks', password='Stud@12345', aadhar='123456789012')

    def retrieve(self):
        res = self.client.post('/student_prof/student_retrieve/',
                               {'student_id': self.student.id, 'school_id': self.school.id}, format='json')
        self.assertEqual(res.status_code, 200)
        return res.json()['data']['aadhar_card_number']

    def test_teacher_sees_masked(self):
        self.login_as('maskt', 'Teach@12345')
        self.assertEqual(self.retrieve(), 'XXXXXXXX9012')

    def test_admin_sees_full(self):
        self.login_as('maska', 'Admin@12345')
        self.assertEqual(self.retrieve(), '123456789012')

    def test_masked_value_sent_back_keeps_real_number(self):
        from django.http import QueryDict
        from student_profile.serializers import StudentProfileSerializerU

        self.assertEqual(drop_masked_echo(self.student, {'aadhar_card_number': 'XXXXXXXX9012', 'x': 1}), {'x': 1})
        self.assertEqual(drop_masked_echo(self.student, {'aadhar_card_number': 'XXXXXXXX0000'}),
                         {'aadhar_card_number': 'XXXXXXXX0000'})
        form = drop_masked_echo(self.student, QueryDict('aadhar_card_number=XXXXXXXX9012&first_name=A'))
        self.assertEqual(dict(form.lists()), {'first_name': ['A']})
        ser = StudentProfileSerializerU(self.student, data={'aadhar_card_number': 'XXXXXXXX9012',
                                                            'middle_name': 'K'}, partial=True)
        self.assertTrue(ser.is_valid(), ser.errors)
        ser.save()
        self.student.refresh_from_db()
        self.assertEqual((self.student.aadhar_card_number, self.student.middle_name), ('123456789012', 'K'))

    def test_mask_helper(self):
        data, changed = mask_data({'a': [{'aadhar_no': '111122223333', 'name': 'x'}], 'aadhar_no': ''},
                                  {'aadhar_no'})
        self.assertTrue(changed)
        self.assertEqual(data, {'a': [{'aadhar_no': 'XXXXXXXX3333', 'name': 'x'}], 'aadhar_no': ''})


class ConsentTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        school = make_school()
        make_student(school, username='cons', password='Stud@12345')
        make_teacher(school, username='const', password='Teach@12345')

    def test_student_consent_needs_parent(self):
        self.login_as('cons', 'Stud@12345')
        res = self.client.post('/auth/consent/', {'purpose': 'data_processing', 'granted': True}, format='json')
        self.assertEqual(res.status_code, 400)
        res = self.client.post('/auth/consent/', {'purpose': 'data_processing', 'granted': True,
                                                  'given_by': 'PARENT', 'guardian_name': 'Ramesh'}, format='json')
        self.assertEqual(res.status_code, 201, res.data)
        status = self.client.get('/auth/consent/').data['data']
        self.assertIs(status['purposes']['data_processing']['granted'], True)
        self.assertIsNone(status['purposes']['notifications']['granted'])

    def test_withdraw_keeps_history(self):
        self.login_as('const', 'Teach@12345')
        for granted in (True, False):
            self.client.post('/auth/consent/', {'purpose': 'face_attendance', 'granted': granted}, format='json')
        status = self.client.get('/auth/consent/').data['data']
        self.assertIs(status['purposes']['face_attendance']['granted'], False)
        self.assertEqual(ConsentRecord.objects.filter(user__username='const').count(), 2)

    def test_unknown_purpose(self):
        self.login_as('const', 'Teach@12345')
        res = self.client.post('/auth/consent/', {'purpose': 'marketing', 'granted': True}, format='json')
        self.assertEqual(res.status_code, 400)


class MyDataAndDeletionTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.school, self.other = make_school(), make_school()
        make_admin(self.school, username='dela', password='Admin@12345')
        make_admin(self.other, username='delb', password='Admin@12345')
        make_teacher(self.school, username='delt', password='Teach@12345')
        self.student = make_student(self.school, username='dels', password='Stud@12345', aadhar='123456789012')

    def test_my_data_export(self):
        self.login_as('dels', 'Stud@12345')
        res = self.client.get('/auth/my-data/')
        self.assertEqual(res.status_code, 200)
        data = res.json()['data']
        self.assertEqual(data['profile']['id'], self.student.id)
        self.assertEqual(data['profile']['aadhar_card_number'], '123456789012')  # own data: not masked
        self.assertEqual(data['account']['username'], 'dels')
        self.assertNoPassword(data)

    def test_deletion_flow(self):
        self.login_as('dels', 'Stud@12345')
        res = self.client.post('/auth/data-deletion/', {'reason': 'Leaving the school'}, format='json')
        self.assertEqual(res.status_code, 201)
        request_id = res.data['data']['id']
        self.assertEqual(self.client.post('/auth/data-deletion/', {}, format='json').status_code, 200)

        self.login_as('delt', 'Teach@12345')
        self.assertEqual(self.client.get('/auth/data-deletion/requests/').status_code, 403)

        self.login_as('delb', 'Admin@12345')
        res = self.client.post('/auth/data-deletion/process/', {'id': request_id, 'action': 'approve'}, format='json')
        self.assertEqual(res.status_code, 404)

        self.login_as('dela', 'Admin@12345')
        listed = self.client.get('/auth/data-deletion/requests/?status=pending').data['data']
        self.assertEqual([r['id'] for r in listed], [request_id])
        res = self.client.post('/auth/data-deletion/process/', {'id': request_id, 'action': 'approve'}, format='json')
        self.assertEqual(res.status_code, 200, res.data)

        profile = StudentProfile.all_objects.get(pk=self.student.pk)
        self.assertEqual((profile.first_name, profile.aadhar_card_number, profile.is_active), ('', '', False))
        user = User.objects.get(pk=self.student.user_id)
        self.assertFalse(user.is_active)
        self.assertTrue(user.username.startswith('deleted_'))
        self.assertEqual(DataErasureRequest.all_objects.get(pk=request_id).status, 'COMPLETED')
        self.unauth()
        res = self.client.post('/auth/login/', {'username': 'dels', 'password': 'Stud@12345'}, format='json')
        self.assertIn(res.status_code, (400, 401, 403))

    def test_super_admin_cannot_request_deletion(self):
        make_superadmin(username='delroot', password='Root@12345')
        self.login_as('delroot', 'Root@12345')
        self.assertEqual(self.client.post('/auth/data-deletion/', {}, format='json').status_code, 400)


class SwaggerSchemaTests(TestCase):

    def test_schema_builds_with_v1_paths_only(self):
        from drf_spectacular.generators import SchemaGenerator

        schema = SchemaGenerator().get_schema(request=None, public=True)
        paths = list(schema['paths'])
        self.assertIn('/api/v1/auth/login/', paths)
        self.assertGreater(len(paths), 200)
        self.assertEqual([p for p in paths if not p.startswith('/api/v1/')], [])

    def test_docs_urls_off_by_default_in_tests(self):
        self.assertNotIn('api/docs/', {p for p, _ in all_routes(get_resolver().url_patterns)})
