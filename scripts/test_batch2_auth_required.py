"""
Batch 2 - every API needs a JWT, except the agreed public list.

Walks EVERY URL in the project, so a new view that forgets auth, or a public
endpoint added by mistake, fails here.
"""
import re
from django.test import TestCase
from django.urls import URLPattern, URLResolver, get_resolver
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView

# Endpoints that work without login (BATCH_2.md lists the same set).
PUBLIC_URLS = {
    # login / account
    'auth/register/', 'auth/login/', 'auth/token/refresh/',
    'auth/password/forgot/', 'auth/password/reset/',  # batch 5
    'superuser/superadmin/login/', 'school/adm_login/', 'teacher_profile/teacher_login/',
    'teacher_profile/Student_login/', 'staff/staff/login/', 'school_bus/driver_login/',
    # 1. admission form submission
    'student_addmission/admission_create/',
    # 2. brochure / enquiry / fee payment
    'school_brochure/create_brochure/', 'school_brochure/add_brochure_status/',
    'school_brochure/retrieve_brochure_id/', 'school_brochure/payment_create/',
    'school_brochure/payment_update', 'school_brochure/payment_retrieve_BID/',
    'school_brochure/school_qr/', 'school_brochure/send-otp/', 'school_brochure/verify-otp/',
    'school_brochure/broucherFee_retrieve_std/', 'school_brochure/broucherFee_retrieve_ID/',
    # 3. states / districts / talukas (read only)
    'state/state_retrieve/', 'state/state_retrieveAll/', 'state/state_retrieveAll_Active/',
    'state/distict_retrieve/', 'state/distict_retrieveAll/', 'state/distict_retrieveAll_Active/',
    'state/taluka_retrieve/', 'state/taluka_retrieveAll/', 'state/taluka_retrieveAll_Active/',
    'state/pincode/', 'state/pincode/search/',  # public postal master read-only
    # 4. school list (school_filter uses the same view)
    'school/school_retriveAll/', 'school/school_filter/',
    # 5. app update check
    'update_app/get_force_update/', 'update_app/get_student_update/', 'update_app/get_driver_update/',
    # 6. school contact details (read; updating through it still needs login)
    'school_contact_us/contact_us_retrieve/',
    # batch 7: load balancer health checks
    'health/', 'health/ready/',
}

SKIP_PREFIXES = ('admin/', 'media/', 'api/')  # batch 7: api/v1/* = the same views (test_batch7)


def all_routes(patterns=None, prefix=''):
    patterns = get_resolver().url_patterns if patterns is None else patterns
    for p in patterns:
        if isinstance(p, URLResolver):
            yield from all_routes(p.url_patterns, prefix + str(p.pattern))
        elif isinstance(p, URLPattern):
            yield prefix + str(p.pattern), p.callback


def project_routes():
    return [(path, cb) for path, cb in all_routes() if not path.startswith(SKIP_PREFIXES)]


def view_class(callback):
    return getattr(callback, 'cls', None) or getattr(callback, 'view_class', None)


class AuthRequiredEverywhereTests(TestCase):

    def test_every_route_is_a_drf_view(self):
        """Plain Django views would skip JWT auth entirely."""
        bad = [path for path, cb in project_routes()
               if not (view_class(cb) and issubclass(view_class(cb), APIView))]
        self.assertEqual(bad, [], f'Not DRF views (no JWT check): {bad}')

    def test_public_endpoints_are_exactly_the_agreed_list(self):
        public = {path for path, cb in project_routes()
                  if AllowAny in getattr(view_class(cb), 'permission_classes', ())}
        self.assertEqual(sorted(public - PUBLIC_URLS), [], 'Unexpected public endpoints')
        self.assertEqual(sorted(PUBLIC_URLS - public), [], 'Agreed public endpoints that need login')

    def test_every_other_endpoint_returns_401_without_token(self):
        protected = [path for path, _ in project_routes() if path not in PUBLIC_URLS]
        self.assertGreater(len(protected), 200)  # sanity: the walk found the project URLs
        failures = []
        for path in protected:
            concrete_path = re.sub(r'<int:[^>]+>', '1', path)
            res = self.client.post('/' + concrete_path, {}, content_type='application/json')
            if res.status_code != 401:
                failures.append((path, res.status_code))
        self.assertEqual(failures, [], f'Endpoints reachable without a token: {failures}')

    def test_invalid_token_is_rejected_on_protected_endpoints(self):
        res = self.client.post('/school_class/create_classroom/', {}, content_type='application/json',
                               HTTP_AUTHORIZATION='Bearer not-a-token')
        self.assertEqual(res.status_code, 401)
