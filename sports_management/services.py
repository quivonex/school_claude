"""
Batch 9: sports, grounds, teams, tournaments, matches, results and awards.

Rules (views only parse input and format replies):
  - everything belongs to one school; year-bound rows to an academic year (closed = read-only)
  - ground bookings: valid times, ground available, no maintenance window, no overlap with a
    CONFIRMED booking - checked under a row lock on the ground (concurrency safe)
  - a match with a ground always owns a booking, so match schedules and bookings never disagree
  - teams: external opponents are never linked to students; a player once per team;
    removing a player only changes membership_status (history kept); unique jersey per team
  - scores are validated by the sport's scoring_format (goals, runs/wickets, points, sets,
    time, distance, rank, custom); draws / ties never need a winner
  - results: DRAFT -> VERIFIED -> PUBLISHED -> CORRECTED (reason + revision row)
  - standings are calculated only from published results, with the tournament's own points
    and tie-break order
  - winners must be approved participants of the tournament
"""
import itertools
import math
import re
from datetime import date, datetime, timedelta
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.utils import timezone
from rest_framework import status as http

from marksheet.services import (actor_of, ensure_writable, field_error, is_admin_role, own_teacher_id,
                                user_role)
from school_attendance.api import ServiceError

from .models import (Ground, GroundBooking, GroundMaintenance, MatchParticipant, MatchResult, MatchResultRevision,
                     SportMaster, SportsAchievement, SportsMatch, SportsTeam, TeamMember, Tournament, TournamentAward,
                     TournamentIndividualRegistration, TournamentRosterEntry, TournamentTeamRegistration)

TIE_BREAKERS = ('points', 'score_difference', 'score_for', 'wins', 'head_to_head')
DEFAULT_TIE_BREAKERS = ['points', 'score_difference', 'score_for', 'wins']
TOURNAMENT_FLOW = {
    'DRAFT': ('REGISTRATION_OPEN', 'SCHEDULED', 'CANCELLED'),
    'REGISTRATION_OPEN': ('SCHEDULED', 'CANCELLED'),
    'SCHEDULED': ('REGISTRATION_OPEN', 'IN_PROGRESS', 'CANCELLED'),
    'IN_PROGRESS': ('COMPLETED', 'CANCELLED'),
    'COMPLETED': ('RESULT_PUBLISHED', 'IN_PROGRESS'),
    'RESULT_PUBLISHED': (),
    'CANCELLED': (),
}
VISIBLE_RESULTS = ('PUBLISHED', 'CORRECTED')
POSITION_OF = {'WINNER': 1, 'RUNNER_UP': 2, 'THIRD_PLACE': 3}
ACTIVE_MATCH = ('SCHEDULED', 'IN_PROGRESS', 'COMPLETED')


def _name(student):
    return ' '.join(p for p in (student.first_name, student.last_name) if p).strip()


def require_admin(request):
    if not is_admin_role(request):
        raise ServiceError('Only an admin can do this.', status_code=http.HTTP_403_FORBIDDEN)


def can_manage_tournament(request, tournament):
    if is_admin_role(request):
        return True
    return (tournament is not None and user_role(request) == 'TEACHER' and tournament.coordinator_id
            and tournament.coordinator_id == own_teacher_id(request))


def can_manage_team(request, team):
    if is_admin_role(request):
        return True
    return user_role(request) == 'TEACHER' and team.coach_id and team.coach_id == own_teacher_id(request)


def require(condition, message='You are not allowed to manage this.'):
    if not condition:
        raise ServiceError(message, status_code=http.HTTP_403_FORBIDDEN)


def same_school(field, obj, school_id, what):
    if obj is not None and obj.school_id != school_id:
        raise field_error(field, f'The {what} belongs to another school.')


def _save(obj, conflict_field, conflict_msg):
    try:
        with transaction.atomic():
            obj.save()
    except IntegrityError:
        raise ServiceError(conflict_msg, status_code=http.HTTP_409_CONFLICT, errors={conflict_field: [conflict_msg]})
    return obj


# ===================================================================================
# Sports master and grounds
# ===================================================================================
SPORT_FIELDS = ('sport_name', 'sport_category', 'participation_type', 'scoring_format', 'minimum_players',
                'maximum_players', 'description', 'rules', 'is_active')


def save_sport(school_id, data, user, sport=None):
    code = (data['sport_code'] if 'sport_code' in data else sport.sport_code).strip().upper()
    low = data.get('minimum_players', getattr(sport, 'minimum_players', 1))
    high = data.get('maximum_players', getattr(sport, 'maximum_players', 1))
    if low < 1 or high < low:
        raise field_error('maximum_players', 'maximum_players must be at least minimum_players (>= 1).')
    if SportMaster.all_objects.filter(school_id=school_id, sport_code__iexact=code).exclude(
            pk=getattr(sport, 'pk', None)).exists():
        raise ServiceError('This sport code already exists.', status_code=http.HTTP_409_CONFLICT,
                           errors={'sport_code': [f'{code} is already used.']})
    sport = sport or SportMaster(school_id=school_id, created_by=user)
    for key in SPORT_FIELDS:
        if key in data:
            setattr(sport, key, data[key])
    sport.sport_code = code
    return _save(sport, 'sport_code', 'This sport code already exists.')


GROUND_FIELDS = ('ground_name', 'ground_type', 'location', 'address', 'capacity', 'facilities',
                 'availability_status', 'description', 'is_active')


def save_ground(school_id, data, user, ground=None, image=None):
    from school_attendance.exports import validate_upload
    code = (data['ground_code'] if 'ground_code' in data else ground.ground_code).strip().upper()
    if Ground.all_objects.filter(school_id=school_id, ground_code__iexact=code).exclude(
            pk=getattr(ground, 'pk', None)).exists():
        raise ServiceError('This ground code already exists.', status_code=http.HTTP_409_CONFLICT,
                           errors={'ground_code': [f'{code} is already used.']})
    sports = None
    if 'supported_sport_ids' in data:
        sports = list(SportMaster.all_objects.filter(pk__in=data['supported_sport_ids'], school_id=school_id))
        if len(sports) != len(set(data['supported_sport_ids'])):
            raise field_error('supported_sport_ids', 'Every sport must exist in this school.')
    if image is not None:
        validate_upload(image, 'ground_image', kinds=('image',))
    ground = ground or Ground(school_id=school_id, created_by=user)
    for key in GROUND_FIELDS:
        if key in data:
            setattr(ground, key, data[key])
    ground.ground_code = code
    if image is not None:
        ground.ground_image = image
    with transaction.atomic():
        _save(ground, 'ground_code', 'This ground code already exists.')
        if sports is not None:
            ground.supported_sports.set(sports)
    return ground


def _overlap(qs, start, end):
    return qs.filter(start_time__lt=end, end_time__gt=start)


def maintenance_on(ground, day):
    return GroundMaintenance.all_objects.filter(ground=ground, status='SCHEDULED', start_date__lte=day,
                                                end_date__gte=day).first()


def availability(ground, day, start=None, end=None):
    """What blocks the ground on a day (and optionally a time slot)."""
    bookings = GroundBooking.all_objects.filter(ground=ground, booking_date=day, booking_status='CONFIRMED')
    clashes = _overlap(bookings, start, end) if start and end else bookings
    window = maintenance_on(ground, day)
    reasons = []
    if not ground.is_active:
        reasons.append('The ground is deactivated.')
    if ground.availability_status != 'AVAILABLE':
        reasons.append(f'The ground is {ground.availability_status.lower()}.')
    if window is not None:
        reasons.append(f'Maintenance from {window.start_date} to {window.end_date}: {window.reason}')
    if start and end and clashes.exists():
        reasons.append('The slot overlaps a confirmed booking.')
    return {
        'ground_id': ground.id, 'date': day, 'available': not reasons, 'reasons': reasons,
        'bookings': [{'id': b.id, 'start_time': b.start_time, 'end_time': b.end_time,
                      'booking_purpose': b.booking_purpose, 'tournament_id': b.tournament_id}
                     for b in bookings.order_by('start_time')],
    }


def add_maintenance(ground, data, user):
    if data['start_date'] > data['end_date']:
        raise field_error('end_date', 'The end date must be on or after the start date.')
    window = GroundMaintenance.objects.create(school_id=ground.school_id, ground=ground, start_date=data['start_date'],
                                              end_date=data['end_date'], reason=data.get('reason') or '',
                                              created_by=user)
    clashes = GroundBooking.all_objects.filter(ground=ground, booking_status__in=('CONFIRMED', 'PENDING'),
                                               booking_date__gte=window.start_date, booking_date__lte=window.end_date)
    return window, list(clashes.values('id', 'booking_date', 'start_time', 'end_time', 'booking_purpose'))


def _check_slot(day, start, end, year):
    errors = {}
    if start >= end:
        errors['end_time'] = ['The end time must be after the start time.']
    if year is not None and year.start_date and year.end_date and not (year.start_date <= day <= year.end_date):
        errors['booking_date'] = [f'The date must be inside academic year {year.year_range}.']
    if errors:
        raise ServiceError('Validation failed.', errors=errors)


def book(ground, year, day, start, end, user, purpose='PRACTICE', sport=None, tournament=None, remarks='',
         booking_status='CONFIRMED', exclude_ids=()):
    """Concurrency-safe booking: the ground row is locked while overlaps are checked."""
    ensure_writable(year, 'ground bookings')
    _check_slot(day, start, end, year)
    with transaction.atomic():
        ground = Ground.all_objects.select_for_update().get(pk=ground.pk)
        info = availability(ground, day)
        blocking = [r for r in info['reasons'] if 'overlaps' not in r]
        if blocking:
            raise ServiceError('The ground cannot be booked.', status_code=http.HTTP_409_CONFLICT,
                               errors={'ground_id': blocking})
        if booking_status == 'CONFIRMED':
            clash = _overlap(GroundBooking.all_objects.filter(ground=ground, booking_date=day,
                                                              booking_status='CONFIRMED'), start, end) \
                .exclude(pk__in=exclude_ids).first()
            if clash is not None:
                raise ServiceError('The slot overlaps a confirmed booking.', status_code=http.HTTP_409_CONFLICT,
                                   errors={'start_time': [f'Booked {clash.start_time}-{clash.end_time} '
                                                          f'({clash.booking_purpose}).']})
        return GroundBooking.objects.create(
            school_id=ground.school_id, academic_year=year, ground=ground, sport=sport, tournament=tournament,
            booking_date=day, start_time=start, end_time=end, booking_purpose=purpose, booking_status=booking_status,
            booked_by=user, remarks=remarks or '')


def confirm_booking(booking, user):
    if booking.booking_status != 'PENDING':
        raise ServiceError('Only a PENDING booking can be confirmed.', status_code=http.HTTP_409_CONFLICT)
    ensure_writable(booking.academic_year, 'ground bookings')
    with transaction.atomic():
        ground = Ground.all_objects.select_for_update().get(pk=booking.ground_id)
        clash = _overlap(GroundBooking.all_objects.filter(ground=ground, booking_date=booking.booking_date,
                                                          booking_status='CONFIRMED'),
                         booking.start_time, booking.end_time).exclude(pk=booking.pk).first()
        if clash is not None:
            raise ServiceError('The slot overlaps a confirmed booking.', status_code=http.HTTP_409_CONFLICT,
                               errors={'start_time': [f'Booked {clash.start_time}-{clash.end_time}.']})
        if maintenance_on(ground, booking.booking_date):
            raise ServiceError('The ground is under maintenance on that date.', status_code=http.HTTP_409_CONFLICT)
        booking.booking_status = 'CONFIRMED'
        booking.save(update_fields=['booking_status', 'updated_at'])
    return booking


def cancel_booking(booking, remarks):
    ensure_writable(booking.academic_year, 'ground bookings')
    if booking.booking_status in ('CANCELLED', 'COMPLETED'):
        raise ServiceError(f'A {booking.booking_status} booking cannot be cancelled.',
                           status_code=http.HTTP_409_CONFLICT)
    if SportsMatch.all_objects.filter(booking=booking).exclude(match_status__in=('CANCELLED', 'POSTPONED')).exists():
        raise ServiceError('This booking belongs to a scheduled match; reschedule or cancel the match.',
                           status_code=http.HTTP_409_CONFLICT)
    booking.booking_status = 'CANCELLED'
    booking.remarks = '; '.join(p for p in (booking.remarks, remarks) if p)
    booking.save(update_fields=['booking_status', 'remarks', 'updated_at'])
    return booking


def calendar(school_id, date_from, date_to, ground_id=None):
    bookings = GroundBooking.all_objects.filter(school_id=school_id, booking_date__gte=date_from,
                                                booking_date__lte=date_to).exclude(booking_status='CANCELLED') \
        .select_related('ground', 'sport', 'tournament')
    windows = GroundMaintenance.all_objects.filter(school_id=school_id, status='SCHEDULED', start_date__lte=date_to,
                                                   end_date__gte=date_from).select_related('ground')
    if ground_id:
        bookings, windows = bookings.filter(ground_id=ground_id), windows.filter(ground_id=ground_id)
    matches = {m.booking_id: m for m in SportsMatch.all_objects.filter(booking__in=bookings)}
    days = {}
    for b in bookings.order_by('booking_date', 'ground__ground_name', 'start_time'):
        match = matches.get(b.id)
        days.setdefault(b.booking_date.isoformat(), []).append({
            'booking_id': b.id, 'ground_id': b.ground_id, 'ground_name': b.ground.ground_name,
            'start_time': b.start_time, 'end_time': b.end_time, 'booking_purpose': b.booking_purpose,
            'booking_status': b.booking_status, 'sport': b.sport.sport_name if b.sport_id else None,
            'tournament': b.tournament.tournament_name if b.tournament_id else None,
            'match_id': match.id if match else None})
    return {'days': days, 'maintenance': [{'id': w.id, 'ground_id': w.ground_id, 'ground_name': w.ground.ground_name,
                                           'start_date': w.start_date, 'end_date': w.end_date, 'reason': w.reason}
                                          for w in windows]}


def ground_utilization(school_id, date_from, date_to):
    rows = []
    span_days = (date_to - date_from).days + 1
    for ground in Ground.all_objects.filter(school_id=school_id).order_by('ground_name'):
        bookings = GroundBooking.all_objects.filter(ground=ground, booking_date__gte=date_from,
                                                    booking_date__lte=date_to,
                                                    booking_status__in=('CONFIRMED', 'COMPLETED'))
        hours, by_purpose = Decimal('0'), {}
        for b in bookings:
            length = Decimal((datetime.combine(date.min, b.end_time) - datetime.combine(date.min, b.start_time))
                             .seconds) / 3600
            hours += length
            by_purpose[b.booking_purpose] = by_purpose.get(b.booking_purpose, Decimal('0')) + length
        maintenance_days = 0
        for w in GroundMaintenance.all_objects.filter(ground=ground, status__in=('SCHEDULED', 'COMPLETED'),
                                                      start_date__lte=date_to, end_date__gte=date_from):
            maintenance_days += (min(w.end_date, date_to) - max(w.start_date, date_from)).days + 1
        rows.append({'ground_id': ground.id, 'ground_name': ground.ground_name, 'ground_type': ground.ground_type,
                     'bookings': bookings.count(), 'booked_hours': round(float(hours), 2),
                     'hours_by_purpose': {k: round(float(v), 2) for k, v in by_purpose.items()},
                     'days_in_period': span_days, 'maintenance_days': maintenance_days,
                     'matches': SportsMatch.all_objects.filter(booking__in=bookings).count()})
    return rows


# ===================================================================================
# Teams and players
# ===================================================================================
TEAM_FIELDS = ('team_name', 'team_category', 'external_institution', 'standard', 'division', 'house_name',
               'age_group', 'gender_category', 'external_coach_name', 'description', 'is_active')


def save_team(request, year, sport, data, team=None, logo=None):
    from school_attendance.exports import validate_upload
    ensure_writable(year, 'teams')
    same_school('sport_id', sport, year.school_id, 'sport')
    if sport.participation_type == 'INDIVIDUAL':
        raise field_error('sport_id', 'This sport is individual only; teams are not used.')

    def value(key):
        return data[key] if key in data else getattr(team, key, '')
    category = value('team_category') or 'SCHOOL'
    errors = {}
    if category in ('STANDARD', 'DIVISION') and not str(value('standard')).strip():
        errors['standard'] = ['A standard is required for standard / division teams.']
    if category == 'DIVISION' and not str(value('division')).strip():
        errors['division'] = ['A division is required for division teams.']
    if category == 'HOUSE' and not str(value('house_name')).strip():
        errors['house_name'] = ['A house name is required for house teams.']
    if category == 'AGE_GROUP' and not str(value('age_group')).strip():
        errors['age_group'] = ['An age group (e.g. Under 14) is required.']
    if category == 'EXTERNAL' and not str(value('external_institution')).strip():
        errors['external_institution'] = ['The opponent school / club name is required.']
    if team is not None and 'team_category' in data and (data['team_category'] == 'EXTERNAL') != team.is_external:
        errors['team_category'] = ['A team cannot switch between internal and external.']
    if errors:
        raise ServiceError('Validation failed.', errors=errors)
    code = (data['team_code'] if 'team_code' in data else team.team_code).strip().upper()
    if SportsTeam.all_objects.filter(school_id=year.school_id, academic_year=year, team_code__iexact=code) \
            .exclude(pk=getattr(team, 'pk', None)).exists():
        raise ServiceError('This team code already exists in the academic year.', status_code=http.HTTP_409_CONFLICT,
                           errors={'team_code': [f'{code} is already used.']})
    coach = None
    if data.get('coach_id'):
        from school_class_teacher.models import teacherProfile
        coach = teacherProfile.all_objects.filter(pk=data['coach_id']).first()
        if coach is None or coach.school_id != year.school_id:
            raise field_error('coach_id', 'The coach must be a teacher of the same school.')
    if logo is not None:
        validate_upload(logo, 'team_logo', kinds=('image',))
    team = team or SportsTeam(school_id=year.school_id, academic_year=year, sport=sport, created_by=actor_of(request))
    for key in TEAM_FIELDS:
        if key in data:
            setattr(team, key, data[key])
    team.team_code, team.is_external = code, category == 'EXTERNAL'
    if 'coach_id' in data:
        team.coach = coach
    if logo is not None:
        team.team_logo = logo
    return _save(team, 'team_code', 'This team code already exists in the academic year.')


def _age_limit(age_group):
    match = re.search(r'(\d+)', age_group or '')
    return int(match.group(1)) if match and re.search(r'(under|u)\s*-?\s*\d', age_group, re.I) else None


def player_eligibility(team, student):
    """(enrollment, reasons) for adding a student to an internal team."""
    from student_profile.enrollment_service import enrollment_for_year
    from student_profile.models import StudentEnrollment
    reasons = []
    if team.is_external:
        return None, ['External (opponent) teams cannot have school students.']
    if student.school_id != team.school_id:
        return None, ['The student belongs to another school.']
    if not student.is_active:
        reasons.append('The student is inactive.')
    year = team.academic_year
    enrollment = enrollment_for_year(student, year)
    if enrollment is None or enrollment.status not in StudentEnrollment.ACTIVE_STATUSES:
        reasons.append(f'The student is not studying in {year.year_range}.')
        return enrollment, reasons
    if team.team_category in ('STANDARD', 'DIVISION') and \
            enrollment.standard.strip().lower() != team.standard.strip().lower():
        reasons.append(f'This team is for standard {team.standard}.')
    if team.team_category == 'DIVISION' and enrollment.division.strip().lower() != team.division.strip().lower():
        reasons.append(f'This team is for division {team.division}.')
    gender = (student.gender or '').lower()
    if team.gender_category == 'BOYS' and gender == 'female' or team.gender_category == 'GIRLS' and gender == 'male':
        reasons.append(f'This is a {team.gender_category.lower()} team.')
    limit = _age_limit(team.age_group)
    if limit and student.date_of_birth:
        # Age on the first day of the academic year (or 1 June of its first year).
        cutoff = year.start_date or date(int(year.year_range[:4]), 6, 1)
        age = cutoff.year - student.date_of_birth.year - (
            (cutoff.month, cutoff.day) < (student.date_of_birth.month, student.date_of_birth.day))
        if age >= limit:
            reasons.append(f'The student is {age} on {cutoff}; the team is {team.age_group}.')
    return enrollment, reasons


def add_members(request, team, entries):
    """entries: [{student_id, player_role, jersey_number, joining_date}] - all or nothing."""
    from student_profile.models import StudentProfile
    require(can_manage_team(request, team), 'Only an admin or the team coach can change players.')
    ensure_writable(team.academic_year, 'teams')
    if team.is_external:
        raise ServiceError('External teams have no school players.', status_code=http.HTTP_409_CONFLICT)
    active = TeamMember.all_objects.filter(team=team, membership_status='ACTIVE')
    jerseys = {m.jersey_number for m in active if m.jersey_number}
    count = active.count()
    errors, plans = {}, []
    for entry in entries:
        key = str(entry['student_id'])
        student = StudentProfile.all_objects.filter(pk=entry['student_id']).first()
        if student is None:
            errors[key] = {'student_id': ['Student not found.']}
            continue
        enrollment, reasons = player_eligibility(team, student)
        existing = TeamMember.all_objects.filter(team=team, student=student).first()
        if existing is not None and existing.membership_status == 'ACTIVE':
            reasons.append('The student is already in this team.')
        jersey = (entry.get('jersey_number') or '').strip()
        if jersey and jersey in jerseys:
            reasons.append(f'Jersey number {jersey} is already used in this team.')
        if reasons:
            errors[key] = {'student_id': reasons}
            continue
        if jersey:
            jerseys.add(jersey)
        count += 1
        plans.append((student, enrollment, existing, entry, jersey))
    if count > team.sport.maximum_players:
        errors['team'] = {'student_ids': [f'The squad would have {count} players; the sport allows '
                                          f'{team.sport.maximum_players}.']}
    if errors:
        raise ServiceError('Validation failed.', errors=errors)
    saved = []
    with transaction.atomic():
        for student, enrollment, existing, entry, jersey in plans:
            role = entry.get('player_role') or 'PLAYER'
            if role in ('CAPTAIN', 'VICE_CAPTAIN'):
                role = 'PLAYER'      # set with assign-roles so there is only one of each
            if existing is not None:   # re-joining: same row, history in remarks
                existing.membership_status, existing.left_date = 'ACTIVE', None
                existing.player_role, existing.jersey_number = role, jersey
                existing.joining_date = entry.get('joining_date') or timezone.localdate()
                existing.student_enrollment = enrollment
                existing.remarks = '; '.join(p for p in (existing.remarks, 'Re-joined') if p)
                existing.save()
                saved.append(existing)
            else:
                saved.append(TeamMember.objects.create(
                    school_id=team.school_id, academic_year=team.academic_year, team=team, student=student,
                    student_enrollment=enrollment, player_role=role, jersey_number=jersey,
                    joining_date=entry.get('joining_date') or timezone.localdate(),
                    remarks=entry.get('remarks') or '', created_by=actor_of(request)))
    return saved


def remove_member(request, member, status_value, remarks):
    team = member.team
    require(can_manage_team(request, team), 'Only an admin or the team coach can change players.')
    ensure_writable(team.academic_year, 'teams')
    with transaction.atomic():
        member.membership_status, member.left_date = status_value, timezone.localdate()
        member.remarks = '; '.join(p for p in (member.remarks, remarks) if p)
        if member.player_role in ('CAPTAIN', 'VICE_CAPTAIN'):
            member.player_role = 'PLAYER'
        member.save()
        changed = []
        if team.captain_id == member.student_id:
            team.captain = None
            changed.append('captain')
        if team.vice_captain_id == member.student_id:
            team.vice_captain = None
            changed.append('vice_captain')
        if changed:
            team.save(update_fields=changed + ['updated_at'])
        TournamentRosterEntry.all_objects.filter(team_member=member).update(is_active=False)
    return member


def assign_roles(request, team, data):
    require(can_manage_team(request, team), 'Only an admin or the team coach can change the team.')
    ensure_writable(team.academic_year, 'teams')
    members = {m.student_id: m for m in TeamMember.all_objects.filter(team=team, membership_status='ACTIVE')}
    captain, vice = data.get('captain_id', team.captain_id), data.get('vice_captain_id', team.vice_captain_id)
    errors = {}
    if captain and captain not in members:
        errors['captain_id'] = ['The captain must be an active player of the team.']
    if vice and vice not in members:
        errors['vice_captain_id'] = ['The vice-captain must be an active player of the team.']
    if captain and vice and captain == vice:
        errors['vice_captain_id'] = ['The captain and vice-captain must be different players.']
    if 'coach_id' in data and data['coach_id'] is not None:
        require_admin(request)
    if errors:
        raise ServiceError('Validation failed.', errors=errors)
    with transaction.atomic():
        for member in members.values():
            role = 'CAPTAIN' if member.student_id == captain else (
                'VICE_CAPTAIN' if member.student_id == vice else (
                    'PLAYER' if member.player_role in ('CAPTAIN', 'VICE_CAPTAIN') else member.player_role))
            if role != member.player_role:
                member.player_role = role
                member.save(update_fields=['player_role', 'updated_at'])
        team.captain_id, team.vice_captain_id = captain, vice
        if 'coach_id' in data:
            save_team(request, team.academic_year, team.sport, {'coach_id': data['coach_id']}, team)
        team.save()
    return team


# ===================================================================================
# Tournaments and participants
# ===================================================================================
TOURNAMENT_FIELDS = ('tournament_name', 'tournament_level', 'tournament_type', 'participation_type',
                     'organizing_authority', 'is_external', 'start_date', 'end_date', 'venue',
                     'registration_deadline', 'points_for_win', 'points_for_draw', 'points_for_loss', 'tie_breakers',
                     'qualifiers_per_group', 'rules', 'description', 'is_active')


def save_tournament(request, year, sport, data, tournament=None):
    ensure_writable(year, 'tournaments')
    same_school('sport_id', sport, year.school_id, 'sport')
    if tournament is not None and tournament.status in ('RESULT_PUBLISHED', 'CANCELLED'):
        raise ServiceError(f'A {tournament.status} tournament cannot be edited.', status_code=http.HTTP_409_CONFLICT)

    def value(key):
        return data[key] if key in data else getattr(tournament, key, None)
    errors = {}
    start, end, deadline = value('start_date'), value('end_date'), value('registration_deadline')
    if start and end and start > end:
        errors['end_date'] = ['The end date must be on or after the start date.']
    if deadline and start and deadline > start:
        errors['registration_deadline'] = ['Registration must close on or before the start date.']
    if start and year.start_date and year.end_date and not (year.start_date <= start <= year.end_date):
        errors['start_date'] = [f'The tournament must start inside academic year {year.year_range}.']
    ttype, participation = value('tournament_type') or 'KNOCKOUT', value('participation_type') or 'TEAM'
    if ttype == 'INDIVIDUAL_EVENT' and participation != 'INDIVIDUAL':
        errors['participation_type'] = ['Individual events take INDIVIDUAL participation.']
    if participation == 'TEAM' and sport.participation_type == 'INDIVIDUAL':
        errors['participation_type'] = ['This sport has no teams.']
    if participation == 'INDIVIDUAL' and sport.participation_type == 'TEAM':
        errors['participation_type'] = ['This sport is played by teams only.']
    breakers = data.get('tie_breakers')
    if breakers is not None and any(b not in TIE_BREAKERS for b in breakers):
        errors['tie_breakers'] = [f'Use only: {", ".join(TIE_BREAKERS)}.']
    if errors:
        raise ServiceError('Validation failed.', errors=errors)
    code = (data['tournament_code'] if 'tournament_code' in data else tournament.tournament_code).strip().upper()
    if Tournament.all_objects.filter(school_id=year.school_id, academic_year=year, tournament_code__iexact=code) \
            .exclude(pk=getattr(tournament, 'pk', None)).exists():
        raise ServiceError('This tournament code already exists in the academic year.',
                           status_code=http.HTTP_409_CONFLICT, errors={'tournament_code': [f'{code} is already used.']})
    venue_ground = coordinator = None
    if data.get('venue_ground_id'):
        venue_ground = Ground.all_objects.filter(pk=data['venue_ground_id']).first()
        if venue_ground is None or venue_ground.school_id != year.school_id:
            raise field_error('venue_ground_id', 'The ground must belong to the same school.')
    if data.get('coordinator_id'):
        from school_class_teacher.models import teacherProfile
        coordinator = teacherProfile.all_objects.filter(pk=data['coordinator_id']).first()
        if coordinator is None or coordinator.school_id != year.school_id:
            raise field_error('coordinator_id', 'The coordinator must be a teacher of the same school.')
    tournament = tournament or Tournament(school_id=year.school_id, academic_year=year, sport=sport,
                                          created_by=actor_of(request))
    for key in TOURNAMENT_FIELDS:
        if key in data:
            setattr(tournament, key, data[key])
    if not tournament.tie_breakers:
        tournament.tie_breakers = list(DEFAULT_TIE_BREAKERS)
    if 'venue_ground_id' in data:
        tournament.venue_ground = venue_ground
    if 'coordinator_id' in data:
        tournament.coordinator = coordinator
    tournament.tournament_code = code
    return _save(tournament, 'tournament_code', 'This tournament code already exists in the academic year.')


def tournament_status(tournament, new_status):
    ensure_writable(tournament.academic_year, 'tournaments')
    allowed = TOURNAMENT_FLOW.get(tournament.status, ())
    if new_status not in allowed:
        raise ServiceError(f'{tournament.status} -> {new_status} is not allowed (allowed: '
                           f'{", ".join(allowed) or "none"}).', status_code=http.HTTP_409_CONFLICT,
                           errors={'status': ['Invalid status change.']})
    if new_status == 'RESULT_PUBLISHED' and SportsMatch.all_objects.filter(tournament=tournament).exclude(
            match_status__in=('COMPLETED', 'CANCELLED', 'ABANDONED')).exists():
        raise ServiceError('Every match must be completed, cancelled or abandoned first.',
                           status_code=http.HTTP_409_CONFLICT)
    if new_status == 'CANCELLED':
        with transaction.atomic():
            for match in SportsMatch.all_objects.filter(tournament=tournament, match_status__in=('SCHEDULED',
                                                                                                'POSTPONED')):
                _release_booking(match)
                match.match_status = 'CANCELLED'
                match.save(update_fields=['match_status', 'booking', 'updated_at'])
    tournament.status = new_status
    tournament.save(update_fields=['status', 'updated_at'])
    return tournament


def _open_for_registration(tournament):
    ensure_writable(tournament.academic_year, 'tournaments')
    if tournament.status not in ('DRAFT', 'REGISTRATION_OPEN', 'SCHEDULED'):
        raise ServiceError(f'Registration is closed (tournament is {tournament.status}).',
                           status_code=http.HTTP_409_CONFLICT)
    if tournament.registration_deadline and timezone.localdate() > tournament.registration_deadline \
            and tournament.status != 'DRAFT':
        raise ServiceError('The registration deadline has passed.', status_code=http.HTTP_409_CONFLICT)


def register_team(request, tournament, team, data):
    require(can_manage_tournament(request, tournament) or can_manage_team(request, team),
            'Only an admin, the tournament coordinator or the team coach can register this team.')
    _open_for_registration(tournament)
    errors = {}
    if tournament.participation_type != 'TEAM':
        errors['tournament_id'] = ['This tournament takes individual participants.']
    if team.school_id != tournament.school_id:
        errors['team_id'] = ['The team belongs to another school.']
    elif team.sport_id != tournament.sport_id:
        errors['team_id'] = ['The team plays another sport.']
    elif team.academic_year_id != tournament.academic_year_id:
        errors['team_id'] = ['The team belongs to another academic year.']
    elif not team.is_active:
        errors['team_id'] = ['The team is inactive.']
    if errors:
        raise ServiceError('Validation failed.', errors=errors)
    try:
        with transaction.atomic():
            return TournamentTeamRegistration.objects.create(
                school_id=tournament.school_id, academic_year=tournament.academic_year, tournament=tournament,
                team=team, group_name=data.get('group_name') or '', seed=data.get('seed'),
                roster_confirmed=team.is_external, remarks=data.get('remarks') or '')
    except IntegrityError:
        raise ServiceError('The team is already registered.', status_code=http.HTTP_409_CONFLICT,
                           errors={'team_id': ['Already registered for this tournament.']})


def confirm_roster(request, registration, member_ids):
    team, tournament = registration.team, registration.tournament
    require(can_manage_tournament(request, tournament) or can_manage_team(request, team),
            'Only an admin, the coordinator or the coach can confirm the roster.')
    ensure_writable(registration.academic_year, 'tournaments')
    if team.is_external:
        raise ServiceError('External teams have no school roster.', status_code=http.HTTP_409_CONFLICT)
    members = list(TeamMember.all_objects.filter(team=team, membership_status='ACTIVE', pk__in=member_ids))
    if len(members) != len(set(member_ids)):
        raise field_error('team_member_ids', 'Every player must be an active member of this team.')
    sport = team.sport
    if not sport.minimum_players <= len(members) <= sport.maximum_players:
        raise field_error('team_member_ids', f'The roster needs {sport.minimum_players} to {sport.maximum_players} '
                                             f'players.')
    with transaction.atomic():
        TournamentRosterEntry.all_objects.filter(registration=registration).exclude(team_member__in=members) \
            .update(is_active=False)
        for member in members:
            entry, created = TournamentRosterEntry.objects.get_or_create(
                registration=registration, team_member=member, defaults={'school_id': registration.school_id})
            if not created and not entry.is_active:
                entry.is_active = True
                entry.save(update_fields=['is_active'])
        registration.roster_confirmed = True
        registration.save(update_fields=['roster_confirmed', 'updated_at'])
    return registration


def register_individual(request, tournament, student, data):
    from student_profile.enrollment_service import enrollment_for_year
    from student_profile.models import StudentEnrollment
    require(can_manage_tournament(request, tournament), 'Only an admin or the coordinator can register students.')
    _open_for_registration(tournament)
    errors = []
    if tournament.participation_type != 'INDIVIDUAL':
        errors.append('This tournament takes teams.')
    if student.school_id != tournament.school_id:
        errors.append('The student belongs to another school.')
    if not student.is_active:
        errors.append('The student is inactive.')
    enrollment = enrollment_for_year(student, tournament.academic_year)
    if enrollment is None or enrollment.status not in StudentEnrollment.ACTIVE_STATUSES:
        errors.append(f'The student is not studying in {tournament.academic_year.year_range}.')
    if errors:
        raise ServiceError('Validation failed.', errors={'student_id': errors})
    try:
        with transaction.atomic():
            return TournamentIndividualRegistration.objects.create(
                school_id=tournament.school_id, academic_year=tournament.academic_year, tournament=tournament,
                student=student, student_enrollment=enrollment, event_name=(data.get('event_name') or '').strip(),
                group_name=data.get('group_name') or '', seed=data.get('seed'), remarks=data.get('remarks') or '')
    except IntegrityError:
        raise ServiceError('The student is already registered for this event.', status_code=http.HTTP_409_CONFLICT,
                           errors={'student_id': ['Already registered.']})


def decide_participant(request, registration, new_status, remarks):
    require(can_manage_tournament(request, registration.tournament),
            'Only an admin or the coordinator can approve participants.')
    ensure_writable(registration.academic_year, 'tournaments')
    if new_status == 'APPROVED':
        if registration.registration_status not in ('PENDING', 'REJECTED'):
            raise ServiceError(f'A {registration.registration_status} entry cannot be approved.',
                               status_code=http.HTTP_409_CONFLICT)
        if isinstance(registration, TournamentTeamRegistration) and not registration.team.is_external \
                and not registration.roster_confirmed:
            raise ServiceError('Confirm the team roster before approval.', status_code=http.HTTP_409_CONFLICT,
                               errors={'roster_confirmed': ['The roster is not confirmed.']})
    if new_status == 'WITHDRAWN':
        team_id = getattr(registration, 'team_id', None)
        if team_id and SportsMatch.all_objects.filter(tournament=registration.tournament).filter(
                Q(team_a_id=team_id) | Q(team_b_id=team_id)).filter(result__isnull=False).exists():
            raise ServiceError('The team already has match results; it cannot withdraw.',
                               status_code=http.HTTP_409_CONFLICT)
    if new_status == 'REJECTED' and not remarks:
        raise field_error('remarks', 'Give the reason for rejecting.')
    registration.registration_status = new_status
    if new_status == 'APPROVED':
        registration.approved_by = actor_of(request)
    registration.remarks = '; '.join(p for p in (registration.remarks, remarks) if p)
    registration.save()
    return registration


def allocate(request, tournament, entries):
    """Group allocation and seeding: entries [{registration_id, group_name, seed}] (team or individual)."""
    require(can_manage_tournament(request, tournament), 'Only an admin or the coordinator can do this.')
    ensure_writable(tournament.academic_year, 'tournaments')
    model = TournamentTeamRegistration if tournament.participation_type == 'TEAM' else TournamentIndividualRegistration
    rows = {r.id: r for r in model.all_objects.filter(tournament=tournament,
                                                      pk__in=[e['registration_id'] for e in entries])}
    missing = [e['registration_id'] for e in entries if e['registration_id'] not in rows]
    if missing:
        raise field_error('entries', f'Registrations {missing} are not part of this tournament.')
    seeds = [e['seed'] for e in entries if e.get('seed') is not None]
    if len(seeds) != len(set(seeds)):
        raise field_error('entries', 'A seed is used more than once.')
    with transaction.atomic():
        for entry in entries:
            row = rows[entry['registration_id']]
            if 'group_name' in entry:
                row.group_name = (entry['group_name'] or '').strip()
            if 'seed' in entry:
                row.seed = entry['seed']
            row.save()
    return list(rows.values())


def approved_teams(tournament):
    return TournamentTeamRegistration.all_objects.filter(tournament=tournament, registration_status='APPROVED') \
        .select_related('team')


# ===================================================================================
# Matches and fixtures
# ===================================================================================
def _release_booking(match):
    if match.booking_id:
        GroundBooking.all_objects.filter(pk=match.booking_id).exclude(booking_status='COMPLETED') \
            .update(booking_status='CANCELLED')
        match.booking = None


def _team_conflict(team_id, day, start, end, exclude_id=None):
    if not (team_id and day and start and end):
        return None
    return SportsMatch.all_objects.filter(match_date=day, match_status__in=('SCHEDULED', 'IN_PROGRESS')) \
        .filter(Q(team_a_id=team_id) | Q(team_b_id=team_id)).filter(start_time__lt=end, end_time__gt=start) \
        .exclude(pk=exclude_id).first()


def _place(request, match, ground, day, start, end):
    """Validate the slot and (re)book the ground for the match."""
    errors = {}
    if (day is None) != (start is None) or (start is None) != (end is None):
        errors['match_date'] = ['Give match_date, start_time and end_time together.']
    if ground is not None and day is None:
        errors['match_date'] = ['A ground needs a date and time.']
    tournament = match.tournament
    if day and tournament and not (tournament.start_date <= day <= tournament.end_date):
        errors['match_date'] = [f'The date must be within the tournament ({tournament.start_date} to '
                                f'{tournament.end_date}).']
    if errors:
        raise ServiceError('Validation failed.', errors=errors)
    for side in ('team_a_id', 'team_b_id'):
        clash = _team_conflict(getattr(match, side), day, start, end, exclude_id=match.pk)
        if clash is not None:
            raise ServiceError('A team already plays another match at that time.', status_code=http.HTTP_409_CONFLICT,
                               errors={side.replace('_id', '_registration_id'): [f'Match {clash.id} at '
                                                                                 f'{clash.start_time}.']})
    old_booking = match.booking_id
    match.ground, match.match_date, match.start_time, match.end_time = ground, day, start, end
    if ground is not None:
        booking = book(ground, match.academic_year, day, start, end, actor_of(request), purpose='MATCH',
                       sport=match.sport, tournament=tournament, remarks=f'Match {match.match_number}',
                       exclude_ids=[old_booking] if old_booking else [])
        if old_booking:
            GroundBooking.all_objects.filter(pk=old_booking).update(booking_status='CANCELLED')
        match.booking = booking
    elif old_booking:
        GroundBooking.all_objects.filter(pk=old_booking).update(booking_status='CANCELLED')
        match.booking = None


def _registered_team(tournament, registration_id, field):
    if registration_id is None:
        return None
    reg = TournamentTeamRegistration.all_objects.filter(pk=registration_id, tournament=tournament).select_related(
        'team').first()
    if reg is None or reg.registration_status != 'APPROVED':
        raise field_error(field, 'The team must have an APPROVED registration in this tournament.')
    return reg.team


def next_match_number(tournament):
    last = SportsMatch.all_objects.filter(tournament=tournament).order_by('-match_number').first()
    return (last.match_number + 1) if last else 1


def schedule_match(request, tournament, data, ground):
    """Manual fixture: two approved teams, or an individual event with approved participants."""
    require(can_manage_tournament(request, tournament), 'Only an admin or the coordinator can schedule matches.')
    ensure_writable(tournament.academic_year, 'matches')
    if tournament.status in ('DRAFT', 'COMPLETED', 'RESULT_PUBLISHED', 'CANCELLED'):
        raise ServiceError(f'Matches cannot be scheduled while the tournament is {tournament.status}.',
                           status_code=http.HTTP_409_CONFLICT)
    same_school('ground_id', ground, tournament.school_id, 'ground')
    with transaction.atomic():
        match = SportsMatch(school_id=tournament.school_id, academic_year=tournament.academic_year,
                            tournament=tournament, sport=tournament.sport, match_number=next_match_number(tournament),
                            round_name=data.get('round_name') or '', round_number=data.get('round_number') or 1,
                            group_name=data.get('group_name') or '', event_name=data.get('event_name') or '',
                            referee=data.get('referee') or '', remarks=data.get('remarks') or '',
                            created_by=actor_of(request))
        if tournament.participation_type == 'TEAM':
            match.team_a = _registered_team(tournament, data.get('team_a_registration_id'), 'team_a_registration_id')
            match.team_b = _registered_team(tournament, data.get('team_b_registration_id'), 'team_b_registration_id')
            if match.team_a is None or match.team_b is None:
                raise field_error('team_b_registration_id', 'Both teams are required for a team match.')
            if match.team_a.pk == match.team_b.pk:
                raise field_error('team_b_registration_id', 'A team cannot play against itself.')
        _place(request, match, ground, data.get('match_date'), data.get('start_time'), data.get('end_time'))
        match.save()
        if tournament.participation_type == 'INDIVIDUAL':
            set_participants(match, data.get('participant_registration_ids') or [])
    return match


def set_participants(match, registration_ids):
    if not registration_ids:
        raise field_error('participant_registration_ids', 'An individual event needs participants.')
    regs = list(TournamentIndividualRegistration.all_objects.filter(
        tournament=match.tournament, pk__in=registration_ids, registration_status='APPROVED'))
    if len(regs) != len(set(registration_ids)):
        raise field_error('participant_registration_ids', 'Every participant must have an APPROVED registration.')
    if match.event_name and any(r.event_name and r.event_name.lower() != match.event_name.lower() for r in regs):
        raise field_error('participant_registration_ids', f'Every participant must be entered in {match.event_name}.')
    for order, reg in enumerate(regs, start=1):
        MatchParticipant.objects.get_or_create(match=match, student=reg.student,
                                               defaults={'school_id': match.school_id, 'lane_or_order': order})


def reschedule(request, match, data, ground):
    require(can_manage_tournament(request, match.tournament), 'Only an admin or the coordinator can reschedule.')
    ensure_writable(match.academic_year, 'matches')
    if match.match_status not in ('SCHEDULED', 'POSTPONED'):
        raise ServiceError(f'A {match.match_status} match cannot be rescheduled.', status_code=http.HTTP_409_CONFLICT)
    same_school('ground_id', ground, match.school_id, 'ground')
    with transaction.atomic():
        _place(request, match, ground, data.get('match_date'), data.get('start_time'), data.get('end_time'))
        match.match_status = 'SCHEDULED'
        if 'referee' in data:
            match.referee = data['referee'] or ''
        note = (data.get('remarks') or '').strip()
        match.remarks = '; '.join(p for p in (match.remarks, f'Rescheduled to {match.match_date} {match.start_time}',
                                              note) if p)
        match.save()
    return match


def match_status(request, match, new_status, remarks):
    require(can_manage_tournament(request, match.tournament), 'Only an admin or the coordinator can do this.')
    ensure_writable(match.academic_year, 'matches')
    allowed = {'SCHEDULED': ('IN_PROGRESS', 'POSTPONED', 'CANCELLED'),
               'IN_PROGRESS': ('POSTPONED', 'ABANDONED'), 'POSTPONED': ('CANCELLED',)}
    if new_status not in allowed.get(match.match_status, ()):
        raise ServiceError(f'{match.match_status} -> {new_status} is not allowed. Completed matches are closed by '
                           f'publishing the result; postponed ones by rescheduling.',
                           status_code=http.HTTP_409_CONFLICT)
    with transaction.atomic():
        if new_status in ('CANCELLED', 'POSTPONED'):
            _release_booking(match)
        match.match_status = new_status
        match.remarks = '; '.join(p for p in (match.remarks, remarks) if p)
        match.save()
    return match


def _round_name(teams_in_round):
    return {2: 'Final', 4: 'Semi-final', 8: 'Quarter-final'}.get(teams_in_round, f'Round of {teams_in_round}')


def generate_fixtures(request, tournament, data):
    """
    Automatic fixtures for the configured tournament type (no dates / grounds: schedule them after):
      LEAGUE / ROUND_ROBIN  every approved team plays every other once (circle method)
      GROUP_STAGE           round robin inside each group_name (groups must be allocated)
      KNOCKOUT              seeded bracket (seed order, then registration order); byes go straight
                            to round 2; later rounds are created empty and filled as results publish
    Refused when the tournament already has matches (no duplicates).
    """
    require(can_manage_tournament(request, tournament), 'Only an admin or the coordinator can generate fixtures.')
    ensure_writable(tournament.academic_year, 'matches')
    if tournament.tournament_type in ('INDIVIDUAL_EVENT', 'CUSTOM'):
        raise ServiceError('Automatic fixtures are not defined for this tournament type; schedule matches manually.',
                           status_code=http.HTTP_409_CONFLICT)
    if SportsMatch.all_objects.filter(tournament=tournament).exists():
        raise ServiceError('The tournament already has matches.', status_code=http.HTTP_409_CONFLICT)
    regs = sorted(approved_teams(tournament), key=lambda r: (r.seed is None, r.seed or 0, r.id))
    if len(regs) < 2:
        raise ServiceError('At least two approved teams are needed.', status_code=http.HTTP_409_CONFLICT)
    created = []
    number = itertools.count(1)

    def new(team_a, team_b, round_name, round_number, group=''):
        match = SportsMatch.objects.create(
            school_id=tournament.school_id, academic_year=tournament.academic_year, tournament=tournament,
            sport=tournament.sport, match_number=next(number), round_name=round_name, round_number=round_number,
            group_name=group, team_a=team_a, team_b=team_b, created_by=actor_of(request))
        created.append(match)
        return match

    with transaction.atomic():
        if tournament.tournament_type in ('LEAGUE', 'ROUND_ROBIN', 'GROUP_STAGE'):
            groups = {}
            for reg in regs:
                if tournament.tournament_type == 'GROUP_STAGE' and not reg.group_name:
                    raise field_error('group_name', 'Allocate every approved team to a group first.')
                groups.setdefault(reg.group_name if tournament.tournament_type == 'GROUP_STAGE' else '', []) \
                    .append(reg.team)
            for group, teams in sorted(groups.items()):
                for round_number, pairs in enumerate(_round_robin(teams), start=1):
                    for team_a, team_b in pairs:
                        new(team_a, team_b, f'Round {round_number}', round_number, group)
        else:   # KNOCKOUT
            size = 2 ** math.ceil(math.log2(len(regs)))
            teams = [regs[i].team if i < len(regs) else None for i in _seeded_slots(size)]
            rounds = []
            for round_number in range(1, int(math.log2(size)) + 1):
                in_round = size // (2 ** (round_number - 1))
                rounds.append([new(None, None, _round_name(in_round), round_number) for _ in range(in_round // 2)])
            for r in range(len(rounds) - 1):
                for i, match in enumerate(rounds[r]):
                    match.next_match, match.next_match_slot = rounds[r + 1][i // 2], 'A' if i % 2 == 0 else 'B'
                    match.save(update_fields=['next_match', 'next_match_slot'])
            for i, match in enumerate(rounds[0]):
                team_a, team_b = teams[2 * i], teams[2 * i + 1]
                match.team_a, match.team_b = team_a, team_b
                if team_a is None or team_b is None:   # bye: the other team goes straight to round 2
                    match.match_status, match.remarks = 'CANCELLED', 'Bye'
                    match.save()
                    if team_a or team_b:
                        _advance(match, team_a or team_b)
                else:
                    match.save()
    return created


def _round_robin(teams):
    """Circle method: list of rounds, each a list of (home, away) pairs; odd counts get a bye."""
    teams = list(teams)
    if len(teams) % 2:
        teams.append(None)
    n = len(teams)
    rounds = []
    for r in range(n - 1):
        pairs = []
        for i in range(n // 2):
            a, b = teams[i], teams[n - 1 - i]
            if a is not None and b is not None:
                pairs.append((a, b) if r % 2 == 0 else (b, a))
        rounds.append(pairs)
        teams = [teams[0]] + [teams[-1]] + teams[1:-1]
    return rounds


def _seeded_slots(size):
    """Standard bracket order so seeds 1 and 2 can only meet in the final (0-based seed indexes)."""
    order = [0]
    while len(order) < size:
        total = len(order) * 2 - 1
        order = [x for s in order for x in (s, total - s)]
    return order


def _advance(match, winner):
    nxt = match.next_match
    if nxt is None:
        return
    nxt = SportsMatch.all_objects.get(pk=nxt.pk)
    if match.next_match_slot == 'A':
        nxt.team_a = winner
    else:
        nxt.team_b = winner
    nxt.save(update_fields=['team_a', 'team_b', 'updated_at'])


# ===================================================================================
# Scores and results
# ===================================================================================
def _int(value, field, low=0, high=None):
    if value is None or isinstance(value, bool) or int(value) != value or value < low or (high is not None and
                                                                                          value > high):
        rng = f'{low} to {high}' if high is not None else f'{low} or more'
        raise field_error(field, f'Use a whole number ({rng}).')
    return int(value)


def validate_score(sport, data):
    """Normalized (team_a_score, team_b_score, detailed_score) for the sport's scoring format."""
    fmt = sport.scoring_format
    detail = data.get('detailed_score') or {}
    a, b = data.get('team_a_score'), data.get('team_b_score')
    if fmt in ('GOALS', 'POINTS'):
        if a is None or b is None:
            raise field_error('team_a_score', 'Both team scores are required.')
        return Decimal(_int(a, 'team_a_score')), Decimal(_int(b, 'team_b_score')), detail
    if fmt == 'RUNS_WICKETS':
        scores = []
        for side in ('team_a', 'team_b'):
            inn = detail.get(side) or {}
            runs = _int(inn.get('runs'), f'detailed_score.{side}.runs')
            _int(inn.get('wickets', 0), f'detailed_score.{side}.wickets', 0, 10)
            overs = inn.get('overs')
            if overs is not None:
                whole, balls = divmod(round(float(overs) * 10), 10)
                if float(overs) < 0 or balls > 5:
                    raise field_error(f'detailed_score.{side}.overs', 'Overs like 19.4 (at most 5 balls).')
            scores.append(Decimal(runs))
        return scores[0], scores[1], detail
    if fmt == 'SETS':
        sets = detail.get('sets')
        if not isinstance(sets, list) or not sets:
            raise field_error('detailed_score.sets', 'Give the sets, e.g. [[21, 15], [18, 21], [21, 19]].')
        won_a = won_b = 0
        for i, pair in enumerate(sets):
            if not isinstance(pair, (list, tuple)) or len(pair) != 2:
                raise field_error('detailed_score.sets', f'Set {i + 1} must be [team_a, team_b].')
            x, y = _int(pair[0], f'detailed_score.sets[{i}]'), _int(pair[1], f'detailed_score.sets[{i}]')
            if x == y:
                raise field_error('detailed_score.sets', f'Set {i + 1} cannot be tied.')
            won_a, won_b = won_a + (x > y), won_b + (y > x)
        return Decimal(won_a), Decimal(won_b), detail
    if fmt in ('TIME', 'DISTANCE', 'RANK'):
        raise field_error('result_type', 'This sport records results per participant (participants list).')
    # CUSTOM: numbers optional, details stored as given
    for key, value in (('team_a_score', a), ('team_b_score', b)):
        if value is not None and value < 0:
            raise field_error(key, 'Scores cannot be negative.')
    return (None if a is None else Decimal(a)), (None if b is None else Decimal(b)), detail


def validate_outcome(match, result_type, winner_id, a, b):
    teams = {match.team_a_id, match.team_b_id} - {None}
    if result_type in ('WIN', 'WALKOVER'):
        if winner_id not in teams:
            raise field_error('winner_team_id', 'The winner must be one of the two teams of the match.')
        if result_type == 'WIN' and a is not None and b is not None:
            winner_score, loser_score = (a, b) if winner_id == match.team_a_id else (b, a)
            if winner_score <= loser_score:
                raise field_error('winner_team_id', 'The winner must have the higher score.')
        return winner_id, (teams - {winner_id}).pop()
    if winner_id is not None:
        raise field_error('winner_team_id', f'A {result_type} has no winner.')
    if result_type in ('DRAW', 'TIE') and a is not None and b is not None and a != b:
        raise field_error('result_type', f'A {result_type} needs equal scores.')
    return None, None


def _rank_participants(match, entries):
    """Save participant results; positions from the values when not given (ties share a position)."""
    fmt = match.sport.scoring_format
    rows = {p.student_id: p for p in MatchParticipant.all_objects.filter(match=match)}
    for entry in entries:
        if entry['student_id'] not in rows:
            raise field_error('participants', f'Student {entry["student_id"]} is not a participant of this event.')
    for entry in entries:
        row = rows[entry['student_id']]
        row.is_absent = entry.get('is_absent', False)
        row.result_value = None if row.is_absent else entry.get('result_value')
        row.result_unit = entry.get('result_unit') or row.result_unit
        row.position = None if row.is_absent else entry.get('position')
        if not row.is_absent and row.result_value is None and row.position is None:
            raise field_error('participants', f'Give a result value or a position for student {row.student_id}.')
        row.remarks = entry.get('remarks') or row.remarks
    present = [r for r in rows.values() if not r.is_absent]
    if present and all(r.position is None for r in present) and fmt in ('TIME', 'DISTANCE', 'POINTS', 'RANK'):
        ordered = [r for r in present if r.result_value is not None]
        ordered.sort(key=lambda r: r.result_value, reverse=fmt in ('DISTANCE', 'POINTS'))
        previous, position = None, 0
        for index, row in enumerate(ordered, start=1):
            if row.result_value != previous:
                position = index
            row.position, previous = position, row.result_value
    for row in rows.values():
        row.save()
    return list(rows.values())


def record_result(request, match, data):
    """Score entry (DRAFT). Admin or the tournament coordinator."""
    require(can_manage_tournament(request, match.tournament) if match.tournament else is_admin_role(request),
            'Only an admin or the tournament coordinator can enter scores.')
    ensure_writable(match.academic_year, 'match results')
    if match.match_status in ('CANCELLED', 'POSTPONED'):
        raise ServiceError(f'A {match.match_status} match has no result.', status_code=http.HTTP_409_CONFLICT)
    existing = MatchResult.all_objects.filter(match=match).first()
    if existing is not None and existing.result_status != 'DRAFT':
        raise ServiceError('The result is verified / published; use result correction.',
                           status_code=http.HTTP_409_CONFLICT)
    result_type = data.get('result_type') or 'WIN'
    with transaction.atomic():
        if match.team_a_id is None:   # individual event
            _rank_participants(match, data.get('participants') or [])
            a = b = None
            winner = loser = None
            detail = data.get('detailed_score') or {}
        else:
            if match.team_b_id is None:
                raise ServiceError('Both teams must be known before a score is entered.',
                                   status_code=http.HTTP_409_CONFLICT)
            if result_type in ('NO_RESULT', 'ABANDONED', 'WALKOVER') and data.get('team_a_score') is None:
                a = b = None
                detail = data.get('detailed_score') or {}
            else:
                a, b, detail = validate_score(match.sport, data)
            winner, loser = validate_outcome(match, result_type, data.get('winner_team_id'), a, b)
        values = {'school_id': match.school_id, 'academic_year': match.academic_year, 'team_a_score': a,
                  'team_b_score': b, 'detailed_score': detail, 'result_type': result_type,
                  'winner_team_id': winner, 'loser_team_id': loser,
                  'result_date': data.get('result_date') or match.match_date or timezone.localdate(),
                  'remarks': data.get('remarks') or '', 'recorded_by': actor_of(request)}
        result, _ = MatchResult.objects.update_or_create(match=match, defaults=values)
        if match.match_status == 'SCHEDULED':
            match.match_status = 'IN_PROGRESS'
            match.save(update_fields=['match_status', 'updated_at'])
    return result


def verify_result(result, user):
    ensure_writable(result.academic_year, 'match results')
    if result.result_status != 'DRAFT':
        raise ServiceError('Only a DRAFT result can be verified.', status_code=http.HTTP_409_CONFLICT)
    result.result_status, result.verified_by, result.verified_at = 'VERIFIED', user, timezone.now()
    result.save()
    return result


def publish_result(result, user):
    ensure_writable(result.academic_year, 'match results')
    if result.result_status != 'VERIFIED':
        raise ServiceError('Verify the result before publishing.', status_code=http.HTTP_409_CONFLICT)
    match = result.match
    with transaction.atomic():
        result.result_status, result.published_by, result.published_at = 'PUBLISHED', user, timezone.now()
        result.save()
        match.match_status = 'ABANDONED' if result.result_type == 'ABANDONED' else 'COMPLETED'
        match.save(update_fields=['match_status', 'updated_at'])
        if match.booking_id:
            GroundBooking.all_objects.filter(pk=match.booking_id).update(booking_status='COMPLETED')
        if result.winner_team_id and match.next_match_id:
            _advance(match, result.winner_team)
    return result


RESULT_SNAPSHOT = ('team_a_score', 'team_b_score', 'detailed_score', 'result_type', 'winner_team_id',
                   'loser_team_id', 'result_status', 'remarks', 'version')


def _snapshot(result):
    data = {k: getattr(result, k) for k in RESULT_SNAPSHOT}
    data['participants'] = [{'student_id': p.student_id, 'result_value': p.result_value, 'position': p.position,
                             'is_absent': p.is_absent}
                            for p in MatchParticipant.all_objects.filter(match=result.match)]
    from competitive_exam.services import _jsonable
    return _jsonable(data)


def correct_result(request, result, data):
    require_admin(request)
    if result.result_status not in VISIBLE_RESULTS:
        raise ServiceError('Only a published result is corrected; a DRAFT is edited by score entry.',
                           status_code=http.HTTP_409_CONFLICT)
    match = result.match
    if result.academic_year.is_locked and user_role(request) != 'SUPERADMIN':
        ensure_writable(result.academic_year, 'match results')
    from school_attendance.closed_year import closed_year_override
    before = _snapshot(result)
    old_winner = result.winner_team_id
    context = closed_year_override(data['reason']) if result.academic_year.is_locked else _Null()
    with context, transaction.atomic():
        if match.team_a_id is None:
            _rank_participants(match, data.get('participants') or [])
            winner = loser = None
            a, b, detail = result.team_a_score, result.team_b_score, data.get('detailed_score',
                                                                                result.detailed_score)
        else:
            merged = {'team_a_score': data.get('team_a_score', result.team_a_score),
                      'team_b_score': data.get('team_b_score', result.team_b_score),
                      'detailed_score': data.get('detailed_score', result.detailed_score)}
            result_type = data.get('result_type', result.result_type)
            if result_type in ('NO_RESULT', 'ABANDONED', 'WALKOVER') and merged['team_a_score'] is None:
                a, b, detail = None, None, merged['detailed_score']
            else:
                a, b, detail = validate_score(match.sport, merged)
            winner, loser = validate_outcome(match, result_type, data.get('winner_team_id', result.winner_team_id),
                                             a, b)
            result.result_type = result_type
        if winner != old_winner and match.next_match_id and MatchResult.all_objects.filter(
                match_id=match.next_match_id).exists():
            raise ServiceError('The next round already has a result; correct that match first.',
                               status_code=http.HTTP_409_CONFLICT)
        result.team_a_score, result.team_b_score, result.detailed_score = a, b, detail
        result.winner_team_id, result.loser_team_id = winner, loser
        if 'remarks' in data:
            result.remarks = data['remarks']
        changed = [k for k in RESULT_SNAPSHOT if str(before.get(k)) != str(_snapshot(result).get(k))]
        if not changed and match.team_a_id is not None:
            raise ServiceError('Nothing to correct.', errors={'reason': ['No field differs from the result.']})
        result.version += 1
        result.result_status = 'CORRECTED'
        result.save()
        MatchResultRevision.objects.create(school_id=result.school_id, result=result, version=result.version - 1,
                                           previous_snapshot=before, changed_fields=changed or ['participants'],
                                           reason=data['reason'], corrected_by=actor_of(request))
        if winner != old_winner and match.next_match_id:
            nxt = SportsMatch.all_objects.get(pk=match.next_match_id)
            slot = 'team_a' if match.next_match_slot == 'A' else 'team_b'
            setattr(nxt, f'{slot}_id', winner)
            nxt.save(update_fields=[slot, 'updated_at'])
    return result


class _Null:
    def __enter__(self):
        return None

    def __exit__(self, *exc):
        return False


# ===================================================================================
# Standings and leaderboard
# ===================================================================================
def standings(tournament):
    """League / group tables from PUBLISHED results only, with the tournament's points and tie-breakers."""
    regs = approved_teams(tournament)
    table = {}
    for reg in regs:
        table[reg.team_id] = {'team_id': reg.team_id, 'team_name': reg.team.team_name, 'group_name': reg.group_name,
                              'played': 0, 'wins': 0, 'losses': 0, 'draws': 0, 'no_results': 0, 'points': 0,
                              'score_for': Decimal('0'), 'score_against': Decimal('0')}
    head = {}
    results = MatchResult.all_objects.filter(match__tournament=tournament, result_status__in=VISIBLE_RESULTS,
                                             match__team_a__isnull=False).select_related('match')
    for result in results:
        match = result.match
        a, b = table.get(match.team_a_id), table.get(match.team_b_id)
        if a is None or b is None:
            continue
        for side, score_for, score_against in ((a, result.team_a_score, result.team_b_score),
                                               (b, result.team_b_score, result.team_a_score)):
            side['played'] += 1
            side['score_for'] += score_for or 0
            side['score_against'] += score_against or 0
        if result.result_type in ('WIN', 'WALKOVER') and result.winner_team_id:
            winner, loser = (a, b) if result.winner_team_id == match.team_a_id else (b, a)
            winner['wins'] += 1
            loser['losses'] += 1
            winner['points'] += tournament.points_for_win
            loser['points'] += tournament.points_for_loss
            head[(winner['team_id'], loser['team_id'])] = head.get((winner['team_id'], loser['team_id']), 0) + 1
        elif result.result_type in ('DRAW', 'TIE'):
            for side in (a, b):
                side['draws'] += 1
                side['points'] += tournament.points_for_draw
        else:
            for side in (a, b):
                side['no_results'] += 1
    groups = {}
    for row in table.values():
        row['score_difference'] = row['score_for'] - row['score_against']
        groups.setdefault(row['group_name'], []).append(row)
    breakers = [b for b in (tournament.tie_breakers or DEFAULT_TIE_BREAKERS) if b != 'head_to_head']
    out = {}
    for group, rows in sorted(groups.items()):
        rows.sort(key=lambda r: tuple(-r[b] for b in breakers) + (r['team_name'],))
        if 'head_to_head' in (tournament.tie_breakers or []):
            for i in range(len(rows) - 1):    # swap equal neighbours when the lower one won their meeting
                x, y = rows[i], rows[i + 1]
                if all(x[b] == y[b] for b in breakers) and head.get((y['team_id'], x['team_id']), 0) > \
                        head.get((x['team_id'], y['team_id']), 0):
                    rows[i], rows[i + 1] = y, x
        for position, row in enumerate(rows, start=1):
            row['position'] = position
            row['qualified'] = bool(tournament.qualifiers_per_group) and position <= tournament.qualifiers_per_group
            row['score_for'], row['score_against'] = float(row['score_for']), float(row['score_against'])
            row['score_difference'] = float(row['score_difference'])
        out[group or 'ALL'] = rows
    return {'tie_breakers': tournament.tie_breakers or DEFAULT_TIE_BREAKERS,
            'points': {'win': tournament.points_for_win, 'draw': tournament.points_for_draw,
                       'loss': tournament.points_for_loss}, 'groups': out}


def leaderboard(tournament):
    awards = TournamentAward.all_objects.filter(tournament=tournament, is_active=True).select_related('team', 'student')
    tally = {}
    for award in awards:
        key = ('team', award.team_id) if award.team_id else ('student', award.student_id)
        name = award.team.team_name if award.team_id else (_name(award.student) if award.student_id else '')
        row = tally.setdefault(key, {'type': key[0], 'id': key[1], 'name': name, 'GOLD': 0, 'SILVER': 0,
                                     'BRONZE': 0, 'OTHER': 0, 'awards': []})
        if award.medal_type:
            row[award.medal_type] += 1
        row['awards'].append({'award_category': award.award_category, 'event_name': award.event_name,
                              'position': award.position, 'medal_type': award.medal_type})
    rows = sorted(tally.values(), key=lambda r: (-r['GOLD'], -r['SILVER'], -r['BRONZE'], r['name']))
    events = []
    for match in SportsMatch.all_objects.filter(tournament=tournament, team_a__isnull=True,
                                                result__result_status__in=VISIBLE_RESULTS):
        events.append({'match_id': match.id, 'event_name': match.event_name, 'round_name': match.round_name,
                       'results': [{'student': p.student_id, 'student_name': _name(p.student) if p.student_id else '',
                                    'position': p.position, 'result_value': p.result_value,
                                    'result_unit': p.result_unit, 'is_absent': p.is_absent}
                                   for p in match.participants.select_related('student').order_by('position')]})
    knockout = [{'match_id': m.id, 'round_name': m.round_name, 'round_number': m.round_number,
                 'team_a': m.team_a.team_name if m.team_a_id else None,
                 'team_b': m.team_b.team_name if m.team_b_id else None, 'match_status': m.match_status,
                 'winner': (m.result.winner_team.team_name if hasattr(m, 'result') and m.result.winner_team_id
                            and m.result.result_status in VISIBLE_RESULTS else None)}
                for m in SportsMatch.all_objects.filter(tournament=tournament, team_a__isnull=False)
                .select_related('team_a', 'team_b').order_by('round_number', 'match_number')] \
        if tournament.tournament_type == 'KNOCKOUT' else []
    return {'medal_table': rows, 'individual_events': events, 'knockout_progress': knockout}


# ===================================================================================
# Awards and achievements
# ===================================================================================
def _eligible_student(tournament, student_id, event_name='', match=None):
    if TournamentIndividualRegistration.all_objects.filter(
            tournament=tournament, student_id=student_id, registration_status='APPROVED').filter(
            Q(event_name__iexact=event_name) | Q(event_name='') if event_name else Q()).exists():
        return True
    rostered = TournamentRosterEntry.all_objects.filter(
        registration__tournament=tournament, registration__registration_status='APPROVED', is_active=True,
        team_member__student_id=student_id)
    if match is not None:
        rostered = rostered.filter(registration__team_id__in=[match.team_a_id, match.team_b_id])
    return rostered.exists()


def save_award(request, year, data, award=None, certificate=None):
    from school_attendance.exports import validate_upload
    require_admin(request)
    ensure_writable(year, 'awards')
    tournament = match = team = student = None
    if data.get('tournament_id'):
        tournament = Tournament.all_objects.filter(pk=data['tournament_id']).first()
        if tournament is None or tournament.school_id != year.school_id or tournament.academic_year_id != year.id:
            raise field_error('tournament_id', 'The tournament must belong to the same school and academic year.')
    elif award is not None:
        tournament = award.tournament
    if data.get('match_id'):
        match = SportsMatch.all_objects.filter(pk=data['match_id'], tournament=tournament).first()
        if match is None:
            raise field_error('match_id', 'The match must belong to the tournament.')
    if data.get('team_id'):
        team = SportsTeam.all_objects.filter(pk=data['team_id']).first()
        if team is None or team.school_id != year.school_id:
            raise field_error('team_id', 'Team not found in this school.')
    if data.get('student_id'):
        from student_profile.models import StudentProfile
        student = StudentProfile.all_objects.filter(pk=data['student_id']).first()
        if student is None or student.school_id != year.school_id:
            raise field_error('student_id', 'Student not found in this school.')
    category = data.get('award_category', getattr(award, 'award_category', 'WINNER'))
    if award is None and team is None and student is None:
        raise field_error('team_id', 'Give the winning team_id or student_id.')
    if category == 'PLAYER_OF_THE_MATCH' and match is None:
        raise field_error('match_id', 'Player of the match needs the match.')
    if category in ('BEST_PLAYER', 'BEST_BATSMAN', 'BEST_BOWLER', 'PLAYER_OF_THE_MATCH',
                    'PLAYER_OF_THE_TOURNAMENT') and student is None and award is None:
        raise field_error('student_id', 'This award goes to a student.')
    if tournament is None and not (data.get('external_reference') or '').strip() and award is None:
        raise field_error('external_reference', 'An award without a tournament needs a verifiable external reference.')
    event_name = (data.get('event_name') or '').strip()
    if tournament is not None:
        if team is not None and not TournamentTeamRegistration.all_objects.filter(
                tournament=tournament, team=team, registration_status='APPROVED').exists():
            raise field_error('team_id', 'The team is not an approved participant of the tournament.')
        if student is not None and not _eligible_student(tournament, student.pk, event_name, match):
            raise field_error('student_id', 'The student is not an approved participant of the tournament.')
    position = data.get('position', POSITION_OF.get(category) if award is None else award.position)
    if category in POSITION_OF and tournament is not None and not data.get('allow_shared_position'):
        clash = TournamentAward.all_objects.filter(tournament=tournament, award_category=category, is_active=True,
                                                   event_name__iexact=event_name).exclude(pk=getattr(award, 'pk', None))
        if clash.exists():
            raise ServiceError(f'{category} is already awarded for this tournament / event. Send '
                               f'"allow_shared_position": true when the rules allow a shared position.',
                               status_code=http.HTTP_409_CONFLICT, errors={'award_category': ['Already awarded.']})
    if certificate is not None:
        validate_upload(certificate, 'certificate')
    award = award or TournamentAward(school_id=year.school_id, academic_year=year, created_by=actor_of(request))
    award.tournament, award.match = tournament, match or award.match
    if team is not None or student is not None:
        award.team, award.student = team, student
    award.award_category, award.event_name, award.position = category, event_name or award.event_name, position
    for key in ('award_level', 'medal_type', 'award_name', 'trophy_name', 'certificate_number', 'award_date',
                'external_reference', 'remarks', 'is_active'):
        if key in data:
            setattr(award, key, data[key])
    if tournament is not None and 'award_level' not in data and award.pk is None:
        award.award_level = tournament.tournament_level
    award.is_external_verified = bool((award.external_reference or '').strip())
    if certificate is not None:
        award.certificate = certificate
    award.save()
    return award


def save_achievement(request, year, student, data, achievement=None, certificate=None):
    from school_attendance.exports import validate_upload
    require_admin(request)
    ensure_writable(year, 'achievements')
    same_school('student_id', student, year.school_id, 'student')
    sport = tournament = coach = None
    if data.get('sport_id'):
        sport = SportMaster.all_objects.filter(pk=data['sport_id'], school_id=year.school_id).first()
        if sport is None:
            raise field_error('sport_id', 'Sport not found in this school.')
    if data.get('tournament_id'):
        tournament = Tournament.all_objects.filter(pk=data['tournament_id'], school_id=year.school_id,
                                                   academic_year=year).first()
        if tournament is None:
            raise field_error('tournament_id', 'The tournament must belong to the same school and year.')
    if data.get('coach_id'):
        from school_class_teacher.models import teacherProfile
        coach = teacherProfile.all_objects.filter(pk=data['coach_id'], school_id=year.school_id).first()
        if coach is None:
            raise field_error('coach_id', 'The coach must be a teacher of the same school.')
    if certificate is not None:
        validate_upload(certificate, 'certificate')
    achievement = achievement or SportsAchievement(school_id=year.school_id, academic_year=year, student=student,
                                                   created_by=actor_of(request))
    for key in ('competition_level', 'achievement_name', 'position', 'medal_type', 'achievement_date',
                'organizing_authority', 'external_reference', 'remarks', 'is_active'):
        if key in data:
            setattr(achievement, key, data[key])
    if 'sport_id' in data:
        achievement.sport = sport
    if 'tournament_id' in data:
        achievement.tournament = tournament
    if 'coach_id' in data:
        achievement.coach = coach
    if certificate is not None:
        achievement.certificate = certificate
    achievement.save()
    return achievement


# ===================================================================================
# History, reports, dashboard
# ===================================================================================
def student_sports_history(student, year=None, published_only=False):
    def by_year(qs):
        return qs.filter(academic_year=year) if year is not None else qs
    memberships = by_year(TeamMember.all_objects.filter(student=student)).select_related(
        'team', 'team__sport', 'academic_year')
    rosters = TournamentRosterEntry.all_objects.filter(team_member__student=student).select_related(
        'registration__tournament', 'registration__team', 'registration__academic_year')
    if year is not None:
        rosters = rosters.filter(registration__academic_year=year)
    individual = by_year(TournamentIndividualRegistration.all_objects.filter(student=student)).select_related(
        'tournament', 'academic_year')
    awards = by_year(TournamentAward.all_objects.filter(Q(student=student) | Q(
        team__in=TeamMember.all_objects.filter(student=student).values('team')), is_active=True)) \
        .select_related('tournament', 'team', 'academic_year')
    achievements = by_year(SportsAchievement.all_objects.filter(student=student, is_active=True)).select_related(
        'sport', 'academic_year')
    events = MatchParticipant.all_objects.filter(student=student).select_related('match', 'match__tournament',
                                                                                 'match__academic_year')
    if published_only:
        events = events.filter(match__result__result_status__in=VISIBLE_RESULTS)
    if year is not None:
        events = events.filter(match__academic_year=year)
    return {
        'team_memberships': [{'team_id': m.team_id, 'team_name': m.team.team_name, 'sport': m.team.sport.sport_name,
                              'academic_year': m.academic_year.year_range, 'player_role': m.player_role,
                              'jersey_number': m.jersey_number, 'membership_status': m.membership_status,
                              'joining_date': m.joining_date, 'left_date': m.left_date} for m in memberships],
        'tournament_participation': [
            {'tournament_id': r.registration.tournament_id, 'tournament_name': r.registration.tournament.tournament_name,
             'academic_year': r.registration.academic_year.year_range, 'team_name': r.registration.team.team_name,
             'registration_status': r.registration.registration_status, 'on_roster': r.is_active} for r in rosters
        ] + [{'tournament_id': r.tournament_id, 'tournament_name': r.tournament.tournament_name,
              'academic_year': r.academic_year.year_range, 'event_name': r.event_name,
              'registration_status': r.registration_status} for r in individual],
        'event_results': [{'match_id': p.match_id, 'event_name': p.match.event_name,
                           'tournament_name': p.match.tournament.tournament_name if p.match.tournament_id else None,
                           'academic_year': p.match.academic_year.year_range, 'position': p.position,
                           'result_value': p.result_value, 'result_unit': p.result_unit} for p in events],
        'awards': [{'id': a.id, 'academic_year': a.academic_year.year_range, 'award_category': a.award_category,
                    'tournament_name': a.tournament.tournament_name if a.tournament_id else None,
                    'team_name': a.team.team_name if a.team_id else None, 'individual': a.student_id == student.pk,
                    'position': a.position, 'medal_type': a.medal_type, 'award_name': a.award_name,
                    'award_date': a.award_date, 'has_certificate': bool(a.certificate)} for a in awards],
        'achievements': [{'id': a.id, 'academic_year': a.academic_year.year_range,
                          'sport': a.sport.sport_name if a.sport_id else None, 'achievement_name': a.achievement_name,
                          'competition_level': a.competition_level, 'position': a.position,
                          'medal_type': a.medal_type, 'achievement_date': a.achievement_date,
                          'has_certificate': bool(a.certificate)} for a in achievements],
    }


def team_history(team):
    members = TeamMember.all_objects.filter(team=team).select_related('student')
    regs = TournamentTeamRegistration.all_objects.filter(team=team).select_related('tournament')
    matches = SportsMatch.all_objects.filter(Q(team_a=team) | Q(team_b=team)).select_related(
        'team_a', 'team_b', 'tournament')
    results = {r.match_id: r for r in MatchResult.all_objects.filter(match__in=matches,
                                                                     result_status__in=VISIBLE_RESULTS)}
    return {
        'team_id': team.id, 'team_name': team.team_name, 'academic_year': team.academic_year.year_range,
        'is_external': team.is_external,
        'roster': [{'member_id': m.id, 'student': m.student_id, 'student_name': _name(m.student),
                    'player_role': m.player_role, 'jersey_number': m.jersey_number,
                    'membership_status': m.membership_status, 'joining_date': m.joining_date,
                    'left_date': m.left_date} for m in members.order_by('player_role', 'id')],
        'tournaments': [{'registration_id': r.id, 'tournament_id': r.tournament_id,
                         'tournament_name': r.tournament.tournament_name, 'registration_status': r.registration_status,
                         'group_name': r.group_name, 'seed': r.seed} for r in regs],
        'matches': [{'match_id': m.id, 'tournament': m.tournament.tournament_name if m.tournament_id else None,
                     'round_name': m.round_name, 'match_date': m.match_date,
                     'opponent': (m.team_b if m.team_a_id == team.id else m.team_a).team_name
                     if m.team_a_id and m.team_b_id else None, 'match_status': m.match_status,
                     'result': None if m.id not in results else {
                         'result_type': results[m.id].result_type,
                         'won': results[m.id].winner_team_id == team.id if results[m.id].winner_team_id else None,
                         'team_a_score': results[m.id].team_a_score, 'team_b_score': results[m.id].team_b_score}}
                    for m in matches.order_by('match_date', 'match_number')],
        'awards': list(TournamentAward.all_objects.filter(team=team, is_active=True).values(
            'id', 'award_category', 'position', 'medal_type', 'award_name', 'award_date')),
    }


def year_results(school_id, year):
    rows = []
    for t in Tournament.all_objects.filter(school_id=school_id, academic_year=year).select_related('sport') \
            .order_by('start_date', 'id'):
        winners = TournamentAward.all_objects.filter(tournament=t, is_active=True,
                                                     award_category__in=('WINNER', 'RUNNER_UP', 'THIRD_PLACE')) \
            .select_related('team', 'student').order_by('position')
        matches = SportsMatch.all_objects.filter(tournament=t)
        rows.append({'tournament_id': t.id, 'tournament_name': t.tournament_name, 'sport': t.sport.sport_name,
                     'tournament_level': t.tournament_level, 'tournament_type': t.tournament_type,
                     'status': t.status, 'start_date': t.start_date, 'end_date': t.end_date,
                     'matches': matches.count(), 'completed_matches': matches.filter(match_status='COMPLETED').count(),
                     'winners': [{'award_category': w.award_category, 'event_name': w.event_name,
                                  'position': w.position, 'medal_type': w.medal_type,
                                  'team_name': w.team.team_name if w.team_id else None,
                                  'student_name': _name(w.student) if w.student_id else None} for w in winners]})
    return rows


def winner_report(school_id, year=None, category=None):
    awards = TournamentAward.all_objects.filter(school_id=school_id, is_active=True).select_related(
        'tournament', 'team', 'student', 'academic_year')
    if year is not None:
        awards = awards.filter(academic_year=year)
    if category:
        awards = awards.filter(award_category=category)
    return [{'award_id': a.id, 'academic_year': a.academic_year.year_range,
             'tournament_name': a.tournament.tournament_name if a.tournament_id else None,
             'award_category': a.award_category, 'event_name': a.event_name, 'position': a.position,
             'medal_type': a.medal_type, 'award_level': a.award_level,
             'team_name': a.team.team_name if a.team_id else None,
             'student': a.student_id, 'student_name': _name(a.student) if a.student_id else None,
             'award_date': a.award_date, 'external_reference': a.external_reference}
            for a in awards.order_by('-academic_year__year_range', 'tournament_id', 'position')]


def medal_distribution(school_id, year=None):
    awards = TournamentAward.all_objects.filter(school_id=school_id, is_active=True).exclude(medal_type='')
    achievements = SportsAchievement.all_objects.filter(school_id=school_id, is_active=True).exclude(medal_type='')
    if year is not None:
        awards, achievements = awards.filter(academic_year=year), achievements.filter(academic_year=year)
    totals = {}
    for row in awards.order_by().values('award_level', 'medal_type').annotate(n=Count('id')):
        totals.setdefault(row['award_level'], {}).setdefault(row['medal_type'], 0)
        totals[row['award_level']][row['medal_type']] += row['n']
    for row in achievements.order_by().values('competition_level', 'medal_type').annotate(n=Count('id')):
        totals.setdefault(row['competition_level'], {}).setdefault(row['medal_type'], 0)
        totals[row['competition_level']][row['medal_type']] += row['n']
    return totals


def participation_report(school_id, year):
    sports = SportMaster.all_objects.filter(school_id=school_id).order_by('sport_name')
    rows = []
    for sport in sports:
        teams = SportsTeam.all_objects.filter(sport=sport, academic_year=year, is_external=False)
        members = TeamMember.all_objects.filter(team__in=teams, membership_status='ACTIVE')
        individual = TournamentIndividualRegistration.all_objects.filter(tournament__sport=sport, academic_year=year)
        rows.append({'sport_id': sport.id, 'sport': sport.sport_name, 'teams': teams.count(),
                     'team_players': members.values('student').distinct().count(),
                     'tournaments': Tournament.all_objects.filter(sport=sport, academic_year=year).count(),
                     'individual_entries': individual.exclude(registration_status__in=('REJECTED', 'WITHDRAWN'))
                     .count()})
    return rows


def dashboard(school_id, year):
    today = timezone.localdate()
    tournaments = Tournament.all_objects.filter(school_id=school_id)
    matches = SportsMatch.all_objects.filter(school_id=school_id)
    teams = SportsTeam.all_objects.filter(school_id=school_id, is_active=True, is_external=False)
    awards = TournamentAward.all_objects.filter(school_id=school_id, is_active=True)
    if year is not None:
        tournaments, matches = tournaments.filter(academic_year=year), matches.filter(academic_year=year)
        teams, awards = teams.filter(academic_year=year), awards.filter(academic_year=year)
    grounds = Ground.all_objects.filter(school_id=school_id, is_active=True)
    return {
        'academic_year_id': year.id if year else None,
        'total_sports': SportMaster.all_objects.filter(school_id=school_id, is_active=True).count(),
        'total_grounds': grounds.count(),
        'available_grounds': grounds.filter(availability_status='AVAILABLE').exclude(
            pk__in=GroundMaintenance.all_objects.filter(status='SCHEDULED', start_date__lte=today,
                                                        end_date__gte=today).values('ground')).count(),
        'active_teams': teams.count(),
        'upcoming_tournaments': tournaments.filter(start_date__gte=today).exclude(status='CANCELLED').count(),
        'scheduled_matches': matches.filter(match_status='SCHEDULED').count(),
        'completed_matches': matches.filter(match_status='COMPLETED').count(),
        'winners': awards.filter(award_category='WINNER').count(),
        'medals': {m: awards.filter(medal_type=m).count() for m in ('GOLD', 'SILVER', 'BRONZE', 'OTHER')},
        'upcoming_matches': list(matches.filter(match_date__gte=today, match_date__lte=today + timedelta(days=14),
                                                match_status='SCHEDULED').order_by('match_date', 'start_time')
                                 .values('id', 'match_date', 'start_time', 'round_name', 'tournament_id')[:10]),
    }
