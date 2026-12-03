"""
Batch 9: historical academic results, alumni, unified student history, historical import,
marksheet documents, reports and the historical dashboard
(all POST, /marksheet/history/... and /api/v1/marksheet/history/...).
"""
from rest_framework import status

from school_attendance.api import (ServiceAPIView, ServiceError, field_error, list_page, list_rows, request_params,
                                   success, validated)
from student_profile.enrollment_service import get_student

from . import history_services as hs
from . import import_services as imports
from . import report_services as reports
from .history_models import (FinalAcademicResult, GradingScheme, HistoricalImportJob, HistoricalMarksheetDocument)
from .history_serializers import (AlumniSearchSerializer, ComparisonSerializer, CorrectionSerializer,
                                  DocumentListSerializer, DocumentOutputSerializer, DocumentUploadSerializer,
                                  ExportSerializer, FinalizeAnnualSerializer, FinalizeSerializer,
                                  GradingSchemeOutputSerializer, GradingSchemeSerializer,
                                  GradingSchemeUpdateSerializer, HistoryIdSerializer, ImportConfirmSerializer,
                                  ImportJobOutputSerializer, ImportListSerializer, ImportTemplateSerializer,
                                  ImportUploadSerializer, MeritSerializer, ReportSerializer, ResultDetailSerializer,
                                  HistoryResultListSerializer, HistoryResultOutputSerializer, HistoryRevisionOutputSerializer,
                                  SelectionSerializer, StudentSerializer, SubjectListSerializer,
                                  SubjectUpdateSerializer, HistoryWithholdSerializer)
from .models import ExamMaster
from .services import (actor_of, get_owned, get_year, is_admin_role, resolve_school_id, user_role)


def _school(request, params, required=False):
    return resolve_school_id(request, params, required=required)


def _result(request, pk, field='id'):
    return get_owned(request, FinalAcademicResult, pk, field, 'Result', ('academic_year', 'examination',
                                                                         'grading_scheme'))


def _visible(request, result):
    if not hs.results_queryset(request, {}, None).filter(pk=result.pk).exists():
        raise ServiceError('You cannot view this result.', status_code=status.HTTP_403_FORBIDDEN)


def _classroom(request, pk):
    from school_classroom.services import get_classroom
    return get_classroom(request, pk) if pk else None


# ===================================================================================
# Grading schemes
# ===================================================================================
class GradingCreateView(ServiceAPIView):
    """POST marksheet/history/grading/create/ {"name": "Board 2026", "passing_percentage": "35",
    "rules": [{"min_percentage": 75, "grade": "A+"}, {"min_percentage": 60, "grade": "A"}], "is_default": true}"""
    serializer_class = GradingSchemeSerializer

    def handle(self, request):
        data = validated(GradingSchemeSerializer, request.data)
        scheme = hs.save_scheme(_school(request, data, True), data, actor_of(request))
        return success('Grading scheme created.', GradingSchemeOutputSerializer(scheme).data, status.HTTP_201_CREATED)


class GradingUpdateView(ServiceAPIView):
    serializer_class = GradingSchemeUpdateSerializer

    def handle(self, request):
        data = validated(GradingSchemeUpdateSerializer, request.data)
        scheme = get_owned(request, GradingScheme, data['id'], 'id', 'Grading scheme')
        scheme = hs.save_scheme(scheme.school_id, data, actor_of(request), scheme)
        return success('Grading scheme updated.', GradingSchemeOutputSerializer(scheme).data)


class GradingListView(ServiceAPIView):
    def handle(self, request):
        params = request_params(request)
        queryset = GradingScheme.all_objects.all()
        school_id = _school(request, params)
        if school_id:
            queryset = queryset.filter(school_id=school_id)
        return list_page(queryset.order_by('-is_default', 'name'), params, GradingSchemeOutputSerializer,
                         'Grading schemes retrieved successfully.')


# ===================================================================================
# Finalization, publication, corrections
# ===================================================================================
def _finalize_inputs(request, data):
    year = get_year(request, data['academic_year_id'])
    exam = get_owned(request, ExamMaster, data['examination_id'], 'examination_id', 'Examination')
    scheme = hs.scheme_for(year.school_id, data.get('grading_scheme_id'))
    return year, exam, _classroom(request, data.get('classroom_id')), scheme


class FinalizePreviewView(ServiceAPIView):
    """POST marksheet/history/result/preview/ (same body as result/finalize/) -> calculated rows, nothing saved."""
    serializer_class = FinalizeSerializer

    def handle(self, request):
        data = validated(FinalizeSerializer, request.data)
        year, exam, room, scheme = _finalize_inputs(request, data)
        report = hs.finalize(request, year, exam, room, data.get('result_type', 'EXAM'), scheme, dry_run=True)
        return success('Result preview (nothing was saved).', report)


class FinalizeView(ServiceAPIView):
    """
    POST marksheet/history/result/finalize/
        {"academic_year_id": 2, "examination_id": 7, "classroom_id": 8?, "result_type": "EXAM", "grading_scheme_id": 1?}
    Calculates DRAFT results from the marks already entered (MarksEntry). Admin, or the class teacher for
    their own class. Verified / published results are never recalculated.
    """
    serializer_class = FinalizeSerializer

    def handle(self, request):
        data = validated(FinalizeSerializer, request.data)
        year, exam, room, scheme = _finalize_inputs(request, data)
        report = hs.finalize(request, year, exam, room, data.get('result_type', 'EXAM'), scheme)
        report.pop('rows', None)
        return success(f"{report['created']} result(s) created, {report['updated']} updated.", report)


class FinalizeAnnualView(ServiceAPIView):
    """POST marksheet/history/result/finalize-annual/ {"academic_year_id": 2, "exam_ids": [7, 9]}"""
    serializer_class = FinalizeAnnualSerializer

    def handle(self, request):
        data = validated(FinalizeAnnualSerializer, request.data)
        year = get_year(request, data['academic_year_id'])
        scheme = hs.scheme_for(year.school_id, data.get('grading_scheme_id'))
        report = hs.finalize_annual(request, year, data['exam_ids'], _classroom(request, data.get('classroom_id')),
                                    scheme)
        return success(f"{report['created']} annual result(s) created, {report['updated']} updated.", report)


class SubjectUpdateView(ServiceAPIView):
    """POST marksheet/history/result/subject-update/ {"id": 41, "subjects": [{"subject_name": "Maths", "is_absent": true}]}"""
    serializer_class = SubjectUpdateSerializer

    def handle(self, request):
        data = validated(SubjectUpdateSerializer, request.data)
        result = _result(request, data['id'])
        if not is_admin_role(request):
            _visible(request, result)   # teacher: own class only
        result = hs.update_draft_subjects(request, result, data['subjects'])
        return success('Result updated.', ResultDetailSerializer(result).data)


def _selection(request, data):
    queryset = FinalAcademicResult.all_objects.all()
    if data.get('result_ids'):
        queryset = queryset.filter(pk__in=data['result_ids'])
    if data.get('academic_year_id'):
        queryset = queryset.filter(academic_year=get_year(request, data['academic_year_id']))
    for key in ('examination_id', 'classroom_id', 'result_type', 'import_job_id'):
        if data.get(key):
            queryset = queryset.filter(**{key: data[key]})
    school_id = _school(request, data)
    if school_id:
        queryset = queryset.filter(school_id=school_id)
    if data.get('result_ids'):
        for result in FinalAcademicResult.all_objects.filter(pk__in=data['result_ids']).only('school_id'):
            from .services import check_school_access
            check_school_access(request, result.school_id, 'result')
    return queryset


class VerifyView(ServiceAPIView):
    serializer_class = SelectionSerializer

    def handle(self, request):
        data = validated(SelectionSerializer, request.data)
        moved, refused = hs.verify(_selection(request, data), actor_of(request))
        return success(f'{len(moved)} result(s) verified.', {'verified': moved, 'refused': refused})


class PublishView(ServiceAPIView):
    serializer_class = SelectionSerializer

    def handle(self, request):
        data = validated(SelectionSerializer, request.data)
        moved = hs.publish(_selection(request, data), actor_of(request))
        return success(f'{len(moved)} result(s) published.', {'published': moved})


class WithholdView(ServiceAPIView):
    serializer_class = HistoryWithholdSerializer

    def handle(self, request):
        data = validated(HistoryWithholdSerializer, request.data)
        result = hs.withhold(request, _result(request, data['id']), data['reason'])
        return success('Result withheld.', HistoryResultOutputSerializer(result).data)


class CorrectView(ServiceAPIView):
    """
    POST marksheet/history/result/correct/
        {"id": 41, "reason": "Re-totalling approved on 2027-05-02", "subjects": [{"subject_name": "Maths", "obtained_marks": "68"}]}
    Admin only; the previous version is kept (result/revisions/).
    """
    serializer_class = CorrectionSerializer

    def handle(self, request):
        data = validated(CorrectionSerializer, request.data)
        result = hs.correct(request, _result(request, data['id']), data)
        return success('Result corrected.', ResultDetailSerializer(result).data)


class RevisionsView(ServiceAPIView):
    serializer_class = HistoryIdSerializer

    def handle(self, request):
        result = _result(request, request_params(request).get('id'))
        if user_role(request) == 'STUDENT':
            raise ServiceError('Correction history is for school staff.', status_code=status.HTTP_403_FORBIDDEN)
        _visible(request, result)
        return success('Result correction history.', HistoryRevisionOutputSerializer(
            result.revisions.order_by('-created_at', '-id'), many=True).data)


# ===================================================================================
# Search
# ===================================================================================
class ResultListView(ServiceAPIView):
    """
    POST marksheet/history/result/list/
        {"school_id": 1, "academic_year_id": 5, "standard": "10", "division": "A", "search": "Rahul", "page": 1, "page_size": 20}
    Year-wise / standard-wise / division-wise / examination-wise result list. Students: own published only.
    """
    serializer_class = HistoryResultListSerializer

    def handle(self, request):
        params = request_params(request)
        validated(HistoryResultListSerializer, params)
        queryset = hs.results_queryset(request, params, _school(request, params))
        return list_page(queryset.order_by('academic_year_id', 'standard_snapshot', 'division_snapshot', 'rank',
                                           'student_name_snapshot'), params, HistoryResultOutputSerializer,
                         'Results retrieved successfully.', {'statistics': hs.statistics(queryset)})


class ResultRetrieveView(ServiceAPIView):
    serializer_class = HistoryIdSerializer

    def handle(self, request):
        result = _result(request, request_params(request).get('id'))
        _visible(request, result)
        return success('Result retrieved successfully.', ResultDetailSerializer(result).data)


class SubjectListView(ServiceAPIView):
    """POST marksheet/history/result/subject-list/ {"academic_year_id": 5, "subject_name": "Science", "standard": "10"}"""
    serializer_class = SubjectListSerializer

    def handle(self, request):
        from .history_models import FinalAcademicResultSubject
        params = request_params(request)
        data = validated(SubjectListSerializer, params)
        results = hs.results_queryset(request, params, _school(request, params))
        rows = FinalAcademicResultSubject.all_objects.filter(final_result__in=results).select_related(
            'final_result', 'final_result__academic_year')
        if data.get('subject_name'):
            rows = rows.filter(subject_name_snapshot__iexact=data['subject_name'].strip())
        out = [{'result_id': r.final_result_id, 'academic_year': r.final_result.academic_year.year_range,
                'student': r.final_result.student_id, 'student_name': r.final_result.student_name_snapshot,
                'standard': r.final_result.standard_snapshot, 'division': r.final_result.division_snapshot,
                'subject': r.subject_name_snapshot, 'maximum_marks': r.maximum_marks,
                'obtained_marks': r.obtained_marks, 'grade': r.grade, 'result_status': r.result_status,
                'is_absent': r.is_absent}
               for r in rows.order_by('final_result__standard_snapshot', 'final_result__division_snapshot',
                                      '-obtained_marks')]
        return list_rows(out, params, 'Subject-wise results retrieved successfully.')


class StudentResultHistoryView(ServiceAPIView):
    """POST marksheet/history/result/student-history/ {"student_id": 12} -> every year, also after leaving."""
    serializer_class = StudentSerializer

    def handle(self, request):
        data = validated(StudentSerializer, request.data)
        student = get_student(request, data['student_id'])
        queryset = hs.results_queryset(request, {}, None).filter(student=student).prefetch_related('subjects')
        if data.get('academic_year_id'):
            queryset = queryset.filter(academic_year=get_year(request, data['academic_year_id']))
        return success('Student result history retrieved successfully.', {
            'student': student.pk, 'student_name': hs.full_name(student), 'is_active': student.is_active,
            'results': ResultDetailSerializer(queryset.order_by('academic_year__year_range', 'result_type', 'id'),
                                              many=True).data})


class MeritListView(ServiceAPIView):
    """POST marksheet/history/result/merit-list/ {"academic_year_id": 5, "result_type": "ANNUAL", "standard": "10", "limit": 10}"""
    serializer_class = MeritSerializer

    def handle(self, request):
        params = request_params(request)
        data = validated(MeritSerializer, params)
        queryset = hs.results_queryset(request, {**params, 'publication_status': None}, _school(request, params))
        if user_role(request) != 'STUDENT':
            include = is_admin_role(request) and str(params.get('include_verified')).lower() == 'true'
            queryset = queryset.filter(publication_status__in=hs.VERIFIED_OR_LATER if include else hs.VISIBLE)
        rows = [{'position': pos, **HistoryResultOutputSerializer(r).data} for pos, r in hs.merit(queryset, data.get('limit'))]
        if params.get('format'):
            from school_attendance.exports import export_response
            columns = [('position', 'Position'), ('student_name', 'Student'), ('standard', 'Std'),
                       ('division', 'Div'), ('roll_number', 'Roll'), ('percentage', '%'), ('grade', 'Grade')]
            return export_response(columns, rows, params['format'], 'merit_list', 'Merit list')
        return list_rows(rows, params, 'Merit list retrieved successfully.',
                         {'rule': 'PASS results by percentage; equal percentage = same position.'})


# ===================================================================================
# Alumni and unified history
# ===================================================================================
class AlumniSearchView(ServiceAPIView):
    """POST marksheet/history/alumni/search/ {"name": "Patil", "gr_number": "", "academic_year_id": 3, "standard": "10"}
    Former, transferred, left and completed students; no login account needed."""
    serializer_class = AlumniSearchSerializer

    def handle(self, request):
        params = request_params(request)
        data = validated(AlumniSearchSerializer, params)
        queryset = hs.alumni_queryset(request, _school(request, params), data)
        if data.get('format'):
            from school_attendance.exports import export_response
            rows = [hs.alumni_row(s) for s in queryset[:5000]]
            for row in rows:
                row['years_on_record'] = ', '.join(row['years_on_record'])
            columns = [('student_id', 'ID'), ('student_name', 'Name'), ('gr_number', 'GR no.'),
                       ('admission_number', 'Admission no.'), ('exit_type', 'Exit'),
                       ('last_academic_year', 'Last year'), ('last_standard', 'Std'), ('last_division', 'Div'),
                       ('school_left_date', 'Left on'), ('results_on_record', 'Results')]
            return export_response(columns, rows, data['format'], 'alumni', 'Alumni records')
        from school_attendance.api import paginate
        items, meta = paginate(queryset, params)
        return success('Alumni records retrieved successfully.',
                       {'results': [hs.alumni_row(s) for s in items], 'pagination': meta})


class StudentCompleteHistoryView(ServiceAPIView):
    """
    POST marksheet/history/student/complete-history/ {"student_id": 12, "academic_year_id": 5?}
    Read-only: enrollment, academic results, competitive exams, sports, achievements, promotions.
    """
    serializer_class = StudentSerializer

    def handle(self, request):
        data = validated(StudentSerializer, request.data)
        student = get_student(request, data['student_id'])
        year = get_year(request, data['academic_year_id']) if data.get('academic_year_id') else None
        return success('Student history retrieved successfully.', hs.unified_history(request, student, year))


# ===================================================================================
# Marksheet documents
# ===================================================================================
def _document(request, pk):
    doc = get_owned(request, HistoricalMarksheetDocument, pk, 'id', 'Marksheet document', ('academic_year',))
    if user_role(request) == 'STUDENT':
        own = getattr(getattr(request.user, 'profile', None), 'pk', None)
        if doc.student_id != own:
            raise ServiceError('You can only open your own marksheets.', status_code=status.HTTP_403_FORBIDDEN)
        if doc.final_result_id and doc.final_result.publication_status not in hs.VISIBLE:
            raise ServiceError('This marksheet is not published.', status_code=status.HTTP_403_FORBIDDEN)
    return doc


class DocumentUploadView(ServiceAPIView):
    """POST (multipart) marksheet/history/marksheet/upload/ academic_year_id, student_id, file=<pdf|jpg|png> (max 10 MB)"""
    serializer_class = DocumentUploadSerializer

    def handle(self, request):
        from school_attendance.exports import validate_upload
        data = validated(DocumentUploadSerializer, request.data)
        year = get_year(request, data['academic_year_id'])
        student = get_student(request, data['student_id'])
        upload = request.FILES.get('file')
        ext = validate_upload(upload, max_mb=10)
        result = None
        if data.get('final_result_id'):
            result = _result(request, data['final_result_id'], 'final_result_id')
            if result.student_id != student.pk or result.academic_year_id != year.id:
                raise field_error('final_result_id', 'The result belongs to another student or academic year.')
        doc = hs.add_document(request, year, student, upload, 'UPLOADED', result, data.get('remarks', ''),
                              content_type={'.pdf': 'application/pdf', '.png': 'image/png'}.get(ext, 'image/jpeg'))
        return success('Marksheet uploaded.', DocumentOutputSerializer(doc).data, status.HTTP_201_CREATED)


class DocumentGenerateView(ServiceAPIView):
    """POST marksheet/history/marksheet/generate/ {"id": <published result id>} -> PDF stored as a new version."""
    serializer_class = HistoryIdSerializer

    def handle(self, request):
        from django.core.files.base import ContentFile
        data = validated(HistoryIdSerializer, request.data)
        result = _result(request, data['id'])
        if result.publication_status not in hs.VISIBLE:
            raise ServiceError('Marksheets are generated only from published (verified) results.',
                               status_code=status.HTTP_409_CONFLICT)
        pdf = hs.marksheet_pdf(result)
        name = f'marksheet_{result.student_id}_{result.academic_year.year_range}_{result.id}_v{result.version}.pdf'
        doc = hs.add_document(request, result.academic_year, result.student, ContentFile(pdf, name=name), 'GENERATED',
                              result, f'Generated from result {result.id} version {result.version}', filename=name,
                              size=len(pdf), content_type='application/pdf')
        return success('Marksheet generated.', DocumentOutputSerializer(doc).data, status.HTTP_201_CREATED)


class DocumentListView(ServiceAPIView):
    serializer_class = DocumentListSerializer

    def handle(self, request):
        params = request_params(request)
        data = validated(DocumentListSerializer, params)
        queryset = HistoricalMarksheetDocument.all_objects.all()
        school_id = _school(request, params)
        if school_id:
            queryset = queryset.filter(school_id=school_id)
        if data.get('student_id'):
            queryset = queryset.filter(student=get_student(request, data['student_id']))
        if data.get('academic_year_id'):
            queryset = queryset.filter(academic_year=get_year(request, data['academic_year_id']))
        if data.get('current_only'):
            queryset = queryset.filter(is_current=True)
        if user_role(request) == 'STUDENT':
            own = getattr(getattr(request.user, 'profile', None), 'pk', None)
            queryset = queryset.filter(student_id=own).exclude(final_result__publication_status__in=(
                'DRAFT', 'VERIFIED', 'WITHHELD'))
        return list_page(queryset.order_by('-created_at'), params, DocumentOutputSerializer,
                         'Marksheet documents retrieved successfully.')


class DocumentDownloadView(ServiceAPIView):
    serializer_class = HistoryIdSerializer

    def handle(self, request):
        from school_attendance.exports import file_download
        doc = _document(request, request_params(request).get('id'))
        return file_download(doc.file, doc.original_filename or None)


# ===================================================================================
# Historical import
# ===================================================================================
class ImportTemplateView(ServiceAPIView):
    """POST marksheet/history/import/template/ {"import_type": "ACADEMIC_RESULTS", "format": "xlsx"}"""
    serializer_class = ImportTemplateSerializer

    def handle(self, request):
        data = validated(ImportTemplateSerializer, request_params(request))
        return imports.template(data['import_type'], data.get('format', 'csv'))


class ImportUploadView(ServiceAPIView):
    """
    POST (multipart) marksheet/history/import/upload/
        import_type=ACADEMIC_RESULTS, academic_year_id=3 (optional), file=<.csv|.xlsx>
    Validates everything and stores the preview; nothing is imported until import/confirm/.
    """
    serializer_class = ImportUploadSerializer

    def handle(self, request):
        data = validated(ImportUploadSerializer, request.data)
        year = get_year(request, data['academic_year_id']) if data.get('academic_year_id') else None
        school_id = year.school_id if year else _school(request, data, True)
        job = imports.upload(request, school_id, data['import_type'], request.FILES.get('file'), year,
                             data.get('allow_closed_year', False), data.get('override_reason', ''))
        return success(f'File validated: {job.valid_rows} valid row(s), {job.invalid_rows} row(s) with errors.',
                       {**ImportJobOutputSerializer(job).data, 'errors': job.errors[:200]}, status.HTTP_201_CREATED)


def _job(request, pk):
    return get_owned(request, HistoricalImportJob, pk, 'id', 'Import job')


class ImportPreviewView(ServiceAPIView):
    serializer_class = HistoryIdSerializer

    def handle(self, request):
        params = request_params(request)
        job = _job(request, params.get('id'))
        return list_rows(job.preview, params, 'Import preview.', {
            'job': ImportJobOutputSerializer(job).data, 'errors': job.errors[:500],
            'will_create': sum(1 for r in job.preview if r.get('action') == 'CREATE'),
            'will_skip_existing': sum(1 for r in job.preview if r.get('action') == 'SKIP_EXISTS')})


class ImportConfirmView(ServiceAPIView):
    serializer_class = ImportConfirmSerializer

    def handle(self, request):
        data = validated(ImportConfirmSerializer, request.data)
        job = _job(request, data['id'])
        scheme = hs.scheme_for(job.school_id, data.get('grading_scheme_id')) \
            if job.import_type == 'ACADEMIC_RESULTS' else None
        job = imports.confirm(request, job, scheme)
        return success(f'Import {job.status.lower().replace("_", " ")}: {job.imported_rows} imported, '
                       f'{job.skipped_rows} skipped.', ImportJobOutputSerializer(job).data)


class ImportStatusView(ServiceAPIView):
    serializer_class = HistoryIdSerializer

    def handle(self, request):
        job = _job(request, request_params(request).get('id'))
        return success('Import status.', {**ImportJobOutputSerializer(job).data, 'error_count': len(job.errors)})


class ImportListView(ServiceAPIView):
    serializer_class = ImportListSerializer

    def handle(self, request):
        params = request_params(request)
        data = validated(ImportListSerializer, params)
        queryset = HistoricalImportJob.all_objects.all()
        school_id = _school(request, params)
        if school_id:
            queryset = queryset.filter(school_id=school_id)
        for key in ('import_type', 'status'):
            if data.get(key):
                queryset = queryset.filter(**{key: data[key]})
        return list_page(queryset.order_by('-created_at'), params, ImportJobOutputSerializer, 'Import history.')


class ImportErrorReportView(ServiceAPIView):
    serializer_class = HistoryIdSerializer

    def handle(self, request):
        from school_attendance.exports import bytes_download
        job = _job(request, request_params(request).get('id'))
        return bytes_download(imports.error_report_csv(job), f'import_{job.id}_errors.csv', 'text/csv; charset=utf-8')


# ===================================================================================
# Reports, exports, dashboard
# ===================================================================================
def _report_args(request, data):
    year = get_year(request, data['academic_year_id'])
    return year, (year.school_id, year, data.get('result_type'), data.get('examination_id'),
                  (data.get('standard') or '').strip() or None, (data.get('division') or '').strip() or None)


class AcademicPerformanceView(ServiceAPIView):
    """POST marksheet/history/report/academic-performance/ {"academic_year_id": 5, "result_type": "ANNUAL", "format": "pdf"?}"""
    serializer_class = ReportSerializer

    def handle(self, request):
        data = validated(ReportSerializer, request_params(request))
        year, args = _report_args(request, data)
        report = reports.academic_performance(*args)
        if data.get('format'):
            from school_attendance.exports import export_response
            columns = [('standard', 'Std'), ('division', 'Div'), ('total_results', 'Results'),
                       ('appeared', 'Appeared'), ('passed', 'Passed'), ('failed', 'Failed'), ('absent', 'Absent'),
                       ('pass_percentage', 'Pass %'), ('average_percentage', 'Average %')]
            return export_response(columns, report['by_division'], data['format'],
                                   f'academic_performance_{year.year_range}', f'Academic performance {year.year_range}')
        return success('Academic performance report (verified / published results).', report)


class SubjectPerformanceView(ServiceAPIView):
    serializer_class = ReportSerializer

    def handle(self, request):
        data = validated(ReportSerializer, request_params(request))
        year, args = _report_args(request, data)
        rows = reports.subject_performance(*args)
        if data.get('format'):
            from school_attendance.exports import export_response
            columns = [('subject', 'Subject'), ('appeared', 'Appeared'), ('passed', 'Passed'), ('failed', 'Failed'),
                       ('absent', 'Absent'), ('pass_percentage', 'Pass %'), ('average_marks', 'Average'),
                       ('highest', 'Highest'), ('maximum_marks', 'Max')]
            return export_response(columns, rows, data['format'], f'subject_performance_{year.year_range}',
                                   f'Subject performance {year.year_range}')
        return success('Subject-wise report.', {'academic_year_id': year.id, 'year_range': year.year_range,
                                                'data_available': bool(rows), 'subjects': rows})


class ComparisonView(ServiceAPIView):
    """
    POST marksheet/history/report/comparison/
        {"last": 5}  or  {"last": 10}  or  {"from_academic_year_id": 1, "to_academic_year_id": 9}
    Academic, competitive exam and sports figures per year; unavailable data = null + data_available false.
    """
    serializer_class = ComparisonSerializer

    def handle(self, request):
        params = request_params(request)
        data = validated(ComparisonSerializer, params)
        from_year = get_year(request, data['from_academic_year_id'], 'from_academic_year_id') \
            if data.get('from_academic_year_id') else None
        to_year = get_year(request, data['to_academic_year_id'], 'to_academic_year_id') \
            if data.get('to_academic_year_id') else None
        school_id = (from_year or to_year).school_id if (from_year or to_year) else _school(request, params, True)
        if from_year and to_year and from_year.school_id != to_year.school_id:
            raise field_error('to_academic_year_id', 'Both years must belong to the same school.')
        years = reports.years_for(school_id, from_year, to_year, data.get('last') or 5)
        rows = reports.comparison(school_id, years, data.get('result_type'))
        if data.get('format'):
            from school_attendance.exports import export_response
            flat = [{'year_range': r['year_range'], 'pass_percentage': r['academic']['pass_percentage'],
                     'appeared': r['academic']['appeared'], 'passed': r['academic']['passed'],
                     'competitive_registered': r['competitive']['registered'],
                     'competitive_qualified': r['competitive']['qualified'], 'sports_winners': r['sports']['winners'],
                     'medals': r['sports']['medals']} for r in rows]
            columns = [(k, k.replace('_', ' ').title()) for k in flat[0]] if flat else [('year_range', 'Year')]
            return export_response(columns, flat, data['format'], 'performance_comparison', 'Performance comparison')
        return success('Multi-year performance comparison.', {'years': rows, 'note': 'null = no verified data for '
                                                                                     'that year (not zero).'})


class ResultExportView(ServiceAPIView):
    """POST marksheet/history/report/export/ (result/list/ filters) + {"format": "csv|xlsx|pdf", "include_subjects": true}"""
    serializer_class = ExportSerializer

    def handle(self, request):
        from school_attendance.exports import export_response
        params = request_params(request)
        data = validated(ExportSerializer, params)
        queryset = hs.results_queryset(request, params, _school(request, params)).prefetch_related('subjects')
        rows, subject_names = [], []
        for result in queryset.order_by('academic_year__year_range', 'standard_snapshot', 'division_snapshot',
                                        'roll_number_snapshot')[:10000]:
            row = {'academic_year': result.academic_year.year_range, 'result_type': result.result_type,
                   'examination': result.examination.name if result.examination_id else '',
                   'standard': result.standard_snapshot, 'division': result.division_snapshot,
                   'roll_number': result.roll_number_snapshot, 'student_name': result.student_name_snapshot,
                   'gr_number': result.admission_number_snapshot, 'total_marks': result.total_marks,
                   'obtained_marks': result.obtained_marks, 'percentage': result.percentage, 'grade': result.grade,
                   'result_status': result.result_status, 'rank': result.rank,
                   'publication_status': result.publication_status}
            if data.get('include_subjects'):
                for s in result.subjects.all():
                    key = f'subject:{s.subject_name_snapshot}'
                    if key not in subject_names:
                        subject_names.append(key)
                    row[key] = 'AB' if s.is_absent else s.obtained_marks
            rows.append(row)
        columns = [(k, k.replace('_', ' ').title()) for k in ('academic_year', 'result_type', 'examination',
                                                              'standard', 'division', 'roll_number', 'student_name',
                                                              'gr_number', 'total_marks', 'obtained_marks',
                                                              'percentage', 'grade', 'result_status', 'rank',
                                                              'publication_status')]
        columns += [(k, k.split(':', 1)[1]) for k in subject_names]
        return export_response(columns, rows, data['format'], 'historical_results', 'Historical results')


class DashboardView(ServiceAPIView):
    def handle(self, request):
        params = request_params(request)
        return success('Historical result dashboard.', reports.dashboard(_school(request, params, True)))
