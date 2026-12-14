"""Shared fixtures for the scripts/ test suite."""
import itertools

from rest_framework.test import APIClient, APITestCase

from accounts.models import User

_counter = itertools.count(1)


def make_school(**overrides):
    from school_profile.models import schoolDetails

    n = next(_counter)
    data = dict(
        school_name=f'Test School {n}',
        register_number=f'REG{n:05d}',
        email_id=f'school{n}@example.com',
        contact_number='9999999999',
        pin_code='411001',
        affilation_number='12345678901',
        school_index_number='1234567',
        trust_name='Test Trust',
        school_establish_year=2000,
        principle_name='Principal',
        board_name='State',
        latitude='18.520400',
        longitude='73.856700',
        allowed_area=100,
    )
    data.update(overrides)
    return schoolDetails.objects.create(**data)


def make_superadmin(username='root', password='Root@12345', **extra):
    from superuser.models import SuperAdmin

    extra.setdefault('email', f'{username}@example.com')
    extra.setdefault('full_name', 'Root Admin')
    sa = SuperAdmin(username=username, **extra)
    sa.set_password(password)
    sa.save()
    return sa


def make_admin(school, username='admin1', password='Admin@12345', **extra):
    from school_profile.models import AdminProfile

    extra.setdefault('email', f'{username}@example.com')
    extra.setdefault('first_name', 'School')
    extra.setdefault('last_name', 'Admin')
    admin = AdminProfile(username=username, school=school, **extra)
    admin.set_password(password)
    admin.save()
    return admin


def make_teacher(school, username='teacher1', password='Teach@12345', **extra):
    """Creates a teacher the same way the API does (profile + login account)."""
    from accounts.utils import create_account
    from school_class_teacher.models import teacherProfile

    user = create_account(
        role=User.Role.TEACHER, username=username, password=password, school=school,
        first_name=extra.get('first_name', 'Ravi'), last_name=extra.get('last_name', 'Patil'),
    )
    extra.setdefault('first_name', 'Ravi')
    extra.setdefault('last_name', 'Patil')
    extra.setdefault('date_of_birth', '1990-01-01')
    return teacherProfile.objects.create(school=school, user=user, **extra)


def make_classroom(school, standard='5', division='A', academic_year='2025-2026'):
    from school_classroom.models import Classroom

    return Classroom.objects.create(
        school=school, academic_year=academic_year, standard=standard,
        division=division, total_students=40,
    )


def student_payload(school, username='student1', password='Stud@12345', aadhar='123412341234'):
    """Every key the StudentProfileCreateView reads from request.data."""
    return {
        'school': school.id,
        'first_name': 'Asha', 'middle_name': 'R', 'last_name': 'Kulkarni',
        'date_of_birth': '2015-06-01', 'gender': 'Female', 'blood_group': 'B+',
        'religion': 'Hindu', 'caste': 'Open', 'birth_place': 'Pune', 'category': 'General',
        'aadhar_card_number': aadhar,
        'parent_full_name': 'Ramesh Kulkarni', 'guardian_full_name': '',
        'parent_mobile': '9876543210', 'guardian_mobile': '9876543211',
        'parent_occupation': 'Engineer', 'guardian_occupation': '',
        'parent_education': 'BE', 'guardian_education': '',
        'mother_full_name': 'Sita Kulkarni', 'mother_occupation': 'Teacher',
        'annual_income': '500000.00', 'guardian_relation': '',
        'parent_address': 'Pune', 'guardian_address': '',
        'state': 'Maharashtra', 'pin_code': '411001', 'disability': 'No',
        'type_of_disability': '', 'parent_email': 'parent@example.com',
        'nationality': 'Indian', 'mother_tongue': 'Marathi', 'rte_number': '',
        'saral_id': '', 'username': username, 'password': password,
        'roll_number': '1', 'standard': '5', 'division': 'A',
    }


class BaseAPITestCase(APITestCase):
    def setUp(self):
        self.client = APIClient()

    def auth(self, access_token):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {access_token}')

    def unauth(self):
        self.client.credentials()

    def login_as(self, username, password):
        """Log in through /auth/login/ and send that token on every following request."""
        role = User.objects.get(username__iexact=username).role
        res = self.client.post('/auth/login/', {'username': username, 'password': password, 'role': role}, format='json')
        assert res.status_code == 200, res.data
        token = res.data['data']['access_token']
        self.auth(token)
        return token

    def assertNoPassword(self, data):
        """Fail if a password (plain or hashed) appears anywhere in a response."""
        if isinstance(data, dict):
            self.assertNotIn('password', data, f'password leaked in response: {data}')
            for value in data.values():
                self.assertNoPassword(value)
        elif isinstance(data, (list, tuple)):
            for item in data:
                self.assertNoPassword(item)


def make_student(school, username='stud1', password='Stud@12345', classroom=None, aadhar='111122223333', **extra):
    """A student profile with its login account (ORM, like the create API does)."""
    from accounts.utils import create_account
    from student_profile.models import StudentProfile

    user = create_account(role=User.Role.STUDENT, username=username, password=password, school=school,
                          first_name='Stu', last_name='Dent')
    return StudentProfile.objects.create(school=school, classroom=classroom, user=user, first_name='Stu',
                                         last_name='Dent', aadhar_card_number=aadhar, **extra)


def make_driver(school, username='drv1', password='Drive@12345'):
    from accounts.utils import create_account
    from bus.models import Driver

    user = create_account(role=User.Role.DRIVER, username=username, password=password, school=school,
                          first_name='Raju')
    return Driver.objects.create(school=school, name='Raju', phone='9000000000', license_number='L1', user=user)
