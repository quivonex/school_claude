"""
Batch 9: sports, grounds, teams, tournaments, matches, results, awards.

Every school-owned model has `objects` (scoped to the request's school) and `all_objects`
(unscoped). Models with `_year_path` are read-only while their academic year is CLOSED /
ARCHIVED (school_attendance/closed_year.py).
"""
from django.conf import settings
from django.db import models

from school_attendance.utils import SchoolScopedManager

SPORT_CATEGORIES = [('INDOOR', 'Indoor'), ('OUTDOOR', 'Outdoor')]
PARTICIPATION_TYPES = [('INDIVIDUAL', 'Individual'), ('TEAM', 'Team'), ('BOTH', 'Both')]
SCORING_FORMATS = [('GOALS', 'Goals'), ('RUNS_WICKETS', 'Runs wickets'), ('POINTS', 'Points'), ('SETS', 'Sets'), ('TIME', 'Time'), ('DISTANCE', 'Distance'), ('RANK', 'Rank'), ('CUSTOM', 'Custom')]
GROUND_TYPES = [('INDOOR', 'Indoor'), ('OUTDOOR', 'Outdoor'), ('EXTERNAL', 'External')]
AVAILABILITY_STATUSES = [('AVAILABLE', 'Available'), ('MAINTENANCE', 'Maintenance'), ('UNAVAILABLE', 'Unavailable')]
MAINTENANCE_STATUSES = [('SCHEDULED', 'Scheduled'), ('COMPLETED', 'Completed'), ('CANCELLED', 'Cancelled')]
BOOKING_PURPOSES = [('PRACTICE', 'Practice'), ('MATCH', 'Match'), ('TOURNAMENT', 'Tournament'), ('EVENT', 'Event'), ('OTHER', 'Other')]
BOOKING_STATUSES = [('PENDING', 'Pending'), ('CONFIRMED', 'Confirmed'), ('COMPLETED', 'Completed'), ('CANCELLED', 'Cancelled')]
TEAM_CATEGORIES = [('SCHOOL', 'School'), ('STANDARD', 'Standard'), ('DIVISION', 'Division'), ('HOUSE', 'House'), ('AGE_GROUP', 'Age group'), ('EXTERNAL', 'External')]
GENDER_CATEGORIES = [('BOYS', 'Boys'), ('GIRLS', 'Girls'), ('MIXED', 'Mixed'), ('OPEN', 'Open')]
PLAYER_ROLES = [('CAPTAIN', 'Captain'), ('VICE_CAPTAIN', 'Vice captain'), ('PLAYER', 'Player'), ('SUBSTITUTE', 'Substitute')]
MEMBERSHIP_STATUSES = [('ACTIVE', 'Active'), ('INACTIVE', 'Inactive'), ('REMOVED', 'Removed')]
LEVELS = [('SCHOOL', 'School'), ('TALUKA', 'Taluka'), ('DISTRICT', 'District'), ('DIVISION', 'Division'), ('STATE', 'State'), ('NATIONAL', 'National'), ('INTERNATIONAL', 'International')]
TOURNAMENT_TYPES = [('KNOCKOUT', 'Knockout'), ('LEAGUE', 'League'), ('ROUND_ROBIN', 'Round robin'), ('GROUP_STAGE', 'Group stage'), ('INDIVIDUAL_EVENT', 'Individual event'), ('CUSTOM', 'Custom')]
TOURNAMENT_PARTICIPATION = [('TEAM', 'Team'), ('INDIVIDUAL', 'Individual')]
TOURNAMENT_STATUSES = [('DRAFT', 'Draft'), ('REGISTRATION_OPEN', 'Registration open'), ('SCHEDULED', 'Scheduled'), ('IN_PROGRESS', 'In progress'), ('COMPLETED', 'Completed'), ('RESULT_PUBLISHED', 'Result published'), ('CANCELLED', 'Cancelled')]
PARTICIPANT_STATUSES = [('PENDING', 'Pending'), ('APPROVED', 'Approved'), ('REJECTED', 'Rejected'), ('WITHDRAWN', 'Withdrawn')]
MATCH_STATUSES = [('SCHEDULED', 'Scheduled'), ('IN_PROGRESS', 'In progress'), ('COMPLETED', 'Completed'), ('POSTPONED', 'Postponed'), ('CANCELLED', 'Cancelled'), ('ABANDONED', 'Abandoned')]
RESULT_TYPES = [('WIN', 'Win'), ('DRAW', 'Draw'), ('TIE', 'Tie'), ('WALKOVER', 'Walkover'), ('NO_RESULT', 'No result'), ('ABANDONED', 'Abandoned')]
RESULT_STATUSES = [('DRAFT', 'Draft'), ('VERIFIED', 'Verified'), ('PUBLISHED', 'Published'), ('CORRECTED', 'Corrected')]
AWARD_CATEGORIES = [('WINNER', 'Winner'), ('RUNNER_UP', 'Runner up'), ('THIRD_PLACE', 'Third place'), ('BEST_PLAYER', 'Best player'), ('BEST_BATSMAN', 'Best batsman'), ('BEST_BOWLER', 'Best bowler'), ('PLAYER_OF_THE_MATCH', 'Player of the match'), ('PLAYER_OF_THE_TOURNAMENT', 'Player of the tournament'), ('PARTICIPATION', 'Participation'), ('CUSTOM', 'Custom')]
MEDAL_TYPES = [('GOLD', 'Gold'), ('SILVER', 'Silver'), ('BRONZE', 'Bronze'), ('OTHER', 'Other')]


class SportMaster(models.Model):
    """A sport the school plays (cricket, kabaddi, athletics ...). scoring_format drives score validation."""

    school = models.ForeignKey('school_profile.schoolDetails', on_delete=models.CASCADE, related_name='+')
    sport_name = models.CharField(max_length=100)
    sport_code = models.CharField(max_length=30)
    sport_category = models.CharField(max_length=10, choices=SPORT_CATEGORIES, default='OUTDOOR')
    participation_type = models.CharField(max_length=12, choices=PARTICIPATION_TYPES, default='TEAM')
    scoring_format = models.CharField(max_length=15, choices=SCORING_FORMATS, default='CUSTOM')
    minimum_players = models.PositiveSmallIntegerField(default=1)
    maximum_players = models.PositiveSmallIntegerField(default=1)
    description = models.TextField(blank=True, default='')
    rules = models.TextField(blank=True, default='')
    is_active = models.BooleanField(default=True)
    flag = models.BooleanField(default=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = SchoolScopedManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ['sport_name', 'id']
        constraints = [
            models.UniqueConstraint(fields=['school', 'sport_code'], name='uniq_sport_code'),
        ]

    def __str__(self):
        return self.sport_name


class Ground(models.Model):
    """A ground / court / hall of the school, or an EXTERNAL tournament venue."""

    school = models.ForeignKey('school_profile.schoolDetails', on_delete=models.CASCADE, related_name='+')
    ground_name = models.CharField(max_length=150)
    ground_code = models.CharField(max_length=30)
    ground_type = models.CharField(max_length=10, choices=GROUND_TYPES, default='OUTDOOR')
    location = models.CharField(max_length=255, blank=True, default='')
    address = models.TextField(blank=True, default='')
    capacity = models.PositiveIntegerField(null=True, blank=True)
    supported_sports = models.ManyToManyField('sports_management.SportMaster', blank=True, related_name='grounds')
    facilities = models.TextField(blank=True, default='')
    availability_status = models.CharField(max_length=12, choices=AVAILABILITY_STATUSES, default='AVAILABLE')
    description = models.TextField(blank=True, default='')
    ground_image = models.FileField(upload_to='sports/grounds/', null=True, blank=True, max_length=255)
    is_active = models.BooleanField(default=True)
    flag = models.BooleanField(default=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = SchoolScopedManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ['ground_name', 'id']
        constraints = [
            models.UniqueConstraint(fields=['school', 'ground_code'], name='uniq_ground_code'),
        ]

    def __str__(self):
        return self.ground_name


class GroundMaintenance(models.Model):
    """A maintenance window: the ground cannot be booked on these dates."""

    school = models.ForeignKey('school_profile.schoolDetails', on_delete=models.CASCADE, related_name='+')
    ground = models.ForeignKey('sports_management.Ground', on_delete=models.PROTECT, related_name='+')
    start_date = models.DateField()
    end_date = models.DateField()
    reason = models.TextField(blank=True, default='')
    status = models.CharField(max_length=10, choices=MAINTENANCE_STATUSES, default='SCHEDULED')
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = SchoolScopedManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ['-start_date', '-id']
        indexes = [
            models.Index(fields=['ground', 'start_date'], name='gmaint_ground_start_idx'),
        ]


class Tournament(models.Model):
    """An internal or external competition in one academic year."""

    school = models.ForeignKey('school_profile.schoolDetails', on_delete=models.CASCADE, related_name='+')
    academic_year = models.ForeignKey('marksheet.AcademicYear', on_delete=models.PROTECT, related_name='+')
    sport = models.ForeignKey('sports_management.SportMaster', on_delete=models.PROTECT, related_name='+')
    tournament_name = models.CharField(max_length=255)
    tournament_code = models.CharField(max_length=50)
    tournament_level = models.CharField(max_length=20, choices=LEVELS, default='SCHOOL')
    tournament_type = models.CharField(max_length=20, choices=TOURNAMENT_TYPES, default='KNOCKOUT')
    participation_type = models.CharField(max_length=12, choices=TOURNAMENT_PARTICIPATION, default='TEAM')
    organizing_authority = models.CharField(max_length=255, blank=True, default='')
    is_external = models.BooleanField(default=False)
    start_date = models.DateField()
    end_date = models.DateField()
    venue = models.CharField(max_length=255, blank=True, default='')
    venue_ground = models.ForeignKey('sports_management.Ground', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    registration_deadline = models.DateField(null=True, blank=True)
    points_for_win = models.SmallIntegerField(default=2)
    points_for_draw = models.SmallIntegerField(default=1)
    points_for_loss = models.SmallIntegerField(default=0)
    tie_breakers = models.JSONField(default=list, blank=True)
    qualifiers_per_group = models.PositiveSmallIntegerField(default=0)
    coordinator = models.ForeignKey('school_class_teacher.teacherProfile', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    rules = models.TextField(blank=True, default='')
    description = models.TextField(blank=True, default='')
    status = models.CharField(max_length=20, choices=TOURNAMENT_STATUSES, default='DRAFT')
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    _year_path = 'academic_year'  # closed academic years are read-only (school_attendance/closed_year.py)
    objects = SchoolScopedManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ['-start_date', '-id']
        indexes = [
            models.Index(fields=['school', 'academic_year', 'status'], name='tour_school_year_status_idx'),
        ]
        constraints = [
            models.UniqueConstraint(fields=['school', 'academic_year', 'tournament_code'], name='uniq_tournament_code'),
        ]

    def __str__(self):
        return self.tournament_name


class GroundBooking(models.Model):
    """A time slot on a ground (practice, match, event). Overlaps are refused under a row lock."""

    school = models.ForeignKey('school_profile.schoolDetails', on_delete=models.CASCADE, related_name='+')
    academic_year = models.ForeignKey('marksheet.AcademicYear', on_delete=models.PROTECT, related_name='+')
    ground = models.ForeignKey('sports_management.Ground', on_delete=models.PROTECT, related_name='+')
    sport = models.ForeignKey('sports_management.SportMaster', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    tournament = models.ForeignKey('sports_management.Tournament', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    booking_date = models.DateField()
    start_time = models.TimeField()
    end_time = models.TimeField()
    booking_purpose = models.CharField(max_length=12, choices=BOOKING_PURPOSES, default='PRACTICE')
    booking_status = models.CharField(max_length=10, choices=BOOKING_STATUSES, default='CONFIRMED')
    booked_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    remarks = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    _year_path = 'academic_year'  # closed academic years are read-only (school_attendance/closed_year.py)
    objects = SchoolScopedManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ['booking_date', 'start_time', 'id']
        indexes = [
            models.Index(fields=['ground', 'booking_date', 'booking_status'], name='gbook_ground_date_idx'),
        ]


class SportsTeam(models.Model):
    """A team of one academic year. is_external=True: an opponent (never linked to students)."""

    school = models.ForeignKey('school_profile.schoolDetails', on_delete=models.CASCADE, related_name='+')
    academic_year = models.ForeignKey('marksheet.AcademicYear', on_delete=models.PROTECT, related_name='+')
    sport = models.ForeignKey('sports_management.SportMaster', on_delete=models.PROTECT, related_name='+')
    team_name = models.CharField(max_length=150)
    team_code = models.CharField(max_length=30)
    team_category = models.CharField(max_length=12, choices=TEAM_CATEGORIES, default='SCHOOL')
    is_external = models.BooleanField(default=False)
    external_institution = models.CharField(max_length=255, blank=True, default='')
    standard = models.CharField(max_length=50, blank=True, default='')
    division = models.CharField(max_length=50, blank=True, default='')
    house_name = models.CharField(max_length=100, blank=True, default='')
    age_group = models.CharField(max_length=30, blank=True, default='')
    gender_category = models.CharField(max_length=10, choices=GENDER_CATEGORIES, default='OPEN')
    coach = models.ForeignKey('school_class_teacher.teacherProfile', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    external_coach_name = models.CharField(max_length=150, blank=True, default='')
    captain = models.ForeignKey('student_profile.StudentProfile', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    vice_captain = models.ForeignKey('student_profile.StudentProfile', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    team_logo = models.FileField(upload_to='sports/teams/', null=True, blank=True, max_length=255)
    description = models.TextField(blank=True, default='')
    is_active = models.BooleanField(default=True)
    flag = models.BooleanField(default=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    _year_path = 'academic_year'  # closed academic years are read-only (school_attendance/closed_year.py)
    objects = SchoolScopedManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ['team_name', 'id']
        indexes = [
            models.Index(fields=['school', 'academic_year', 'sport'], name='team_school_year_sport_idx'),
        ]
        constraints = [
            models.UniqueConstraint(fields=['school', 'academic_year', 'team_code'], name='uniq_team_code'),
        ]

    def __str__(self):
        return self.team_name


class TeamMember(models.Model):
    """A student in a team. Removing a player only changes membership_status (history kept)."""

    school = models.ForeignKey('school_profile.schoolDetails', on_delete=models.CASCADE, related_name='+')
    academic_year = models.ForeignKey('marksheet.AcademicYear', on_delete=models.PROTECT, related_name='+')
    team = models.ForeignKey('sports_management.SportsTeam', on_delete=models.PROTECT, related_name='members')
    student = models.ForeignKey('student_profile.StudentProfile', on_delete=models.PROTECT, related_name='+')
    student_enrollment = models.ForeignKey('student_profile.StudentEnrollment', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    player_role = models.CharField(max_length=15, choices=PLAYER_ROLES, default='PLAYER')
    jersey_number = models.CharField(max_length=10, blank=True, default='')
    joining_date = models.DateField()
    membership_status = models.CharField(max_length=10, choices=MEMBERSHIP_STATUSES, default='ACTIVE')
    left_date = models.DateField(null=True, blank=True)
    remarks = models.TextField(blank=True, default='')
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    _year_path = 'academic_year'  # closed academic years are read-only (school_attendance/closed_year.py)
    objects = SchoolScopedManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ['team', 'player_role', 'id']
        indexes = [
            models.Index(fields=['student', 'academic_year'], name='tmember_student_year_idx'),
        ]
        constraints = [
            models.UniqueConstraint(fields=['team', 'student'], name='uniq_team_member'),
        ]


class TournamentTeamRegistration(models.Model):
    """A team entered in a tournament (internal or external opponent)."""

    school = models.ForeignKey('school_profile.schoolDetails', on_delete=models.CASCADE, related_name='+')
    academic_year = models.ForeignKey('marksheet.AcademicYear', on_delete=models.PROTECT, related_name='+')
    tournament = models.ForeignKey('sports_management.Tournament', on_delete=models.PROTECT, related_name='team_registrations')
    team = models.ForeignKey('sports_management.SportsTeam', on_delete=models.PROTECT, related_name='+')
    registration_status = models.CharField(max_length=10, choices=PARTICIPANT_STATUSES, default='PENDING')
    group_name = models.CharField(max_length=30, blank=True, default='')
    seed = models.PositiveSmallIntegerField(null=True, blank=True)
    roster_confirmed = models.BooleanField(default=False)
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    remarks = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    _year_path = 'academic_year'  # closed academic years are read-only (school_attendance/closed_year.py)
    objects = SchoolScopedManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ['tournament', 'seed', 'id']
        constraints = [
            models.UniqueConstraint(fields=['tournament', 'team'], name='uniq_tournament_team'),
        ]


class TournamentRosterEntry(models.Model):
    """A player listed for one tournament (tournament roster)."""

    school = models.ForeignKey('school_profile.schoolDetails', on_delete=models.CASCADE, related_name='+')
    registration = models.ForeignKey('sports_management.TournamentTeamRegistration', on_delete=models.PROTECT, related_name='roster')
    team_member = models.ForeignKey('sports_management.TeamMember', on_delete=models.PROTECT, related_name='+')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    _year_path = 'registration__academic_year'  # closed academic years are read-only (school_attendance/closed_year.py)
    objects = SchoolScopedManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ['registration', 'id']
        constraints = [
            models.UniqueConstraint(fields=['registration', 'team_member'], name='uniq_roster_member'),
        ]


class TournamentIndividualRegistration(models.Model):
    """A student entered in an individual event (100 m, chess, ...)."""

    school = models.ForeignKey('school_profile.schoolDetails', on_delete=models.CASCADE, related_name='+')
    academic_year = models.ForeignKey('marksheet.AcademicYear', on_delete=models.PROTECT, related_name='+')
    tournament = models.ForeignKey('sports_management.Tournament', on_delete=models.PROTECT, related_name='individual_registrations')
    student = models.ForeignKey('student_profile.StudentProfile', on_delete=models.PROTECT, related_name='+')
    student_enrollment = models.ForeignKey('student_profile.StudentEnrollment', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    event_name = models.CharField(max_length=100, blank=True, default='')
    registration_status = models.CharField(max_length=10, choices=PARTICIPANT_STATUSES, default='PENDING')
    group_name = models.CharField(max_length=30, blank=True, default='')
    seed = models.PositiveSmallIntegerField(null=True, blank=True)
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    remarks = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    _year_path = 'academic_year'  # closed academic years are read-only (school_attendance/closed_year.py)
    objects = SchoolScopedManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ['tournament', 'event_name', 'id']
        constraints = [
            models.UniqueConstraint(fields=['tournament', 'student', 'event_name'], name='uniq_tournament_individual'),
        ]


class SportsMatch(models.Model):
    """A match (team_a vs team_b) or an individual event heat (participants, no teams)."""

    school = models.ForeignKey('school_profile.schoolDetails', on_delete=models.CASCADE, related_name='+')
    academic_year = models.ForeignKey('marksheet.AcademicYear', on_delete=models.PROTECT, related_name='+')
    tournament = models.ForeignKey('sports_management.Tournament', on_delete=models.PROTECT, null=True, blank=True, related_name='matches')
    sport = models.ForeignKey('sports_management.SportMaster', on_delete=models.PROTECT, related_name='+')
    match_number = models.PositiveIntegerField(default=1)
    round_name = models.CharField(max_length=50, blank=True, default='')
    round_number = models.PositiveSmallIntegerField(default=1)
    group_name = models.CharField(max_length=30, blank=True, default='')
    event_name = models.CharField(max_length=100, blank=True, default='')
    team_a = models.ForeignKey('sports_management.SportsTeam', on_delete=models.PROTECT, null=True, blank=True, related_name='+')
    team_b = models.ForeignKey('sports_management.SportsTeam', on_delete=models.PROTECT, null=True, blank=True, related_name='+')
    ground = models.ForeignKey('sports_management.Ground', on_delete=models.PROTECT, null=True, blank=True, related_name='+')
    booking = models.OneToOneField('sports_management.GroundBooking', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    match_date = models.DateField(null=True, blank=True)
    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)
    referee = models.CharField(max_length=150, blank=True, default='')
    match_status = models.CharField(max_length=12, choices=MATCH_STATUSES, default='SCHEDULED')
    next_match = models.ForeignKey('sports_management.SportsMatch', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    next_match_slot = models.CharField(max_length=1, blank=True, default='')
    remarks = models.TextField(blank=True, default='')
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    _year_path = 'academic_year'  # closed academic years are read-only (school_attendance/closed_year.py)
    objects = SchoolScopedManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ['match_date', 'start_time', 'match_number', 'id']
        indexes = [
            models.Index(fields=['ground', 'match_date'], name='match_ground_date_idx'),
            models.Index(fields=['school', 'academic_year', 'match_status'], name='match_school_year_status_idx'),
        ]
        constraints = [
            models.UniqueConstraint(fields=['tournament', 'match_number'], name='uniq_tournament_match_number'),
        ]


class MatchParticipant(models.Model):
    """A participant of an individual event (time / distance / points and finishing position)."""

    school = models.ForeignKey('school_profile.schoolDetails', on_delete=models.CASCADE, related_name='+')
    match = models.ForeignKey('sports_management.SportsMatch', on_delete=models.PROTECT, related_name='participants')
    student = models.ForeignKey('student_profile.StudentProfile', on_delete=models.PROTECT, null=True, blank=True, related_name='+')
    team = models.ForeignKey('sports_management.SportsTeam', on_delete=models.PROTECT, null=True, blank=True, related_name='+')
    lane_or_order = models.PositiveSmallIntegerField(null=True, blank=True)
    result_value = models.DecimalField(max_digits=12, decimal_places=3, null=True, blank=True)
    result_unit = models.CharField(max_length=20, blank=True, default='')
    position = models.PositiveSmallIntegerField(null=True, blank=True)
    is_absent = models.BooleanField(default=False)
    remarks = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    _year_path = 'match__academic_year'  # closed academic years are read-only (school_attendance/closed_year.py)
    objects = SchoolScopedManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ['match', 'position', 'lane_or_order', 'id']
        constraints = [
            models.UniqueConstraint(fields=['match', 'student'], name='uniq_match_participant_student'),
        ]


class MatchResult(models.Model):
    """Score and result of a match: DRAFT -> VERIFIED -> PUBLISHED (-> CORRECTED with a revision row)."""

    school = models.ForeignKey('school_profile.schoolDetails', on_delete=models.CASCADE, related_name='+')
    academic_year = models.ForeignKey('marksheet.AcademicYear', on_delete=models.PROTECT, related_name='+')
    match = models.OneToOneField('sports_management.SportsMatch', on_delete=models.PROTECT, related_name='result')
    team_a_score = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    team_b_score = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    detailed_score = models.JSONField(default=dict, blank=True)
    result_type = models.CharField(max_length=12, choices=RESULT_TYPES, default='WIN')
    winner_team = models.ForeignKey('sports_management.SportsTeam', on_delete=models.PROTECT, null=True, blank=True, related_name='+')
    loser_team = models.ForeignKey('sports_management.SportsTeam', on_delete=models.PROTECT, null=True, blank=True, related_name='+')
    result_status = models.CharField(max_length=10, choices=RESULT_STATUSES, default='DRAFT')
    result_date = models.DateField(null=True, blank=True)
    remarks = models.TextField(blank=True, default='')
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    verified_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    verified_at = models.DateTimeField(null=True, blank=True)
    published_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    published_at = models.DateTimeField(null=True, blank=True)
    version = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    _year_path = 'academic_year'  # closed academic years are read-only (school_attendance/closed_year.py)
    objects = SchoolScopedManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ['-result_date', '-id']


class MatchResultRevision(models.Model):
    """Previous version of a corrected published match result."""

    school = models.ForeignKey('school_profile.schoolDetails', on_delete=models.CASCADE, related_name='+')
    result = models.ForeignKey('sports_management.MatchResult', on_delete=models.PROTECT, related_name='revisions')
    version = models.PositiveIntegerField(default=1)
    previous_snapshot = models.JSONField(default=dict, blank=True)
    changed_fields = models.JSONField(default=list, blank=True)
    reason = models.TextField(blank=True, default='')
    corrected_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)

    _year_path = 'result__academic_year'  # closed academic years are read-only (school_attendance/closed_year.py)
    objects = SchoolScopedManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ['-created_at', '-id']


class TournamentAward(models.Model):
    """Winner / runner-up / best player / medal of a tournament (team or student)."""

    school = models.ForeignKey('school_profile.schoolDetails', on_delete=models.CASCADE, related_name='+')
    academic_year = models.ForeignKey('marksheet.AcademicYear', on_delete=models.PROTECT, related_name='+')
    tournament = models.ForeignKey('sports_management.Tournament', on_delete=models.PROTECT, null=True, blank=True, related_name='+')
    match = models.ForeignKey('sports_management.SportsMatch', on_delete=models.PROTECT, null=True, blank=True, related_name='+')
    award_category = models.CharField(max_length=30, choices=AWARD_CATEGORIES, default='WINNER')
    event_name = models.CharField(max_length=100, blank=True, default='')
    team = models.ForeignKey('sports_management.SportsTeam', on_delete=models.PROTECT, null=True, blank=True, related_name='+')
    student = models.ForeignKey('student_profile.StudentProfile', on_delete=models.PROTECT, null=True, blank=True, related_name='+')
    position = models.PositiveSmallIntegerField(null=True, blank=True)
    award_level = models.CharField(max_length=20, choices=LEVELS, default='SCHOOL')
    medal_type = models.CharField(max_length=10, choices=MEDAL_TYPES, default='', blank=True)
    award_name = models.CharField(max_length=255, blank=True, default='')
    trophy_name = models.CharField(max_length=255, blank=True, default='')
    certificate = models.FileField(upload_to='sports/certificates/', null=True, blank=True, max_length=255)
    certificate_number = models.CharField(max_length=100, blank=True, default='')
    award_date = models.DateField()
    is_external_verified = models.BooleanField(default=False)
    external_reference = models.CharField(max_length=255, blank=True, default='')
    is_active = models.BooleanField(default=True)
    remarks = models.TextField(blank=True, default='')
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    _year_path = 'academic_year'  # closed academic years are read-only (school_attendance/closed_year.py)
    objects = SchoolScopedManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ['-award_date', 'position', 'id']
        indexes = [
            models.Index(fields=['school', 'academic_year', 'award_category'], name='award_school_year_cat_idx'),
        ]


class SportsAchievement(models.Model):
    """A student's sports achievement, also from external competitions without a full bracket."""

    school = models.ForeignKey('school_profile.schoolDetails', on_delete=models.CASCADE, related_name='+')
    academic_year = models.ForeignKey('marksheet.AcademicYear', on_delete=models.PROTECT, related_name='+')
    student = models.ForeignKey('student_profile.StudentProfile', on_delete=models.PROTECT, related_name='+')
    sport = models.ForeignKey('sports_management.SportMaster', on_delete=models.PROTECT, null=True, blank=True, related_name='+')
    tournament = models.ForeignKey('sports_management.Tournament', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    competition_level = models.CharField(max_length=20, choices=LEVELS, default='SCHOOL')
    achievement_name = models.CharField(max_length=255)
    position = models.PositiveSmallIntegerField(null=True, blank=True)
    medal_type = models.CharField(max_length=10, choices=MEDAL_TYPES, default='', blank=True)
    certificate = models.FileField(upload_to='sports/achievements/', null=True, blank=True, max_length=255)
    achievement_date = models.DateField()
    coach = models.ForeignKey('school_class_teacher.teacherProfile', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    organizing_authority = models.CharField(max_length=255, blank=True, default='')
    external_reference = models.CharField(max_length=255, blank=True, default='')
    remarks = models.TextField(blank=True, default='')
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    _year_path = 'academic_year'  # closed academic years are read-only (school_attendance/closed_year.py)
    objects = SchoolScopedManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ['-achievement_date', '-id']
        indexes = [
            models.Index(fields=['student', 'academic_year'], name='sach_student_year_idx'),
        ]
