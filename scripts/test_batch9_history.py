"""
Batch 9 - historical academic results: finalization from marks, publication, student visibility,
corrections, closed years, preservation after promotion, alumni, imports (validation, duplicates,
formula injection), marksheet documents, reports, comparison, exports, unified history, migrations.
"""
import importlib
from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile

from marksheet.history_models import (FinalAcademicResult, FinalAcademicResultRevision, GradingScheme,
                                      HistoricalImportJob)
from marksheet.models import AcademicYear, ExamMaster, ExamSubject, MarksEntry
from school_homework.models import SubjectMaster
from student_profile.models import StudentEnrollment

from .batch9_helpers import Batch9Base, make_year, pdf_file


def csv_file(text, name='import.csv'):
    return SimpleUploadedFile(name, text.encode('utf-8'), content_type='text/csv')


class HistoryBase(Batch9Base):

    def setUp(self):
        super().setUp()
        self.scheme = GradingScheme.objects.create(school=self.school, name='Default', passing_percentage=35,
                                                   rules=[{'min_percentage': 75, 'grade': 'A'},
                                                          {'min_percentage': 35, 'grade': 'C'},
                                                          {'min_percentage': 0, 'grade': 'F'}], is_default=True)
        self.maths = SubjectMaster.objects.create(school=self.school, name='Maths', code='M')
        self.science = SubjectMaster.objects.create(school=self.school, name='Science', code='S')
        self.exam = ExamMaster.objects.create(school=self.school, name='Annual Exam', year=self.year,
                                              start_date='2027-03-01', end_date='2027-03-10')
        self.es = ExamSubject.objects.create(school=self.school, exam=self.exam, classroom=self.c8a, name='Annual',
                                             total_marks=100)
        self.es.subjects.set([self.maths, self.science])

    def marks(self, student, maths, science):
        for subject, value in ((self.maths, maths), (self.science, science)):
            if value is not None:
                MarksEntry.objects.create(school=self.school, student=student, exam_subject=self.es, subject=subject,
                                          marks_obtained=value)

    def finalize(self, user=('adm', 'Admin@12345'), **extra):
        return self.post('/marksheet/history/result/finalize/', {
            'academic_year_id': self.year.id, 'examination_id': self.exam.id, 'classroom_id': self.c8a.id, **extra},
            user)

    def publish_all(self):
        self.as_admin()
        self.client.post('/marksheet/history/result/verify/', {'academic_year_id': self.year.id}, format='json')
        return self.client.post('/marksheet/history/result/publish/', {'academic_year_id': self.year.id},
                                format='json')


class FinalizationTests(HistoryBase):

    def test_grading_scheme_is_required(self):
        GradingScheme.objects.all().delete()
        self.marks(self.s1, 80, 70)
        res = self.finalize()
        self.assertEqual(res.status_code, 400)
        self.assertIn('grading_scheme_id', res.data['errors'])

    def test_results_from_marks_ranks_and_pending(self):
        self.marks(self.s1, 80, 70)          # 75 %  PASS, grade A
        self.marks(self.s2, 20, None)        # science missing -> PENDING (never invented)
        res = self.finalize()
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['data']['pending'], [self.s2.id])
        r1 = FinalAcademicResult.objects.get(student=self.s1)
        self.assertEqual((r1.percentage, r1.grade, r1.result_status, r1.rank, r1.standard_snapshot),
                         (Decimal('75.00'), 'A', 'PASS', 1, '8'))
        self.assertEqual(r1.subjects.count(), 2)
        res = self.client.post('/marksheet/history/result/verify/', {'academic_year_id': self.year.id},
                               format='json')
        self.assertEqual(res.data['data']['verified'], [r1.id])
        self.assertEqual(res.data['data']['refused'][0]['id'],
                         FinalAcademicResult.objects.get(student=self.s2).id)

    def test_fail_and_absent_subjects(self):
        self.marks(self.s1, 30, 90)
        self.finalize()
        r1 = FinalAcademicResult.objects.get(student=self.s1)
        self.assertEqual(r1.result_status, 'FAIL')
        res = self.client.post('/marksheet/history/result/subject-update/', {
            'id': r1.id, 'subjects': [{'subject_name': 'Maths', 'is_absent': True}]}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        r1.refresh_from_db()
        self.assertEqual(r1.result_status, 'FAIL')
        self.assertTrue(r1.subjects.get(subject_name_snapshot='Maths').is_absent)

    def test_teacher_finalizes_only_own_class(self):
        self.marks(self.s1, 80, 70)
        self.assertEqual(self.finalize(('t2', 'Teach@12345')).status_code, 403)
        self.assertEqual(self.finalize(('t1', 'Teach@12345')).status_code, 200)
        res = self.client.post('/marksheet/history/result/publish/', {'academic_year_id': self.year.id},
                               format='json')
        self.assertEqual(res.status_code, 403)

    def test_finalize_never_overwrites_published(self):
        self.marks(self.s1, 80, 70)
        self.finalize()
        self.publish_all()
        MarksEntry.objects.filter(student=self.s1, subject=self.maths).update(marks_obtained=10)
        res = self.finalize()
        self.assertEqual(res.data['data']['skipped_locked'], [FinalAcademicResult.objects.get(student=self.s1).id])
        self.assertEqual(FinalAcademicResult.objects.get(student=self.s1).percentage, Decimal('75.00'))


class PublicationTests(HistoryBase):

    def setUp(self):
        super().setUp()
        self.marks(self.s1, 80, 70)
        self.marks(self.s2, 60, 50)
        self.finalize()

    def test_students_see_only_their_own_published_results(self):
        self.login_as('s1', 'Stud@12345')
        self.assertEqual(self.client.post('/marksheet/history/result/list/', {}, format='json')
                         .data['data']['results'], [])
        self.publish_all()
        self.login_as('s1', 'Stud@12345')
        res = self.client.post('/marksheet/history/result/list/', {}, format='json')
        self.assertEqual([r['student'] for r in res.data['data']['results']], [self.s1.id])
        other = FinalAcademicResult.objects.get(student=self.s2)
        self.assertEqual(self.client.post('/marksheet/history/result/retrieve/', {'id': other.id},
                                          format='json').status_code, 403)
        res = self.client.post('/marksheet/history/student/complete-history/', {'student_id': self.s1.id},
                               format='json')
        self.assertEqual(res.status_code, 200, res.data)
        for key in ('academic_history', 'competitive_exam_history', 'sports_history', 'achievements',
                    'promotion_history', 'enrollment_history'):
            self.assertIn(key, res.data['data'])
        self.assertEqual(res.data['data']['academic_history'][0]['percentage'], Decimal('75.00'))

    def test_results_survive_promotion(self):
        self.publish_all()
        next_year = make_year(self.school, '2027-2028')
        from .helpers import make_classroom
        c9 = make_classroom(self.school, '9', 'A', academic_year='2027-2028')
        res = self.client.post('/student_prof/promotion/create/', {
            'student_id': self.s1.id, 'from_academic_year_id': self.year.id, 'to_academic_year_id': next_year.id,
            'to_classroom_id': c9.id, 'promotion_type': 'PROMOTE', 'decision_basis': 'AUTHORIZED_DECISION',
            'remarks': 'Annual result meeting'}, format='json')
        self.assertEqual(res.status_code, 201, res.data)
        self.s1.refresh_from_db()
        self.assertEqual(self.s1.standard, '9')
        result = FinalAcademicResult.objects.get(student=self.s1)
        self.assertEqual((result.standard_snapshot, result.division_snapshot, result.academic_year_id),
                         ('8', 'A', self.year.id))
        res = self.client.post('/marksheet/history/result/list/', {'academic_year_id': self.year.id,
                                                                   'standard': '8'}, format='json')
        self.assertIn(self.s1.id, [r['student'] for r in res.data['data']['results']])

    def test_correction_history_and_closed_year(self):
        self.publish_all()
        result = FinalAcademicResult.objects.get(student=self.s2)
        body = {'id': result.id, 'reason': 'Re-totalling approved 2027-05-02',
                'subjects': [{'subject_name': 'Maths', 'obtained_marks': '70'}]}
        res = self.client.post('/marksheet/history/result/correct/', body, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        result.refresh_from_db()
        self.assertEqual((result.publication_status, result.version, result.obtained_marks),
                         ('CORRECTED', 2, Decimal('120.00')))
        revision = FinalAcademicResultRevision.objects.get(final_result=result)
        self.assertEqual(revision.previous_snapshot['obtained_marks'], '110.00')
        self.assertIn('obtained_marks', revision.changed_fields)
        res = self.client.post('/marksheet/history/result/revisions/', {'id': result.id}, format='json')
        self.assertEqual(len(res.data['data']), 1)
        # closed year: admins are refused, the super admin corrects with the reason stored
        AcademicYear.objects.filter(pk=self.year.pk).update(status='CLOSED', is_current=False)
        body['subjects'] = [{'subject_name': 'Maths', 'obtained_marks': '72'}]
        self.assertEqual(self.client.post('/marksheet/history/result/correct/', body, format='json').status_code, 409)
        self.login_as('root', 'Root@12345')
        res = self.client.post('/marksheet/history/result/correct/', body, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(FinalAcademicResultRevision.objects.filter(final_result=result).count(), 2)

    def test_merit_list_statistics_and_reports(self):
        self.publish_all()
        res = self.client.post('/marksheet/history/result/merit-list/', {'academic_year_id': self.year.id},
                               format='json')
        self.assertEqual([r['student'] for r in res.data['data']['results']], [self.s1.id, self.s2.id])
        res = self.client.post('/marksheet/history/report/academic-performance/', {'academic_year_id': self.year.id},
                               format='json')
        school = res.data['data']['school']
        self.assertEqual((school['appeared'], school['passed'], school['pass_percentage']), (2, 2, Decimal('100.00')))
        empty = make_year(self.school, '2016-2017')
        res = self.client.post('/marksheet/history/report/academic-performance/', {'academic_year_id': empty.id},
                               format='json')
        self.assertEqual((res.data['data']['school']['data_available'], res.data['data']['school']['passed']),
                         (False, None))                                          # unavailable, not zero
        res = self.client.post('/marksheet/history/report/comparison/', {'last': 5}, format='json')
        years = {r['year_range']: r for r in res.data['data']['years']}
        self.assertTrue(years['2026-2027']['academic']['data_available'])
        self.assertFalse(years['2016-2017']['academic']['data_available'])

    def test_export_authorization(self):
        self.publish_all()
        res = self.client.post('/marksheet/history/report/export/', {'academic_year_id': self.year.id,
                                                                     'format': 'csv', 'include_subjects': True},
                               format='json')
        self.assertEqual(res.status_code, 200)
        content = res.content.decode('utf-8-sig')
        self.assertIn('Maths', content)
        self.login_as('t1', 'Teach@12345')
        self.assertEqual(self.client.post('/marksheet/history/report/export/', {
            'academic_year_id': self.year.id, 'format': 'csv'}, format='json').status_code, 403)
        self.login_as('adm2', 'Admin@12345')
        result = FinalAcademicResult.objects.get(student=self.s1)
        self.assertEqual(self.client.post('/marksheet/history/result/retrieve/', {'id': result.id},
                                          format='json').status_code, 403)


class AlumniAndDocumentTests(HistoryBase):

    def test_alumni_search_without_login(self):
        self.marks(self.s1, 80, 70)
        self.finalize()
        self.as_admin()
        self.client.post('/student_prof/promotion/create/', {
            'student_id': self.s1.id, 'from_academic_year_id': self.year.id, 'promotion_type': 'LEAVE',
            'remarks': 'Family moved to Pune'}, format='json')
        res = self.client.post('/marksheet/history/alumni/search/', {'gr_number': 'GR-s1'}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        row = res.data['data']['results'][0]
        self.assertEqual((row['student_id'], row['exit_type'], row['results_on_record']), (self.s1.id, 'LEAVE', 1))
        res = self.client.post('/marksheet/history/alumni/search/', {'name': 'Zade'}, format='json')
        self.assertEqual(res.data['data']['results'], [])                        # still studying: not an alumnus
        self.login_as('t1', 'Teach@12345')
        self.assertEqual(self.client.post('/marksheet/history/alumni/search/', {}, format='json').status_code, 403)

    def test_marksheet_documents_are_private_and_versioned(self):
        self.as_admin()
        url = '/marksheet/history/marksheet/upload/'
        body = {'academic_year_id': self.year.id, 'student_id': self.s1.id}
        res = self.client.post(url, {**body, 'file': pdf_file('old.pdf')}, format='multipart')
        self.assertEqual(res.status_code, 201, res.data)
        first = res.data['data']['id']
        res = self.client.post(url, {**body, 'file': pdf_file('new.pdf')}, format='multipart')
        self.assertEqual(res.data['data']['version'], 2)
        bad = SimpleUploadedFile('fake.pdf', b'MZ not a pdf', content_type='application/pdf')
        self.assertEqual(self.client.post(url, {**body, 'file': bad}, format='multipart').status_code, 400)
        self.login_as('s1', 'Stud@12345')
        res = self.client.post('/marksheet/history/marksheet/download/', {'id': first}, format='json')
        self.assertEqual(res.status_code, 200)
        self.login_as('s2', 'Stud@12345')
        self.assertEqual(self.client.post('/marksheet/history/marksheet/download/', {'id': first},
                                          format='json').status_code, 403)


class ImportTests(HistoryBase):
    HEADER = ('academic_year,student_id,gr_number,standard,division,roll_number,examination_name,result_type,'
              'subject_name,maximum_marks,obtained_marks,is_absent,grade,result_status,remarks\n')

    def setUp(self):
        super().setUp()
        self.old = make_year(self.school, '2016-2017')
        self.old_exam = ExamMaster.objects.create(school=self.school, name='Final 2017', year=self.old,
                                                  start_date='2017-03-01', end_date='2017-03-10')

    def upload(self, text, import_type='ACADEMIC_RESULTS', **extra):
        self.as_admin()
        return self.client.post('/marksheet/history/import/upload/', {
            'import_type': import_type, 'file': csv_file(text), **extra}, format='multipart')

    def test_template_download(self):
        self.as_admin()
        res = self.client.post('/marksheet/history/import/template/', {'import_type': 'ACADEMIC_RESULTS'},
                               format='json')
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.content.decode('utf-8-sig').startswith('academic_year,student_id'))

    def test_validation_preview_confirm_and_duplicate_file(self):
        text = self.HEADER + (
            f'2016-2017,,GR-s1,7,A,3,Final 2017,EXAM,Maths,100,81,,,,\n'
            f'2016-2017,,GR-s1,7,A,3,Final 2017,EXAM,Science,100,74,,,,\n'
            f'2016-2017,,GR-nobody,7,A,4,Final 2017,EXAM,Maths,100,50,,,,\n'          # unknown student
            f'2016-2017,{self.s2.id},,7,A,5,Final 2017,EXAM,Maths,100,=1+1,,,,\n'        # formula
            f'2010-2011,{self.s2.id},,7,A,5,Final 2017,EXAM,Maths,100,40,,,,\n'          # unknown year
            f'2016-2017,{self.s2.id},,7,A,5,Final 2017,EXAM,Science,100,,,,,\n')        # marks missing
        res = self.upload(text)
        self.assertEqual(res.status_code, 201, res.data)
        job_id = res.data['data']['id']
        self.assertEqual((res.data['data']['valid_rows'], res.data['data']['invalid_rows']), (2, 4))
        self.assertFalse(FinalAcademicResult.objects.exists())                  # nothing imported yet
        res = self.client.post('/marksheet/history/import/preview/', {'id': job_id}, format='json')
        self.assertEqual(res.data['data']['will_create'], 2)
        res = self.client.post('/marksheet/history/import/confirm/', {'id': job_id}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual((res.data['data']['status'], res.data['data']['imported_rows']), ('PARTIALLY_COMPLETED', 2))
        result = FinalAcademicResult.objects.get(student=self.s1, academic_year=self.old)
        self.assertEqual((result.source, result.publication_status, result.percentage, result.standard_snapshot),
                         ('IMPORTED', 'DRAFT', Decimal('77.50'), '7'))
        self.assertEqual(self.client.post('/marksheet/history/import/confirm/', {'id': job_id},
                                          format='json').status_code, 409)       # once only
        self.assertEqual(self.upload(text).status_code, 409)                     # same file again
        res = self.client.post('/marksheet/history/import/error-report/', {'id': job_id}, format='json')
        self.assertIn('GR-nobody', res.content.decode('utf-8-sig'))
        # a second file with the same result is skipped, never overwritten
        again = self.HEADER + '2016-2017,,GR-s1,7,A,3,Final 2017,EXAM,Maths,100,10,,,,\n'
        res = self.upload(again)
        self.assertEqual(res.data['data']['valid_rows'], 1)
        res = self.client.post('/marksheet/history/import/confirm/', {'id': res.data['data']['id']}, format='json')
        self.assertEqual(res.data['data']['imported_rows'], 0)
        self.assertEqual(FinalAcademicResult.objects.get(student=self.s1, academic_year=self.old).percentage,
                         Decimal('77.50'))

    def test_enrollment_history_import_and_closed_year(self):
        header = 'academic_year,student_id,gr_number,standard,division,roll_number,enrollment_status,enrollment_date,remarks\n'
        res = self.upload(header + '2016-2017,,GR-s1,7,A,3,PROMOTED,2016-06-15,\n', 'ENROLLMENT_HISTORY')
        self.assertEqual(res.status_code, 201, res.data)
        self.client.post('/marksheet/history/import/confirm/', {'id': res.data['data']['id']}, format='json')
        self.assertEqual(StudentEnrollment.objects.get(student=self.s1, academic_year='2016-2017').status, 'PROMOTED')
        AcademicYear.objects.filter(pk=self.old.pk).update(status='CLOSED')
        res = self.upload(header + '2016-2017,,GR-s2,7,B,4,PROMOTED,,\n', 'ENROLLMENT_HISTORY',
                          academic_year_id=self.old.id)
        self.assertEqual(res.status_code, 409)                                   # closed year
        res = self.upload(header + '2016-2017,,GR-s2,7,B,4,PROMOTED,,\n', 'ENROLLMENT_HISTORY',
                          academic_year_id=self.old.id, allow_closed_year=True, override_reason='Old register scan')
        self.assertEqual(res.status_code, 403)                                   # only a super admin
        self.assertTrue(HistoricalImportJob.objects.exists())

    def test_migrations_are_importable(self):
        for module in ('competitive_exam.migrations.0001_initial', 'sports_management.migrations.0001_initial',
                       'marksheet.migrations.0007_batch9_historical_results'):
            migration = importlib.import_module(module).Migration
            self.assertTrue(migration.operations, module)
        dashboard = self.client.post('/marksheet/history/dashboard/', {}, format='json')
        self.assertEqual(dashboard.status_code, 401)
