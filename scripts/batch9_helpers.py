"""Shared fixtures for the batch 9 tests (competitive exams, sports, historical results)."""
from datetime import date

from django.core.files.uploadedfile import SimpleUploadedFile

from marksheet.models import AcademicYear
from student_profile.models import StudentEnrollment, StudentProfile

from .helpers import BaseAPITestCase, make_admin, make_classroom, make_school, make_student, make_superadmin, make_teacher

Y = '2026-2027'
PDF = b'%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n'


def pdf_file(name='file.pdf'):
    return SimpleUploadedFile(name, PDF, content_type='application/pdf')


def make_year(school, label=Y, status='OPEN', current=False, dates=True):
    start = int(label[:4])
    return AcademicYear.objects.create(
        school=school, year_range=label, status=status, is_current=current,
        start_date=date(start, 6, 1) if dates else None, end_date=date(start + 1, 5, 31) if dates else None)


class Batch9Base(BaseAPITestCase):
    """
    School A: admin "adm", teachers "t1" (coordinator / coach / class teacher of 8A) and "t2",
    current year 2026-2027 with classrooms 8A, 8B, 9A and students s1, s2 (8A), s3 (8B), s4 (9A).
    School B: admin "adm2", student "x1".
    """

    def setUp(self):
        super().setUp()
        self.school, self.other_school = make_school(), make_school()
        self.admin = make_admin(self.school, username='adm', password='Admin@12345')
        self.other_admin = make_admin(self.other_school, username='adm2', password='Admin@12345')
        self.root = make_superadmin(username='root', password='Root@12345')
        self.t1 = make_teacher(self.school, username='t1', password='Teach@12345')
        self.t2 = make_teacher(self.school, username='t2', password='Teach@12345')
        self.year = make_year(self.school, current=True)
        self.other_year = make_year(self.other_school, current=True)
        self.c8a = make_classroom(self.school, '8', 'A', academic_year=Y)
        self.c8a.class_teacher = self.t1
        self.c8a.save()
        self.c8b = make_classroom(self.school, '8', 'B', academic_year=Y)
        self.c9a = make_classroom(self.school, '9', 'A', academic_year=Y)
        self.s1 = self.student('s1', 'Apte', '700000000001', self.c8a, gender='Male')
        self.s2 = self.student('s2', 'Zade', '700000000002', self.c8a, gender='Male')
        self.s3 = self.student('s3', 'Kale', '700000000003', self.c8b, gender='Female')
        self.s4 = self.student('s4', 'More', '700000000004', self.c9a, gender='Male')
        foreign_room = make_classroom(self.other_school, '8', 'A', academic_year=Y)
        self.x1 = self.student('x1', 'Out', '700000000009', foreign_room, school=self.other_school)

    def student(self, username, last_name, aadhar, room, school=None, gender='Male', roll=''):
        school = school or self.school
        s = make_student(school, username=username, classroom=room, aadhar=aadhar)
        StudentProfile.objects.filter(pk=s.pk).update(
            last_name=last_name, standard=room.standard, division=room.division, academic_year=room.academic_year,
            register_no=f'GR-{username}', gender=gender, date_of_birth=date(2013, 7, 1))
        s.refresh_from_db()
        StudentEnrollment.objects.create(school=school, student=s, academic_year=room.academic_year, classroom=room,
                                         standard=room.standard, division=room.division, roll_number=roll,
                                         status='ENROLLED')
        return s

    def as_admin(self):
        self.login_as('adm', 'Admin@12345')

    def post(self, url, body=None, user=None, fmt='json'):
        if user:
            self.login_as(*user)
        return self.client.post(url, body or {}, format=fmt)
