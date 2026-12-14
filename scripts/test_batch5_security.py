"""
Batch 5 - security: login lockout, rate limits, forgot password by e-mail OTP,
admin reset, log out everywhere, admin password rule, brochure OTP limits,
masked logging, safe error messages, Indian time.
"""
import re

from django.core import mail
from django.core.cache import cache
from django.test import SimpleTestCase, override_settings
from django.utils import timezone

from accounts.models import PasswordResetOTP, User
from school_attendance.utils import api_exception_handler, mask, now_ist, safe_error, today_ist

from .helpers import BaseAPITestCase, make_admin, make_school, make_student, make_superadmin, make_teacher


def code_from_last_mail():
    return re.search(r'\b(\d{6})\b', mail.outbox[-1].body).group(1)


class LockoutTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.school = make_school()
        self.admin = make_admin(self.school, username='adm', password='Admin@12345')

    def login(self, password, url='/auth/login/', username='adm'):
        return self.client.post(url, {'username': username, 'password': password, 'role': 'ADMIN' if username == 'adm' else 'TEACHER'}, format='json')

    def test_five_wrong_passwords_lock_the_account(self):
        for _ in range(4):
            self.assertEqual(self.login('wrong').status_code, 401)
        self.assertEqual(self.login('wrong').status_code, 429)          # 5th -> locked
        self.assertEqual(self.login('Admin@12345').status_code, 429)    # right password refused while locked

        User.objects.filter(pk=self.admin.pk).update(locked_until=timezone.now() - timezone.timedelta(seconds=1))
        self.assertEqual(self.login('Admin@12345').status_code, 200)    # lock expired
        self.admin.refresh_from_db()
        self.assertEqual((self.admin.failed_login_attempts, self.admin.locked_until), (0, None))

    def test_successful_login_resets_the_counter(self):
        for _ in range(3):
            self.login('wrong')
        self.assertEqual(self.login('Admin@12345').status_code, 200)
        for _ in range(4):
            self.assertEqual(self.login('wrong').status_code, 401)      # counter started again

    def test_legacy_login_endpoints_are_locked_too(self):
        make_teacher(self.school, username='t1', password='Teach@12345')
        url = '/teacher_profile/teacher_login/'
        for _ in range(5):
            self.login('wrong', url, 't1')
        self.assertEqual(self.login('Teach@12345', url, 't1').status_code, 429)
        self.assertEqual(self.login('Admin@12345', '/school/adm_login/').status_code, 200)  # other users unaffected


@override_settings(API_THROTTLE_RATES={'login': '3/min', 'otp': '2/min'})
class RateLimitTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        cache.clear()

    def tearDown(self):
        cache.clear()

    def test_login_rate_limit_per_ip(self):
        for _ in range(3):
            self.client.post('/auth/login/', {'username': 'x', 'password': 'y', 'role': 'ADMIN'}, format='json')
        res = self.client.post('/auth/login/', {'username': 'x', 'password': 'y', 'role': 'ADMIN'}, format='json')
        self.assertEqual(res.status_code, 429)
        res = self.client.post('/teacher_profile/teacher_login/', {'username': 'x', 'password': 'y', 'role': 'ADMIN'}, format='json')
        self.assertEqual(res.status_code, 429)  # same 'login' bucket

    def test_otp_rate_limit(self):
        for _ in range(2):
            self.client.post('/auth/password/forgot/', {'username': 'nobody'}, format='json')
        res = self.client.post('/auth/password/forgot/', {'username': 'nobody'}, format='json')
        self.assertEqual(res.status_code, 429)


class ForgotPasswordTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.school = make_school()
        self.admin = make_admin(self.school, username='adm', password='Admin@12345', email='adm@example.com')

    def forgot(self, **body):
        return self.client.post('/auth/password/forgot/', body, format='json')

    def reset(self, otp, new_password='Brand@New2026', **who):
        who = who or {'username': 'adm'}
        return self.client.post('/auth/password/reset/', {**who, 'otp': otp, 'new_password': new_password},
                                format='json')

    def test_full_flow(self):
        old_access = self.login_as('adm', 'Admin@12345')
        self.unauth()
        res = self.forgot(username='adm')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['adm@example.com'])
        code = code_from_last_mail()
        stored = PasswordResetOTP.objects.get(user=self.admin)
        self.assertNotEqual(stored.code_hash, code)                      # only a hash is stored

        self.assertEqual(self.reset('000000' if code != '000000' else '111111').status_code, 400)
        self.assertEqual(self.reset(code, new_password='abc').status_code, 400)   # weak password
        self.assertEqual(self.reset(code).status_code, 200)
        self.assertEqual(self.reset(code).status_code, 400)                        # one-time

        res = self.client.post('/auth/login/', {'username': 'adm', 'password': 'Brand@New2026', 'role': 'ADMIN'}, format='json')
        self.assertEqual(res.status_code, 200)
        self.auth(old_access)
        self.assertEqual(self.client.get('/auth/me/').status_code, 401)  # old sessions logged out

    def test_unknown_account_gets_the_same_answer(self):
        known = self.forgot(username='adm')
        unknown = self.forgot(username='ghost')
        self.assertEqual((known.status_code, known.data['msg']), (unknown.status_code, unknown.data['msg']))
        self.assertEqual(len(mail.outbox), 1)

    def test_student_code_goes_to_parent_email(self):
        make_student(self.school, username='kid', parent_email='parent@example.com')
        self.forgot(email='parent@example.com')
        self.assertEqual(mail.outbox[-1].to, ['parent@example.com'])
        res = self.reset(code_from_last_mail(), new_password='Kid-Strong-2026', email='parent@example.com')
        self.assertEqual(res.status_code, 200, res.data)

    def test_user_without_email_gets_no_mail(self):
        make_teacher(self.school, username='t1')
        self.assertEqual(self.forgot(username='t1').status_code, 200)
        self.assertEqual(len(mail.outbox), 0)

    def test_at_most_three_codes_per_hour(self):
        for _ in range(4):
            self.forgot(username='adm')
        self.assertEqual(len(mail.outbox), 3)

    def test_five_wrong_tries_kill_the_code(self):
        self.forgot(username='adm')
        code = code_from_last_mail()
        wrong = '000000' if code != '000000' else '111111'
        for _ in range(5):
            self.reset(wrong)
        self.assertEqual(self.reset(code).status_code, 400)

    def test_expired_code(self):
        self.forgot(username='adm')
        code = code_from_last_mail()
        PasswordResetOTP.objects.update(expires_at=timezone.now() - timezone.timedelta(seconds=1))
        self.assertEqual(self.reset(code).status_code, 400)

    def test_new_code_replaces_the_old_one(self):
        self.forgot(username='adm')
        first = code_from_last_mail()
        self.forgot(username='adm')
        second = code_from_last_mail()
        if first != second:
            self.assertEqual(self.reset(first).status_code, 400)
        self.assertEqual(self.reset(second).status_code, 200)


class AdminResetTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.school = make_school()
        self.admin = make_admin(self.school, username='adm', password='Admin@12345')
        self.teacher = make_teacher(self.school, username='t1', password='Teach@12345')
        self.url = '/auth/password/admin-reset/'

    def test_admin_resets_own_school_teacher(self):
        teacher_token = self.login_as('t1', 'Teach@12345')
        self.login_as('adm', 'Admin@12345')
        res = self.client.post(self.url, {'username': 't1', 'new_password': 'Fresh@2026'}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.auth(teacher_token)
        self.assertEqual(self.client.get('/auth/me/').status_code, 401)  # teacher logged out
        self.unauth()
        res = self.client.post('/teacher_profile/teacher_login/', {'username': 't1', 'password': 'Fresh@2026'},
                               format='json')
        self.assertEqual(res.status_code, 200)

    def test_admin_cannot_reset_other_school_or_other_admins(self):
        other_teacher = make_teacher(make_school(), username='t9')
        other_admin = make_admin(self.school, username='adm2', password='Admin@12345')
        self.login_as('adm', 'Admin@12345')
        res = self.client.post(self.url, {'user_id': other_teacher.user_id, 'new_password': 'x1'}, format='json')
        self.assertEqual(res.status_code, 403)
        res = self.client.post(self.url, {'user_id': other_admin.id, 'new_password': 'Fresh@2026'}, format='json')
        self.assertEqual(res.status_code, 403)

    def test_teacher_cannot_reset(self):
        self.login_as('t1', 'Teach@12345')
        res = self.client.post(self.url, {'username': 't1', 'new_password': 'x'}, format='json')
        self.assertEqual(res.status_code, 403)

    def test_superadmin_reset_of_admin_follows_admin_rule(self):
        make_superadmin(username='root', password='Root@12345')
        self.login_as('root', 'Root@12345')
        res = self.client.post(self.url, {'username': 'adm', 'new_password': 'weak'}, format='json')
        self.assertEqual(res.status_code, 400)
        res = self.client.post(self.url, {'username': 'adm', 'new_password': 'Strong2026x'}, format='json')
        self.assertEqual(res.status_code, 200)


class SessionTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.school = make_school()
        make_admin(self.school, username='adm', password='Admin@12345')

    def login_pair(self):
        res = self.client.post('/auth/login/', {'username': 'adm', 'password': 'Admin@12345', 'role': 'ADMIN'}, format='json')
        return res.data['data']['access_token'], res.data['data']['refresh_token']

    def test_logout_all_devices(self):
        phone_access, phone_refresh = self.login_pair()
        laptop_access, _ = self.login_pair()
        self.auth(laptop_access)
        self.assertEqual(self.client.post('/auth/logout-all/', {}, format='json').status_code, 200)
        for token in (phone_access, laptop_access):
            self.auth(token)
            self.assertEqual(self.client.get('/auth/me/').status_code, 401)
        self.unauth()
        res = self.client.post('/auth/token/refresh/', {'refresh_token': phone_refresh}, format='json')
        self.assertEqual(res.status_code, 401)

    def test_change_password_returns_new_tokens_and_logs_out_other_devices(self):
        other_access, _ = self.login_pair()
        access, _ = self.login_pair()
        self.auth(access)
        res = self.client.post('/auth/change-password/', {'old_password': 'Admin@12345',
                                                          'new_password': 'N3w-Strong-Pass!'}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        new_access = res.data['data']['access_token']
        self.auth(other_access)
        self.assertEqual(self.client.get('/auth/me/').status_code, 401)
        self.auth(new_access)
        self.assertEqual(self.client.get('/auth/me/').status_code, 200)


class AdminPasswordRuleTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.school = make_school()
        make_superadmin(username='root', password='Root@12345')
        self.login_as('root', 'Root@12345')

    def test_weak_admin_passwords_are_refused(self):
        for weak in ('short1', 'onlyletters', '12345678'):
            res = self.client.post('/school/adm_profile/', {
                'school': self.school.id, 'first_name': 'A', 'last_name': 'B', 'username': f'a{weak}',
                'email': f'{weak}@example.com', 'password': weak}, format='json')
            self.assertEqual(res.status_code, 400, weak)
        res = self.client.post('/superuser/superadmin/create/', {
            'username': 's2', 'email': 's2@example.com', 'password': 'weak', 'full_name': 'S'}, format='json')
        self.assertEqual(res.status_code, 400)
        res = self.client.post('/auth/register/', {'username': 'a9', 'password': 'weak', 'role': 'ADMIN',
                                                   'school': self.school.id}, format='json')
        self.assertEqual(res.status_code, 400)

    def test_strong_admin_password_is_accepted(self):
        res = self.client.post('/school/adm_profile/', {
            'school': self.school.id, 'first_name': 'A', 'last_name': 'B', 'username': 'good',
            'email': 'good@example.com', 'password': 'Good2026pass'}, format='json')
        self.assertEqual(res.status_code, 201, res.data)


class BrochureOtpTests(BaseAPITestCase):

    def send(self):
        return self.client.post('/school_brochure/send-otp/', {'email': 'parent@example.com'}, format='json')

    def verify(self, otp):
        return self.client.post('/school_brochure/verify-otp/', {'email': 'parent@example.com', 'otp': otp},
                                format='json')

    def test_three_codes_per_hour(self):
        for _ in range(3):
            self.assertEqual(self.send().status_code, 200)
        self.assertEqual(self.send().status_code, 429)

    def test_wrong_tries_are_limited(self):
        self.send()
        code = code_from_last_mail()
        wrong = '000000' if code != '000000' else '111111'
        for _ in range(5):
            self.assertEqual(self.verify(wrong).status_code, 400)
        self.assertEqual(self.verify(code).status_code, 400)  # code is dead after 5 wrong tries

    def test_right_code_verifies(self):
        self.send()
        self.assertEqual(self.verify(code_from_last_mail()).status_code, 200)

    def test_only_the_latest_code_works(self):
        self.send()
        first = code_from_last_mail()
        self.send()
        second = code_from_last_mail()
        if first != second:
            self.assertEqual(self.verify(first).status_code, 400)
        self.assertEqual(self.verify(second).status_code, 200)


class HelperTests(SimpleTestCase):

    def test_mask_hides_sensitive_values(self):
        masked = mask({'username': 'a', 'password': 'p', 'new_password': 'q', 'otp': '1',
                       'aadhar_card_number': '1234', 'nested': [{'refresh_token': 'r'}]})
        self.assertEqual(masked['username'], 'a')
        for key in ('password', 'new_password', 'otp', 'aadhar_card_number'):
            self.assertEqual(masked[key], '***')
        self.assertEqual(masked['nested'][0]['refresh_token'], '***')

    @override_settings(DEBUG=False)
    def test_safe_error_hides_internal_errors(self):
        self.assertIn('Reference', safe_error(ZeroDivisionError('secret db detail')))
        self.assertNotIn('secret', safe_error(ZeroDivisionError('secret db detail')))
        self.assertEqual(safe_error(ValueError('Invalid date')), 'Invalid date')

    @override_settings(DEBUG=False)
    def test_unexpected_crash_returns_json_500(self):
        response = api_exception_handler(RuntimeError('boom at line 12'), {})
        self.assertEqual(response.status_code, 500)
        self.assertNotIn('boom', str(response.data))
        self.assertIn('reference', response.data)

    def test_indian_time(self):
        self.assertIsNone(now_ist().tzinfo)
        self.assertEqual(now_ist().date(), timezone.localdate())
        self.assertEqual(today_ist(), timezone.localdate())
        self.assertEqual(str(timezone.get_current_timezone()), 'Asia/Kolkata')
