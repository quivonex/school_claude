"""
Batch 9: competitive examination APIs (all POST, /competitive_exam/... and /api/v1/competitive_exam/...).
Business rules live in services.py; roles in accounts/access_policy.py.
"""
from django.db.models import Q
from rest_framework import status

from marksheet.services import (actor_of, get_owned, get_year, is_admin_role, own_teacher_id, resolve_school_id,
                                user_role, year_for_request)
from school_attendance.api import (ServiceAPIView, ServiceError, field_error, list_page, list_rows, request_params,
                                   success, validated)
from student_profile.enrollment_service import get_student

from . import services
from .models import (CompetitiveExamAchievement, CompetitiveExamMaster, CompetitiveExamPaper,
                     CompetitiveExamPaperResult, CompetitiveExamRegistration, CompetitiveExamResult)
from .serializers import (ExamAchievementCreateSerializer, ExamAchievementListSerializer, ExamAchievementOutputSerializer,
                          ExamAchievementUpdateSerializer, ExamActiveSerializer, AttendanceSerializer, EligibleSerializer,
                          ExamCreateSerializer, ExamIdSerializer, ExamListSerializer, ExamOutputSerializer,
                          ExamStatusSerializer, ExamUpdateSerializer, ExternalResultSerializer, FeeSerializer,
                          HallTicketGenerateSerializer, CexIdSerializer, MarksListSerializer, MarksSerializer,
                          MasterCreateSerializer, MasterListSerializer, MasterOutputSerializer,
                          MasterUpdateSerializer, PaperCreateSerializer, PaperOutputSerializer,
                          PaperUpdateSerializer, RegistrationBulkSerializer, RegistrationCancelSerializer,
                          RegistrationCreateSerializer, RegistrationDecisionSerializer, RegistrationListSerializer,
                          RegistrationOutputSerializer, ResultCorrectionSerializer, ExamResultListSerializer,
                          ExamResultOutputSerializer, ExamRevisionOutputSerializer, ExamStudentHistorySerializer,
                          ExamWithholdSerializer, ExamYearSerializer)


def _registration(request, pk, field='id'):
    return get_owned(request, CompetitiveExamRegistration, pk, field, 'Registration',
                     ('competitive_exam', 'competitive_exam__exam_master', 'academic_year'))


def _result(request, pk, field='id'):
    return get_owned(request, CompetitiveExamResult, pk, field, 'Result',
                     ('competitive_exam', 'competitive_exam__academic_year', 'registration'))


def _school(request, params):
    return resolve_school_id(request, params, required=False)


# ===================================================================================
# Exam master
# ===================================================================================
class MasterCreateView(ServiceAPIView):
    """POST competitive_exam/master/create/ {"exam_name": "NMMS", "exam_code": "NMMS", "exam_category": "SCHOLARSHIP"}"""
    serializer_class = MasterCreateSerializer

    def handle(self, request):
        data = validated(MasterCreateSerializer, request.data)
        school_id = resolve_school_id(request, data)
        master = services.save_master(school_id, data, actor_of(request))
        return success('Exam master created successfully.', MasterOutputSerializer(master).data,
                       status.HTTP_201_CREATED)


class MasterRetrieveView(ServiceAPIView):
    serializer_class = CexIdSerializer

    def handle(self, request):
        master = get_owned(request, CompetitiveExamMaster, request_params(request).get('id'), 'id', 'Exam master')
        return success('Exam master retrieved successfully.', MasterOutputSerializer(master).data)


class MasterListView(ServiceAPIView):
    """POST competitive_exam/master/list/ {"search": "olymp", "exam_category": "OLYMPIAD", "is_active": true}"""
    serializer_class = MasterListSerializer

    def handle(self, request):
        params = request_params(request)
        data = validated(MasterListSerializer, params)
        queryset = CompetitiveExamMaster.all_objects.all()
        school_id = _school(request, params)
        if school_id:
            queryset = queryset.filter(school_id=school_id)
        if data.get('exam_category'):
            queryset = queryset.filter(exam_category=data['exam_category'])
        if data.get('is_active') is not None:
            queryset = queryset.filter(is_active=data['is_active'])
        if data.get('search'):
            queryset = queryset.filter(Q(exam_name__icontains=data['search']) | Q(exam_code__icontains=data['search'])
                                       | Q(organizing_authority__icontains=data['search']))
        return list_page(queryset.order_by('exam_name', 'id'), params, MasterOutputSerializer,
                         'Exam masters retrieved successfully.')


class MasterUpdateView(ServiceAPIView):
    serializer_class = MasterUpdateSerializer

    def handle(self, request):
        data = validated(MasterUpdateSerializer, request.data)
        master = get_owned(request, CompetitiveExamMaster, data['id'], 'id', 'Exam master')
        master = services.save_master(master.school_id, data, actor_of(request), master)
        return success('Exam master updated successfully.', MasterOutputSerializer(master).data)


class MasterStatusView(ServiceAPIView):
    """POST competitive_exam/master/status/ {"id": 3, "is_active": false} -> activate / deactivate (never deleted)."""
    serializer_class = ExamActiveSerializer

    def handle(self, request):
        data = validated(ExamActiveSerializer, request.data)
        master = get_owned(request, CompetitiveExamMaster, data['id'], 'id', 'Exam master')
        master.is_active, master.updated_by = data['is_active'], actor_of(request)
        master.save(update_fields=['is_active', 'updated_by', 'updated_at'])
        return success('Exam master activated.' if master.is_active else 'Exam master deactivated.',
                       MasterOutputSerializer(master).data)


# ===================================================================================
# Year-wise exam
# ===================================================================================
class ExamCreateView(ServiceAPIView):
    """
    POST competitive_exam/exam/create/
        {"academic_year_id": 2, "exam_master_id": 1, "exam_title": "NMMS 2026", "exam_level": "STATE",
         "exam_date": "2026-12-20", "registration_start_date": "2026-09-01", "registration_end_date": "2026-10-15",
         "eligible_standards": ["8"], "exam_fee": "100.00", "qualifying_marks": "40"}
    """
    serializer_class = ExamCreateSerializer

    def handle(self, request):
        data = validated(ExamCreateSerializer, request.data)
        year = get_year(request, data['academic_year_id'])
        master = get_owned(request, CompetitiveExamMaster, data['exam_master_id'], 'exam_master_id', 'Exam master')
        exam = services.save_exam(request, year, master, data)
        return success('Competitive exam created successfully.', ExamOutputSerializer(exam).data,
                       status.HTTP_201_CREATED)


class ExamRetrieveView(ServiceAPIView):
    serializer_class = CexIdSerializer

    def handle(self, request):
        exam = services.get_exam(request, request_params(request).get('id'), 'id')
        papers = CompetitiveExamPaper.all_objects.filter(competitive_exam=exam).order_by('sequence', 'id')
        return success('Competitive exam retrieved successfully.', {
            **ExamOutputSerializer(exam).data, 'papers': PaperOutputSerializer(papers, many=True).data})


class ExamListView(ServiceAPIView):
    """POST competitive_exam/exam/list/ {"academic_year_id": 2, "status": "REGISTRATION_OPEN", "search": "NMMS"}"""
    serializer_class = ExamListSerializer

    def handle(self, request):
        params = request_params(request)
        data = validated(ExamListSerializer, params)
        queryset = services.exam_queryset(request, _school(request, params))
        if data.get('academic_year_id'):
            queryset = queryset.filter(academic_year=get_year(request, data['academic_year_id']))
        for key in ('exam_master_id', 'exam_level', 'status'):
            if data.get(key):
                queryset = queryset.filter(**{key: data[key]})
        if data.get('search'):
            queryset = queryset.filter(Q(exam_title__icontains=data['search'])
                                       | Q(exam_master__exam_name__icontains=data['search']))
        return list_page(queryset.order_by('-exam_date', '-id'), params, ExamOutputSerializer,
                         'Competitive exams retrieved successfully.')


class ExamUpdateView(ServiceAPIView):
    serializer_class = ExamUpdateSerializer

    def handle(self, request):
        data = validated(ExamUpdateSerializer, request.data)
        exam = services.get_exam(request, data['id'], 'id')
        exam = services.save_exam(request, exam.academic_year, exam.exam_master, data, exam)
        return success('Competitive exam updated successfully.', ExamOutputSerializer(exam).data)


class ExamStatusView(ServiceAPIView):
    """POST competitive_exam/exam/status/ {"id": 5, "status": "REGISTRATION_OPEN"} (allowed transitions only)."""
    serializer_class = ExamStatusSerializer

    def handle(self, request):
        data = validated(ExamStatusSerializer, request.data)
        exam = services.get_exam(request, data['id'], 'id')
        exam = services.change_status(exam, data['status'], actor_of(request))
        return success(f'Exam status changed to {exam.status}.', ExamOutputSerializer(exam).data)


# ===================================================================================
# Papers
# ===================================================================================
class PaperCreateView(ServiceAPIView):
    serializer_class = PaperCreateSerializer

    def handle(self, request):
        data = validated(PaperCreateSerializer, request.data)
        exam = services.get_exam(request, data['competitive_exam_id'])
        paper = services.save_paper(exam, data)
        return success('Paper created successfully.', PaperOutputSerializer(paper).data, status.HTTP_201_CREATED)


class PaperRetrieveView(ServiceAPIView):
    serializer_class = CexIdSerializer

    def handle(self, request):
        paper = get_owned(request, CompetitiveExamPaper, request_params(request).get('id'), 'id', 'Paper')
        return success('Paper retrieved successfully.', PaperOutputSerializer(paper).data)


class PaperListView(ServiceAPIView):
    serializer_class = ExamIdSerializer

    def handle(self, request):
        params = request_params(request)
        data = validated(ExamIdSerializer, params)
        exam = services.get_exam(request, data['competitive_exam_id'])
        return list_page(CompetitiveExamPaper.all_objects.filter(competitive_exam=exam).order_by('sequence', 'id'),
                         params, PaperOutputSerializer, 'Papers retrieved successfully.')


class PaperUpdateView(ServiceAPIView):
    serializer_class = PaperUpdateSerializer

    def handle(self, request):
        data = validated(PaperUpdateSerializer, request.data)
        paper = get_owned(request, CompetitiveExamPaper, data['id'], 'id', 'Paper', ('competitive_exam',))
        exam = services.get_exam(request, paper.competitive_exam_id)
        paper = services.save_paper(exam, data, paper)
        return success('Paper updated successfully.', PaperOutputSerializer(paper).data)


# ===================================================================================
# Registrations
# ===================================================================================
class EligibleStudentsView(ServiceAPIView):
    """POST competitive_exam/registration/eligible-students/ {"competitive_exam_id": 5, "classroom_id": 8?}"""
    serializer_class = EligibleSerializer

    def handle(self, request):
        params = request_params(request)
        data = validated(EligibleSerializer, params)
        exam = services.get_exam(request, data['competitive_exam_id'])
        services.require_manage(request, exam)
        rows = services.eligible_students(exam, data.get('classroom_id'), data.get('standard'), data.get('division'),
                                          (data.get('search') or '').strip())
        return list_rows(rows, params, 'Eligible students retrieved successfully.',
                         {'competitive_exam_id': exam.id, 'eligible_standards': exam.eligible_standards})


class RegistrationCreateView(ServiceAPIView):
    """POST competitive_exam/registration/create/ {"competitive_exam_id": 5, "student_id": 12}"""
    serializer_class = RegistrationCreateSerializer

    def handle(self, request):
        data = validated(RegistrationCreateSerializer, request.data)
        exam = services.get_exam(request, data['competitive_exam_id'])
        services.require_manage(request, exam)
        student = get_student(request, data['student_id'])
        registration = services.register(request, exam, student, data)
        return success('Student registered successfully.', RegistrationOutputSerializer(registration).data,
                       status.HTTP_201_CREATED)


class RegistrationBulkView(ServiceAPIView):
    """
    POST competitive_exam/registration/bulk-create/
        {"competitive_exam_id": 5, "student_ids": [12, 13]}  or  {"competitive_exam_id": 5, "classroom_id": 8}
    All or nothing; already registered students are reported, not duplicated.
    """
    serializer_class = RegistrationBulkSerializer

    def handle(self, request):
        data = validated(RegistrationBulkSerializer, request.data)
        exam = services.get_exam(request, data['competitive_exam_id'])
        services.require_manage(request, exam)
        ids = list(data.get('student_ids') or [])
        if data.get('classroom_id'):
            from school_classroom.services import get_classroom
            room = get_classroom(request, data['classroom_id'])
            ids += [r['student_id'] for r in services.eligible_students(exam, classroom_id=room.id)
                    if r['student_id'] not in ids]
        if not ids:
            raise field_error('classroom_id', 'No eligible student found.')
        created, already = services.bulk_register(request, exam, ids, data)
        return success(f'{len(created)} student(s) registered, {len(already)} already registered.', {
            'created': RegistrationOutputSerializer(created, many=True).data, 'already_registered': already},
            status.HTTP_201_CREATED if created else status.HTTP_200_OK)


class RegistrationListView(ServiceAPIView):
    serializer_class = RegistrationListSerializer

    def handle(self, request):
        params = request_params(request)
        data = validated(RegistrationListSerializer, params)
        queryset = CompetitiveExamRegistration.all_objects.select_related('competitive_exam')
        school_id = _school(request, params)
        if school_id:
            queryset = queryset.filter(school_id=school_id)
        if data.get('competitive_exam_id'):
            queryset = queryset.filter(competitive_exam=services.get_exam(request, data['competitive_exam_id']))
        if data.get('academic_year_id'):
            queryset = queryset.filter(academic_year=get_year(request, data['academic_year_id']))
        for key in ('student_id', 'registration_status', 'payment_status'):
            if data.get(key):
                queryset = queryset.filter(**{key: data[key]})
        if data.get('standard'):
            queryset = queryset.filter(standard_snapshot__iexact=data['standard'])
        if data.get('division'):
            queryset = queryset.filter(division_snapshot__iexact=data['division'])
        if data.get('search'):
            queryset = queryset.filter(Q(student_name_snapshot__icontains=data['search'])
                                       | Q(registration_number__icontains=data['search']))
        role = user_role(request)
        if role == 'STUDENT':
            queryset = queryset.filter(student_id=getattr(request.user.profile, 'pk', None))
        elif role == 'TEACHER':
            queryset = queryset.filter(competitive_exam__coordinator_id=own_teacher_id(request))
        return list_page(queryset.order_by('competitive_exam_id', 'registration_number'), params,
                         RegistrationOutputSerializer, 'Registrations retrieved successfully.')


class RegistrationRetrieveView(ServiceAPIView):
    serializer_class = CexIdSerializer

    def handle(self, request):
        registration = _registration(request, request_params(request).get('id'))
        if not services.can_view_registration(request, registration):
            raise ServiceError('You cannot view this registration.', status_code=status.HTTP_403_FORBIDDEN)
        return success('Registration retrieved successfully.', RegistrationOutputSerializer(registration).data)


class RegistrationApproveView(ServiceAPIView):
    """POST competitive_exam/registration/approve/ {"id": 9, "approve": true | false, "remarks": "..."}"""
    serializer_class = RegistrationDecisionSerializer

    def handle(self, request):
        data = validated(RegistrationDecisionSerializer, request.data)
        registration = services.decide(_registration(request, data['id']), data['approve'],
                                       (data.get('remarks') or '').strip(), actor_of(request))
        return success(f'Registration {registration.registration_status.lower()}.',
                       RegistrationOutputSerializer(registration).data)


class RegistrationCancelView(ServiceAPIView):
    serializer_class = RegistrationCancelSerializer

    def handle(self, request):
        data = validated(RegistrationCancelSerializer, request.data)
        registration = services.cancel(_registration(request, data['id']), data['remarks'].strip(),
                                       actor_of(request))
        return success('Registration cancelled.', RegistrationOutputSerializer(registration).data)


class RegistrationFeeView(ServiceAPIView):
    """
    POST competitive_exam/registration/fee/
        {"id": 9, "payment_status": "PAID", "amount": "100.00", "payment_reference": "RCPT-2026-117",
         "payment_date": "2026-09-05"}   or   {"id": 9, "payment_status": "WAIVED", "remarks": "RTE student"}
    Admin only: a fee is never marked paid without a recorded reference.
    """
    serializer_class = FeeSerializer

    def handle(self, request):
        data = validated(FeeSerializer, request.data)
        registration = services.record_fee(_registration(request, data['id']), data, actor_of(request))
        return success('Exam fee status recorded.', RegistrationOutputSerializer(registration).data)


class RegistrationAttendanceView(ServiceAPIView):
    serializer_class = AttendanceSerializer

    def handle(self, request):
        data = validated(AttendanceSerializer, request.data)
        registration = _registration(request, data['id'])
        services.require_manage(request, registration.competitive_exam)
        registration = services.set_attendance(registration, data['registration_status'])
        return success('Attendance recorded.', RegistrationOutputSerializer(registration).data)


# ===================================================================================
# Hall tickets
# ===================================================================================
class HallTicketGenerateView(ServiceAPIView):
    """POST competitive_exam/hall-ticket/generate/ {"competitive_exam_id": 5, "registration_ids": [9, 10]?}"""
    serializer_class = HallTicketGenerateSerializer

    def handle(self, request):
        data = validated(HallTicketGenerateSerializer, request.data)
        exam = services.get_exam(request, data['competitive_exam_id'])
        ids = services.generate_hall_tickets(exam, data.get('registration_ids'))
        return success(f'{len(ids)} hall ticket(s) generated.', {'registration_ids': ids})


def _ticket_registration(request, pk):
    registration = _registration(request, pk)
    if not services.can_view_registration(request, registration):
        raise ServiceError('You cannot view this hall ticket.', status_code=status.HTTP_403_FORBIDDEN)
    if not registration.hall_ticket_number and not registration.hall_ticket_file:
        raise ServiceError('The hall ticket is not generated yet.', status_code=status.HTTP_404_NOT_FOUND)
    if user_role(request) == 'STUDENT' and registration.registration_status not in ('APPROVED', 'APPEARED', 'ABSENT'):
        raise ServiceError('The registration is not approved.', status_code=status.HTTP_403_FORBIDDEN)
    return registration


class HallTicketRetrieveView(ServiceAPIView):
    serializer_class = CexIdSerializer

    def handle(self, request):
        registration = _ticket_registration(request, request_params(request).get('id'))
        return success('Hall ticket retrieved successfully.', services.hall_ticket_data(registration))


class HallTicketDownloadView(ServiceAPIView):
    """POST competitive_exam/hall-ticket/download/ {"id": 9} -> PDF (the uploaded external file if there is one)."""
    serializer_class = CexIdSerializer

    def handle(self, request):
        from school_attendance.exports import bytes_download, file_download
        registration = _ticket_registration(request, request_params(request).get('id'))
        if registration.hall_ticket_file:
            return file_download(registration.hall_ticket_file, f'hall_ticket_{registration.registration_number}'
                                 + registration.hall_ticket_file.name[registration.hall_ticket_file.name.rfind('.'):])
        return bytes_download(services.hall_ticket_pdf(registration),
                              f'hall_ticket_{registration.registration_number}.pdf', 'application/pdf')


class HallTicketUploadView(ServiceAPIView):
    """POST (multipart) competitive_exam/hall-ticket/upload/ id=9, file=<pdf|jpg|png> (external hall ticket)."""
    serializer_class = CexIdSerializer

    def handle(self, request):
        from marksheet.services import ensure_writable
        from school_attendance.exports import validate_upload
        data = validated(CexIdSerializer, request.data)
        registration = _registration(request, data['id'])
        ensure_writable(registration.academic_year, 'hall tickets')
        upload = request.FILES.get('file')
        validate_upload(upload)
        registration.hall_ticket_file = upload
        registration.hall_ticket_number = registration.hall_ticket_number or f'HT-{registration.registration_number}'
        registration.save()
        return success('Hall ticket uploaded.', RegistrationOutputSerializer(registration).data)


# ===================================================================================
# Marks and results
# ===================================================================================
class MarksEntryView(ServiceAPIView):
    """
    POST competitive_exam/marks/entry/  (also marks/bulk-entry/)
        {"competitive_exam_id": 5, "entries": [{"registration_id": 9, "paper_id": 2, "marks_obtained": "78.5"},
                                               {"registration_id": 10, "paper_id": 2, "is_absent": true}]}
    Admin or the exam coordinator. All or nothing.
    """
    serializer_class = MarksSerializer

    def handle(self, request):
        data = validated(MarksSerializer, request.data)
        exam = services.get_exam(request, data['competitive_exam_id'])
        rows = services.enter_marks(request, exam, data['entries'])
        return success(f'{len(rows)} mark(s) saved.', {'saved': len(rows)})


class MarksListView(ServiceAPIView):
    serializer_class = MarksListSerializer

    def handle(self, request):
        params = request_params(request)
        data = validated(MarksListSerializer, params)
        exam = services.get_exam(request, data['competitive_exam_id'])
        services.require_manage(request, exam)
        rows = CompetitiveExamPaperResult.all_objects.filter(registration__competitive_exam=exam) \
            .select_related('registration', 'paper')
        if data.get('paper_id'):
            rows = rows.filter(paper_id=data['paper_id'])
        out = [{'id': r.id, 'registration_id': r.registration_id, 'student': r.registration.student_id,
                'student_name': r.registration.student_name_snapshot, 'paper_id': r.paper_id,
                'paper_name': r.paper.paper_name, 'marks_obtained': r.marks_obtained, 'is_absent': r.is_absent}
               for r in rows.order_by('registration__registration_number', 'paper__sequence')]
        return list_rows(out, params, 'Marks retrieved successfully.')


class ResultPreviewView(ServiceAPIView):
    """POST competitive_exam/result/preview/ {"competitive_exam_id": 5} -> calculated results, nothing saved."""
    serializer_class = ExamIdSerializer

    def handle(self, request):
        data = validated(ExamIdSerializer, request.data)
        exam = services.get_exam(request, data['competitive_exam_id'])
        preview, incomplete, skipped = services.calculate_results(request, exam, dry_run=True)
        return success('Result preview (nothing was saved).', {
            'competitive_exam_id': exam.id, 'results': preview, 'incomplete': incomplete,
            'locked_results': skipped, 'rank_rule': 'Total marks, then paper-wise marks in paper order; '
                                                    'still equal = same rank.'})


class ResultCalculateView(ServiceAPIView):
    """POST competitive_exam/result/calculate/ -> saves DRAFT results (verified / published ones are kept)."""
    serializer_class = ExamIdSerializer

    def handle(self, request):
        data = validated(ExamIdSerializer, request.data)
        exam = services.get_exam(request, data['competitive_exam_id'])
        preview, incomplete, skipped = services.calculate_results(request, exam)
        return success(f'{len(preview) - len(skipped)} result(s) calculated.', {
            'competitive_exam_id': exam.id, 'results': preview, 'incomplete': incomplete, 'locked_results': skipped})


class ResultVerifyView(ServiceAPIView):
    serializer_class = ExamIdSerializer

    def handle(self, request):
        data = validated(ExamIdSerializer, request.data)
        exam = services.get_exam(request, data['competitive_exam_id'])
        ids = services.verify_results(exam, actor_of(request))
        return success(f'{len(ids)} result(s) verified.', {'result_ids': ids})


class ResultPublishView(ServiceAPIView):
    serializer_class = ExamIdSerializer

    def handle(self, request):
        data = validated(ExamIdSerializer, request.data)
        exam = services.get_exam(request, data['competitive_exam_id'])
        ids = services.publish_results(exam, actor_of(request))
        return success(f'{len(ids)} result(s) published.', {'result_ids': ids})


class ResultCorrectView(ServiceAPIView):
    """
    POST competitive_exam/result/correct/
        {"id": 31, "reason": "Re-evaluation letter 12/2026", "paper_marks": [{"paper_id": 2, "marks_obtained": "81"}]}
    Admin only; the previous version is kept in result/revisions/.
    """
    serializer_class = ResultCorrectionSerializer

    def handle(self, request):
        data = validated(ResultCorrectionSerializer, request.data)
        result = services.correct_result(request, _result(request, data['id']), data)
        return success('Result corrected.', ExamResultOutputSerializer(result).data)


class ResultWithholdView(ServiceAPIView):
    serializer_class = ExamWithholdSerializer

    def handle(self, request):
        data = validated(ExamWithholdSerializer, request.data)
        result = services.withhold(request, _result(request, data['id']), data['reason'])
        return success('Result withheld.', ExamResultOutputSerializer(result).data)


class ResultExternalView(ServiceAPIView):
    """
    POST competitive_exam/result/external/
        {"registration_id": 9, "external_result_reference": "MSCE merit list 2027 p.14", "district_rank": 12,
         "qualification_status": "QUALIFIED"}
    The only way to record taluka / district / state / national ranks.
    """
    serializer_class = ExternalResultSerializer

    def handle(self, request):
        data = validated(ExternalResultSerializer, request.data)
        result = services.set_external(request, _registration(request, data['registration_id'], 'registration_id'),
                                       data)
        return success('External result recorded.', ExamResultOutputSerializer(result).data)


class ResultDocumentUploadView(ServiceAPIView):
    """POST (multipart) competitive_exam/result/document-upload/ id=31, file=<pdf|jpg|png>."""
    serializer_class = CexIdSerializer

    def handle(self, request):
        from marksheet.services import ensure_writable
        from school_attendance.exports import validate_upload
        data = validated(CexIdSerializer, request.data)
        result = _result(request, data['id'])
        services.require_admin(request)
        ensure_writable(result.academic_year, 'results')
        upload = request.FILES.get('file')
        validate_upload(upload)
        result.result_document = upload
        result.save(update_fields=['result_document', 'updated_at'])
        return success('Result document uploaded.', ExamResultOutputSerializer(result).data)


class ResultDocumentDownloadView(ServiceAPIView):
    serializer_class = CexIdSerializer

    def handle(self, request):
        from school_attendance.exports import file_download
        result = _result(request, request_params(request).get('id'))
        if not services.visible_results(request, CompetitiveExamResult.all_objects.filter(pk=result.pk)).exists():
            raise ServiceError('You cannot view this result.', status_code=status.HTTP_403_FORBIDDEN)
        if not result.result_document:
            raise ServiceError('No result document uploaded.', status_code=status.HTTP_404_NOT_FOUND)
        return file_download(result.result_document)


class ResultListView(ServiceAPIView):
    serializer_class = ExamResultListSerializer

    def handle(self, request):
        params = request_params(request)
        data = validated(ExamResultListSerializer, params)
        queryset = CompetitiveExamResult.all_objects.select_related('registration')
        school_id = _school(request, params)
        if school_id:
            queryset = queryset.filter(school_id=school_id)
        if data.get('competitive_exam_id'):
            queryset = queryset.filter(competitive_exam=services.get_exam(request, data['competitive_exam_id']))
        if data.get('academic_year_id'):
            queryset = queryset.filter(academic_year=get_year(request, data['academic_year_id']))
        for key in ('student_id', 'result_status', 'qualification_status'):
            if data.get(key):
                queryset = queryset.filter(**{key: data[key]})
        if data.get('search'):
            queryset = queryset.filter(registration__student_name_snapshot__icontains=data['search'])
        queryset = services.visible_results(request, queryset)
        return list_page(queryset.order_by('competitive_exam_id', 'school_rank', 'id'), params,
                         ExamResultOutputSerializer, 'Results retrieved successfully.')


class ResultRetrieveView(ServiceAPIView):
    serializer_class = CexIdSerializer

    def handle(self, request):
        result = _result(request, request_params(request).get('id'))
        if not services.visible_results(request, CompetitiveExamResult.all_objects.filter(pk=result.pk)).exists():
            raise ServiceError('You cannot view this result.', status_code=status.HTTP_403_FORBIDDEN)
        papers = CompetitiveExamPaperResult.all_objects.filter(registration=result.registration).select_related('paper')
        return success('Result retrieved successfully.', {
            **ExamResultOutputSerializer(result).data,
            'papers': [{'paper_id': p.paper_id, 'paper_name': p.paper.paper_name, 'total_marks': p.paper.total_marks,
                        'marks_obtained': p.marks_obtained, 'is_absent': p.is_absent} for p in papers]})


class ResultRevisionsView(ServiceAPIView):
    serializer_class = CexIdSerializer

    def handle(self, request):
        result = _result(request, request_params(request).get('id'))
        services.require_admin(request)
        return success('Correction history retrieved successfully.',
                       ExamRevisionOutputSerializer(result.revisions.order_by('-created_at', '-id'), many=True).data)


class MeritListView(ServiceAPIView):
    """POST competitive_exam/merit-list/ {"competitive_exam_id": 5, "include_unpublished": false}"""
    serializer_class = ExamIdSerializer

    def handle(self, request):
        params = request_params(request)
        data = validated(ExamIdSerializer, params)
        exam = services.get_exam(request, data['competitive_exam_id'])
        published_only = not (is_admin_role(request) and str(params.get('include_unpublished')).lower() == 'true')
        return list_page(services.merit_list(exam, published_only), params, ExamResultOutputSerializer,
                         'Merit list retrieved successfully.',
                         {'competitive_exam_id': exam.id, 'published_only': published_only,
                          'rank_rule': 'Total marks, then paper-wise marks in paper order; still equal = same rank.'})


# ===================================================================================
# Achievements and certificates
# ===================================================================================
class AchievementCreateView(ServiceAPIView):
    """POST (JSON or multipart with certificate_file) competitive_exam/achievement/create/"""
    serializer_class = ExamAchievementCreateSerializer

    def handle(self, request):
        data = validated(ExamAchievementCreateSerializer, request.data)
        year = get_year(request, data['academic_year_id'])
        student = get_student(request, data['student_id'])
        achievement = services.save_achievement(request, year, student, data,
                                                certificate=request.FILES.get('certificate_file'))
        return success('Achievement recorded.', ExamAchievementOutputSerializer(achievement).data, status.HTTP_201_CREATED)


class AchievementUpdateView(ServiceAPIView):
    serializer_class = ExamAchievementUpdateSerializer

    def handle(self, request):
        data = validated(ExamAchievementUpdateSerializer, request.data)
        achievement = get_owned(request, CompetitiveExamAchievement, data['id'], 'id', 'Achievement',
                                ('academic_year', 'student'))
        achievement = services.save_achievement(request, achievement.academic_year, achievement.student, data,
                                                achievement, certificate=request.FILES.get('certificate_file'))
        return success('Achievement updated.', ExamAchievementOutputSerializer(achievement).data)


class AchievementListView(ServiceAPIView):
    serializer_class = ExamAchievementListSerializer

    def handle(self, request):
        params = request_params(request)
        data = validated(ExamAchievementListSerializer, params)
        queryset = CompetitiveExamAchievement.all_objects.filter(is_active=True)
        school_id = _school(request, params)
        if school_id:
            queryset = queryset.filter(school_id=school_id)
        if data.get('academic_year_id'):
            queryset = queryset.filter(academic_year=get_year(request, data['academic_year_id']))
        for key in ('student_id', 'competitive_exam_id', 'achievement_type'):
            if data.get(key):
                queryset = queryset.filter(**{key: data[key]})
        if data.get('search'):
            queryset = queryset.filter(Q(award_name__icontains=data['search'])
                                       | Q(certificate_number__iexact=data['search']))
        if user_role(request) == 'STUDENT':
            queryset = queryset.filter(student_id=getattr(request.user.profile, 'pk', None))
        return list_page(queryset.order_by('-achievement_date', '-id'), params, ExamAchievementOutputSerializer,
                         'Achievements retrieved successfully.')


class CertificateUploadView(ServiceAPIView):
    """POST (multipart) competitive_exam/achievement/certificate-upload/ id=4, certificate_file=<pdf|jpg|png>"""
    serializer_class = CexIdSerializer

    def handle(self, request):
        data = validated(CexIdSerializer, request.data)
        achievement = get_owned(request, CompetitiveExamAchievement, data['id'], 'id', 'Achievement',
                                ('academic_year', 'student'))
        if request.FILES.get('certificate_file') is None:
            raise field_error('certificate_file', 'A file is required.')
        achievement = services.save_achievement(request, achievement.academic_year, achievement.student, {},
                                                achievement, certificate=request.FILES['certificate_file'])
        return success('Certificate uploaded.', ExamAchievementOutputSerializer(achievement).data)


class CertificateDownloadView(ServiceAPIView):
    serializer_class = CexIdSerializer

    def handle(self, request):
        from school_attendance.exports import file_download
        achievement = get_owned(request, CompetitiveExamAchievement, request_params(request).get('id'), 'id',
                                'Achievement')
        if user_role(request) == 'STUDENT' and getattr(request.user.profile, 'pk', None) != achievement.student_id:
            raise ServiceError('You can only download your own certificates.', status_code=status.HTTP_403_FORBIDDEN)
        if not achievement.certificate_file:
            raise ServiceError('No certificate uploaded.', status_code=status.HTTP_404_NOT_FOUND)
        return file_download(achievement.certificate_file)


# ===================================================================================
# History, reports, dashboard
# ===================================================================================
class StudentExamHistoryView(ServiceAPIView):
    """POST competitive_exam/student/history/ {"student_id": 12, "academic_year_id": 2?}"""
    serializer_class = ExamStudentHistorySerializer

    def handle(self, request):
        data = validated(ExamStudentHistorySerializer, request.data)
        student = get_student(request, data['student_id'])
        year = get_year(request, data['academic_year_id']) if data.get('academic_year_id') else None
        exams, achievements = services.student_history(request, student, year)
        return success('Competitive exam history retrieved successfully.',
                       {'student': student.pk, 'examinations': exams, 'achievements': achievements})


class YearReportView(ServiceAPIView):
    """POST competitive_exam/report/year/ {"academic_year_id": 2, "format": "xlsx"?} (JSON, csv, xlsx or pdf)."""
    serializer_class = ExamYearSerializer

    def handle(self, request):
        params = request_params(request)
        year = year_for_request(request, params, required=True)
        rows, scholarships = services.year_report(year.school_id, year)
        if params.get('format'):
            from school_attendance.exports import export_response
            columns = [('exam_name', 'Exam'), ('exam_title', 'Title'), ('exam_level', 'Level'),
                       ('exam_date', 'Date'), ('status', 'Status'), ('registered', 'Registered'),
                       ('appeared', 'Appeared'), ('absent', 'Absent'), ('qualified', 'Qualified'),
                       ('published_results', 'Published results')]
            return export_response(columns, rows, params['format'], f'competitive_exams_{year.year_range}',
                                   f'Competitive examinations {year.year_range}')
        return success('Competitive examination report.', {
            'academic_year_id': year.id, 'year_range': year.year_range, 'examinations': rows,
            'scholarships': scholarships,
            'note': 'null = no result recorded yet (different from 0).'})


class DashboardView(ServiceAPIView):
    serializer_class = ExamYearSerializer

    def handle(self, request):
        params = request_params(request)
        year = year_for_request(request, params)
        school_id = year.school_id if year else resolve_school_id(request, params, required=False)
        if school_id is None:
            raise field_error('school_id', 'school_id is required for a super admin.')
        return success('Competitive examination dashboard.', services.dashboard(school_id, year))
