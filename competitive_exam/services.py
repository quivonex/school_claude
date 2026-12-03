"""
Batch 9: competitive examination workflow.

    exam master -> year-wise exam -> papers + eligibility -> registrations (fee, approval)
    -> hall tickets -> paper marks -> calculated results (DRAFT) -> VERIFIED -> PUBLISHED
    -> CORRECTED (reason + revision row) -> certificates / achievements

Rules kept here (the views only parse input and format replies):
  - every exam belongs to an academic year of the same school; closed years are read-only
  - registration only for students enrolled in that year, in an eligible standard
  - one registration per student and exam (DB unique + check)
  - fee PAID only with a payment reference recorded by an admin; WAIVED needs remarks
  - marks within the paper's range (negative marking allows down to -total)
  - totals / percentage / grade / school rank / qualification are calculated here
  - district / state / national ranks are never calculated: only entered with an external
    result reference
  - published results change only through a correction (reason, revision row, version + 1)
"""
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.utils import timezone
from rest_framework import status as http

from marksheet.services import (actor_of, ensure_writable, field_error, get_owned, is_admin_role, own_teacher_id,
                                user_role)
from school_attendance.api import ServiceError, int_or_none

from .models import (CompetitiveExam, CompetitiveExamAchievement, CompetitiveExamMaster, CompetitiveExamPaper,
                     CompetitiveExamPaperResult, CompetitiveExamRegistration, CompetitiveExamResult,
                     CompetitiveExamResultRevision)

TWO = Decimal('0.01')
STATUS_FLOW = {
    'DRAFT': ('REGISTRATION_OPEN', 'SCHEDULED', 'CANCELLED'),
    'REGISTRATION_OPEN': ('REGISTRATION_CLOSED', 'CANCELLED'),
    'REGISTRATION_CLOSED': ('REGISTRATION_OPEN', 'SCHEDULED', 'CANCELLED'),
    'SCHEDULED': ('COMPLETED', 'CANCELLED'),
    'COMPLETED': (),            # RESULT_PUBLISHED is set by result publication
    'RESULT_PUBLISHED': (),
    'CANCELLED': (),
}
ACTIVE_REGISTRATION = ('REGISTERED', 'APPROVED', 'APPEARED', 'ABSENT')
RESULT_LOCKED = ('VERIFIED', 'PUBLISHED', 'CORRECTED', 'WITHHELD')
VISIBLE_TO_STUDENT = ('PUBLISHED', 'CORRECTED')


def q2(value):
    return None if value is None else Decimal(value).quantize(TWO, rounding=ROUND_HALF_UP)


# ---------------------------------------------------------------------------
# Lookups and permissions
# ---------------------------------------------------------------------------
def get_exam(request, pk, field='competitive_exam_id'):
    return get_owned(request, CompetitiveExam, pk, field, 'Competitive exam', ('academic_year', 'exam_master'))


def can_manage(request, exam):
    """Admins, or the TEACHER who coordinates this exam."""
    if is_admin_role(request):
        return True
    return user_role(request) == 'TEACHER' and exam.coordinator_id and exam.coordinator_id == own_teacher_id(request)


def require_manage(request, exam):
    if not can_manage(request, exam):
        raise ServiceError('Only an admin or the exam coordinator can do this.', status_code=http.HTTP_403_FORBIDDEN)


def require_admin(request):
    if not is_admin_role(request):
        raise ServiceError('Only an admin can do this.', status_code=http.HTTP_403_FORBIDDEN)


def can_view_registration(request, registration):
    role = user_role(request)
    if role in ('ADMIN', 'SUPERADMIN'):
        return True
    if role == 'STUDENT':
        return getattr(getattr(request.user, 'profile', None), 'pk', None) == registration.student_id
    if role == 'TEACHER':
        return registration.competitive_exam.coordinator_id == own_teacher_id(request)
    return False


def exam_queryset(request, school_id):
    queryset = CompetitiveExam.all_objects.select_related('academic_year', 'exam_master', 'coordinator')
    if school_id is not None:
        queryset = queryset.filter(school_id=school_id)
    return queryset


# ---------------------------------------------------------------------------
# Exam master
# ---------------------------------------------------------------------------
def save_master(school_id, data, user, master=None):
    code = (data.get('exam_code') if 'exam_code' in data else master.exam_code).strip().upper()
    if CompetitiveExamMaster.all_objects.filter(school_id=school_id, exam_code__iexact=code) \
            .exclude(pk=getattr(master, 'pk', None)).exists():
        raise ServiceError('This exam code already exists.', status_code=http.HTTP_409_CONFLICT,
                           errors={'exam_code': [f'{code} is already used by another exam master.']})
    master = master or CompetitiveExamMaster(school_id=school_id, created_by=user)
    for key in ('exam_name', 'exam_category', 'organizing_authority', 'description', 'eligibility_details',
                'is_active'):
        if key in data:
            setattr(master, key, data[key].strip() if isinstance(data[key], str) else data[key])
    master.exam_code, master.updated_by = code, user
    try:
        with transaction.atomic():
            master.save()
    except IntegrityError:
        raise ServiceError('This exam code already exists.', status_code=http.HTTP_409_CONFLICT,
                           errors={'exam_code': [f'{code} is already used by another exam master.']})
    return master


# ---------------------------------------------------------------------------
# Year-wise exam
# ---------------------------------------------------------------------------
def _standards_of_year(year):
    from school_classroom.services import standards_of_year
    return {s.strip().lower() for s in standards_of_year(year)}


def validate_exam(year, data, exam=None):
    """Field errors for dates, standards and marks (values from data, else the current exam)."""
    def value(key):
        return data[key] if key in data else getattr(exam, key, None)
    errors = {}
    exam_date, reg_start, reg_end, result_date = (value('exam_date'), value('registration_start_date'),
                                                  value('registration_end_date'), value('result_date'))
    if reg_start and reg_end and reg_start > reg_end:
        errors['registration_end_date'] = ['Registration must end on or after its start date.']
    if reg_end and exam_date and reg_end > exam_date:
        errors['registration_end_date'] = ['Registration must end on or before the exam date.']
    if result_date and exam_date and result_date < exam_date:
        errors['result_date'] = ['The result date cannot be before the exam date.']
    if exam_date and year.start_date and year.end_date and not (year.start_date <= exam_date <= year.end_date):
        errors['exam_date'] = [f'The exam date must be inside academic year {year.year_range} '
                               f'({year.start_date} to {year.end_date}).']
    total, qualifying = value('total_marks'), value('qualifying_marks')
    if total is not None and qualifying is not None and qualifying > total:
        errors['qualifying_marks'] = ['Qualifying marks cannot exceed total marks.']
    if 'eligible_standards' in data:
        standards = [str(s).strip() for s in (data['eligible_standards'] or [])]
        if any(not s for s in standards) or len({s.lower() for s in standards}) != len(standards):
            errors['eligible_standards'] = ['Standards must be non-empty and listed once.']
        else:
            known = _standards_of_year(year)
            unknown = [s for s in standards if known and s.lower() not in known]
            if unknown:
                errors['eligible_standards'] = [f'No classroom of {year.year_range} has standard(s) {unknown}.']
            data['eligible_standards'] = standards
    rules = data.get('grading_rules')
    if rules:
        for rule in rules:
            if not isinstance(rule, dict) or 'grade' not in rule or 'min_percentage' not in rule:
                errors['grading_rules'] = ['Each rule needs "min_percentage" and "grade".']
                break
    if errors:
        raise ServiceError('Validation failed.', errors=errors)


EXAM_FIELDS = ('exam_title', 'exam_level', 'exam_date', 'registration_start_date', 'registration_end_date',
               'result_date', 'exam_center', 'is_external_center', 'examination_mode', 'eligible_standards',
               'total_marks', 'qualifying_marks', 'exam_fee', 'grading_rules', 'instructions', 'is_active')


def save_exam(request, year, master, data, exam=None):
    ensure_writable(year, 'competitive exams')
    if master.school_id != year.school_id:
        raise field_error('exam_master_id', 'The exam master belongs to another school.')
    if not master.is_active and exam is None:
        raise field_error('exam_master_id', 'The exam master is inactive.')
    if exam is not None and exam.status in ('RESULT_PUBLISHED', 'CANCELLED'):
        raise ServiceError(f'An exam with status {exam.status} cannot be edited.', status_code=http.HTTP_409_CONFLICT)
    validate_exam(year, data, exam)
    coordinator = None
    if data.get('coordinator_id'):
        from school_class_teacher.models import teacherProfile
        coordinator = teacherProfile.all_objects.filter(pk=data['coordinator_id']).first()
        if coordinator is None or coordinator.school_id != year.school_id:
            raise field_error('coordinator_id', 'The coordinator must be a teacher of the same school.')
    user = actor_of(request)
    exam = exam or CompetitiveExam(school_id=year.school_id, academic_year=year, exam_master=master, created_by=user)
    for key in EXAM_FIELDS:
        if key in data:
            setattr(exam, key, data[key])
    if 'coordinator_id' in data:
        exam.coordinator = coordinator
    exam.updated_by = user
    try:
        with transaction.atomic():
            exam.save()
    except IntegrityError:
        raise ServiceError('This exam already exists for the academic year.', status_code=http.HTTP_409_CONFLICT,
                           errors={'exam_title': ['An exam with this master and title exists in the year.']})
    return exam


def change_status(exam, new_status, user):
    ensure_writable(exam.academic_year, 'competitive exams')
    allowed = STATUS_FLOW.get(exam.status, ())
    if new_status not in allowed:
        raise ServiceError(f'{exam.status} -> {new_status} is not allowed (allowed: {", ".join(allowed) or "none"}).',
                           status_code=http.HTTP_409_CONFLICT, errors={'status': ['Invalid status change.']})
    if new_status == 'REGISTRATION_OPEN' and not exam.registration_end_date:
        raise field_error('status', 'Set the registration dates before opening registration.')
    if new_status == 'COMPLETED' and not CompetitiveExamPaper.all_objects.filter(competitive_exam=exam).exists():
        raise field_error('status', 'Add the papers before completing the exam.')
    exam.status, exam.updated_by = new_status, user
    exam.save(update_fields=['status', 'updated_by', 'updated_at'])
    return exam


# ---------------------------------------------------------------------------
# Papers
# ---------------------------------------------------------------------------
PAPER_FIELDS = ('paper_name', 'subject_name', 'paper_date', 'start_time', 'end_time', 'total_marks',
                'qualifying_marks', 'negative_marking', 'instructions', 'sequence', 'is_active')


def save_paper(exam, data, paper=None):
    ensure_writable(exam.academic_year, 'competitive exams')
    if exam.status in ('RESULT_PUBLISHED', 'CANCELLED', 'COMPLETED'):
        raise ServiceError(f'Papers of an exam with status {exam.status} cannot be changed.',
                           status_code=http.HTTP_409_CONFLICT)
    def value(key):
        return data[key] if key in data else getattr(paper, key, None)
    errors = {}
    total, qualifying = value('total_marks'), value('qualifying_marks')
    if total is None or total <= 0:
        errors['total_marks'] = ['Total marks must be greater than 0.']
    elif qualifying is not None and qualifying > total:
        errors['qualifying_marks'] = ['Qualifying marks cannot exceed total marks.']
    start, end = value('start_time'), value('end_time')
    if start and end and start >= end:
        errors['end_time'] = ['The end time must be after the start time.']
    if (value('negative_marking') or 0) < 0:
        errors['negative_marking'] = ['Negative marking cannot be below 0.']
    if errors:
        raise ServiceError('Validation failed.', errors=errors)
    if paper is not None and 'total_marks' in data and CompetitiveExamPaperResult.all_objects.filter(
            paper=paper, marks_obtained__gt=data['total_marks']).exists():
        raise field_error('total_marks', 'Marks already entered are higher than the new total.')
    paper = paper or CompetitiveExamPaper(school_id=exam.school_id, competitive_exam=exam)
    for key in PAPER_FIELDS:
        if key in data:
            setattr(paper, key, data[key])
    try:
        with transaction.atomic():
            paper.save()
    except IntegrityError:
        raise ServiceError('A paper with this name already exists.', status_code=http.HTTP_409_CONFLICT,
                           errors={'paper_name': ['Already used in this exam.']})
    return paper


# ---------------------------------------------------------------------------
# Eligibility and registration
# ---------------------------------------------------------------------------
def eligibility(exam, student):
    """(enrollment, [reasons]) - empty reasons = eligible."""
    from student_profile.enrollment_service import enrollment_for_year
    from student_profile.models import StudentEnrollment
    reasons = []
    if student.school_id != exam.school_id:
        return None, ['The student belongs to another school.']
    if not student.is_active:
        reasons.append('The student is inactive (left the school).')
    enrollment = enrollment_for_year(student, exam.academic_year)
    if enrollment is None or enrollment.status not in StudentEnrollment.ACTIVE_STATUSES:
        reasons.append(f'The student is not studying in {exam.academic_year.year_range}.')
        return enrollment, reasons
    standards = {s.strip().lower() for s in exam.eligible_standards or []}
    if standards and (enrollment.standard or '').strip().lower() not in standards:
        reasons.append(f'Standard {enrollment.standard} is not eligible for this exam.')
    return enrollment, reasons


def eligible_students(exam, classroom_id=None, standard=None, division=None, search=None):
    from marksheet.services import year_q
    from student_profile.models import StudentEnrollment
    rows = (StudentEnrollment.all_objects.filter(year_q(exam.academic_year), is_active=True,
                                                 status__in=StudentEnrollment.ACTIVE_STATUSES,
                                                 student__is_active=True)
            .select_related('student'))
    standards = [s for s in exam.eligible_standards or []]
    if standards:
        query = Q()
        for s in standards:
            query |= Q(standard__iexact=s)
        rows = rows.filter(query)
    if classroom_id:
        rows = rows.filter(classroom_id=classroom_id)
    if standard:
        rows = rows.filter(standard__iexact=standard)
    if division:
        rows = rows.filter(division__iexact=division)
    if search:
        rows = rows.filter(Q(student__first_name__icontains=search) | Q(student__last_name__icontains=search)
                           | Q(student__register_no__iexact=search))
    registered = set(CompetitiveExamRegistration.all_objects.filter(competitive_exam=exam)
                     .values_list('student_id', flat=True))
    return [{'student_id': e.student_id, 'student_name': _name(e.student), 'register_no': e.student.register_no,
             'enrollment_id': e.id, 'classroom_id': e.classroom_id, 'standard': e.standard, 'division': e.division,
             'roll_number': e.roll_number, 'already_registered': e.student_id in registered}
            for e in rows.order_by('standard', 'division', 'roll_number', 'student_id')]


def _name(student):
    return ' '.join(p for p in (student.first_name, student.middle_name, student.last_name) if p).strip()


def _next_registration_number(exam):
    prefix = f'{exam.exam_master.exam_code}-{exam.academic_year.year_range[:4]}-{exam.id}'
    used = CompetitiveExamRegistration.all_objects.filter(competitive_exam=exam).count()
    number = used + 1
    while CompetitiveExamRegistration.all_objects.filter(competitive_exam=exam,
                                                         registration_number=f'{prefix}-{number:04d}').exists():
        number += 1
    return f'{prefix}-{number:04d}'


def register(request, exam, student, data):
    """One registration (row lock on the exam keeps registration numbers unique under concurrency)."""
    ensure_writable(exam.academic_year, 'competitive exam registrations')
    if exam.status != 'REGISTRATION_OPEN':
        raise ServiceError('Registration is not open for this exam.', status_code=http.HTTP_409_CONFLICT,
                           errors={'competitive_exam_id': [f'The exam status is {exam.status}.']})
    enrollment, reasons = eligibility(exam, student)
    if reasons:
        raise ServiceError('The student is not eligible.', errors={'student_id': reasons})
    user = actor_of(request)
    with transaction.atomic():
        CompetitiveExam.all_objects.select_for_update().filter(pk=exam.pk).first()
        if CompetitiveExamRegistration.all_objects.filter(competitive_exam=exam, student=student).exists():
            raise ServiceError('The student is already registered for this exam.',
                               status_code=http.HTTP_409_CONFLICT, errors={'student_id': ['Already registered.']})
        fee = exam.exam_fee or Decimal('0')
        try:
            with transaction.atomic():
                return CompetitiveExamRegistration.objects.create(
                    school_id=exam.school_id, academic_year=exam.academic_year, competitive_exam=exam,
                    student=student, student_enrollment=enrollment,
                    registration_number=_next_registration_number(exam),
                    registration_date=data.get('registration_date') or timezone.localdate(),
                    roll_number=data.get('roll_number') or '', standard_snapshot=enrollment.standard,
                    division_snapshot=enrollment.division, student_name_snapshot=_name(student), fee_amount=fee,
                    payment_status='PENDING' if fee > 0 else 'NOT_REQUIRED',
                    registration_status='REGISTERED' if is_admin_role(request) else 'PENDING',
                    remarks=data.get('remarks') or '', registered_by=user)
        except IntegrityError:
            raise ServiceError('The student is already registered for this exam.',
                               status_code=http.HTTP_409_CONFLICT, errors={'student_id': ['Already registered.']})


def bulk_register(request, exam, student_ids, data):
    """All or nothing: any ineligible student -> nothing is saved; already registered ones are reported."""
    from student_profile.models import StudentProfile
    created, already, errors = [], [], {}
    with transaction.atomic():
        for sid in student_ids:
            student = StudentProfile.all_objects.filter(pk=sid).first()
            if student is None or student.school_id != exam.school_id:
                errors[str(sid)] = {'student_id': ['Student not found in this school.']}
                continue
            if CompetitiveExamRegistration.all_objects.filter(competitive_exam=exam, student=student).exists():
                already.append(sid)
                continue
            try:
                with transaction.atomic():
                    created.append(register(request, exam, student, data))
            except ServiceError as exc:
                errors[str(sid)] = exc.errors or {'student_id': [exc.msg]}
        if errors:
            transaction.set_rollback(True)
    if errors:
        raise ServiceError('Validation failed.', errors=errors,
                           data={'valid': len(created) + len(already), 'invalid': len(errors)})
    return created, already


def decide(registration, approve, remarks, user):
    ensure_writable(registration.academic_year, 'competitive exam registrations')
    if registration.registration_status not in ('PENDING', 'REGISTERED'):
        raise ServiceError(f'A {registration.registration_status} registration cannot be approved or rejected.',
                           status_code=http.HTTP_409_CONFLICT)
    if approve and registration.payment_status == 'PENDING':
        raise ServiceError('The exam fee is not recorded yet.', status_code=http.HTTP_409_CONFLICT,
                           errors={'payment_status': ['Record the payment or a waiver first.']})
    if not approve and not remarks:
        raise field_error('remarks', 'Give the reason for rejecting.')
    registration.registration_status = 'APPROVED' if approve else 'REJECTED'
    registration.approved_by = user
    registration.remarks = '; '.join(p for p in (registration.remarks, remarks) if p)
    registration.save(update_fields=['registration_status', 'approved_by', 'remarks', 'updated_at'])
    return registration


def cancel(registration, remarks, user):
    ensure_writable(registration.academic_year, 'competitive exam registrations')
    if not remarks:
        raise field_error('remarks', 'Give the reason for the cancellation.')
    if CompetitiveExamResult.all_objects.filter(registration=registration).exists() or \
            CompetitiveExamPaperResult.all_objects.filter(registration=registration).exists():
        raise ServiceError('Marks or results exist for this registration; it cannot be cancelled.',
                           status_code=http.HTTP_409_CONFLICT)
    if registration.registration_status == 'CANCELLED':
        return registration
    registration.registration_status = 'CANCELLED'
    registration.remarks = '; '.join(p for p in (registration.remarks, remarks) if p)
    registration.save(update_fields=['registration_status', 'remarks', 'updated_at'])
    return registration


def record_fee(registration, data, user):
    """Admin-recorded payment: PAID needs a reference, date and the exact fee; WAIVED needs remarks."""
    ensure_writable(registration.academic_year, 'competitive exam fees')
    new = data['payment_status']
    errors = {}
    if registration.fee_amount <= 0 and new != 'NOT_REQUIRED':
        errors['payment_status'] = ['This exam has no fee.']
    if new == 'PAID':
        if not (data.get('payment_reference') or '').strip():
            errors['payment_reference'] = ['A receipt / transaction reference is required to mark the fee paid.']
        if not data.get('payment_date'):
            errors['payment_date'] = ['The payment date is required.']
        elif data['payment_date'] > timezone.localdate():
            errors['payment_date'] = ['The payment date cannot be in the future.']
        if data.get('amount') is None or q2(data['amount']) != q2(registration.fee_amount):
            errors['amount'] = [f'The amount must equal the exam fee ({registration.fee_amount}).']
    if new == 'WAIVED' and not (data.get('remarks') or '').strip():
        errors['remarks'] = ['Give the reason for the waiver.']
    if errors:
        raise ServiceError('Validation failed.', errors=errors)
    if registration.payment_status == 'PAID' and new != 'PAID':
        raise ServiceError('A recorded payment cannot be undone here.', status_code=http.HTTP_409_CONFLICT)
    registration.payment_status = new
    registration.payment_reference = (data.get('payment_reference') or '').strip()
    registration.payment_date = data.get('payment_date')
    registration.payment_recorded_by = user
    if data.get('remarks'):
        registration.remarks = '; '.join(p for p in (registration.remarks, data['remarks']) if p)
    registration.save()
    return registration


def set_attendance(registration, status_value):
    ensure_writable(registration.academic_year, 'competitive exam registrations')
    if registration.registration_status not in ('APPROVED', 'REGISTERED', 'APPEARED', 'ABSENT'):
        raise ServiceError('Only approved registrations can be marked appeared / absent.',
                           status_code=http.HTTP_409_CONFLICT)
    registration.registration_status = status_value
    registration.save(update_fields=['registration_status', 'updated_at'])
    return registration


# ---------------------------------------------------------------------------
# Hall tickets
# ---------------------------------------------------------------------------
def generate_hall_tickets(exam, registration_ids=None):
    ensure_writable(exam.academic_year, 'hall tickets')
    if exam.status in ('DRAFT', 'CANCELLED'):
        raise ServiceError(f'Hall tickets cannot be generated for a {exam.status} exam.',
                           status_code=http.HTTP_409_CONFLICT)
    regs = CompetitiveExamRegistration.all_objects.filter(competitive_exam=exam, registration_status='APPROVED')
    if registration_ids:
        regs = regs.filter(pk__in=registration_ids)
    taken = [int(s) for s in CompetitiveExamRegistration.all_objects.filter(competitive_exam=exam)
             .exclude(seat_number='').values_list('seat_number', flat=True) if str(s).isdigit()]
    seat = max(taken or [0])
    done = []
    now = timezone.now()
    with transaction.atomic():
        for reg in regs.order_by('standard_snapshot', 'division_snapshot', 'student_name_snapshot', 'id'):
            if not reg.seat_number:
                seat += 1
                reg.seat_number = str(seat)
            reg.hall_ticket_number = reg.hall_ticket_number or f'HT-{reg.registration_number}'
            reg.hall_ticket_generated_at = now
            reg.save(update_fields=['seat_number', 'hall_ticket_number', 'hall_ticket_generated_at', 'updated_at'])
            done.append(reg.id)
    return done


def hall_ticket_data(registration):
    exam = registration.competitive_exam
    papers = CompetitiveExamPaper.all_objects.filter(competitive_exam=exam, is_active=True)
    return {
        'registration_id': registration.id, 'hall_ticket_number': registration.hall_ticket_number,
        'student': registration.student_id, 'student_name': registration.student_name_snapshot,
        'standard': registration.standard_snapshot, 'division': registration.division_snapshot,
        'registration_number': registration.registration_number, 'roll_number': registration.roll_number,
        'seat_number': registration.seat_number, 'exam_title': exam.exam_title,
        'exam_name': exam.exam_master.exam_name, 'exam_date': exam.exam_date, 'exam_center': exam.exam_center,
        'examination_mode': exam.examination_mode, 'instructions': exam.instructions,
        'papers': [{'paper_name': p.paper_name, 'subject_name': p.subject_name, 'paper_date': p.paper_date,
                    'start_time': p.start_time, 'end_time': p.end_time} for p in papers],
        'external_file': bool(registration.hall_ticket_file),
    }


def hall_ticket_pdf(registration):
    from django.utils.html import escape

    from school_attendance.exports import html_to_pdf
    d = hall_ticket_data(registration)
    rows = ''.join(f'<tr><td>{escape(p["paper_name"])}</td><td>{escape(p["subject_name"])}</td>'
                   f'<td>{p["paper_date"] or ""}</td><td>{p["start_time"] or ""} - {p["end_time"] or ""}</td></tr>'
                   for p in d['papers'])
    html = (f'<html><head><meta charset="utf-8"><style>body{{font-family:sans-serif;font-size:12px}}'
            f'table{{border-collapse:collapse;width:100%}}td,th{{border:1px solid #888;padding:4px}}</style></head>'
            f'<body><h2>Hall Ticket - {escape(d["exam_name"])}</h2><h3>{escape(d["exam_title"])}</h3>'
            f'<table><tr><th>Hall ticket no.</th><td>{escape(d["hall_ticket_number"])}</td>'
            f'<th>Seat no.</th><td>{escape(d["seat_number"])}</td></tr>'
            f'<tr><th>Student</th><td>{escape(d["student_name"])}</td><th>Class</th>'
            f'<td>{escape(d["standard"])} {escape(d["division"])}</td></tr>'
            f'<tr><th>Registration no.</th><td>{escape(d["registration_number"])}</td><th>Roll no.</th>'
            f'<td>{escape(d["roll_number"])}</td></tr>'
            f'<tr><th>Exam date</th><td>{d["exam_date"] or ""}</td><th>Centre</th>'
            f'<td>{escape(d["exam_center"])}</td></tr></table>'
            f'<h4>Paper schedule</h4><table><tr><th>Paper</th><th>Subject</th><th>Date</th><th>Time</th></tr>{rows}'
            f'</table><h4>Instructions</h4><p>{escape(d["instructions"])}</p></body></html>')
    return html_to_pdf(html)


# ---------------------------------------------------------------------------
# Marks
# ---------------------------------------------------------------------------
def enter_marks(request, exam, entries):
    """entries: [{registration_id, paper_id, marks_obtained, is_absent}] - all or nothing."""
    require_manage(request, exam)
    ensure_writable(exam.academic_year, 'competitive exam marks')
    if exam.status not in ('SCHEDULED', 'COMPLETED', 'RESULT_PUBLISHED'):
        raise ServiceError(f'Marks cannot be entered while the exam is {exam.status}.',
                           status_code=http.HTTP_409_CONFLICT)
    papers = {p.id: p for p in CompetitiveExamPaper.all_objects.filter(competitive_exam=exam, is_active=True)}
    regs = {r.id: r for r in CompetitiveExamRegistration.all_objects.filter(
        competitive_exam=exam, pk__in=[e['registration_id'] for e in entries])}
    locked = set(CompetitiveExamResult.all_objects.filter(registration_id__in=regs, result_status__in=RESULT_LOCKED)
                 .values_list('registration_id', flat=True))
    errors = {}
    for index, entry in enumerate(entries):
        problems = {}
        reg, paper = regs.get(entry['registration_id']), papers.get(entry['paper_id'])
        if reg is None:
            problems['registration_id'] = ['Registration not found in this exam.']
        elif reg.registration_status not in ('APPROVED', 'APPEARED', 'ABSENT'):
            problems['registration_id'] = [f'The registration is {reg.registration_status}.']
        elif reg.id in locked:
            problems['registration_id'] = ['The result is verified / published; use a result correction.']
        if paper is None:
            problems['paper_id'] = ['Paper not found in this exam.']
        absent, marks = entry.get('is_absent', False), entry.get('marks_obtained')
        if paper is not None and not absent:
            low = -paper.total_marks if paper.negative_marking > 0 else Decimal('0')
            if marks is None:
                problems['marks_obtained'] = ['Marks are required unless the student was absent.']
            elif not low <= marks <= paper.total_marks:
                problems['marks_obtained'] = [f'Marks must be between {low} and {paper.total_marks}.']
        if absent and marks is not None:
            problems['marks_obtained'] = ['An absent student has no marks.']
        if problems:
            errors[str(index)] = problems
    if errors:
        raise ServiceError('Validation failed.', errors=errors)
    user = actor_of(request)
    saved = []
    with transaction.atomic():
        for entry in entries:
            row, _ = CompetitiveExamPaperResult.objects.update_or_create(
                registration_id=entry['registration_id'], paper_id=entry['paper_id'],
                defaults={'school_id': exam.school_id, 'is_absent': entry.get('is_absent', False),
                          'marks_obtained': None if entry.get('is_absent') else entry.get('marks_obtained'),
                          'entered_by': user})
            saved.append(row)
    return saved


# ---------------------------------------------------------------------------
# Results
# ---------------------------------------------------------------------------
def _grade(exam, percentage):
    if percentage is None:
        return ''
    for rule in sorted(exam.grading_rules or [], key=lambda r: -Decimal(str(r['min_percentage']))):
        if percentage >= Decimal(str(rule['min_percentage'])):
            return str(rule['grade'])[:10]
    return ''


def compute(exam):
    """
    Totals for every approved registration. Returns (rows, incomplete):
    rows: {registration, total, obtained, percentage, grade, qualification, paper_marks}
    incomplete: [{registration_id, missing_papers}] - never given a result.
    """
    papers = list(CompetitiveExamPaper.all_objects.filter(competitive_exam=exam, is_active=True)
                  .order_by('sequence', 'id'))
    if not papers:
        raise ServiceError('The exam has no papers.', status_code=http.HTTP_409_CONFLICT)
    regs = list(CompetitiveExamRegistration.all_objects.filter(
        competitive_exam=exam, registration_status__in=('APPROVED', 'APPEARED', 'ABSENT')).order_by('id'))
    marks = {}
    for row in CompetitiveExamPaperResult.all_objects.filter(registration__in=regs):
        marks[(row.registration_id, row.paper_id)] = row
    total = sum((p.total_marks for p in papers), Decimal('0'))
    rows, incomplete = [], []
    for reg in regs:
        entered = [marks.get((reg.id, p.id)) for p in papers]
        missing = [p.paper_name for p, m in zip(papers, entered) if m is None]
        if missing:
            incomplete.append({'registration_id': reg.id, 'student': reg.student_id, 'missing_papers': missing})
            continue
        all_absent = all(m.is_absent for m in entered)
        obtained = sum((m.marks_obtained or Decimal('0') for m in entered), Decimal('0'))
        percentage = q2(obtained * 100 / total) if total else None
        if all_absent:
            qualification = 'ABSENT'
        elif exam.qualifying_marks is None and all(p.qualifying_marks is None for p in papers):
            qualification = 'PENDING'      # no rule configured: decided externally
        else:
            ok = exam.qualifying_marks is None or obtained >= exam.qualifying_marks
            for p, m in zip(papers, entered):
                if p.qualifying_marks is not None and (m.is_absent or (m.marks_obtained or 0) < p.qualifying_marks):
                    ok = False
            qualification = 'QUALIFIED' if ok else 'NOT_QUALIFIED'
        rows.append({'registration': reg, 'total': q2(total), 'obtained': None if all_absent else q2(obtained),
                     'percentage': None if all_absent else percentage,
                     'grade': '' if all_absent else _grade(exam, percentage), 'qualification': qualification,
                     'paper_marks': [None if m.is_absent else (m.marks_obtained or Decimal('0')) for m in entered]})
    assign_ranks(rows)
    return rows, incomplete


def assign_ranks(rows):
    """
    School merit rank (documented tie-break):
      1. higher total obtained marks
      2. then higher marks in the papers in paper order (sequence)
      3. still equal -> the same rank (1, 2, 2, 4)
    Absent students get no rank.
    """
    ranked = [r for r in rows if r['obtained'] is not None]
    key = (lambda r: (r['obtained'], tuple(m if m is not None else Decimal('-1e9') for m in r['paper_marks'])))
    ranked.sort(key=key, reverse=True)
    previous, rank = None, 0
    for position, row in enumerate(ranked, start=1):
        current = key(row)
        if current != previous:
            rank = position
        row['rank'] = rank
        previous = current
    for row in rows:
        row.setdefault('rank', None)


def calculate_results(request, exam, dry_run=False):
    """Create / refresh DRAFT results. VERIFIED / PUBLISHED / CORRECTED / WITHHELD are never touched."""
    require_manage(request, exam)
    rows, incomplete = compute(exam)
    existing = {r.registration_id: r for r in CompetitiveExamResult.all_objects.filter(competitive_exam=exam)}
    preview, skipped = [], []
    for row in rows:
        reg = row['registration']
        current = existing.get(reg.id)
        locked = current is not None and current.result_status != 'DRAFT'
        preview.append({'registration_id': reg.id, 'student': reg.student_id,
                        'student_name': reg.student_name_snapshot, 'total_marks': row['total'],
                        'obtained_marks': row['obtained'], 'percentage': row['percentage'], 'grade': row['grade'],
                        'school_rank': row['rank'], 'qualification_status': row['qualification'],
                        'result_status': current.result_status if current else 'DRAFT',
                        'will_update': not locked})
        if locked:
            skipped.append(reg.id)
    if dry_run:
        return preview, incomplete, skipped
    ensure_writable(exam.academic_year, 'competitive exam results')
    with transaction.atomic():
        for row in rows:
            reg = row['registration']
            if reg.id in skipped:
                continue
            values = {'school_id': exam.school_id, 'academic_year': exam.academic_year, 'competitive_exam': exam,
                      'student_id': reg.student_id, 'total_marks': row['total'], 'obtained_marks': row['obtained'],
                      'percentage': row['percentage'], 'grade': row['grade'], 'school_rank': row['rank'],
                      'qualification_status': row['qualification'], 'source': 'COMPUTED'}
            CompetitiveExamResult.objects.update_or_create(registration=reg, defaults=values)
            new_status = 'ABSENT' if row['qualification'] == 'ABSENT' else 'APPEARED'
            if reg.registration_status != new_status:
                reg.registration_status = new_status
                reg.save(update_fields=['registration_status', 'updated_at'])
    return preview, incomplete, skipped


def _move(exam, user, from_status, to_status, extra=None):
    ensure_writable(exam.academic_year, 'competitive exam results')
    queryset = CompetitiveExamResult.all_objects.filter(competitive_exam=exam, result_status=from_status)
    ids = list(queryset.values_list('id', flat=True))
    now = timezone.now()
    with transaction.atomic():
        for result in CompetitiveExamResult.all_objects.filter(pk__in=ids):
            result.result_status = to_status
            if to_status == 'VERIFIED':
                result.verified_by, result.verified_at = user, now
            if to_status == 'PUBLISHED':
                result.published_by, result.published_at = user, now
            result.save()
        if extra:
            extra()
    return ids


def verify_results(exam, user):
    ids = _move(exam, user, 'DRAFT', 'VERIFIED')
    if not ids:
        raise ServiceError('No DRAFT result to verify. Calculate the results first.',
                           status_code=http.HTTP_409_CONFLICT)
    return ids


def publish_results(exam, user):
    if exam.status not in ('COMPLETED', 'RESULT_PUBLISHED'):
        raise ServiceError('Mark the exam COMPLETED before publishing results.', status_code=http.HTTP_409_CONFLICT)

    def mark_exam():
        exam.status = 'RESULT_PUBLISHED'
        exam.result_date = exam.result_date or timezone.localdate()
        exam.save(update_fields=['status', 'result_date', 'updated_at'])
    ids = _move(exam, user, 'VERIFIED', 'PUBLISHED', mark_exam)
    if not ids:
        raise ServiceError('No VERIFIED result to publish.', status_code=http.HTTP_409_CONFLICT)
    return ids


SNAPSHOT_FIELDS = ('total_marks', 'obtained_marks', 'percentage', 'grade', 'school_rank', 'taluka_rank',
                   'district_rank', 'division_rank', 'state_rank', 'national_rank', 'external_rank_source',
                   'external_result_reference', 'qualification_status', 'merit_status', 'result_status', 'remarks',
                   'version')


def snapshot(result):
    data = {key: getattr(result, key) for key in SNAPSHOT_FIELDS}
    data['paper_marks'] = {str(r.paper_id): {'marks_obtained': r.marks_obtained, 'is_absent': r.is_absent}
                           for r in CompetitiveExamPaperResult.all_objects.filter(registration=result.registration)}
    return _jsonable(data)


def _jsonable(value):
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, dict):
        return {k: _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    if hasattr(value, 'isoformat'):
        return value.isoformat()
    return value


EXTERNAL_RANKS = ('taluka_rank', 'district_rank', 'division_rank', 'state_rank', 'national_rank')


def correct_result(request, result, data):
    """Published result correction: reason required, previous version kept, ranks recalculated."""
    require_admin(request)
    if result.result_status not in ('PUBLISHED', 'CORRECTED'):
        raise ServiceError('Only a published result is corrected; DRAFT marks are edited directly.',
                           status_code=http.HTTP_409_CONFLICT)
    from school_attendance.closed_year import closed_year_override
    exam, user = result.competitive_exam, actor_of(request)
    reason = data['reason'].strip()
    if exam.academic_year.is_locked and user_role(request) != 'SUPERADMIN':
        ensure_writable(exam.academic_year, 'results')
    before = snapshot(result)
    changed = []
    context = closed_year_override(reason) if exam.academic_year.is_locked else _nullcontext()
    with context, transaction.atomic():
        for entry in data.get('paper_marks') or []:
            paper = CompetitiveExamPaper.all_objects.filter(pk=entry['paper_id'], competitive_exam=exam).first()
            if paper is None:
                raise field_error('paper_marks', f'Paper {entry["paper_id"]} is not part of this exam.')
            absent, marks = entry.get('is_absent', False), entry.get('marks_obtained')
            low = -paper.total_marks if paper.negative_marking > 0 else Decimal('0')
            if not absent and (marks is None or not low <= marks <= paper.total_marks):
                raise field_error('paper_marks', f'Marks for {paper.paper_name} must be between {low} and '
                                                 f'{paper.total_marks}.')
            CompetitiveExamPaperResult.objects.update_or_create(
                registration=result.registration, paper=paper,
                defaults={'school_id': exam.school_id, 'is_absent': absent,
                          'marks_obtained': None if absent else marks, 'entered_by': user})
            changed.append(f'paper:{paper.id}')
        if data.get('paper_marks'):
            rows, _ = compute(exam)
            mine = next((r for r in rows if r['registration'].id == result.registration_id), None)
            if mine:
                result.total_marks, result.obtained_marks = mine['total'], mine['obtained']
                result.percentage, result.grade = mine['percentage'], mine['grade']
                result.qualification_status = mine['qualification']
                changed += ['total_marks', 'obtained_marks', 'percentage', 'grade']
        for key in ('qualification_status', 'merit_status', 'remarks', 'grade') + EXTERNAL_RANKS + (
                'external_result_reference',):
            if key in data and data[key] != getattr(result, key):
                setattr(result, key, data[key])
                changed.append(key)
        if any(key in data for key in EXTERNAL_RANKS) and not (result.external_result_reference or '').strip():
            raise field_error('external_result_reference', 'External ranks need the external result reference.')
        if not changed:
            raise ServiceError('Nothing to correct.', errors={'reason': ['No field differs from the result.']})
        result.version += 1
        result.result_status = 'CORRECTED'
        result.save()
        CompetitiveExamResultRevision.objects.create(
            school_id=result.school_id, result=result, version=result.version - 1, previous_snapshot=before,
            changed_fields=sorted(set(changed)), reason=reason, corrected_by=user)
        if data.get('paper_marks'):
            rerank(exam, user, f'School rank recalculated after the correction of result {result.id}.',
                   skip_id=result.id)
    return result


class _nullcontext:
    def __enter__(self):
        return None

    def __exit__(self, *exc):
        return False


def rerank(exam, user, reason, skip_id=None):
    """
    Recalculate school ranks of every result; other published results whose rank changes get a
    revision row (the corrected result itself, skip_id, already has one).
    """
    rows, _ = compute(exam)
    by_reg = {r['registration'].id: r['rank'] for r in rows}
    for result in CompetitiveExamResult.all_objects.filter(competitive_exam=exam):
        new_rank = by_reg.get(result.registration_id)
        if new_rank != result.school_rank:
            if result.pk != skip_id and result.result_status in ('PUBLISHED', 'CORRECTED'):
                CompetitiveExamResultRevision.objects.create(
                    school_id=result.school_id, result=result, version=result.version,
                    previous_snapshot=snapshot(result), changed_fields=['school_rank'], reason=reason,
                    corrected_by=user)
                result.version += 1
                result.result_status = 'CORRECTED'
            result.school_rank = new_rank
            result.save()


def set_external(request, registration, data):
    """External (officially published) result: ranks only with a verifiable external reference."""
    require_admin(request)
    exam = registration.competitive_exam
    ensure_writable(exam.academic_year, 'competitive exam results')
    if not (data.get('external_result_reference') or '').strip():
        raise field_error('external_result_reference', 'The external result reference (letter / URL / list number) '
                                                       'is required.')
    result = CompetitiveExamResult.all_objects.filter(registration=registration).first()
    if result is not None and result.result_status in ('PUBLISHED', 'CORRECTED', 'WITHHELD'):
        raise ServiceError('The result is published; use result/correct/.', status_code=http.HTTP_409_CONFLICT)
    for key in ('obtained_marks', 'total_marks'):
        if data.get(key) is not None and data[key] < 0:
            raise field_error(key, 'Marks cannot be negative.')
    if data.get('obtained_marks') is not None and data.get('total_marks') is not None \
            and data['obtained_marks'] > data['total_marks']:
        raise field_error('obtained_marks', 'Obtained marks cannot exceed total marks.')
    values = {'school_id': exam.school_id, 'academic_year': exam.academic_year, 'competitive_exam': exam,
              'student_id': registration.student_id, 'source': 'EXTERNAL',
              'external_result_reference': data['external_result_reference'].strip(),
              'external_rank_source': (data.get('external_rank_source') or data['external_result_reference']).strip()}
    for key in ('obtained_marks', 'total_marks', 'qualification_status', 'merit_status', 'remarks',
                'grade') + EXTERNAL_RANKS:
        if key in data:
            values[key] = data[key]
    if values.get('obtained_marks') is not None and values.get('total_marks'):
        values['percentage'] = q2(values['obtained_marks'] * 100 / values['total_marks'])
    with transaction.atomic():
        result, _ = CompetitiveExamResult.objects.update_or_create(registration=registration, defaults=values)
    return result


def withhold(request, result, reason):
    require_admin(request)
    ensure_writable(result.academic_year, 'competitive exam results')
    if result.result_status == 'WITHHELD':
        return result
    before = snapshot(result)
    with transaction.atomic():
        CompetitiveExamResultRevision.objects.create(
            school_id=result.school_id, result=result, version=result.version, previous_snapshot=before,
            changed_fields=['result_status'], reason=reason, corrected_by=actor_of(request))
        result.result_status, result.version = 'WITHHELD', result.version + 1
        result.save()
    return result


def merit_list(exam, published_only=True):
    results = CompetitiveExamResult.all_objects.filter(competitive_exam=exam, school_rank__isnull=False) \
        .select_related('registration')
    if published_only:
        results = results.filter(result_status__in=VISIBLE_TO_STUDENT)
    return results.order_by('school_rank', 'registration__student_name_snapshot')


def visible_results(request, queryset):
    role = user_role(request)
    if role == 'STUDENT':
        own = getattr(getattr(request.user, 'profile', None), 'pk', None)
        return queryset.filter(student_id=own, result_status__in=VISIBLE_TO_STUDENT)
    if role == 'TEACHER':
        return queryset.filter(competitive_exam__coordinator_id=own_teacher_id(request))
    return queryset


# ---------------------------------------------------------------------------
# Achievements
# ---------------------------------------------------------------------------
def save_achievement(request, year, student, data, achievement=None, certificate=None):
    from school_attendance.exports import validate_upload
    ensure_writable(year, 'achievements')
    if student.school_id != year.school_id:
        raise field_error('student_id', 'The student belongs to another school.')
    exam = None
    if data.get('competitive_exam_id'):
        exam = CompetitiveExam.all_objects.filter(pk=data['competitive_exam_id']).first()
        if exam is None or exam.school_id != year.school_id or exam.academic_year_id != year.id:
            raise field_error('competitive_exam_id', 'The exam must belong to the same school and academic year.')
        if not CompetitiveExamRegistration.all_objects.filter(competitive_exam=exam, student=student).exists():
            raise field_error('student_id', 'The student is not registered for this exam.')
    if data.get('achievement_type') == 'SCHOLARSHIP' and data.get('scholarship_amount') is None and achievement is None:
        raise field_error('scholarship_amount', 'Give the scholarship amount (0 if not monetary).')
    number = (data.get('certificate_number') or '').strip()
    if number and CompetitiveExamAchievement.all_objects.filter(school_id=year.school_id, certificate_number=number) \
            .exclude(pk=getattr(achievement, 'pk', None)).exists():
        raise ServiceError('This certificate number is already used.', status_code=http.HTTP_409_CONFLICT,
                           errors={'certificate_number': ['Already used.']})
    if certificate is not None:
        validate_upload(certificate, 'certificate_file')
    achievement = achievement or CompetitiveExamAchievement(school_id=year.school_id, academic_year=year,
                                                            student=student, created_by=actor_of(request))
    for key in ('achievement_type', 'award_name', 'award_level', 'rank', 'scholarship_amount', 'achievement_date',
                'remarks', 'is_active'):
        if key in data:
            setattr(achievement, key, data[key])
    achievement.certificate_number = number if 'certificate_number' in data or achievement.pk is None \
        else achievement.certificate_number
    if exam is not None:
        achievement.competitive_exam = exam
        achievement.result = CompetitiveExamResult.all_objects.filter(competitive_exam=exam, student=student).first()
    if certificate is not None:
        achievement.certificate_file = certificate
    achievement.save()
    return achievement


# ---------------------------------------------------------------------------
# History, reports, dashboard
# ---------------------------------------------------------------------------
def student_history(request, student, year=None):
    regs = CompetitiveExamRegistration.all_objects.filter(student=student).select_related(
        'competitive_exam', 'competitive_exam__exam_master', 'academic_year')
    if year is not None:
        regs = regs.filter(academic_year=year)
    results = {r.registration_id: r for r in CompetitiveExamResult.all_objects.filter(registration__in=regs)}
    student_view = user_role(request) == 'STUDENT'
    rows = []
    for reg in regs.order_by('academic_year__year_range', 'id'):
        result = results.get(reg.id)
        if result is not None and student_view and result.result_status not in VISIBLE_TO_STUDENT:
            result = None
        rows.append({
            'registration_id': reg.id, 'academic_year_id': reg.academic_year_id,
            'academic_year': reg.academic_year.year_range, 'competitive_exam_id': reg.competitive_exam_id,
            'exam_name': reg.competitive_exam.exam_master.exam_name, 'exam_title': reg.competitive_exam.exam_title,
            'exam_level': reg.competitive_exam.exam_level, 'standard': reg.standard_snapshot,
            'division': reg.division_snapshot, 'registration_status': reg.registration_status,
            'result': None if result is None else {
                'obtained_marks': result.obtained_marks, 'total_marks': result.total_marks,
                'percentage': result.percentage, 'grade': result.grade, 'school_rank': result.school_rank,
                'district_rank': result.district_rank, 'state_rank': result.state_rank,
                'national_rank': result.national_rank, 'qualification_status': result.qualification_status,
                'result_status': result.result_status},
        })
    achievements = CompetitiveExamAchievement.all_objects.filter(student=student, is_active=True) \
        .select_related('academic_year')
    if year is not None:
        achievements = achievements.filter(academic_year=year)
    return rows, [{'id': a.id, 'academic_year': a.academic_year.year_range, 'achievement_type': a.achievement_type,
                   'award_name': a.award_name, 'award_level': a.award_level, 'rank': a.rank,
                   'scholarship_amount': a.scholarship_amount, 'certificate_number': a.certificate_number,
                   'has_certificate': bool(a.certificate_file), 'achievement_date': a.achievement_date}
                  for a in achievements]


def year_report(school_id, year):
    exams = CompetitiveExam.all_objects.filter(school_id=school_id, academic_year=year).select_related('exam_master')
    reg_counts = {}
    for row in (CompetitiveExamRegistration.all_objects.filter(competitive_exam__in=exams).order_by()
                .values('competitive_exam_id', 'registration_status').annotate(n=Count('id'))):
        reg_counts.setdefault(row['competitive_exam_id'], {})[row['registration_status']] = row['n']
    res_counts = {}
    for row in (CompetitiveExamResult.all_objects.filter(competitive_exam__in=exams).order_by()
                .values('competitive_exam_id', 'qualification_status', 'result_status').annotate(n=Count('id'))):
        bucket = res_counts.setdefault(row['competitive_exam_id'], {'qualified': 0, 'published': 0, 'results': 0})
        bucket['results'] += row['n']
        if row['qualification_status'] == 'QUALIFIED':
            bucket['qualified'] += row['n']
        if row['result_status'] in VISIBLE_TO_STUDENT:
            bucket['published'] += row['n']
    rows = []
    for exam in exams.order_by('exam_date', 'id'):
        regs, res = reg_counts.get(exam.id, {}), res_counts.get(exam.id)
        registered = sum(n for s, n in regs.items() if s not in ('CANCELLED', 'REJECTED'))
        rows.append({'competitive_exam_id': exam.id, 'exam_name': exam.exam_master.exam_name,
                     'exam_title': exam.exam_title, 'exam_level': exam.exam_level, 'exam_date': exam.exam_date,
                     'status': exam.status, 'registered': registered, 'appeared': regs.get('APPEARED', 0),
                     'absent': regs.get('ABSENT', 0),
                     # None = no result recorded yet (not the same as 0 qualified)
                     'qualified': res['qualified'] if res else None,
                     'published_results': res['published'] if res else None})
    scholarships = CompetitiveExamAchievement.all_objects.filter(school_id=school_id, academic_year=year,
                                                                 achievement_type='SCHOLARSHIP', is_active=True)
    return rows, {'count': scholarships.count(),
                  'total_amount': sum((a.scholarship_amount or 0 for a in scholarships), Decimal('0'))}


def dashboard(school_id, year):
    exams = CompetitiveExam.all_objects.filter(school_id=school_id)
    if year is not None:
        exams = exams.filter(academic_year=year)
    today = timezone.localdate()
    regs = CompetitiveExamRegistration.all_objects.filter(competitive_exam__in=exams)
    results = CompetitiveExamResult.all_objects.filter(competitive_exam__in=exams)
    achievements = CompetitiveExamAchievement.all_objects.filter(school_id=school_id, achievement_type='SCHOLARSHIP',
                                                                 is_active=True)
    if year is not None:
        achievements = achievements.filter(academic_year=year)
    return {
        'academic_year_id': year.id if year else None,
        'total_examinations': exams.exclude(status='CANCELLED').count(),
        'upcoming_examinations': exams.filter(exam_date__gte=today, exam_date__lte=today + timedelta(days=60))
        .exclude(status='CANCELLED').count(),
        'registered_students': regs.exclude(registration_status__in=('CANCELLED', 'REJECTED')).count(),
        'appeared_students': regs.filter(registration_status='APPEARED').count(),
        'qualified_students': results.filter(qualification_status='QUALIFIED',
                                             result_status__in=VISIBLE_TO_STUDENT).count(),
        'published_results': results.filter(result_status__in=VISIBLE_TO_STUDENT).count(),
        'pending_results': results.filter(result_status__in=('DRAFT', 'VERIFIED')).count()
        + regs.filter(registration_status='APPROVED', result__isnull=True).count(),
        'scholarship_achievements': achievements.count(),
    }


def int_ids(values):
    return [i for i in (int_or_none(v) for v in values or []) if i is not None]
