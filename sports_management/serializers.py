"""Batch 9: plain Serializers (input validation + output) for the sports management APIs."""
from rest_framework import serializers

from .models import (AVAILABILITY_STATUSES, AWARD_CATEGORIES, BOOKING_PURPOSES, BOOKING_STATUSES, GENDER_CATEGORIES,
                     GROUND_TYPES, LEVELS, MAINTENANCE_STATUSES, MATCH_STATUSES, MEDAL_TYPES, PARTICIPANT_STATUSES,
                     PARTICIPATION_TYPES, PLAYER_ROLES, RESULT_TYPES, SCORING_FORMATS, SPORT_CATEGORIES,
                     TEAM_CATEGORIES, TOURNAMENT_PARTICIPATION, TOURNAMENT_STATUSES, TOURNAMENT_TYPES)


def values(choices):
    return [value for value, _ in choices]


class SportsIdSerializer(serializers.Serializer):
    id = serializers.IntegerField(min_value=1)


class SportsActiveSerializer(SportsIdSerializer):
    is_active = serializers.BooleanField()


class SportsPageSerializer(serializers.Serializer):
    page = serializers.IntegerField(required=False, min_value=1)
    page_size = serializers.IntegerField(required=False, min_value=1, max_value=500)
    search = serializers.CharField(required=False, allow_blank=True, max_length=100)
    school_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    academic_year_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    is_active = serializers.BooleanField(required=False, allow_null=True, default=None)


# ---- sports ------------------------------------------------------------------------
class SportFieldsSerializer(serializers.Serializer):
    sport_name = serializers.CharField(max_length=100)
    sport_code = serializers.CharField(max_length=30)
    sport_category = serializers.ChoiceField(choices=values(SPORT_CATEGORIES), required=False)
    participation_type = serializers.ChoiceField(choices=values(PARTICIPATION_TYPES), required=False)
    scoring_format = serializers.ChoiceField(choices=values(SCORING_FORMATS), required=False)
    minimum_players = serializers.IntegerField(required=False, min_value=1, max_value=200)
    maximum_players = serializers.IntegerField(required=False, min_value=1, max_value=200)
    description = serializers.CharField(required=False, allow_blank=True)
    rules = serializers.CharField(required=False, allow_blank=True)


class SportCreateSerializer(SportFieldsSerializer):
    school_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)


class SportUpdateSerializer(SportFieldsSerializer):
    id = serializers.IntegerField(min_value=1)
    sport_name = serializers.CharField(max_length=100, required=False)
    sport_code = serializers.CharField(max_length=30, required=False)


class SportListSerializer(SportsPageSerializer):
    sport_category = serializers.ChoiceField(choices=values(SPORT_CATEGORIES), required=False)
    participation_type = serializers.ChoiceField(choices=values(PARTICIPATION_TYPES), required=False)


class SportOutputSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    school = serializers.IntegerField(source='school_id')
    sport_name = serializers.CharField()
    sport_code = serializers.CharField()
    sport_category = serializers.CharField()
    participation_type = serializers.CharField()
    scoring_format = serializers.CharField()
    minimum_players = serializers.IntegerField()
    maximum_players = serializers.IntegerField()
    description = serializers.CharField()
    rules = serializers.CharField()
    is_active = serializers.BooleanField()


# ---- grounds -----------------------------------------------------------------------
class GroundFieldsSerializer(serializers.Serializer):
    ground_name = serializers.CharField(max_length=150)
    ground_code = serializers.CharField(max_length=30)
    ground_type = serializers.ChoiceField(choices=values(GROUND_TYPES), required=False)
    location = serializers.CharField(required=False, allow_blank=True, max_length=255)
    address = serializers.CharField(required=False, allow_blank=True)
    capacity = serializers.IntegerField(required=False, allow_null=True, min_value=0)
    supported_sport_ids = serializers.ListField(child=serializers.IntegerField(min_value=1), required=False)
    facilities = serializers.CharField(required=False, allow_blank=True)
    availability_status = serializers.ChoiceField(choices=values(AVAILABILITY_STATUSES), required=False)
    description = serializers.CharField(required=False, allow_blank=True)


class GroundCreateSerializer(GroundFieldsSerializer):
    school_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)


class GroundUpdateSerializer(GroundFieldsSerializer):
    id = serializers.IntegerField(min_value=1)
    ground_name = serializers.CharField(max_length=150, required=False)
    ground_code = serializers.CharField(max_length=30, required=False)


class GroundStatusSerializer(SportsIdSerializer):
    is_active = serializers.BooleanField(required=False)
    availability_status = serializers.ChoiceField(choices=values(AVAILABILITY_STATUSES), required=False)


class GroundListSerializer(SportsPageSerializer):
    ground_type = serializers.ChoiceField(choices=values(GROUND_TYPES), required=False)
    availability_status = serializers.ChoiceField(choices=values(AVAILABILITY_STATUSES), required=False)
    sport_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)


class GroundOutputSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    school = serializers.IntegerField(source='school_id')
    ground_name = serializers.CharField()
    ground_code = serializers.CharField()
    ground_type = serializers.CharField()
    location = serializers.CharField()
    address = serializers.CharField()
    capacity = serializers.IntegerField(allow_null=True)
    supported_sports = serializers.SerializerMethodField()
    facilities = serializers.CharField()
    availability_status = serializers.CharField()
    description = serializers.CharField()
    has_image = serializers.SerializerMethodField()
    is_active = serializers.BooleanField()

    def get_supported_sports(self, obj):
        return [{'id': s.id, 'sport_name': s.sport_name} for s in obj.supported_sports.all()]

    def get_has_image(self, obj):
        return bool(obj.ground_image)


class AvailabilitySerializer(serializers.Serializer):
    ground_id = serializers.IntegerField(min_value=1)
    date = serializers.DateField()
    start_time = serializers.TimeField(required=False, allow_null=True)
    end_time = serializers.TimeField(required=False, allow_null=True)


class MaintenanceCreateSerializer(serializers.Serializer):
    ground_id = serializers.IntegerField(min_value=1)
    start_date = serializers.DateField()
    end_date = serializers.DateField()
    reason = serializers.CharField(max_length=2000)


class MaintenanceStatusSerializer(SportsIdSerializer):
    status = serializers.ChoiceField(choices=values(MAINTENANCE_STATUSES))


class MaintenanceListSerializer(SportsPageSerializer):
    ground_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    status = serializers.ChoiceField(choices=values(MAINTENANCE_STATUSES), required=False)


class MaintenanceOutputSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    school = serializers.IntegerField(source='school_id')
    ground_id = serializers.IntegerField()
    start_date = serializers.DateField()
    end_date = serializers.DateField()
    reason = serializers.CharField()
    status = serializers.CharField()


# ---- bookings ----------------------------------------------------------------------
class BookingCreateSerializer(serializers.Serializer):
    academic_year_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    ground_id = serializers.IntegerField(min_value=1)
    sport_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    tournament_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    booking_date = serializers.DateField()
    start_time = serializers.TimeField()
    end_time = serializers.TimeField()
    booking_purpose = serializers.ChoiceField(choices=[p for p in values(BOOKING_PURPOSES) if p != 'MATCH'],
                                              required=False, default='PRACTICE')
    remarks = serializers.CharField(required=False, allow_blank=True, max_length=2000)


class BookingCancelSerializer(SportsIdSerializer):
    remarks = serializers.CharField(max_length=2000)


class BookingListSerializer(SportsPageSerializer):
    ground_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    booking_status = serializers.ChoiceField(choices=values(BOOKING_STATUSES), required=False)
    booking_purpose = serializers.ChoiceField(choices=values(BOOKING_PURPOSES), required=False)
    date_from = serializers.DateField(required=False, allow_null=True)
    date_to = serializers.DateField(required=False, allow_null=True)


class CalendarSerializer(serializers.Serializer):
    date_from = serializers.DateField()
    date_to = serializers.DateField()
    ground_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    school_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)

    def validate(self, attrs):
        if attrs['date_to'] < attrs['date_from']:
            raise serializers.ValidationError({'date_to': ['date_to must be on or after date_from.']})
        if (attrs['date_to'] - attrs['date_from']).days > 366:
            raise serializers.ValidationError({'date_to': ['At most one year at a time.']})
        return attrs


class BookingOutputSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    school = serializers.IntegerField(source='school_id')
    academic_year_id = serializers.IntegerField()
    ground_id = serializers.IntegerField()
    ground_name = serializers.CharField(source='ground.ground_name')
    sport_id = serializers.IntegerField(allow_null=True)
    tournament_id = serializers.IntegerField(allow_null=True)
    booking_date = serializers.DateField()
    start_time = serializers.TimeField()
    end_time = serializers.TimeField()
    booking_purpose = serializers.CharField()
    booking_status = serializers.CharField()
    booked_by = serializers.IntegerField(source='booked_by_id', allow_null=True)
    remarks = serializers.CharField()


# ---- teams -------------------------------------------------------------------------
class TeamFieldsSerializer(serializers.Serializer):
    team_name = serializers.CharField(max_length=150)
    team_code = serializers.CharField(max_length=30)
    team_category = serializers.ChoiceField(choices=values(TEAM_CATEGORIES), required=False, default='SCHOOL')
    external_institution = serializers.CharField(required=False, allow_blank=True, max_length=255)
    standard = serializers.CharField(required=False, allow_blank=True, max_length=50)
    division = serializers.CharField(required=False, allow_blank=True, max_length=50)
    house_name = serializers.CharField(required=False, allow_blank=True, max_length=100)
    age_group = serializers.CharField(required=False, allow_blank=True, max_length=30)
    gender_category = serializers.ChoiceField(choices=values(GENDER_CATEGORIES), required=False)
    coach_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    external_coach_name = serializers.CharField(required=False, allow_blank=True, max_length=150)
    description = serializers.CharField(required=False, allow_blank=True)


class TeamCreateSerializer(TeamFieldsSerializer):
    academic_year_id = serializers.IntegerField(min_value=1)
    sport_id = serializers.IntegerField(min_value=1)


class TeamUpdateSerializer(TeamFieldsSerializer):
    id = serializers.IntegerField(min_value=1)
    team_name = serializers.CharField(max_length=150, required=False)
    team_code = serializers.CharField(max_length=30, required=False)
    team_category = serializers.ChoiceField(choices=values(TEAM_CATEGORIES), required=False)


class TeamListSerializer(SportsPageSerializer):
    sport_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    team_category = serializers.ChoiceField(choices=values(TEAM_CATEGORIES), required=False)
    is_external = serializers.BooleanField(required=False, allow_null=True, default=None)


class TeamRolesSerializer(SportsIdSerializer):
    captain_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    vice_captain_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    coach_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)


class TeamOutputSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    school = serializers.IntegerField(source='school_id')
    academic_year_id = serializers.IntegerField()
    sport_id = serializers.IntegerField()
    sport = serializers.CharField(source='sport.sport_name')
    team_name = serializers.CharField()
    team_code = serializers.CharField()
    team_category = serializers.CharField()
    is_external = serializers.BooleanField()
    external_institution = serializers.CharField()
    standard = serializers.CharField()
    division = serializers.CharField()
    house_name = serializers.CharField()
    age_group = serializers.CharField()
    gender_category = serializers.CharField()
    coach_id = serializers.IntegerField(allow_null=True)
    external_coach_name = serializers.CharField()
    captain_id = serializers.IntegerField(allow_null=True)
    vice_captain_id = serializers.IntegerField(allow_null=True)
    has_logo = serializers.SerializerMethodField()
    description = serializers.CharField()
    is_active = serializers.BooleanField()

    def get_has_logo(self, obj):
        return bool(obj.team_logo)


class PlayerSerializer(serializers.Serializer):
    student_id = serializers.IntegerField(min_value=1)
    player_role = serializers.ChoiceField(choices=['PLAYER', 'SUBSTITUTE'], required=False, default='PLAYER')
    jersey_number = serializers.CharField(required=False, allow_blank=True, max_length=10)
    joining_date = serializers.DateField(required=False, allow_null=True)
    remarks = serializers.CharField(required=False, allow_blank=True, max_length=2000)


class MembersAddSerializer(serializers.Serializer):
    team_id = serializers.IntegerField(min_value=1)
    players = PlayerSerializer(many=True, allow_empty=False)

    def validate_players(self, value):
        ids = [p['student_id'] for p in value]
        if len(set(ids)) != len(ids):
            raise serializers.ValidationError('A student appears more than once.')
        if len(value) > 200:
            raise serializers.ValidationError('At most 200 players per request.')
        return value


class MemberRemoveSerializer(SportsIdSerializer):
    membership_status = serializers.ChoiceField(choices=['INACTIVE', 'REMOVED'], required=False, default='REMOVED')
    remarks = serializers.CharField(max_length=2000)


class MemberUpdateSerializer(SportsIdSerializer):
    jersey_number = serializers.CharField(required=False, allow_blank=True, max_length=10)
    player_role = serializers.ChoiceField(choices=['PLAYER', 'SUBSTITUTE'], required=False)
    remarks = serializers.CharField(required=False, allow_blank=True, max_length=2000)


class MemberListSerializer(SportsPageSerializer):
    team_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    student_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    membership_status = serializers.ChoiceField(choices=['ACTIVE', 'INACTIVE', 'REMOVED'], required=False)


class MemberOutputSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    school = serializers.IntegerField(source='school_id')
    academic_year_id = serializers.IntegerField()
    team_id = serializers.IntegerField()
    student = serializers.IntegerField(source='student_id')
    student_name = serializers.SerializerMethodField()
    player_role = serializers.ChoiceField(choices=values(PLAYER_ROLES))
    jersey_number = serializers.CharField()
    joining_date = serializers.DateField()
    membership_status = serializers.CharField()
    left_date = serializers.DateField()
    remarks = serializers.CharField()

    def get_student_name(self, obj):
        return ' '.join(p for p in (obj.student.first_name, obj.student.last_name) if p).strip()


# ---- tournaments ------------------------------------------------------------------
class TournamentFieldsSerializer(serializers.Serializer):
    tournament_name = serializers.CharField(max_length=255)
    tournament_code = serializers.CharField(max_length=50)
    tournament_level = serializers.ChoiceField(choices=values(LEVELS), required=False)
    tournament_type = serializers.ChoiceField(choices=values(TOURNAMENT_TYPES), required=False)
    participation_type = serializers.ChoiceField(choices=values(TOURNAMENT_PARTICIPATION), required=False)
    organizing_authority = serializers.CharField(required=False, allow_blank=True, max_length=255)
    is_external = serializers.BooleanField(required=False)
    start_date = serializers.DateField()
    end_date = serializers.DateField()
    venue = serializers.CharField(required=False, allow_blank=True, max_length=255)
    venue_ground_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    registration_deadline = serializers.DateField(required=False, allow_null=True)
    points_for_win = serializers.IntegerField(required=False, min_value=-100, max_value=100)
    points_for_draw = serializers.IntegerField(required=False, min_value=-100, max_value=100)
    points_for_loss = serializers.IntegerField(required=False, min_value=-100, max_value=100)
    tie_breakers = serializers.ListField(child=serializers.CharField(max_length=30), required=False)
    qualifiers_per_group = serializers.IntegerField(required=False, min_value=0, max_value=64)
    coordinator_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    rules = serializers.CharField(required=False, allow_blank=True)
    description = serializers.CharField(required=False, allow_blank=True)


class TournamentCreateSerializer(TournamentFieldsSerializer):
    academic_year_id = serializers.IntegerField(min_value=1)
    sport_id = serializers.IntegerField(min_value=1)


class TournamentUpdateSerializer(TournamentFieldsSerializer):
    id = serializers.IntegerField(min_value=1)
    tournament_name = serializers.CharField(max_length=255, required=False)
    tournament_code = serializers.CharField(max_length=50, required=False)
    start_date = serializers.DateField(required=False)
    end_date = serializers.DateField(required=False)
    is_active = serializers.BooleanField(required=False)


class TournamentStatusSerializer(SportsIdSerializer):
    status = serializers.ChoiceField(choices=values(TOURNAMENT_STATUSES))


class TournamentListSerializer(SportsPageSerializer):
    sport_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    tournament_level = serializers.ChoiceField(choices=values(LEVELS), required=False)
    tournament_type = serializers.ChoiceField(choices=values(TOURNAMENT_TYPES), required=False)
    status = serializers.ChoiceField(choices=values(TOURNAMENT_STATUSES), required=False)


class TournamentOutputSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    school = serializers.IntegerField(source='school_id')
    academic_year_id = serializers.IntegerField()
    academic_year = serializers.CharField(source='academic_year.year_range')
    sport_id = serializers.IntegerField()
    sport = serializers.CharField(source='sport.sport_name')
    tournament_name = serializers.CharField()
    tournament_code = serializers.CharField()
    tournament_level = serializers.CharField()
    tournament_type = serializers.CharField()
    participation_type = serializers.CharField()
    organizing_authority = serializers.CharField()
    is_external = serializers.BooleanField()
    start_date = serializers.DateField()
    end_date = serializers.DateField()
    venue = serializers.CharField()
    venue_ground_id = serializers.IntegerField(allow_null=True)
    registration_deadline = serializers.DateField()
    points_for_win = serializers.IntegerField()
    points_for_draw = serializers.IntegerField()
    points_for_loss = serializers.IntegerField()
    tie_breakers = serializers.ListField()
    qualifiers_per_group = serializers.IntegerField()
    coordinator_id = serializers.IntegerField(allow_null=True)
    rules = serializers.CharField()
    description = serializers.CharField()
    status = serializers.CharField()
    is_active = serializers.BooleanField()


class TeamRegisterSerializer(serializers.Serializer):
    tournament_id = serializers.IntegerField(min_value=1)
    team_id = serializers.IntegerField(min_value=1)
    group_name = serializers.CharField(required=False, allow_blank=True, max_length=30)
    seed = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    remarks = serializers.CharField(required=False, allow_blank=True, max_length=2000)


class RosterSerializer(SportsIdSerializer):
    team_member_ids = serializers.ListField(child=serializers.IntegerField(min_value=1), allow_empty=False)


class IndividualRegisterSerializer(serializers.Serializer):
    tournament_id = serializers.IntegerField(min_value=1)
    student_id = serializers.IntegerField(min_value=1)
    event_name = serializers.CharField(required=False, allow_blank=True, max_length=100)
    group_name = serializers.CharField(required=False, allow_blank=True, max_length=30)
    seed = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    remarks = serializers.CharField(required=False, allow_blank=True, max_length=2000)


class ParticipantDecisionSerializer(SportsIdSerializer):
    participant_type = serializers.ChoiceField(choices=['TEAM', 'INDIVIDUAL'])
    registration_status = serializers.ChoiceField(choices=['APPROVED', 'REJECTED', 'WITHDRAWN'])
    remarks = serializers.CharField(required=False, allow_blank=True, max_length=2000)


class AllocationEntrySerializer(serializers.Serializer):
    registration_id = serializers.IntegerField(min_value=1)
    group_name = serializers.CharField(required=False, allow_blank=True, max_length=30)
    seed = serializers.IntegerField(required=False, allow_null=True, min_value=1)


class AllocationSerializer(serializers.Serializer):
    tournament_id = serializers.IntegerField(min_value=1)
    entries = AllocationEntrySerializer(many=True, allow_empty=False)


class TournamentIdSerializer(serializers.Serializer):
    tournament_id = serializers.IntegerField(min_value=1)


class ParticipantListSerializer(TournamentIdSerializer):
    registration_status = serializers.ChoiceField(choices=values(PARTICIPANT_STATUSES), required=False)


class TeamRegistrationOutputSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    school = serializers.IntegerField(source='school_id')
    tournament_id = serializers.IntegerField()
    team_id = serializers.IntegerField()
    team_name = serializers.CharField(source='team.team_name')
    is_external = serializers.BooleanField(source='team.is_external')
    registration_status = serializers.CharField()
    group_name = serializers.CharField()
    seed = serializers.IntegerField(allow_null=True)
    roster_confirmed = serializers.BooleanField()
    remarks = serializers.CharField()


class IndividualRegistrationOutputSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    school = serializers.IntegerField(source='school_id')
    tournament_id = serializers.IntegerField()
    student = serializers.IntegerField(source='student_id')
    student_name = serializers.SerializerMethodField()
    event_name = serializers.CharField()
    registration_status = serializers.CharField()
    group_name = serializers.CharField()
    seed = serializers.IntegerField(allow_null=True)
    remarks = serializers.CharField()

    def get_student_name(self, obj):
        return ' '.join(p for p in (obj.student.first_name, obj.student.last_name) if p).strip()


# ---- matches -------------------------------------------------------------------------
class MatchCreateSerializer(TournamentIdSerializer):
    team_a_registration_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    team_b_registration_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    participant_registration_ids = serializers.ListField(child=serializers.IntegerField(min_value=1), required=False)
    event_name = serializers.CharField(required=False, allow_blank=True, max_length=100)
    round_name = serializers.CharField(required=False, allow_blank=True, max_length=50)
    round_number = serializers.IntegerField(required=False, min_value=1, max_value=50)
    group_name = serializers.CharField(required=False, allow_blank=True, max_length=30)
    ground_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    match_date = serializers.DateField(required=False, allow_null=True)
    start_time = serializers.TimeField(required=False, allow_null=True)
    end_time = serializers.TimeField(required=False, allow_null=True)
    referee = serializers.CharField(required=False, allow_blank=True, max_length=150)
    remarks = serializers.CharField(required=False, allow_blank=True, max_length=2000)


class RescheduleSerializer(SportsIdSerializer):
    ground_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    match_date = serializers.DateField()
    start_time = serializers.TimeField()
    end_time = serializers.TimeField()
    referee = serializers.CharField(required=False, allow_blank=True, max_length=150)
    remarks = serializers.CharField(required=False, allow_blank=True, max_length=2000)


class MatchStatusSerializer(SportsIdSerializer):
    match_status = serializers.ChoiceField(choices=['IN_PROGRESS', 'POSTPONED', 'CANCELLED', 'ABANDONED'])
    remarks = serializers.CharField(required=False, allow_blank=True, max_length=2000)


class MatchUpdateSerializer(SportsIdSerializer):
    referee = serializers.CharField(required=False, allow_blank=True, max_length=150)
    round_name = serializers.CharField(required=False, allow_blank=True, max_length=50)
    remarks = serializers.CharField(required=False, allow_blank=True, max_length=2000)


class MatchListSerializer(SportsPageSerializer):
    tournament_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    team_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    ground_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    match_status = serializers.ChoiceField(choices=values(MATCH_STATUSES), required=False)
    date_from = serializers.DateField(required=False, allow_null=True)
    date_to = serializers.DateField(required=False, allow_null=True)


class MatchOutputSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    school = serializers.IntegerField(source='school_id')
    academic_year_id = serializers.IntegerField()
    tournament_id = serializers.IntegerField(allow_null=True)
    sport_id = serializers.IntegerField()
    match_number = serializers.IntegerField()
    round_name = serializers.CharField()
    round_number = serializers.IntegerField()
    group_name = serializers.CharField()
    event_name = serializers.CharField()
    team_a_id = serializers.IntegerField(allow_null=True)
    team_a = serializers.SerializerMethodField()
    team_b_id = serializers.IntegerField(allow_null=True)
    team_b = serializers.SerializerMethodField()
    ground_id = serializers.IntegerField(allow_null=True)
    booking_id = serializers.IntegerField(allow_null=True)
    match_date = serializers.DateField()
    start_time = serializers.TimeField()
    end_time = serializers.TimeField()
    referee = serializers.CharField()
    match_status = serializers.CharField()
    next_match_id = serializers.IntegerField(allow_null=True)
    next_match_slot = serializers.CharField()
    remarks = serializers.CharField()

    def get_team_a(self, obj):
        return obj.team_a.team_name if obj.team_a_id else None

    def get_team_b(self, obj):
        return obj.team_b.team_name if obj.team_b_id else None


class ParticipantResultSerializer(serializers.Serializer):
    student_id = serializers.IntegerField(min_value=1)
    result_value = serializers.DecimalField(max_digits=12, decimal_places=3, required=False, allow_null=True,
                                            min_value=0)
    result_unit = serializers.CharField(required=False, allow_blank=True, max_length=20)
    position = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    is_absent = serializers.BooleanField(required=False, default=False)
    remarks = serializers.CharField(required=False, allow_blank=True, max_length=500)


class ScoreSerializer(serializers.Serializer):
    team_a_score = serializers.DecimalField(max_digits=10, decimal_places=2, required=False, allow_null=True)
    team_b_score = serializers.DecimalField(max_digits=10, decimal_places=2, required=False, allow_null=True)
    detailed_score = serializers.DictField(required=False)
    result_type = serializers.ChoiceField(choices=values(RESULT_TYPES), required=False)
    winner_team_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    participants = ParticipantResultSerializer(many=True, required=False)
    result_date = serializers.DateField(required=False, allow_null=True)
    remarks = serializers.CharField(required=False, allow_blank=True, max_length=2000)


class ScoreEntrySerializer(ScoreSerializer):
    match_id = serializers.IntegerField(min_value=1)


class ResultCorrectSerializer(ScoreSerializer):
    id = serializers.IntegerField(min_value=1)
    reason = serializers.CharField(min_length=10, max_length=2000)


class MatchResultOutputSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    school = serializers.IntegerField(source='school_id')
    match_id = serializers.IntegerField()
    team_a_score = serializers.DecimalField(max_digits=10, decimal_places=2)
    team_b_score = serializers.DecimalField(max_digits=10, decimal_places=2)
    detailed_score = serializers.JSONField()
    result_type = serializers.CharField()
    winner_team_id = serializers.IntegerField(allow_null=True)
    loser_team_id = serializers.IntegerField(allow_null=True)
    result_status = serializers.CharField()
    result_date = serializers.DateField()
    remarks = serializers.CharField()
    verified_at = serializers.DateTimeField()
    published_at = serializers.DateTimeField()
    version = serializers.IntegerField()
    participants = serializers.SerializerMethodField()

    def get_participants(self, obj):
        return [{'student': p.student_id, 'result_value': p.result_value, 'result_unit': p.result_unit,
                 'position': p.position, 'is_absent': p.is_absent}
                for p in obj.match.participants.order_by('position', 'lane_or_order', 'id')]


class SportsRevisionOutputSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    version = serializers.IntegerField()
    previous_snapshot = serializers.JSONField()
    changed_fields = serializers.JSONField()
    reason = serializers.CharField()
    corrected_by = serializers.IntegerField(source='corrected_by_id', allow_null=True)
    created_at = serializers.DateTimeField()


# ---- awards and achievements ---------------------------------------------------------
class AwardFieldsSerializer(serializers.Serializer):
    tournament_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    match_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    award_category = serializers.ChoiceField(choices=values(AWARD_CATEGORIES))
    event_name = serializers.CharField(required=False, allow_blank=True, max_length=100)
    team_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    student_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    position = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    award_level = serializers.ChoiceField(choices=values(LEVELS), required=False)
    medal_type = serializers.ChoiceField(choices=values(MEDAL_TYPES) + [''], required=False)
    award_name = serializers.CharField(required=False, allow_blank=True, max_length=255)
    trophy_name = serializers.CharField(required=False, allow_blank=True, max_length=255)
    certificate_number = serializers.CharField(required=False, allow_blank=True, max_length=100)
    award_date = serializers.DateField()
    external_reference = serializers.CharField(required=False, allow_blank=True, max_length=255)
    allow_shared_position = serializers.BooleanField(required=False, default=False)
    remarks = serializers.CharField(required=False, allow_blank=True)


class AwardCreateSerializer(AwardFieldsSerializer):
    academic_year_id = serializers.IntegerField(min_value=1)


class AwardUpdateSerializer(AwardFieldsSerializer):
    id = serializers.IntegerField(min_value=1)
    award_category = serializers.ChoiceField(choices=values(AWARD_CATEGORIES), required=False)
    award_date = serializers.DateField(required=False)
    is_active = serializers.BooleanField(required=False)


class AwardListSerializer(SportsPageSerializer):
    tournament_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    award_category = serializers.ChoiceField(choices=values(AWARD_CATEGORIES), required=False)
    student_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    team_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    medal_type = serializers.ChoiceField(choices=values(MEDAL_TYPES), required=False)


class AwardOutputSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    school = serializers.IntegerField(source='school_id')
    academic_year_id = serializers.IntegerField()
    tournament_id = serializers.IntegerField(allow_null=True)
    match_id = serializers.IntegerField(allow_null=True)
    award_category = serializers.CharField()
    event_name = serializers.CharField()
    team_id = serializers.IntegerField(allow_null=True)
    student = serializers.IntegerField(source='student_id', allow_null=True)
    position = serializers.IntegerField(allow_null=True)
    award_level = serializers.CharField()
    medal_type = serializers.CharField()
    award_name = serializers.CharField()
    trophy_name = serializers.CharField()
    certificate_number = serializers.CharField()
    has_certificate = serializers.SerializerMethodField()
    award_date = serializers.DateField()
    is_external_verified = serializers.BooleanField()
    external_reference = serializers.CharField()
    is_active = serializers.BooleanField()
    remarks = serializers.CharField()

    def get_has_certificate(self, obj):
        return bool(obj.certificate)


class SportsAchievementFieldsSerializer(serializers.Serializer):
    sport_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    tournament_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    competition_level = serializers.ChoiceField(choices=values(LEVELS), required=False)
    achievement_name = serializers.CharField(max_length=255)
    position = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    medal_type = serializers.ChoiceField(choices=values(MEDAL_TYPES) + [''], required=False)
    achievement_date = serializers.DateField()
    coach_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    organizing_authority = serializers.CharField(required=False, allow_blank=True, max_length=255)
    external_reference = serializers.CharField(required=False, allow_blank=True, max_length=255)
    remarks = serializers.CharField(required=False, allow_blank=True)


class SportsAchievementCreateSerializer(SportsAchievementFieldsSerializer):
    academic_year_id = serializers.IntegerField(min_value=1)
    student_id = serializers.IntegerField(min_value=1)


class SportsAchievementUpdateSerializer(SportsAchievementFieldsSerializer):
    id = serializers.IntegerField(min_value=1)
    achievement_name = serializers.CharField(max_length=255, required=False)
    achievement_date = serializers.DateField(required=False)
    is_active = serializers.BooleanField(required=False)


class SportsAchievementListSerializer(SportsPageSerializer):
    student_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    sport_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    competition_level = serializers.ChoiceField(choices=values(LEVELS), required=False)


class SportsAchievementOutputSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    school = serializers.IntegerField(source='school_id')
    academic_year_id = serializers.IntegerField()
    student = serializers.IntegerField(source='student_id')
    sport_id = serializers.IntegerField(allow_null=True)
    tournament_id = serializers.IntegerField(allow_null=True)
    competition_level = serializers.CharField()
    achievement_name = serializers.CharField()
    position = serializers.IntegerField(allow_null=True)
    medal_type = serializers.CharField()
    has_certificate = serializers.SerializerMethodField()
    achievement_date = serializers.DateField()
    coach_id = serializers.IntegerField(allow_null=True)
    organizing_authority = serializers.CharField()
    external_reference = serializers.CharField()
    remarks = serializers.CharField()
    is_active = serializers.BooleanField()

    def get_has_certificate(self, obj):
        return bool(obj.certificate)


class SportsStudentHistorySerializer(serializers.Serializer):
    student_id = serializers.IntegerField(min_value=1)
    academic_year_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)


class SportsYearSerializer(serializers.Serializer):
    academic_year_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    school_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    format = serializers.ChoiceField(choices=['csv', 'xlsx', 'pdf'], required=False)


class UtilizationSerializer(serializers.Serializer):
    date_from = serializers.DateField()
    date_to = serializers.DateField()
    school_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    format = serializers.ChoiceField(choices=['csv', 'xlsx', 'pdf'], required=False)
