"""
Batch 9 - competitive examinations: masters, year-wise exams, eligibility, registration, fees,
hall tickets, marks, results, merit list, publication, corrections, certificates, history.
"""
from decimal import Decimal

from competitive_exam.models import (CompetitiveExam, CompetitiveExamMaster, CompetitiveExamPaper,
                                     CompetitiveExamRegistration, CompetitiveExamResult,
                                     CompetitiveExamResultRevision)
from marksheet.models import AcademicYear

from .batch9_helpers import Y, Batch9Base, make_year, pdf_file


class CompetitiveBase(Batch9Base):

    def setUp(self):
        super().setUp()
        self.master = CompetitiveExamMaster.objects.create(school=self.school, exam_name='NMMS', exam_code='NMMS',
                                                           exam_category='SCHOLARSHIP')
        self.exam = CompetitiveExam.objects.create(
            school=self.school, academic_year=self.year, exam_master=self.master, exam_title='NMMS 2026',
            exam_level='STATE', exam_date='2026-12-20', registration_start_date='2026-09-01',
            registration_end_date='2026-10-15', eligible_standards=['8'], status='REGISTRATION_OPEN',
            coordinator=self.t1, qualifying_marks=Decimal('60'))
        self.p1 = CompetitiveExamPaper.objects.create(school=self.school, competitive_exam=self.exam,
                                                      paper_name='MAT', total_marks=Decimal('90'), sequence=1)
        self.p2 = CompetitiveExamPaper.objects.create(school=self.school, competitive_exam=self.exam,
                                                      paper_name='SAT', total_marks=Decimal('90'), sequence=2)

    def register(self, student, user=('adm', 'Admin@12345')):
        return self.post('/competitive_exam/registration/create/',
                         {'competitive_exam_id': self.exam.id, 'student_id': student.id}, user)

    def approve_all(self):
        CompetitiveExamRegistration.objects.filter(competitive_exam=self.exam).update(registration_status='APPROVED')

    def marks(self, reg, p1, p2, user=('adm', 'Admin@12345')):
        return self.post('/competitive_exam/marks/entry/', {'competitive_exam_id': self.exam.id, 'entries': [
            {'registration_id': reg.id, 'paper_id': self.p1.id, 'marks_obtained': str(p1)},
            {'registration_id': reg.id, 'paper_id': self.p2.id, 'marks_obtained': str(p2)}]}, user)


class ExamSetupTests(CompetitiveBase):

    def test_master_create_and_duplicate_code(self):
        res = self.post('/competitive_exam/master/create/', {'exam_name': 'Maths Olympiad', 'exam_code': 'imo',
                                                             'exam_category': 'OLYMPIAD'}, ('adm', 'Admin@12345'))
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data['data']['exam_code'], 'IMO')
        res = self.client.post('/competitive_exam/master/create/', {'exam_name': 'Other', 'exam_code': 'IMO'},
                               format='json')
        self.assertEqual(res.status_code, 409)
        self.assertIn('exam_code', res.data['errors'])
        res = self.client.post('/competitive_exam/master/status/', {'id': self.master.id, 'is_active': False},
                               format='json')
        self.assertEqual(res.status_code, 200)
        self.assertTrue(CompetitiveExamMaster.objects.filter(pk=self.master.pk).exists())   # never deleted

    def test_exam_validation(self):
        self.as_admin()
        base = {'academic_year_id': self.year.id, 'exam_master_id': self.master.id, 'exam_title': 'NMMS B'}
        cases = [
            ({'eligible_standards': ['12']}, 'eligible_standards'),
            ({'registration_start_date': '2026-10-01', 'registration_end_date': '2026-09-01'},
             'registration_end_date'),
            ({'exam_date': '2026-11-01', 'registration_end_date': '2026-11-20'}, 'registration_end_date'),
            ({'exam_date': '2028-01-01'}, 'exam_date'),
            ({'total_marks': '100', 'qualifying_marks': '120'}, 'qualifying_marks'),
        ]
        for extra, field in cases:
            res = self.client.post('/competitive_exam/exam/create/', {**base, **extra}, format='json')
            self.assertEqual(res.status_code, 400, (extra, res.data))
            self.assertIn(field, res.data['errors'], (extra, res.data))
        res = self.client.post('/competitive_exam/exam/create/', {**base, 'eligible_standards': ['8', '9']},
                               format='json')
        self.assertEqual(res.status_code, 201, res.data)
        res = self.client.post('/competitive_exam/exam/create/', {**base}, format='json')
        self.assertEqual(res.status_code, 409)    # same master + title in the year

    def test_status_transitions(self):
        draft = CompetitiveExam.objects.create(school=self.school, academic_year=self.year, exam_master=self.master,
                                               exam_title='Draft one')
        self.as_admin()
        res = self.client.post('/competitive_exam/exam/status/', {'id': draft.id, 'status': 'COMPLETED'},
                               format='json')
        self.assertEqual(res.status_code, 409)
        res = self.client.post('/competitive_exam/exam/status/', {'id': draft.id, 'status': 'REGISTRATION_OPEN'},
                               format='json')
        self.assertEqual(res.status_code, 400)    # registration dates missing
        res = self.client.post('/competitive_exam/exam/status/', {'id': draft.id, 'status': 'CANCELLED'},
                               format='json')
        self.assertEqual(res.status_code, 200)

    def test_same_exam_in_two_years_and_history_kept(self):
        old_year = make_year(self.school, '2018-2019')
        old = CompetitiveExam.objects.create(school=self.school, academic_year=old_year, exam_master=self.master,
                                             exam_title='NMMS 2026', status='RESULT_PUBLISHED')
        res = self.post('/competitive_exam/exam/list/', {'academic_year_id': old_year.id}, ('adm', 'Admin@12345'))
        self.assertEqual([r['id'] for r in res.data['data']['results']], [old.id])

    def test_other_school_cannot_touch_the_exam(self):
        res = self.post('/competitive_exam/exam/retrieve/', {'id': self.exam.id}, ('adm2', 'Admin@12345'))
        self.assertEqual(res.status_code, 403)
        res = self.client.post('/competitive_exam/exam/list/', {}, format='json')
        self.assertEqual(res.data['data']['results'], [])

    def test_closed_year_is_read_only(self):
        AcademicYear.objects.filter(pk=self.year.pk).update(status='CLOSED', is_current=False)
        res = self.post('/competitive_exam/exam/update/', {'id': self.exam.id, 'exam_title': 'Renamed'},
                        ('adm', 'Admin@12345'))
        self.assertEqual(res.status_code, 409)


class RegistrationTests(CompetitiveBase):

    def test_eligibility_and_duplicates(self):
        res = self.register(self.s1)
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual((res.data['data']['registration_status'], res.data['data']['standard']), ('REGISTERED', '8'))
        self.assertEqual(self.register(self.s1).status_code, 409)
        res = self.register(self.s4)     # standard 9 is not eligible
        self.assertEqual(res.status_code, 400)
        self.assertIn('student_id', res.data['errors'])
        self.assertEqual(self.register(self.x1).status_code, 403)    # other school

    def test_teacher_registration_needs_approval_and_non_coordinator_is_refused(self):
        res = self.register(self.s1, ('t1', 'Teach@12345'))
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data['data']['registration_status'], 'PENDING')
        res = self.register(self.s2, ('t2', 'Teach@12345'))
        self.assertEqual(res.status_code, 403)

    def test_bulk_registration_is_all_or_nothing(self):
        body = {'competitive_exam_id': self.exam.id, 'student_ids': [self.s1.id, self.s4.id]}
        res = self.post('/competitive_exam/registration/bulk-create/', body, ('adm', 'Admin@12345'))
        self.assertEqual(res.status_code, 400)
        self.assertIn(str(self.s4.id), res.data['errors'])
        self.assertFalse(CompetitiveExamRegistration.objects.exists())
        res = self.client.post('/competitive_exam/registration/bulk-create/',
                               {'competitive_exam_id': self.exam.id, 'classroom_id': self.c8a.id}, format='json')
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(CompetitiveExamRegistration.objects.count(), 2)

    def test_fee_must_be_recorded_with_a_reference(self):
        CompetitiveExam.objects.filter(pk=self.exam.pk).update(exam_fee=Decimal('100'))
        reg_id = self.register(self.s1).data['data']['id']
        res = self.client.post('/competitive_exam/registration/approve/', {'id': reg_id, 'approve': True},
                               format='json')
        self.assertEqual(res.status_code, 409)     # fee pending
        res = self.client.post('/competitive_exam/registration/fee/', {'id': reg_id, 'payment_status': 'PAID',
                                                                      'amount': '100.00'}, format='json')
        self.assertEqual(res.status_code, 400)
        self.assertIn('payment_reference', res.data['errors'])
        res = self.client.post('/competitive_exam/registration/fee/', {
            'id': reg_id, 'payment_status': 'PAID', 'amount': '90.00', 'payment_reference': 'R-1',
            'payment_date': '2025-09-05'}, format='json')
        self.assertIn('amount', res.data['errors'])
        res = self.client.post('/competitive_exam/registration/fee/', {
            'id': reg_id, 'payment_status': 'PAID', 'amount': '100.00', 'payment_reference': 'R-1',
            'payment_date': '2025-09-05'}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        res = self.client.post('/competitive_exam/registration/approve/', {'id': reg_id, 'approve': True},
                               format='json')
        self.assertEqual(res.status_code, 200)
        self.login_as('t1', 'Teach@12345')
        res = self.client.post('/competitive_exam/registration/fee/', {'id': reg_id, 'payment_status': 'WAIVED',
                                                                      'remarks': 'x'}, format='json')
        self.assertEqual(res.status_code, 403)     # admins only

    def test_hall_ticket_access(self):
        reg_id = self.register(self.s1).data['data']['id']
        self.approve_all()
        res = self.client.post('/competitive_exam/hall-ticket/generate/', {'competitive_exam_id': self.exam.id},
                               format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.login_as('s1', 'Stud@12345')
        res = self.client.post('/competitive_exam/hall-ticket/retrieve/', {'id': reg_id}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['data']['seat_number'], '1')
        res = self.client.post('/competitive_exam/hall-ticket/download/', {'id': reg_id}, format='json')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res['Content-Type'], 'application/pdf')
        self.login_as('s2', 'Stud@12345')
        res = self.client.post('/competitive_exam/hall-ticket/download/', {'id': reg_id}, format='json')
        self.assertEqual(res.status_code, 403)


class ResultTests(CompetitiveBase):

    def setUp(self):
        super().setUp()
        self.r1 = CompetitiveExamRegistration.objects.get(pk=self.register(self.s1).data['data']['id'])
        self.r2 = CompetitiveExamRegistration.objects.get(pk=self.register(self.s2).data['data']['id'])
        self.r3 = CompetitiveExamRegistration.objects.get(pk=self.register(self.s3).data['data']['id'])
        self.approve_all()
        CompetitiveExam.objects.filter(pk=self.exam.pk).update(status='SCHEDULED')

    def test_marks_are_validated_and_only_the_coordinator_enters_them(self):
        res = self.marks(self.r1, 95, 10)
        self.assertEqual(res.status_code, 400)
        self.assertIn('0', res.data['errors'])
        self.assertEqual(self.marks(self.r1, 50, 40, ('t2', 'Teach@12345')).status_code, 403)
        self.assertEqual(self.marks(self.r1, 50, 40, ('t1', 'Teach@12345')).status_code, 200)

    def test_calculation_ranks_merit_and_publication(self):
        self.marks(self.r1, 50, 40)            # 90  -> rank 2 (MAT 50)
        self.marks(self.r2, 60, 30)            # 90  -> rank 1 (MAT 60 breaks the tie)
        self.marks(self.r3, 20, 20)            # 40  -> rank 3, below qualifying 60
        res = self.post('/competitive_exam/result/calculate/', {'competitive_exam_id': self.exam.id})
        self.assertEqual(res.status_code, 200, res.data)
        results = {r.registration_id: r for r in CompetitiveExamResult.objects.all()}
        self.assertEqual((results[self.r2.id].school_rank, results[self.r1.id].school_rank,
                          results[self.r3.id].school_rank), (1, 2, 3))
        self.assertEqual(results[self.r1.id].percentage, Decimal('50.00'))
        self.assertEqual((results[self.r1.id].qualification_status, results[self.r3.id].qualification_status),
                         ('QUALIFIED', 'NOT_QUALIFIED'))
        # students see nothing before publication
        self.login_as('s1', 'Stud@12345')
        self.assertEqual(self.client.post('/competitive_exam/result/list/', {}, format='json')
                         .data['data']['results'], [])
        self.as_admin()
        self.assertEqual(self.client.post('/competitive_exam/result/verify/', {'competitive_exam_id': self.exam.id},
                                          format='json').status_code, 200)
        res = self.client.post('/competitive_exam/result/publish/', {'competitive_exam_id': self.exam.id},
                               format='json')
        self.assertEqual(res.status_code, 409)    # exam not completed yet
        CompetitiveExam.objects.filter(pk=self.exam.pk).update(status='COMPLETED')
        res = self.client.post('/competitive_exam/result/publish/', {'competitive_exam_id': self.exam.id},
                               format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.exam.refresh_from_db()
        self.assertEqual(self.exam.status, 'RESULT_PUBLISHED')
        # published marks cannot be changed by marks entry
        self.assertEqual(self.marks(self.r1, 10, 10).status_code, 400)
        res = self.client.post('/competitive_exam/merit-list/', {'competitive_exam_id': self.exam.id}, format='json')
        self.assertEqual([r['registration_id'] for r in res.data['data']['results']],
                         [self.r2.id, self.r1.id, self.r3.id])
        self.login_as('s1', 'Stud@12345')
        res = self.client.post('/competitive_exam/result/list/', {}, format='json')
        self.assertEqual([r['student'] for r in res.data['data']['results']], [self.s1.id])
        res = self.client.post('/competitive_exam/student/history/', {'student_id': self.s1.id}, format='json')
        self.assertEqual(res.data['data']['examinations'][0]['result']['school_rank'], 2)

    def test_correction_keeps_the_previous_version(self):
        for reg, a, b in ((self.r1, 50, 40), (self.r2, 60, 30), (self.r3, 20, 20)):
            self.marks(reg, a, b)
        self.post('/competitive_exam/result/calculate/', {'competitive_exam_id': self.exam.id})
        CompetitiveExamResult.objects.update(result_status='PUBLISHED')
        result = CompetitiveExamResult.objects.get(registration=self.r3)
        res = self.client.post('/competitive_exam/result/correct/', {'id': result.id, 'reason': 'short'},
                               format='json')
        self.assertEqual(res.status_code, 400)
        res = self.client.post('/competitive_exam/result/correct/', {
            'id': result.id, 'reason': 'Re-evaluation letter 12/2026',
            'paper_marks': [{'paper_id': self.p1.id, 'marks_obtained': '85'}]}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        result.refresh_from_db()
        self.assertEqual((result.result_status, result.version, result.obtained_marks, result.school_rank),
                         ('CORRECTED', 2, Decimal('105.00'), 1))
        revision = CompetitiveExamResultRevision.objects.get(result=result)
        self.assertEqual(revision.previous_snapshot['obtained_marks'], '40.00')
        # the others' ranks moved and their old versions are kept too
        self.assertTrue(CompetitiveExamResultRevision.objects.filter(result__registration=self.r2).exists())
        self.login_as('t1', 'Teach@12345')
        self.assertEqual(self.client.post('/competitive_exam/result/correct/', {
            'id': result.id, 'reason': 'Teacher should not do this'}, format='json').status_code, 403)

    def test_external_ranks_need_a_reference(self):
        res = self.post('/competitive_exam/result/external/', {'registration_id': self.r1.id, 'district_rank': 4})
        self.assertEqual(res.status_code, 400)
        self.assertIn('external_result_reference', res.data['errors'])
        res = self.client.post('/competitive_exam/result/external/', {
            'registration_id': self.r1.id, 'district_rank': 4, 'qualification_status': 'QUALIFIED',
            'external_result_reference': 'District merit list 2027 page 3'}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual((res.data['data']['district_rank'], res.data['data']['source']), (4, 'EXTERNAL'))


class AchievementTests(CompetitiveBase):

    def test_certificate_upload_and_private_download(self):
        self.register(self.s1)
        self.as_admin()
        res = self.client.post('/competitive_exam/achievement/create/', {
            'academic_year_id': self.year.id, 'student_id': self.s1.id, 'competitive_exam_id': self.exam.id,
            'achievement_type': 'SCHOLARSHIP', 'award_name': 'NMMS scholarship', 'scholarship_amount': '12000',
            'achievement_date': '2027-03-01', 'certificate_number': 'NMMS-26-01',
            'certificate_file': pdf_file()}, format='multipart')
        self.assertEqual(res.status_code, 201, res.data)
        achievement_id = res.data['data']['id']
        self.assertTrue(res.data['data']['has_certificate'])
        res = self.client.post('/competitive_exam/achievement/create/', {
            'academic_year_id': self.year.id, 'student_id': self.s2.id, 'achievement_type': 'MERIT',
            'award_name': 'Merit', 'achievement_date': '2027-03-01', 'certificate_number': 'NMMS-26-01'},
            format='json')
        self.assertEqual(res.status_code, 409)    # certificate number reused
        bad = self.client.post('/competitive_exam/achievement/certificate-upload/', {
            'id': achievement_id, 'certificate_file': pdf_file('evil.exe')}, format='multipart')
        self.assertEqual(bad.status_code, 400)
        self.login_as('s1', 'Stud@12345')
        res = self.client.post('/competitive_exam/achievement/certificate-download/', {'id': achievement_id},
                               format='json')
        self.assertEqual(res.status_code, 200)
        self.login_as('s2', 'Stud@12345')
        res = self.client.post('/competitive_exam/achievement/certificate-download/', {'id': achievement_id},
                               format='json')
        self.assertEqual(res.status_code, 403)

    def test_dashboard_and_year_report(self):
        self.register(self.s1)
        res = self.post('/competitive_exam/dashboard/', {}, ('adm', 'Admin@12345'))
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['data']['registered_students'], 1)
        res = self.client.post('/competitive_exam/report/year/', {'academic_year_id': self.year.id}, format='json')
        self.assertIsNone(res.data['data']['examinations'][0]['qualified'])   # no result yet: null, not 0
        res = self.client.post('/competitive_exam/report/year/', {'academic_year_id': self.year.id, 'format': 'csv'},
                               format='json')
        self.assertEqual(res.status_code, 200)
        self.assertIn('NMMS', res.content.decode('utf-8-sig'))
        self.login_as('s1', 'Stud@12345')
        self.assertEqual(self.client.post('/competitive_exam/dashboard/', {}, format='json').status_code, 403)
        self.assertEqual(Y, self.year.year_range)
