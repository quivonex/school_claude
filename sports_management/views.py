"""
Batch 9: sports, ground, team, tournament, match, result and award APIs
(all POST, /sports_management/... and /api/v1/sports_management/...).
Rules live in services.py; roles in accounts/access_policy.py.
"""
from django.db.models import Q
from rest_framework import status

from marksheet.services import (actor_of, get_owned, get_year, is_admin_role, resolve_school_id,
                                user_role, year_for_request)
from school_attendance.api import (ServiceAPIView, ServiceError, field_error, list_page, list_rows, request_params,
                                   success, validated)
from student_profile.enrollment_service import get_student

from . import services
from .models import (Ground, GroundBooking, GroundMaintenance, MatchResult, SportMaster, SportsAchievement,
                     SportsMatch, SportsTeam, TeamMember, Tournament, TournamentAward,
                     TournamentIndividualRegistration, TournamentTeamRegistration)
from .serializers import (SportsAchievementCreateSerializer, SportsAchievementListSerializer, SportsAchievementOutputSerializer,
                          SportsAchievementUpdateSerializer, SportsActiveSerializer, AllocationSerializer, AvailabilitySerializer,
                          AwardCreateSerializer, AwardListSerializer, AwardOutputSerializer, AwardUpdateSerializer,
                          BookingCancelSerializer, BookingCreateSerializer, BookingListSerializer,
                          BookingOutputSerializer, CalendarSerializer, GroundCreateSerializer, GroundListSerializer,
                          GroundOutputSerializer, GroundStatusSerializer, GroundUpdateSerializer, SportsIdSerializer,
                          IndividualRegisterSerializer, IndividualRegistrationOutputSerializer,
                          MaintenanceCreateSerializer, MaintenanceListSerializer, MaintenanceOutputSerializer,
                          MaintenanceStatusSerializer, MatchCreateSerializer, MatchListSerializer,
                          MatchOutputSerializer, MatchResultOutputSerializer, MatchStatusSerializer,
                          MatchUpdateSerializer, MemberListSerializer, MemberOutputSerializer, MemberRemoveSerializer,
                          MemberUpdateSerializer, MembersAddSerializer, ParticipantDecisionSerializer,
                          ParticipantListSerializer, RescheduleSerializer, ResultCorrectSerializer,
                          SportsRevisionOutputSerializer, RosterSerializer, ScoreEntrySerializer, SportCreateSerializer,
                          SportListSerializer, SportOutputSerializer, SportUpdateSerializer, SportsStudentHistorySerializer,
                          TeamCreateSerializer, TeamListSerializer, TeamOutputSerializer, TeamRegisterSerializer,
                          TeamRegistrationOutputSerializer, TeamRolesSerializer, TeamUpdateSerializer,
                          TournamentCreateSerializer, TournamentIdSerializer, TournamentListSerializer,
                          TournamentOutputSerializer, TournamentStatusSerializer, TournamentUpdateSerializer,
                          UtilizationSerializer, SportsYearSerializer)


def _school(request, params):
    return resolve_school_id(request, params, required=False)


def _scoped(request, params, queryset):
    school_id = _school(request, params)
    return queryset.filter(school_id=school_id) if school_id else queryset


def _active_filter(queryset, data):
    return queryset.filter(is_active=data['is_active']) if data.get('is_active') is not None else queryset


def _sport(request, pk, field='sport_id'):
    return get_owned(request, SportMaster, pk, field, 'Sport')


def _ground(request, pk, field='ground_id'):
    return get_owned(request, Ground, pk, field, 'Ground')


def _team(request, pk, field='team_id'):
    return get_owned(request, SportsTeam, pk, field, 'Team', ('academic_year', 'sport'))


def _tournament(request, pk, field='tournament_id'):
    return get_owned(request, Tournament, pk, field, 'Tournament', ('academic_year', 'sport'))


def _match(request, pk, field='match_id'):
    return get_owned(request, SportsMatch, pk, field, 'Match', ('academic_year', 'tournament', 'sport'))


def _own_student(request):
    return getattr(getattr(request.user, 'profile', None), 'pk', None) if user_role(request) == 'STUDENT' else None


# ===================================================================================
# Sports master
# ===================================================================================
class SportCreateView(ServiceAPIView):
    """POST sports_management/sport/create/ {"sport_name": "Kabaddi", "sport_code": "KBD", "scoring_format": "POINTS",
    "participation_type": "TEAM", "minimum_players": 7, "maximum_players": 12}"""
    serializer_class = SportCreateSerializer

    def handle(self, request):
        data = validated(SportCreateSerializer, request.data)
        sport = services.save_sport(resolve_school_id(request, data), data, actor_of(request))
        return success('Sport created successfully.', SportOutputSerializer(sport).data, status.HTTP_201_CREATED)


class SportRetrieveView(ServiceAPIView):
    serializer_class = SportsIdSerializer

    def handle(self, request):
        return success('Sport retrieved successfully.',
                       SportOutputSerializer(_sport(request, request_params(request).get('id'), 'id')).data)


class SportListView(ServiceAPIView):
    serializer_class = SportListSerializer

    def handle(self, request):
        params = request_params(request)
        data = validated(SportListSerializer, params)
        queryset = _active_filter(_scoped(request, params, SportMaster.all_objects.all()), data)
        for key in ('sport_category', 'participation_type'):
            if data.get(key):
                queryset = queryset.filter(**{key: data[key]})
        if data.get('search'):
            queryset = queryset.filter(Q(sport_name__icontains=data['search']) | Q(sport_code__icontains=data['search']))
        return list_page(queryset.order_by('sport_name'), params, SportOutputSerializer,
                         'Sports retrieved successfully.')


class SportUpdateView(ServiceAPIView):
    serializer_class = SportUpdateSerializer

    def handle(self, request):
        data = validated(SportUpdateSerializer, request.data)
        sport = _sport(request, data['id'], 'id')
        sport = services.save_sport(sport.school_id, data, actor_of(request), sport)
        return success('Sport updated successfully.', SportOutputSerializer(sport).data)


class SportStatusView(ServiceAPIView):
    """POST sports_management/sport/status/ {"id": 2, "is_active": false} (deactivate; never deleted)."""
    serializer_class = SportsActiveSerializer

    def handle(self, request):
        data = validated(SportsActiveSerializer, request.data)
        sport = _sport(request, data['id'], 'id')
        sport.is_active = data['is_active']
        sport.save(update_fields=['is_active', 'updated_at'])
        return success('Sport status updated.', SportOutputSerializer(sport).data)


# ===================================================================================
# Grounds, availability, maintenance
# ===================================================================================
class GroundCreateView(ServiceAPIView):
    """POST (JSON or multipart with ground_image) sports_management/ground/create/"""
    serializer_class = GroundCreateSerializer

    def handle(self, request):
        data = validated(GroundCreateSerializer, request.data)
        ground = services.save_ground(resolve_school_id(request, data), data, actor_of(request),
                                      image=request.FILES.get('ground_image'))
        return success('Ground created successfully.', GroundOutputSerializer(ground).data, status.HTTP_201_CREATED)


class GroundRetrieveView(ServiceAPIView):
    serializer_class = SportsIdSerializer

    def handle(self, request):
        return success('Ground retrieved successfully.',
                       GroundOutputSerializer(_ground(request, request_params(request).get('id'), 'id')).data)


class GroundListView(ServiceAPIView):
    serializer_class = GroundListSerializer

    def handle(self, request):
        params = request_params(request)
        data = validated(GroundListSerializer, params)
        queryset = _active_filter(_scoped(request, params, Ground.all_objects.prefetch_related('supported_sports')),
                                  data)
        for key in ('ground_type', 'availability_status'):
            if data.get(key):
                queryset = queryset.filter(**{key: data[key]})
        if data.get('sport_id'):
            queryset = queryset.filter(supported_sports__id=data['sport_id'])
        if data.get('search'):
            queryset = queryset.filter(Q(ground_name__icontains=data['search']) | Q(location__icontains=data['search']))
        return list_page(queryset.order_by('ground_name').distinct(), params, GroundOutputSerializer,
                         'Grounds retrieved successfully.')


class GroundUpdateView(ServiceAPIView):
    serializer_class = GroundUpdateSerializer

    def handle(self, request):
        data = validated(GroundUpdateSerializer, request.data)
        ground = _ground(request, data['id'], 'id')
        ground = services.save_ground(ground.school_id, data, actor_of(request), ground,
                                      image=request.FILES.get('ground_image'))
        return success('Ground updated successfully.', GroundOutputSerializer(ground).data)


class GroundStatusView(ServiceAPIView):
    """POST sports_management/ground/status/ {"id": 3, "is_active": false} or {"id": 3, "availability_status": "UNAVAILABLE"}"""
    serializer_class = GroundStatusSerializer

    def handle(self, request):
        data = validated(GroundStatusSerializer, request.data)
        ground = _ground(request, data['id'], 'id')
        for key in ('is_active', 'availability_status'):
            if key in data:
                setattr(ground, key, data[key])
        ground.save()
        return success('Ground status updated.', GroundOutputSerializer(ground).data)


class GroundAvailabilityView(ServiceAPIView):
    """POST sports_management/ground/availability/ {"ground_id": 3, "date": "2026-12-10", "start_time": "16:00", "end_time": "17:30"}"""
    serializer_class = AvailabilitySerializer

    def handle(self, request):
        data = validated(AvailabilitySerializer, request_params(request))
        ground = _ground(request, data['ground_id'])
        return success('Ground availability.', services.availability(ground, data['date'], data.get('start_time'),
                                                                     data.get('end_time')))


class MaintenanceCreateView(ServiceAPIView):
    serializer_class = MaintenanceCreateSerializer

    def handle(self, request):
        data = validated(MaintenanceCreateSerializer, request.data)
        window, clashes = services.add_maintenance(_ground(request, data['ground_id']), data, actor_of(request))
        return success('Maintenance scheduled.' + (' Some bookings fall in this window; cancel or move them.'
                                                   if clashes else ''),
                       {**MaintenanceOutputSerializer(window).data, 'conflicting_bookings': clashes},
                       status.HTTP_201_CREATED)


class MaintenanceListView(ServiceAPIView):
    serializer_class = MaintenanceListSerializer

    def handle(self, request):
        params = request_params(request)
        data = validated(MaintenanceListSerializer, params)
        queryset = _scoped(request, params, GroundMaintenance.all_objects.all())
        for key in ('ground_id', 'status'):
            if data.get(key):
                queryset = queryset.filter(**{key: data[key]})
        return list_page(queryset.order_by('-start_date'), params, MaintenanceOutputSerializer,
                         'Maintenance windows retrieved successfully.')


class MaintenanceStatusView(ServiceAPIView):
    serializer_class = MaintenanceStatusSerializer

    def handle(self, request):
        data = validated(MaintenanceStatusSerializer, request.data)
        window = get_owned(request, GroundMaintenance, data['id'], 'id', 'Maintenance window')
        if window.status != 'SCHEDULED':
            raise ServiceError(f'A {window.status} window cannot change.', status_code=status.HTTP_409_CONFLICT)
        window.status = data['status']
        window.save(update_fields=['status', 'updated_at'])
        return success('Maintenance window updated.', MaintenanceOutputSerializer(window).data)


# ===================================================================================
# Bookings and calendar
# ===================================================================================
class BookingCreateView(ServiceAPIView):
    """
    POST sports_management/booking/create/
        {"ground_id": 3, "booking_date": "2026-12-10", "start_time": "16:00", "end_time": "17:30",
         "booking_purpose": "PRACTICE", "sport_id": 2}
    Admin: CONFIRMED at once. Teacher (coach): PENDING until an admin confirms. Overlaps -> 409.
    """
    serializer_class = BookingCreateSerializer

    def handle(self, request):
        data = validated(BookingCreateSerializer, request.data)
        ground = _ground(request, data['ground_id'])
        year = year_for_request(request, {**data, 'school_id': ground.school_id})
        if year is None:
            raise field_error('academic_year_id', 'academic_year_id is required (the school has no current year).')
        if year.school_id != ground.school_id:
            raise field_error('academic_year_id', 'The academic year belongs to another school.')
        sport = _sport(request, data['sport_id']) if data.get('sport_id') else None
        tournament = _tournament(request, data['tournament_id']) if data.get('tournament_id') else None
        booking = services.book(ground, year, data['booking_date'], data['start_time'], data['end_time'],
                                actor_of(request), data.get('booking_purpose') or 'PRACTICE', sport, tournament,
                                data.get('remarks', ''),
                                booking_status='CONFIRMED' if is_admin_role(request) else 'PENDING')
        return success('Ground booked.' if booking.booking_status == 'CONFIRMED' else
                       'Booking requested; an admin must confirm it.', BookingOutputSerializer(booking).data,
                       status.HTTP_201_CREATED)


class BookingRetrieveView(ServiceAPIView):
    serializer_class = SportsIdSerializer

    def handle(self, request):
        booking = get_owned(request, GroundBooking, request_params(request).get('id'), 'id', 'Booking', ('ground',))
        return success('Booking retrieved successfully.', BookingOutputSerializer(booking).data)


class BookingListView(ServiceAPIView):
    serializer_class = BookingListSerializer

    def handle(self, request):
        params = request_params(request)
        data = validated(BookingListSerializer, params)
        queryset = _scoped(request, params, GroundBooking.all_objects.select_related('ground'))
        if data.get('academic_year_id'):
            queryset = queryset.filter(academic_year=get_year(request, data['academic_year_id']))
        for key in ('ground_id', 'booking_status', 'booking_purpose'):
            if data.get(key):
                queryset = queryset.filter(**{key: data[key]})
        if data.get('date_from'):
            queryset = queryset.filter(booking_date__gte=data['date_from'])
        if data.get('date_to'):
            queryset = queryset.filter(booking_date__lte=data['date_to'])
        return list_page(queryset.order_by('booking_date', 'start_time'), params, BookingOutputSerializer,
                         'Bookings retrieved successfully.')


class BookingConfirmView(ServiceAPIView):
    serializer_class = SportsIdSerializer

    def handle(self, request):
        data = validated(SportsIdSerializer, request.data)
        booking = get_owned(request, GroundBooking, data['id'], 'id', 'Booking', ('ground', 'academic_year'))
        return success('Booking confirmed.',
                       BookingOutputSerializer(services.confirm_booking(booking, actor_of(request))).data)


class BookingCancelView(ServiceAPIView):
    serializer_class = BookingCancelSerializer

    def handle(self, request):
        data = validated(BookingCancelSerializer, request.data)
        booking = get_owned(request, GroundBooking, data['id'], 'id', 'Booking', ('ground', 'academic_year'))
        if not is_admin_role(request) and booking.booked_by_id != getattr(request.user, 'pk', None):
            raise ServiceError('You can only cancel your own booking requests.', status_code=status.HTTP_403_FORBIDDEN)
        return success('Booking cancelled.', BookingOutputSerializer(services.cancel_booking(booking,
                                                                                             data['remarks'])).data)


class BookingCalendarView(ServiceAPIView):
    """POST sports_management/booking/calendar/ {"date_from": "2026-12-01", "date_to": "2026-12-31", "ground_id": 3?}"""
    serializer_class = CalendarSerializer

    def handle(self, request):
        params = request_params(request)
        data = validated(CalendarSerializer, params)
        school_id = _school(request, params)
        if school_id is None:
            raise field_error('school_id', 'school_id is required for a super admin.')
        if data.get('ground_id'):
            _ground(request, data['ground_id'])
        return success('Ground booking calendar.', services.calendar(school_id, data['date_from'], data['date_to'],
                                                                     data.get('ground_id')))


# ===================================================================================
# Teams and players
# ===================================================================================
class TeamCreateView(ServiceAPIView):
    """POST (JSON or multipart with team_logo) sports_management/team/create/
    {"academic_year_id": 2, "sport_id": 1, "team_name": "U14 Boys", "team_code": "U14B", "team_category": "AGE_GROUP",
     "age_group": "Under 14", "gender_category": "BOYS", "coach_id": 7}"""
    serializer_class = TeamCreateSerializer

    def handle(self, request):
        data = validated(TeamCreateSerializer, request.data)
        team = services.save_team(request, get_year(request, data['academic_year_id']),
                                  _sport(request, data['sport_id']), data, logo=request.FILES.get('team_logo'))
        return success('Team created successfully.', TeamOutputSerializer(team).data, status.HTTP_201_CREATED)


class TeamRetrieveView(ServiceAPIView):
    serializer_class = SportsIdSerializer

    def handle(self, request):
        team = _team(request, request_params(request).get('id'), 'id')
        members = TeamMember.all_objects.filter(team=team).select_related('student').order_by('player_role', 'id')
        return success('Team retrieved successfully.', {**TeamOutputSerializer(team).data,
                                                        'members': MemberOutputSerializer(members, many=True).data})


class TeamListView(ServiceAPIView):
    serializer_class = TeamListSerializer

    def handle(self, request):
        params = request_params(request)
        data = validated(TeamListSerializer, params)
        queryset = _active_filter(_scoped(request, params, SportsTeam.all_objects.select_related('sport')), data)
        if data.get('academic_year_id'):
            queryset = queryset.filter(academic_year=get_year(request, data['academic_year_id']))
        for key in ('sport_id', 'team_category'):
            if data.get(key):
                queryset = queryset.filter(**{key: data[key]})
        if data.get('is_external') is not None:
            queryset = queryset.filter(is_external=data['is_external'])
        if data.get('search'):
            queryset = queryset.filter(Q(team_name__icontains=data['search']) | Q(team_code__icontains=data['search']))
        if user_role(request) == 'STUDENT':
            queryset = queryset.filter(pk__in=TeamMember.all_objects.filter(student_id=_own_student(request))
                                       .values('team'))
        return list_page(queryset.order_by('team_name'), params, TeamOutputSerializer, 'Teams retrieved successfully.')


class TeamUpdateView(ServiceAPIView):
    serializer_class = TeamUpdateSerializer

    def handle(self, request):
        data = validated(TeamUpdateSerializer, request.data)
        team = _team(request, data['id'], 'id')
        services.require(services.can_manage_team(request, team), 'Only an admin or the coach can edit the team.')
        if 'coach_id' in data:
            services.require_admin(request)
        team = services.save_team(request, team.academic_year, team.sport, data, team,
                                  logo=request.FILES.get('team_logo'))
        return success('Team updated successfully.', TeamOutputSerializer(team).data)


class TeamStatusView(ServiceAPIView):
    serializer_class = SportsActiveSerializer

    def handle(self, request):
        from marksheet.services import ensure_writable
        data = validated(SportsActiveSerializer, request.data)
        team = _team(request, data['id'], 'id')
        ensure_writable(team.academic_year, 'teams')
        team.is_active = data['is_active']
        team.save(update_fields=['is_active', 'updated_at'])
        return success('Team status updated.', TeamOutputSerializer(team).data)


class TeamRolesView(ServiceAPIView):
    """POST sports_management/team/roles/ {"id": 4, "captain_id": 51, "vice_captain_id": 52, "coach_id": 7}"""
    serializer_class = TeamRolesSerializer

    def handle(self, request):
        data = validated(TeamRolesSerializer, request.data)
        team = services.assign_roles(request, _team(request, data['id'], 'id'), data)
        return success('Captain / vice-captain / coach updated.', TeamOutputSerializer(team).data)


class TeamHistoryView(ServiceAPIView):
    serializer_class = SportsIdSerializer

    def handle(self, request):
        team = _team(request, request_params(request).get('id'), 'id')
        return success('Team history retrieved successfully.', services.team_history(team))


class MembersAddView(ServiceAPIView):
    """POST sports_management/team-member/add/ {"team_id": 4, "players": [{"student_id": 51, "jersey_number": "7"}]}
    One or many players; all or nothing."""
    serializer_class = MembersAddSerializer

    def handle(self, request):
        data = validated(MembersAddSerializer, request.data)
        rows = services.add_members(request, _team(request, data['team_id']), data['players'])
        return success(f'{len(rows)} player(s) added.', MemberOutputSerializer(rows, many=True).data,
                       status.HTTP_201_CREATED)


class MemberListView(ServiceAPIView):
    serializer_class = MemberListSerializer

    def handle(self, request):
        params = request_params(request)
        data = validated(MemberListSerializer, params)
        queryset = _scoped(request, params, TeamMember.all_objects.select_related('student'))
        if data.get('academic_year_id'):
            queryset = queryset.filter(academic_year=get_year(request, data['academic_year_id']))
        for key in ('team_id', 'student_id', 'membership_status'):
            if data.get(key):
                queryset = queryset.filter(**{key: data[key]})
        if user_role(request) == 'STUDENT':
            queryset = queryset.filter(student_id=_own_student(request))
        return list_page(queryset.order_by('team_id', 'player_role', 'id'), params, MemberOutputSerializer,
                         'Team members retrieved successfully.')


class MemberRemoveView(ServiceAPIView):
    """POST sports_management/team-member/remove/ {"id": 90, "remarks": "Left the school"} - history is kept."""
    serializer_class = MemberRemoveSerializer

    def handle(self, request):
        data = validated(MemberRemoveSerializer, request.data)
        member = get_owned(request, TeamMember, data['id'], 'id', 'Team member', ('team', 'team__academic_year'))
        member = services.remove_member(request, member, data['membership_status'], data['remarks'])
        return success('Player removed from active participation.', MemberOutputSerializer(member).data)


class MemberUpdateView(ServiceAPIView):
    serializer_class = MemberUpdateSerializer

    def handle(self, request):
        from marksheet.services import ensure_writable
        data = validated(MemberUpdateSerializer, request.data)
        member = get_owned(request, TeamMember, data['id'], 'id', 'Team member', ('team', 'team__academic_year'))
        services.require(services.can_manage_team(request, member.team), 'Only an admin or the coach can do this.')
        ensure_writable(member.team.academic_year, 'teams')
        jersey = (data.get('jersey_number') or '').strip() if 'jersey_number' in data else member.jersey_number
        if jersey and TeamMember.all_objects.filter(team=member.team, membership_status='ACTIVE',
                                                    jersey_number=jersey).exclude(pk=member.pk).exists():
            raise ServiceError('This jersey number is already used in the team.', status_code=status.HTTP_409_CONFLICT,
                               errors={'jersey_number': ['Already used.']})
        member.jersey_number = jersey
        if data.get('player_role') and member.player_role not in ('CAPTAIN', 'VICE_CAPTAIN'):
            member.player_role = data['player_role']
        if data.get('remarks'):
            member.remarks = '; '.join(p for p in (member.remarks, data['remarks']) if p)
        member.save()
        return success('Player updated.', MemberOutputSerializer(member).data)


# ===================================================================================
# Tournaments and participants
# ===================================================================================
class TournamentCreateView(ServiceAPIView):
    """POST sports_management/tournament/create/ {"academic_year_id": 2, "sport_id": 1, "tournament_name": "Inter-house Kabaddi",
    "tournament_code": "IHK26", "tournament_type": "LEAGUE", "start_date": "2026-12-01", "end_date": "2026-12-15",
    "points_for_win": 2, "points_for_draw": 1, "tie_breakers": ["points", "score_difference"]}"""
    serializer_class = TournamentCreateSerializer

    def handle(self, request):
        data = validated(TournamentCreateSerializer, request.data)
        tournament = services.save_tournament(request, get_year(request, data['academic_year_id']),
                                              _sport(request, data['sport_id']), data)
        return success('Tournament created successfully.', TournamentOutputSerializer(tournament).data,
                       status.HTTP_201_CREATED)


class TournamentRetrieveView(ServiceAPIView):
    serializer_class = SportsIdSerializer

    def handle(self, request):
        tournament = _tournament(request, request_params(request).get('id'), 'id')
        return success('Tournament retrieved successfully.', TournamentOutputSerializer(tournament).data)


class TournamentListView(ServiceAPIView):
    serializer_class = TournamentListSerializer

    def handle(self, request):
        params = request_params(request)
        data = validated(TournamentListSerializer, params)
        queryset = _active_filter(_scoped(request, params, Tournament.all_objects.select_related(
            'academic_year', 'sport')), data)
        if data.get('academic_year_id'):
            queryset = queryset.filter(academic_year=get_year(request, data['academic_year_id']))
        for key in ('sport_id', 'tournament_level', 'tournament_type', 'status'):
            if data.get(key):
                queryset = queryset.filter(**{key: data[key]})
        if data.get('search'):
            queryset = queryset.filter(Q(tournament_name__icontains=data['search'])
                                       | Q(tournament_code__icontains=data['search']))
        return list_page(queryset.order_by('-start_date', '-id'), params, TournamentOutputSerializer,
                         'Tournaments retrieved successfully.')


class TournamentUpdateView(ServiceAPIView):
    serializer_class = TournamentUpdateSerializer

    def handle(self, request):
        data = validated(TournamentUpdateSerializer, request.data)
        tournament = _tournament(request, data['id'], 'id')
        tournament = services.save_tournament(request, tournament.academic_year, tournament.sport, data, tournament)
        return success('Tournament updated successfully.', TournamentOutputSerializer(tournament).data)


class TournamentStatusView(ServiceAPIView):
    serializer_class = TournamentStatusSerializer

    def handle(self, request):
        data = validated(TournamentStatusSerializer, request.data)
        tournament = services.tournament_status(_tournament(request, data['id'], 'id'), data['status'])
        return success(f'Tournament status changed to {tournament.status}.',
                       TournamentOutputSerializer(tournament).data)


class TeamRegisterView(ServiceAPIView):
    """POST sports_management/tournament/team-register/ {"tournament_id": 3, "team_id": 4, "group_name": "A"}"""
    serializer_class = TeamRegisterSerializer

    def handle(self, request):
        data = validated(TeamRegisterSerializer, request.data)
        reg = services.register_team(request, _tournament(request, data['tournament_id']),
                                     _team(request, data['team_id']), data)
        return success('Team registered.', TeamRegistrationOutputSerializer(reg).data, status.HTTP_201_CREATED)


class RosterConfirmView(ServiceAPIView):
    """POST sports_management/tournament/roster-confirm/ {"id": <team registration id>, "team_member_ids": [90, 91]}"""
    serializer_class = RosterSerializer

    def handle(self, request):
        data = validated(RosterSerializer, request.data)
        reg = get_owned(request, TournamentTeamRegistration, data['id'], 'id', 'Team registration',
                        ('team', 'team__sport', 'tournament', 'academic_year'))
        reg = services.confirm_roster(request, reg, data['team_member_ids'])
        return success('Tournament roster confirmed.', TeamRegistrationOutputSerializer(reg).data)


class IndividualRegisterView(ServiceAPIView):
    serializer_class = IndividualRegisterSerializer

    def handle(self, request):
        data = validated(IndividualRegisterSerializer, request.data)
        reg = services.register_individual(request, _tournament(request, data['tournament_id']),
                                           get_student(request, data['student_id']), data)
        return success('Student registered.', IndividualRegistrationOutputSerializer(reg).data,
                       status.HTTP_201_CREATED)


class ParticipantDecisionView(ServiceAPIView):
    """POST sports_management/tournament/participant-decision/ {"id": 8, "participant_type": "TEAM", "registration_status": "APPROVED"}"""
    serializer_class = ParticipantDecisionSerializer

    def handle(self, request):
        data = validated(ParticipantDecisionSerializer, request.data)
        model = TournamentTeamRegistration if data['participant_type'] == 'TEAM' else TournamentIndividualRegistration
        reg = get_owned(request, model, data['id'], 'id', 'Registration', ('tournament', 'academic_year'))
        reg = services.decide_participant(request, reg, data['registration_status'], (data.get('remarks') or '').strip())
        out = TeamRegistrationOutputSerializer if data['participant_type'] == 'TEAM' else \
            IndividualRegistrationOutputSerializer
        return success(f'Registration {reg.registration_status.lower()}.', out(reg).data)


class ParticipantListView(ServiceAPIView):
    serializer_class = ParticipantListSerializer

    def handle(self, request):
        params = request_params(request)
        data = validated(ParticipantListSerializer, params)
        tournament = _tournament(request, data['tournament_id'])
        if tournament.participation_type == 'TEAM':
            queryset = TournamentTeamRegistration.all_objects.filter(tournament=tournament).select_related('team')
            serializer = TeamRegistrationOutputSerializer
        else:
            queryset = TournamentIndividualRegistration.all_objects.filter(tournament=tournament) \
                .select_related('student')
            serializer = IndividualRegistrationOutputSerializer
        if data.get('registration_status'):
            queryset = queryset.filter(registration_status=data['registration_status'])
        return list_page(queryset.order_by('group_name', 'seed', 'id'), params, serializer,
                         'Participants retrieved successfully.', {'participation_type': tournament.participation_type})


class AllocationView(ServiceAPIView):
    """POST sports_management/tournament/allocate/ {"tournament_id": 3, "entries": [{"registration_id": 8, "group_name": "A", "seed": 1}]}"""
    serializer_class = AllocationSerializer

    def handle(self, request):
        data = validated(AllocationSerializer, request.data)
        rows = services.allocate(request, _tournament(request, data['tournament_id']), data['entries'])
        return success(f'{len(rows)} participant(s) allocated.', {'updated': [r.id for r in rows]})


class StandingsView(ServiceAPIView):
    serializer_class = TournamentIdSerializer

    def handle(self, request):
        data = validated(TournamentIdSerializer, request_params(request))
        tournament = _tournament(request, data['tournament_id'])
        return success('Tournament standings (published results only).', {
            'tournament_id': tournament.id, **services.standings(tournament)})


class LeaderboardView(ServiceAPIView):
    serializer_class = TournamentIdSerializer

    def handle(self, request):
        data = validated(TournamentIdSerializer, request_params(request))
        tournament = _tournament(request, data['tournament_id'])
        return success('Tournament leaderboard.', {'tournament_id': tournament.id,
                                                   **services.leaderboard(tournament)})


# ===================================================================================
# Matches
# ===================================================================================
class FixtureGenerateView(ServiceAPIView):
    """POST sports_management/fixture/generate/ {"tournament_id": 3} (league / round robin / groups / knockout)."""
    serializer_class = TournamentIdSerializer

    def handle(self, request):
        data = validated(TournamentIdSerializer, request.data)
        matches = services.generate_fixtures(request, _tournament(request, data['tournament_id']), data)
        return success(f'{len(matches)} fixture(s) generated. Schedule dates and grounds with match/reschedule/.',
                       MatchOutputSerializer(matches, many=True).data, status.HTTP_201_CREATED)


class MatchCreateView(ServiceAPIView):
    """POST sports_management/match/create/ {"tournament_id": 3, "team_a_registration_id": 8, "team_b_registration_id": 9,
    "ground_id": 2, "match_date": "2026-12-05", "start_time": "09:00", "end_time": "10:30", "round_name": "Round 1"}
    Individual events: {"tournament_id": 4, "event_name": "100 m", "participant_registration_ids": [21, 22, 23]}"""
    serializer_class = MatchCreateSerializer

    def handle(self, request):
        data = validated(MatchCreateSerializer, request.data)
        ground = _ground(request, data['ground_id']) if data.get('ground_id') else None
        match = services.schedule_match(request, _tournament(request, data['tournament_id']), data, ground)
        return success('Match scheduled.', MatchOutputSerializer(match).data, status.HTTP_201_CREATED)


class MatchRetrieveView(ServiceAPIView):
    serializer_class = SportsIdSerializer

    def handle(self, request):
        match = _match(request, request_params(request).get('id'), 'id')
        result = MatchResult.all_objects.filter(match=match).first()
        show = result is not None and (result.result_status in services.VISIBLE_RESULTS or is_admin_role(request)
                                       or services.can_manage_tournament(request, match.tournament))
        return success('Match retrieved successfully.', {
            **MatchOutputSerializer(match).data,
            'participants': [{'student': p.student_id, 'lane_or_order': p.lane_or_order, 'position': p.position}
                             for p in match.participants.order_by('lane_or_order', 'id')],
            'result': MatchResultOutputSerializer(result).data if show else None})


class MatchListView(ServiceAPIView):
    serializer_class = MatchListSerializer

    def handle(self, request):
        params = request_params(request)
        data = validated(MatchListSerializer, params)
        queryset = _scoped(request, params, SportsMatch.all_objects.select_related('team_a', 'team_b'))
        if data.get('academic_year_id'):
            queryset = queryset.filter(academic_year=get_year(request, data['academic_year_id']))
        for key in ('tournament_id', 'ground_id', 'match_status'):
            if data.get(key):
                queryset = queryset.filter(**{key: data[key]})
        if data.get('team_id'):
            queryset = queryset.filter(Q(team_a_id=data['team_id']) | Q(team_b_id=data['team_id']))
        if data.get('date_from'):
            queryset = queryset.filter(match_date__gte=data['date_from'])
        if data.get('date_to'):
            queryset = queryset.filter(match_date__lte=data['date_to'])
        return list_page(queryset.order_by('match_date', 'start_time', 'match_number'), params, MatchOutputSerializer,
                         'Matches retrieved successfully.')


class MatchRescheduleView(ServiceAPIView):
    serializer_class = RescheduleSerializer

    def handle(self, request):
        data = validated(RescheduleSerializer, request.data)
        match = _match(request, data['id'], 'id')
        ground = _ground(request, data['ground_id']) if data.get('ground_id') else None
        return success('Match rescheduled.', MatchOutputSerializer(services.reschedule(request, match, data,
                                                                                         ground)).data)


class MatchStatusView(ServiceAPIView):
    serializer_class = MatchStatusSerializer

    def handle(self, request):
        data = validated(MatchStatusSerializer, request.data)
        match = services.match_status(request, _match(request, data['id'], 'id'), data['match_status'],
                                      (data.get('remarks') or '').strip())
        return success(f'Match is {match.match_status}.', MatchOutputSerializer(match).data)


class MatchUpdateView(ServiceAPIView):
    """POST sports_management/match/update/ {"id": 15, "referee": "Mr. Kale"} (referee assignment, notes)."""
    serializer_class = MatchUpdateSerializer

    def handle(self, request):
        from marksheet.services import ensure_writable
        data = validated(MatchUpdateSerializer, request.data)
        match = _match(request, data['id'], 'id')
        services.require(services.can_manage_tournament(request, match.tournament))
        ensure_writable(match.academic_year, 'matches')
        for key in ('referee', 'round_name', 'remarks'):
            if key in data:
                setattr(match, key, data[key])
        match.save()
        return success('Match updated.', MatchOutputSerializer(match).data)


# ===================================================================================
# Results
# ===================================================================================
def _result(request, pk, field='id'):
    return get_owned(request, MatchResult, pk, field, 'Match result',
                     ('match', 'match__sport', 'match__tournament', 'academic_year'))


class ScoreEntryView(ServiceAPIView):
    """
    POST sports_management/result/score-entry/
      football  {"match_id": 15, "team_a_score": 2, "team_b_score": 1, "result_type": "WIN", "winner_team_id": 4}
      cricket   {"match_id": 15, "detailed_score": {"team_a": {"runs": 142, "wickets": 6, "overs": 20},
                 "team_b": {"runs": 138, "wickets": 9, "overs": 20}}, "result_type": "WIN", "winner_team_id": 4}
      badminton {"match_id": 15, "detailed_score": {"sets": [[21, 15], [18, 21], [21, 19]]}, "winner_team_id": 4}
      draw      {"match_id": 15, "team_a_score": 1, "team_b_score": 1, "result_type": "DRAW"}
      100 m     {"match_id": 16, "participants": [{"student_id": 51, "result_value": "12.84", "result_unit": "s"}]}
    """
    serializer_class = ScoreEntrySerializer

    def handle(self, request):
        data = validated(ScoreEntrySerializer, request.data)
        result = services.record_result(request, _match(request, data['match_id']), data)
        return success('Score saved (DRAFT).', MatchResultOutputSerializer(result).data)


class ResultVerifyView(ServiceAPIView):
    serializer_class = SportsIdSerializer

    def handle(self, request):
        data = validated(SportsIdSerializer, request.data)
        return success('Result verified.', MatchResultOutputSerializer(
            services.verify_result(_result(request, data['id']), actor_of(request))).data)


class ResultPublishView(ServiceAPIView):
    serializer_class = SportsIdSerializer

    def handle(self, request):
        data = validated(SportsIdSerializer, request.data)
        return success('Result published.', MatchResultOutputSerializer(
            services.publish_result(_result(request, data['id']), actor_of(request))).data)


class ResultCorrectView(ServiceAPIView):
    serializer_class = ResultCorrectSerializer

    def handle(self, request):
        data = validated(ResultCorrectSerializer, request.data)
        return success('Result corrected.', MatchResultOutputSerializer(
            services.correct_result(request, _result(request, data['id']), data)).data)


class ResultRetrieveView(ServiceAPIView):
    serializer_class = SportsIdSerializer

    def handle(self, request):
        params = request_params(request)
        result = (_result(request, params.get('id')) if params.get('id') else
                  get_owned(request, MatchResult, MatchResult.all_objects.filter(
                      match_id=params.get('match_id')).values_list('id', flat=True).first(), 'match_id',
                      'Match result'))
        if result.result_status not in services.VISIBLE_RESULTS and not (
                is_admin_role(request) or services.can_manage_tournament(request, result.match.tournament)):
            raise ServiceError('The result is not published yet.', status_code=status.HTTP_404_NOT_FOUND)
        return success('Match result retrieved successfully.', MatchResultOutputSerializer(result).data)


class ResultRevisionsView(ServiceAPIView):
    serializer_class = SportsIdSerializer

    def handle(self, request):
        result = _result(request, request_params(request).get('id'))
        services.require_admin(request)
        return success('Result revision history.', SportsRevisionOutputSerializer(
            result.revisions.order_by('-created_at', '-id'), many=True).data)


# ===================================================================================
# Awards and achievements
# ===================================================================================
class AwardCreateView(ServiceAPIView):
    """POST (JSON or multipart with certificate) sports_management/award/create/
    {"academic_year_id": 2, "tournament_id": 3, "award_category": "WINNER", "team_id": 4, "medal_type": "GOLD",
     "award_date": "2026-12-15", "trophy_name": "Inter-house Kabaddi Trophy"}"""
    serializer_class = AwardCreateSerializer

    def handle(self, request):
        data = validated(AwardCreateSerializer, request.data)
        award = services.save_award(request, get_year(request, data['academic_year_id']), data,
                                    certificate=request.FILES.get('certificate'))
        return success('Award recorded.', AwardOutputSerializer(award).data, status.HTTP_201_CREATED)


class AwardUpdateView(ServiceAPIView):
    """Also revokes an award: {"id": 5, "is_active": false, "remarks": "..."} (never deleted)."""
    serializer_class = AwardUpdateSerializer

    def handle(self, request):
        data = validated(AwardUpdateSerializer, request.data)
        award = get_owned(request, TournamentAward, data['id'], 'id', 'Award', ('academic_year', 'tournament'))
        award = services.save_award(request, award.academic_year, data, award,
                                    certificate=request.FILES.get('certificate'))
        return success('Award updated.', AwardOutputSerializer(award).data)


class AwardListView(ServiceAPIView):
    serializer_class = AwardListSerializer

    def handle(self, request):
        params = request_params(request)
        data = validated(AwardListSerializer, params)
        queryset = _scoped(request, params, TournamentAward.all_objects.filter(is_active=True))
        if data.get('academic_year_id'):
            queryset = queryset.filter(academic_year=get_year(request, data['academic_year_id']))
        for key in ('tournament_id', 'award_category', 'student_id', 'team_id', 'medal_type'):
            if data.get(key):
                queryset = queryset.filter(**{key: data[key]})
        if data.get('search'):
            queryset = queryset.filter(Q(award_name__icontains=data['search']) | Q(event_name__icontains=data['search']))
        return list_page(queryset.order_by('-award_date', 'position'), params, AwardOutputSerializer,
                         'Awards retrieved successfully.')


def _certificate_download(request, obj, field, owner_ids):
    from school_attendance.exports import file_download
    if user_role(request) == 'STUDENT' and _own_student(request) not in owner_ids:
        raise ServiceError('You can only download your own certificates.', status_code=status.HTTP_403_FORBIDDEN)
    file = getattr(obj, field)
    if not file:
        raise ServiceError('No certificate uploaded.', status_code=status.HTTP_404_NOT_FOUND)
    return file_download(file)


class AwardCertificateUploadView(ServiceAPIView):
    serializer_class = SportsIdSerializer

    def handle(self, request):
        data = validated(SportsIdSerializer, request.data)
        award = get_owned(request, TournamentAward, data['id'], 'id', 'Award', ('academic_year',))
        if request.FILES.get('certificate') is None:
            raise field_error('certificate', 'A file is required.')
        award = services.save_award(request, award.academic_year, {}, award, certificate=request.FILES['certificate'])
        return success('Certificate uploaded.', AwardOutputSerializer(award).data)


class AwardCertificateDownloadView(ServiceAPIView):
    serializer_class = SportsIdSerializer

    def handle(self, request):
        award = get_owned(request, TournamentAward, request_params(request).get('id'), 'id', 'Award')
        owners = {award.student_id} | set(TeamMember.all_objects.filter(team_id=award.team_id)
                                          .values_list('student_id', flat=True)) if award.team_id else {award.student_id}
        return _certificate_download(request, award, 'certificate', owners)


class AchievementCreateView(ServiceAPIView):
    serializer_class = SportsAchievementCreateSerializer

    def handle(self, request):
        data = validated(SportsAchievementCreateSerializer, request.data)
        achievement = services.save_achievement(request, get_year(request, data['academic_year_id']),
                                                get_student(request, data['student_id']), data,
                                                certificate=request.FILES.get('certificate'))
        return success('Sports achievement recorded.', SportsAchievementOutputSerializer(achievement).data,
                       status.HTTP_201_CREATED)


class AchievementUpdateView(ServiceAPIView):
    serializer_class = SportsAchievementUpdateSerializer

    def handle(self, request):
        data = validated(SportsAchievementUpdateSerializer, request.data)
        achievement = get_owned(request, SportsAchievement, data['id'], 'id', 'Achievement',
                                ('academic_year', 'student'))
        achievement = services.save_achievement(request, achievement.academic_year, achievement.student, data,
                                                achievement, certificate=request.FILES.get('certificate'))
        return success('Sports achievement updated.', SportsAchievementOutputSerializer(achievement).data)


class AchievementListView(ServiceAPIView):
    serializer_class = SportsAchievementListSerializer

    def handle(self, request):
        params = request_params(request)
        data = validated(SportsAchievementListSerializer, params)
        queryset = _scoped(request, params, SportsAchievement.all_objects.filter(is_active=True))
        if data.get('academic_year_id'):
            queryset = queryset.filter(academic_year=get_year(request, data['academic_year_id']))
        for key in ('student_id', 'sport_id', 'competition_level'):
            if data.get(key):
                queryset = queryset.filter(**{key: data[key]})
        if user_role(request) == 'STUDENT':
            queryset = queryset.filter(student_id=_own_student(request))
        if data.get('search'):
            queryset = queryset.filter(achievement_name__icontains=data['search'])
        return list_page(queryset.order_by('-achievement_date'), params, SportsAchievementOutputSerializer,
                         'Sports achievements retrieved successfully.')


class AchievementCertificateUploadView(ServiceAPIView):
    serializer_class = SportsIdSerializer

    def handle(self, request):
        data = validated(SportsIdSerializer, request.data)
        achievement = get_owned(request, SportsAchievement, data['id'], 'id', 'Achievement',
                                ('academic_year', 'student'))
        if request.FILES.get('certificate') is None:
            raise field_error('certificate', 'A file is required.')
        achievement = services.save_achievement(request, achievement.academic_year, achievement.student, {},
                                                achievement, certificate=request.FILES['certificate'])
        return success('Certificate uploaded.', SportsAchievementOutputSerializer(achievement).data)


class AchievementCertificateDownloadView(ServiceAPIView):
    serializer_class = SportsIdSerializer

    def handle(self, request):
        achievement = get_owned(request, SportsAchievement, request_params(request).get('id'), 'id', 'Achievement')
        return _certificate_download(request, achievement, 'certificate', {achievement.student_id})


# ===================================================================================
# History, reports, dashboard
# ===================================================================================
class StudentSportsHistoryView(ServiceAPIView):
    serializer_class = SportsStudentHistorySerializer

    def handle(self, request):
        data = validated(SportsStudentHistorySerializer, request.data)
        student = get_student(request, data['student_id'])
        year = get_year(request, data['academic_year_id']) if data.get('academic_year_id') else None
        return success('Student sports history retrieved successfully.', {
            'student': student.pk, **services.student_sports_history(student, year,
                                                                     published_only=user_role(request) == 'STUDENT')})


def _export_or_json(params, rows, columns, filename, title, msg, extra=None):
    if params.get('format'):
        from school_attendance.exports import export_response
        return export_response(columns, rows, params['format'], filename, title)
    return success(msg, {**(extra or {}), 'results': rows})


class GroundUtilizationView(ServiceAPIView):
    """POST sports_management/report/ground-utilization/ {"date_from": "2026-06-01", "date_to": "2027-05-31", "format": "xlsx"?}"""
    serializer_class = UtilizationSerializer

    def handle(self, request):
        params = request_params(request)
        data = validated(UtilizationSerializer, params)
        school_id = _school(request, params)
        if school_id is None:
            raise field_error('school_id', 'school_id is required for a super admin.')
        if data['date_to'] < data['date_from']:
            raise field_error('date_to', 'date_to must be on or after date_from.')
        rows = services.ground_utilization(school_id, data['date_from'], data['date_to'])
        columns = [('ground_name', 'Ground'), ('ground_type', 'Type'), ('bookings', 'Bookings'),
                   ('booked_hours', 'Booked hours'), ('matches', 'Matches'), ('maintenance_days', 'Maintenance days'),
                   ('days_in_period', 'Days in period')]
        return _export_or_json(params, rows, columns, 'ground_utilization', 'Ground utilization',
                               'Ground utilization report.', {'date_from': data['date_from'],
                                                              'date_to': data['date_to']})


class YearResultsView(ServiceAPIView):
    serializer_class = SportsYearSerializer

    def handle(self, request):
        params = request_params(request)
        year = year_for_request(request, params, required=True)
        rows = services.year_results(year.school_id, year)
        flat = [{**r, 'winners': '; '.join(f"{w['award_category']}: {w['team_name'] or w['student_name']}"
                                           for w in r['winners'])} for r in rows]
        columns = [('tournament_name', 'Tournament'), ('sport', 'Sport'), ('tournament_level', 'Level'),
                   ('status', 'Status'), ('start_date', 'Start'), ('matches', 'Matches'), ('winners', 'Winners')]
        return _export_or_json(params, flat if params.get('format') else rows, columns,
                               f'tournament_results_{year.year_range}', f'Tournament results {year.year_range}',
                               'Year-wise tournament results.', {'academic_year_id': year.id,
                                                                 'year_range': year.year_range})


class WinnerReportView(ServiceAPIView):
    serializer_class = SportsYearSerializer

    def handle(self, request):
        params = request_params(request)
        year = year_for_request(request, params) if params.get('academic_year_id') else None
        school_id = year.school_id if year else _school(request, params)
        if school_id is None:
            raise field_error('school_id', 'school_id is required for a super admin.')
        rows = services.winner_report(school_id, year, params.get('award_category'))
        columns = [('academic_year', 'Year'), ('tournament_name', 'Tournament'), ('award_category', 'Award'),
                   ('event_name', 'Event'), ('position', 'Position'), ('medal_type', 'Medal'),
                   ('team_name', 'Team'), ('student_name', 'Student'), ('award_date', 'Date')]
        if params.get('format'):
            return _export_or_json(params, rows, columns, 'winners', 'Winners', '')
        return list_rows(rows, params, 'Winner report.')


class MedalReportView(ServiceAPIView):
    serializer_class = SportsYearSerializer

    def handle(self, request):
        params = request_params(request)
        year = year_for_request(request, params) if params.get('academic_year_id') else None
        school_id = year.school_id if year else _school(request, params)
        if school_id is None:
            raise field_error('school_id', 'school_id is required for a super admin.')
        return success('Medal distribution by level.', {'academic_year_id': year.id if year else None,
                                                        'levels': services.medal_distribution(school_id, year)})


class ParticipationReportView(ServiceAPIView):
    serializer_class = SportsYearSerializer

    def handle(self, request):
        params = request_params(request)
        year = year_for_request(request, params, required=True)
        rows = services.participation_report(year.school_id, year)
        columns = [('sport', 'Sport'), ('teams', 'Teams'), ('team_players', 'Team players'),
                   ('tournaments', 'Tournaments'), ('individual_entries', 'Individual entries')]
        return _export_or_json(params, rows, columns, f'sports_participation_{year.year_range}',
                               f'Sports participation {year.year_range}', 'Sports participation report.',
                               {'academic_year_id': year.id})


class DashboardView(ServiceAPIView):
    serializer_class = SportsYearSerializer

    def handle(self, request):
        params = request_params(request)
        year = year_for_request(request, params)
        school_id = year.school_id if year else _school(request, params)
        if school_id is None:
            raise field_error('school_id', 'school_id is required for a super admin.')
        return success('Sports dashboard.', services.dashboard(school_id, year))

