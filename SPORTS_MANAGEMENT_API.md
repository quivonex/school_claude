# Sports Management API (Batch 9)

Sports, grounds, maintenance, bookings and calendar; teams, players, captains and coaches; tournaments, participants, fixtures and matches; sport-specific scores, verification, publication and corrections; standings and leaderboards; winners, medals and certificates; achievements, history, reports and the dashboard.

## Conventions

- **Method:** every endpoint is `POST` (project convention). Each is served at `/<url>` and at `/api/v1/<url>`.
- **Authentication:** `Authorization: Bearer <access token>` (JWT from `POST /auth/login/`). Without a token: **401**.
- **Roles:** from `accounts/access_policy.py`. SUPERADMIN passes every role check and must send `school_id` where a school is needed. `TEACHER*` means the service also checks that the teacher is the coordinator, coach or class teacher of that record.
- **Success:** `{"status": "success", "msg": "...", "data": {...}}`. Lists return `data.results` and `data.pagination` (`count`, `page`, `page_size`, `total_pages`). Paging uses `page` (default 1) and `page_size` (default 50, max 500).
- **Validation error (400):** `{"status": "error", "msg": "Validation failed.", "errors": {"field": ["message"]}}`.
- **Other errors:**
  - 403: wrong role, another school's record, or not the student's own record.
  - 404: not found.
  - 409: duplicate, invalid status change, or closed academic year. A write to a closed year is rolled back and answered with 409.
- **Files:** uploads are multipart; the PDF and image signature is checked.
- **Downloads:** the API streams the private file after the permission check. No public URL is returned.

## Workflow

1. `sport/create/`: set `scoring_format` (`GOALS`, `RUNS_WICKETS`, `POINTS`, `SETS`, `TIME`, `DISTANCE`, `RANK` or `CUSTOM`) and the squad size.
2. `ground/create/`: add the grounds, then `ground/maintenance/create/` for maintenance windows.
3. Teams:
   - `team/create/` creates a school, standard, division, house, age-group or external team.
   - `team-member/add/` adds the players.
   - `team/roles/` sets the captain, vice-captain and coach.
4. Tournaments:
   - `tournament/create/` sets the points and `tie_breakers`.
   - `tournament/team-register/` or `tournament/individual-register/` adds the participants.
   - `tournament/roster-confirm/` confirms the roster.
   - `tournament/participant-decision/` approves or rejects participants.
   - `tournament/allocate/` assigns groups and seeds.
5. Matches:
   - `fixture/generate/` builds league, round-robin, group or knockout fixtures.
   - `match/reschedule/` sets the date, time and ground (the ground is booked under a lock).
   - `match/create/` adds a match by hand.
6. Results:
   - `result/score-entry/` saves a DRAFT score (admin or coordinator).
   - `result/verify/`, then `result/publish/` (admin).
   - Publishing completes the match and the booking, and moves knockout winners to the next round.
7. Tables: `tournament/standings/` (published results only) and `tournament/leaderboard/`.
8. Awards:
   - `award/create/` records winners and medals (approved participants only).
   - `award/certificate-upload/` attaches the certificate.
   - `achievement/create/` records external achievements.
9. History and reports: `student/history/`, `team/history/`, `report/*` and `dashboard/`.

**Concurrency:**
- Every booking, confirmation and match placement locks the ground row (`SELECT ... FOR UPDATE` on MySQL) before checking overlaps with CONFIRMED bookings.
- Every registration is also protected by a database unique constraint (409 on a race).

## Endpoints

### sport

#### `POST /sports_management/sport/create/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `SportCreateView`

```text
POST sports_management/sport/create/ {"sport_name": "Kabaddi", "sport_code": "KBD", "scoring_format": "POINTS",
"participation_type": "TEAM", "minimum_players": 7, "maximum_players": 12}
```

**Request** (`SportCreateSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `sport_name` | Char | yes | max_length=100 |
| `sport_code` | Char | yes | max_length=30 |
| `sport_category` | Choice | no | choices: INDOOR, OUTDOOR |
| `participation_type` | Choice | no | choices: INDIVIDUAL, TEAM, BOTH |
| `scoring_format` | Choice | no | choices: GOALS, RUNS_WICKETS, POINTS, SETS, TIME, DISTANCE, RANK, CUSTOM |
| `minimum_players` | Integer | no | min_value=1, max_value=200 |
| `maximum_players` | Integer | no | min_value=1, max_value=200 |
| `description` | Char | no |  |
| `rules` | Char | no |  |
| `school_id` | Integer | no | min_value=1, nullable |

#### `POST /sports_management/sport/retrieve/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER, STUDENT (own) (`ACADEMIC_READ`)
- **View:** `SportRetrieveView`

**Request** (`SportsIdSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |

#### `POST /sports_management/sport/list/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER, STUDENT (own) (`ACADEMIC_READ`)
- **View:** `SportListView`

**Request** (`SportListSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `page` | Integer | no | min_value=1 |
| `page_size` | Integer | no | min_value=1, max_value=500 |
| `search` | Char | no | max_length=100 |
| `school_id` | Integer | no | min_value=1, nullable |
| `academic_year_id` | Integer | no | min_value=1, nullable |
| `is_active` | Boolean | no | default None, nullable |
| `sport_category` | Choice | no | choices: INDOOR, OUTDOOR |
| `participation_type` | Choice | no | choices: INDIVIDUAL, TEAM, BOTH |

#### `POST /sports_management/sport/update/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `SportUpdateView`

**Request** (`SportUpdateSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `sport_category` | Choice | no | choices: INDOOR, OUTDOOR |
| `participation_type` | Choice | no | choices: INDIVIDUAL, TEAM, BOTH |
| `scoring_format` | Choice | no | choices: GOALS, RUNS_WICKETS, POINTS, SETS, TIME, DISTANCE, RANK, CUSTOM |
| `minimum_players` | Integer | no | min_value=1, max_value=200 |
| `maximum_players` | Integer | no | min_value=1, max_value=200 |
| `description` | Char | no |  |
| `rules` | Char | no |  |
| `id` | Integer | yes | min_value=1 |
| `sport_name` | Char | no | max_length=100 |
| `sport_code` | Char | no | max_length=30 |

#### `POST /sports_management/sport/status/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `SportStatusView`

```text
POST sports_management/sport/status/ {"id": 2, "is_active": false} (deactivate; never deleted).
```

**Request** (`SportsActiveSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |
| `is_active` | Boolean | yes |  |

### ground

#### `POST /sports_management/ground/create/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `GroundCreateView`

```text
POST (JSON or multipart with ground_image) sports_management/ground/create/
```

**Request** (`GroundCreateSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `ground_name` | Char | yes | max_length=150 |
| `ground_code` | Char | yes | max_length=30 |
| `ground_type` | Choice | no | choices: INDOOR, OUTDOOR, EXTERNAL |
| `location` | Char | no | max_length=255 |
| `address` | Char | no |  |
| `capacity` | Integer | no | min_value=0, nullable |
| `supported_sport_ids` | List | no |  |
| `facilities` | Char | no |  |
| `availability_status` | Choice | no | choices: AVAILABLE, MAINTENANCE, UNAVAILABLE |
| `description` | Char | no |  |
| `school_id` | Integer | no | min_value=1, nullable |

#### `POST /sports_management/ground/retrieve/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER, STAFF (`STAFF_READ`)
- **View:** `GroundRetrieveView`

**Request** (`SportsIdSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |

#### `POST /sports_management/ground/list/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER, STAFF (`STAFF_READ`)
- **View:** `GroundListView`

**Request** (`GroundListSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `page` | Integer | no | min_value=1 |
| `page_size` | Integer | no | min_value=1, max_value=500 |
| `search` | Char | no | max_length=100 |
| `school_id` | Integer | no | min_value=1, nullable |
| `academic_year_id` | Integer | no | min_value=1, nullable |
| `is_active` | Boolean | no | default None, nullable |
| `ground_type` | Choice | no | choices: INDOOR, OUTDOOR, EXTERNAL |
| `availability_status` | Choice | no | choices: AVAILABLE, MAINTENANCE, UNAVAILABLE |
| `sport_id` | Integer | no | min_value=1, nullable |

#### `POST /sports_management/ground/update/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `GroundUpdateView`

**Request** (`GroundUpdateSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `ground_type` | Choice | no | choices: INDOOR, OUTDOOR, EXTERNAL |
| `location` | Char | no | max_length=255 |
| `address` | Char | no |  |
| `capacity` | Integer | no | min_value=0, nullable |
| `supported_sport_ids` | List | no |  |
| `facilities` | Char | no |  |
| `availability_status` | Choice | no | choices: AVAILABLE, MAINTENANCE, UNAVAILABLE |
| `description` | Char | no |  |
| `id` | Integer | yes | min_value=1 |
| `ground_name` | Char | no | max_length=150 |
| `ground_code` | Char | no | max_length=30 |

#### `POST /sports_management/ground/status/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `GroundStatusView`

```text
POST sports_management/ground/status/ {"id": 3, "is_active": false} or {"id": 3, "availability_status": "UNAVAILABLE"}
```

**Request** (`GroundStatusSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |
| `is_active` | Boolean | no |  |
| `availability_status` | Choice | no | choices: AVAILABLE, MAINTENANCE, UNAVAILABLE |

#### `POST /sports_management/ground/availability/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER, STAFF (`STAFF_READ`)
- **View:** `GroundAvailabilityView`

```text
POST sports_management/ground/availability/ {"ground_id": 3, "date": "2026-12-10", "start_time": "16:00", "end_time": "17:30"}
```

**Request** (`AvailabilitySerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `ground_id` | Integer | yes | min_value=1 |
| `date` | Date | yes |  |
| `start_time` | Time | no | nullable |
| `end_time` | Time | no | nullable |

#### `POST /sports_management/ground/maintenance/create/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `MaintenanceCreateView`

**Request** (`MaintenanceCreateSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `ground_id` | Integer | yes | min_value=1 |
| `start_date` | Date | yes |  |
| `end_date` | Date | yes |  |
| `reason` | Char | yes | max_length=2000 |

#### `POST /sports_management/ground/maintenance/list/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER, STAFF (`STAFF_READ`)
- **View:** `MaintenanceListView`

**Request** (`MaintenanceListSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `page` | Integer | no | min_value=1 |
| `page_size` | Integer | no | min_value=1, max_value=500 |
| `search` | Char | no | max_length=100 |
| `school_id` | Integer | no | min_value=1, nullable |
| `academic_year_id` | Integer | no | min_value=1, nullable |
| `is_active` | Boolean | no | default None, nullable |
| `ground_id` | Integer | no | min_value=1, nullable |
| `status` | Choice | no | choices: SCHEDULED, COMPLETED, CANCELLED |

#### `POST /sports_management/ground/maintenance/status/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `MaintenanceStatusView`

**Request** (`MaintenanceStatusSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |
| `status` | Choice | yes | choices: SCHEDULED, COMPLETED, CANCELLED |

### booking

#### `POST /sports_management/booking/create/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER* (`TEACHER_WRITE`)
- **View:** `BookingCreateView`

```text
POST sports_management/booking/create/
    {"ground_id": 3, "booking_date": "2026-12-10", "start_time": "16:00", "end_time": "17:30",
     "booking_purpose": "PRACTICE", "sport_id": 2}
Admin: CONFIRMED at once. Teacher (coach): PENDING until an admin confirms. Overlaps -> 409.
```

**Request** (`BookingCreateSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `academic_year_id` | Integer | no | min_value=1, nullable |
| `ground_id` | Integer | yes | min_value=1 |
| `sport_id` | Integer | no | min_value=1, nullable |
| `tournament_id` | Integer | no | min_value=1, nullable |
| `booking_date` | Date | yes |  |
| `start_time` | Time | yes |  |
| `end_time` | Time | yes |  |
| `booking_purpose` | Choice | no | default 'PRACTICE', choices: [p for p in PRACTICE, MATCH, TOURNAMENT, EVENT, OTHER if p != 'MATCH'] |
| `remarks` | Char | no | max_length=2000 |

#### `POST /sports_management/booking/retrieve/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER, STAFF (`STAFF_READ`)
- **View:** `BookingRetrieveView`

**Request** (`SportsIdSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |

#### `POST /sports_management/booking/list/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER, STAFF (`STAFF_READ`)
- **View:** `BookingListView`

**Request** (`BookingListSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `page` | Integer | no | min_value=1 |
| `page_size` | Integer | no | min_value=1, max_value=500 |
| `search` | Char | no | max_length=100 |
| `school_id` | Integer | no | min_value=1, nullable |
| `academic_year_id` | Integer | no | min_value=1, nullable |
| `is_active` | Boolean | no | default None, nullable |
| `ground_id` | Integer | no | min_value=1, nullable |
| `booking_status` | Choice | no | choices: PENDING, CONFIRMED, COMPLETED, CANCELLED |
| `booking_purpose` | Choice | no | choices: PRACTICE, MATCH, TOURNAMENT, EVENT, OTHER |
| `date_from` | Date | no | nullable |
| `date_to` | Date | no | nullable |

#### `POST /sports_management/booking/confirm/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `BookingConfirmView`

**Request** (`SportsIdSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |

#### `POST /sports_management/booking/cancel/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER* (`TEACHER_WRITE`)
- **View:** `BookingCancelView`

**Request** (`BookingCancelSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |
| `remarks` | Char | yes | max_length=2000 |

#### `POST /sports_management/booking/calendar/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER, STAFF (`STAFF_READ`)
- **View:** `BookingCalendarView`

```text
POST sports_management/booking/calendar/ {"date_from": "2026-12-01", "date_to": "2026-12-31", "ground_id": 3?}
```

**Request** (`CalendarSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `date_from` | Date | yes |  |
| `date_to` | Date | yes |  |
| `ground_id` | Integer | no | min_value=1, nullable |
| `school_id` | Integer | no | min_value=1, nullable |

### team

#### `POST /sports_management/team/create/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `TeamCreateView`

```text
POST (JSON or multipart with team_logo) sports_management/team/create/
{"academic_year_id": 2, "sport_id": 1, "team_name": "U14 Boys", "team_code": "U14B", "team_category": "AGE_GROUP",
 "age_group": "Under 14", "gender_category": "BOYS", "coach_id": 7}
```

**Request** (`TeamCreateSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `team_name` | Char | yes | max_length=150 |
| `team_code` | Char | yes | max_length=30 |
| `team_category` | Choice | no | default 'SCHOOL', choices: SCHOOL, STANDARD, DIVISION, HOUSE, AGE_GROUP, EXTERNAL |
| `external_institution` | Char | no | max_length=255 |
| `standard` | Char | no | max_length=50 |
| `division` | Char | no | max_length=50 |
| `house_name` | Char | no | max_length=100 |
| `age_group` | Char | no | max_length=30 |
| `gender_category` | Choice | no | choices: BOYS, GIRLS, MIXED, OPEN |
| `coach_id` | Integer | no | min_value=1, nullable |
| `external_coach_name` | Char | no | max_length=150 |
| `description` | Char | no |  |
| `academic_year_id` | Integer | yes | min_value=1 |
| `sport_id` | Integer | yes | min_value=1 |

#### `POST /sports_management/team/retrieve/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER, STUDENT (own) (`ACADEMIC_READ`)
- **View:** `TeamRetrieveView`

**Request** (`SportsIdSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |

#### `POST /sports_management/team/list/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER, STUDENT (own) (`ACADEMIC_READ`)
- **View:** `TeamListView`

**Request** (`TeamListSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `page` | Integer | no | min_value=1 |
| `page_size` | Integer | no | min_value=1, max_value=500 |
| `search` | Char | no | max_length=100 |
| `school_id` | Integer | no | min_value=1, nullable |
| `academic_year_id` | Integer | no | min_value=1, nullable |
| `is_active` | Boolean | no | default None, nullable |
| `sport_id` | Integer | no | min_value=1, nullable |
| `team_category` | Choice | no | choices: SCHOOL, STANDARD, DIVISION, HOUSE, AGE_GROUP, EXTERNAL |
| `is_external` | Boolean | no | default None, nullable |

#### `POST /sports_management/team/update/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER* (`TEACHER_WRITE`)
- **View:** `TeamUpdateView`

**Request** (`TeamUpdateSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `external_institution` | Char | no | max_length=255 |
| `standard` | Char | no | max_length=50 |
| `division` | Char | no | max_length=50 |
| `house_name` | Char | no | max_length=100 |
| `age_group` | Char | no | max_length=30 |
| `gender_category` | Choice | no | choices: BOYS, GIRLS, MIXED, OPEN |
| `coach_id` | Integer | no | min_value=1, nullable |
| `external_coach_name` | Char | no | max_length=150 |
| `description` | Char | no |  |
| `id` | Integer | yes | min_value=1 |
| `team_name` | Char | no | max_length=150 |
| `team_code` | Char | no | max_length=30 |
| `team_category` | Choice | no | choices: SCHOOL, STANDARD, DIVISION, HOUSE, AGE_GROUP, EXTERNAL |

#### `POST /sports_management/team/status/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `TeamStatusView`

**Request** (`SportsActiveSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |
| `is_active` | Boolean | yes |  |

#### `POST /sports_management/team/roles/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER* (`TEACHER_WRITE`)
- **View:** `TeamRolesView`

```text
POST sports_management/team/roles/ {"id": 4, "captain_id": 51, "vice_captain_id": 52, "coach_id": 7}
```

**Request** (`TeamRolesSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |
| `captain_id` | Integer | no | min_value=1, nullable |
| `vice_captain_id` | Integer | no | min_value=1, nullable |
| `coach_id` | Integer | no | min_value=1, nullable |

#### `POST /sports_management/team/history/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER (`TEACHER_READ`)
- **View:** `TeamHistoryView`

**Request** (`SportsIdSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |

### team-member

#### `POST /sports_management/team-member/add/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER* (`TEACHER_WRITE`)
- **View:** `MembersAddView`

```text
POST sports_management/team-member/add/ {"team_id": 4, "players": [{"student_id": 51, "jersey_number": "7"}]}
One or many players; all or nothing.
```

**Request** (`MembersAddSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `team_id` | Integer | yes | min_value=1 |
| `players` | list of PlayerSerializer | yes |  |

#### `POST /sports_management/team-member/list/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER, STUDENT (own) (`ACADEMIC_READ`)
- **View:** `MemberListView`

**Request** (`MemberListSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `page` | Integer | no | min_value=1 |
| `page_size` | Integer | no | min_value=1, max_value=500 |
| `search` | Char | no | max_length=100 |
| `school_id` | Integer | no | min_value=1, nullable |
| `academic_year_id` | Integer | no | min_value=1, nullable |
| `is_active` | Boolean | no | default None, nullable |
| `team_id` | Integer | no | min_value=1, nullable |
| `student_id` | Integer | no | min_value=1, nullable |
| `membership_status` | Choice | no | choices: ['ACTIVE', 'INACTIVE', 'REMOVED'] |

#### `POST /sports_management/team-member/update/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER* (`TEACHER_WRITE`)
- **View:** `MemberUpdateView`

**Request** (`MemberUpdateSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |
| `jersey_number` | Char | no | max_length=10 |
| `player_role` | Choice | no | choices: ['PLAYER', 'SUBSTITUTE'] |
| `remarks` | Char | no | max_length=2000 |

#### `POST /sports_management/team-member/remove/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER* (`TEACHER_WRITE`)
- **View:** `MemberRemoveView`

```text
POST sports_management/team-member/remove/ {"id": 90, "remarks": "Left the school"} - history is kept.
```

**Request** (`MemberRemoveSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |
| `membership_status` | Choice | no | default 'REMOVED', choices: ['INACTIVE', 'REMOVED'] |
| `remarks` | Char | yes | max_length=2000 |

### tournament

#### `POST /sports_management/tournament/create/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `TournamentCreateView`

```text
POST sports_management/tournament/create/ {"academic_year_id": 2, "sport_id": 1, "tournament_name": "Inter-house Kabaddi",
"tournament_code": "IHK26", "tournament_type": "LEAGUE", "start_date": "2026-12-01", "end_date": "2026-12-15",
"points_for_win": 2, "points_for_draw": 1, "tie_breakers": ["points", "score_difference"]}
```

**Request** (`TournamentCreateSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `tournament_name` | Char | yes | max_length=255 |
| `tournament_code` | Char | yes | max_length=50 |
| `tournament_level` | Choice | no | choices: SCHOOL, TALUKA, DISTRICT, DIVISION, STATE, NATIONAL, INTERNATIONAL |
| `tournament_type` | Choice | no | choices: KNOCKOUT, LEAGUE, ROUND_ROBIN, GROUP_STAGE, INDIVIDUAL_EVENT, CUSTOM |
| `participation_type` | Choice | no | choices: TEAM, INDIVIDUAL |
| `organizing_authority` | Char | no | max_length=255 |
| `is_external` | Boolean | no |  |
| `start_date` | Date | yes |  |
| `end_date` | Date | yes |  |
| `venue` | Char | no | max_length=255 |
| `venue_ground_id` | Integer | no | min_value=1, nullable |
| `registration_deadline` | Date | no | nullable |
| `points_for_win` | Integer | no | min_value=-100, max_value=100 |
| `points_for_draw` | Integer | no | min_value=-100, max_value=100 |
| `points_for_loss` | Integer | no | min_value=-100, max_value=100 |
| `tie_breakers` | List | no |  |
| `qualifiers_per_group` | Integer | no | min_value=0, max_value=64 |
| `coordinator_id` | Integer | no | min_value=1, nullable |
| `rules` | Char | no |  |
| `description` | Char | no |  |
| `academic_year_id` | Integer | yes | min_value=1 |
| `sport_id` | Integer | yes | min_value=1 |

#### `POST /sports_management/tournament/retrieve/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER, STUDENT (own) (`ACADEMIC_READ`)
- **View:** `TournamentRetrieveView`

**Request** (`SportsIdSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |

#### `POST /sports_management/tournament/list/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER, STUDENT (own) (`ACADEMIC_READ`)
- **View:** `TournamentListView`

**Request** (`TournamentListSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `page` | Integer | no | min_value=1 |
| `page_size` | Integer | no | min_value=1, max_value=500 |
| `search` | Char | no | max_length=100 |
| `school_id` | Integer | no | min_value=1, nullable |
| `academic_year_id` | Integer | no | min_value=1, nullable |
| `is_active` | Boolean | no | default None, nullable |
| `sport_id` | Integer | no | min_value=1, nullable |
| `tournament_level` | Choice | no | choices: SCHOOL, TALUKA, DISTRICT, DIVISION, STATE, NATIONAL, INTERNATIONAL |
| `tournament_type` | Choice | no | choices: KNOCKOUT, LEAGUE, ROUND_ROBIN, GROUP_STAGE, INDIVIDUAL_EVENT, CUSTOM |
| `status` | Choice | no | choices: DRAFT, REGISTRATION_OPEN, SCHEDULED, IN_PROGRESS, COMPLETED, RESULT_PUBLISHED, CANCELLED |

#### `POST /sports_management/tournament/update/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `TournamentUpdateView`

**Request** (`TournamentUpdateSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `tournament_level` | Choice | no | choices: SCHOOL, TALUKA, DISTRICT, DIVISION, STATE, NATIONAL, INTERNATIONAL |
| `tournament_type` | Choice | no | choices: KNOCKOUT, LEAGUE, ROUND_ROBIN, GROUP_STAGE, INDIVIDUAL_EVENT, CUSTOM |
| `participation_type` | Choice | no | choices: TEAM, INDIVIDUAL |
| `organizing_authority` | Char | no | max_length=255 |
| `is_external` | Boolean | no |  |
| `venue` | Char | no | max_length=255 |
| `venue_ground_id` | Integer | no | min_value=1, nullable |
| `registration_deadline` | Date | no | nullable |
| `points_for_win` | Integer | no | min_value=-100, max_value=100 |
| `points_for_draw` | Integer | no | min_value=-100, max_value=100 |
| `points_for_loss` | Integer | no | min_value=-100, max_value=100 |
| `tie_breakers` | List | no |  |
| `qualifiers_per_group` | Integer | no | min_value=0, max_value=64 |
| `coordinator_id` | Integer | no | min_value=1, nullable |
| `rules` | Char | no |  |
| `description` | Char | no |  |
| `id` | Integer | yes | min_value=1 |
| `tournament_name` | Char | no | max_length=255 |
| `tournament_code` | Char | no | max_length=50 |
| `start_date` | Date | no |  |
| `end_date` | Date | no |  |
| `is_active` | Boolean | no |  |

#### `POST /sports_management/tournament/status/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `TournamentStatusView`

**Request** (`TournamentStatusSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |
| `status` | Choice | yes | choices: DRAFT, REGISTRATION_OPEN, SCHEDULED, IN_PROGRESS, COMPLETED, RESULT_PUBLISHED, CANCELLED |

#### `POST /sports_management/tournament/team-register/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER* (`TEACHER_WRITE`)
- **View:** `TeamRegisterView`

```text
POST sports_management/tournament/team-register/ {"tournament_id": 3, "team_id": 4, "group_name": "A"}
```

**Request** (`TeamRegisterSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `tournament_id` | Integer | yes | min_value=1 |
| `team_id` | Integer | yes | min_value=1 |
| `group_name` | Char | no | max_length=30 |
| `seed` | Integer | no | min_value=1, nullable |
| `remarks` | Char | no | max_length=2000 |

#### `POST /sports_management/tournament/roster-confirm/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER* (`TEACHER_WRITE`)
- **View:** `RosterConfirmView`

```text
POST sports_management/tournament/roster-confirm/ {"id": <team registration id>, "team_member_ids": [90, 91]}
```

**Request** (`RosterSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |
| `team_member_ids` | List | yes |  |

#### `POST /sports_management/tournament/individual-register/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER* (`TEACHER_WRITE`)
- **View:** `IndividualRegisterView`

**Request** (`IndividualRegisterSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `tournament_id` | Integer | yes | min_value=1 |
| `student_id` | Integer | yes | min_value=1 |
| `event_name` | Char | no | max_length=100 |
| `group_name` | Char | no | max_length=30 |
| `seed` | Integer | no | min_value=1, nullable |
| `remarks` | Char | no | max_length=2000 |

#### `POST /sports_management/tournament/participant-decision/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER* (`TEACHER_WRITE`)
- **View:** `ParticipantDecisionView`

```text
POST sports_management/tournament/participant-decision/ {"id": 8, "participant_type": "TEAM", "registration_status": "APPROVED"}
```

**Request** (`ParticipantDecisionSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |
| `participant_type` | Choice | yes | choices: ['TEAM', 'INDIVIDUAL'] |
| `registration_status` | Choice | yes | choices: ['APPROVED', 'REJECTED', 'WITHDRAWN'] |
| `remarks` | Char | no | max_length=2000 |

#### `POST /sports_management/tournament/participants/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER, STUDENT (own) (`ACADEMIC_READ`)
- **View:** `ParticipantListView`

**Request** (`ParticipantListSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `tournament_id` | Integer | yes | min_value=1 |
| `registration_status` | Choice | no | choices: PENDING, APPROVED, REJECTED, WITHDRAWN |

#### `POST /sports_management/tournament/allocate/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER* (`TEACHER_WRITE`)
- **View:** `AllocationView`

```text
POST sports_management/tournament/allocate/ {"tournament_id": 3, "entries": [{"registration_id": 8, "group_name": "A", "seed": 1}]}
```

**Request** (`AllocationSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `tournament_id` | Integer | yes | min_value=1 |
| `entries` | list of AllocationEntrySerializer | yes |  |

#### `POST /sports_management/tournament/standings/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER, STUDENT (own) (`ACADEMIC_READ`)
- **View:** `StandingsView`

**Request** (`TournamentIdSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `tournament_id` | Integer | yes | min_value=1 |

#### `POST /sports_management/tournament/leaderboard/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER, STUDENT (own) (`ACADEMIC_READ`)
- **View:** `LeaderboardView`

**Request** (`TournamentIdSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `tournament_id` | Integer | yes | min_value=1 |

### fixture

#### `POST /sports_management/fixture/generate/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER* (`TEACHER_WRITE`)
- **View:** `FixtureGenerateView`

```text
POST sports_management/fixture/generate/ {"tournament_id": 3} (league / round robin / groups / knockout).
```

**Request** (`TournamentIdSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `tournament_id` | Integer | yes | min_value=1 |

### match

#### `POST /sports_management/match/create/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER* (`TEACHER_WRITE`)
- **View:** `MatchCreateView`

```text
POST sports_management/match/create/ {"tournament_id": 3, "team_a_registration_id": 8, "team_b_registration_id": 9,
"ground_id": 2, "match_date": "2026-12-05", "start_time": "09:00", "end_time": "10:30", "round_name": "Round 1"}
Individual events: {"tournament_id": 4, "event_name": "100 m", "participant_registration_ids": [21, 22, 23]}
```

**Request** (`MatchCreateSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `tournament_id` | Integer | yes | min_value=1 |
| `team_a_registration_id` | Integer | no | min_value=1, nullable |
| `team_b_registration_id` | Integer | no | min_value=1, nullable |
| `participant_registration_ids` | List | no |  |
| `event_name` | Char | no | max_length=100 |
| `round_name` | Char | no | max_length=50 |
| `round_number` | Integer | no | min_value=1, max_value=50 |
| `group_name` | Char | no | max_length=30 |
| `ground_id` | Integer | no | min_value=1, nullable |
| `match_date` | Date | no | nullable |
| `start_time` | Time | no | nullable |
| `end_time` | Time | no | nullable |
| `referee` | Char | no | max_length=150 |
| `remarks` | Char | no | max_length=2000 |

#### `POST /sports_management/match/retrieve/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER, STUDENT (own) (`ACADEMIC_READ`)
- **View:** `MatchRetrieveView`

**Request** (`SportsIdSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |

#### `POST /sports_management/match/list/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER, STUDENT (own) (`ACADEMIC_READ`)
- **View:** `MatchListView`

**Request** (`MatchListSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `page` | Integer | no | min_value=1 |
| `page_size` | Integer | no | min_value=1, max_value=500 |
| `search` | Char | no | max_length=100 |
| `school_id` | Integer | no | min_value=1, nullable |
| `academic_year_id` | Integer | no | min_value=1, nullable |
| `is_active` | Boolean | no | default None, nullable |
| `tournament_id` | Integer | no | min_value=1, nullable |
| `team_id` | Integer | no | min_value=1, nullable |
| `ground_id` | Integer | no | min_value=1, nullable |
| `match_status` | Choice | no | choices: SCHEDULED, IN_PROGRESS, COMPLETED, POSTPONED, CANCELLED, ABANDONED |
| `date_from` | Date | no | nullable |
| `date_to` | Date | no | nullable |

#### `POST /sports_management/match/reschedule/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER* (`TEACHER_WRITE`)
- **View:** `MatchRescheduleView`

**Request** (`RescheduleSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |
| `ground_id` | Integer | no | min_value=1, nullable |
| `match_date` | Date | yes |  |
| `start_time` | Time | yes |  |
| `end_time` | Time | yes |  |
| `referee` | Char | no | max_length=150 |
| `remarks` | Char | no | max_length=2000 |

#### `POST /sports_management/match/status/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER* (`TEACHER_WRITE`)
- **View:** `MatchStatusView`

**Request** (`MatchStatusSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |
| `match_status` | Choice | yes | choices: ['IN_PROGRESS', 'POSTPONED', 'CANCELLED', 'ABANDONED'] |
| `remarks` | Char | no | max_length=2000 |

#### `POST /sports_management/match/update/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER* (`TEACHER_WRITE`)
- **View:** `MatchUpdateView`

```text
POST sports_management/match/update/ {"id": 15, "referee": "Mr. Kale"} (referee assignment, notes).
```

**Request** (`MatchUpdateSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |
| `referee` | Char | no | max_length=150 |
| `round_name` | Char | no | max_length=50 |
| `remarks` | Char | no | max_length=2000 |

### result

#### `POST /sports_management/result/score-entry/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER* (`TEACHER_WRITE`)
- **View:** `ScoreEntryView`

```text
POST sports_management/result/score-entry/
  football  {"match_id": 15, "team_a_score": 2, "team_b_score": 1, "result_type": "WIN", "winner_team_id": 4}
  cricket   {"match_id": 15, "detailed_score": {"team_a": {"runs": 142, "wickets": 6, "overs": 20},
             "team_b": {"runs": 138, "wickets": 9, "overs": 20}}, "result_type": "WIN", "winner_team_id": 4}
  badminton {"match_id": 15, "detailed_score": {"sets": [[21, 15], [18, 21], [21, 19]]}, "winner_team_id": 4}
  draw      {"match_id": 15, "team_a_score": 1, "team_b_score": 1, "result_type": "DRAW"}
  100 m     {"match_id": 16, "participants": [{"student_id": 51, "result_value": "12.84", "result_unit": "s"}]}
```

**Request** (`ScoreEntrySerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `team_a_score` | Decimal | no | nullable |
| `team_b_score` | Decimal | no | nullable |
| `detailed_score` | Dict | no |  |
| `result_type` | Choice | no | choices: WIN, DRAW, TIE, WALKOVER, NO_RESULT, ABANDONED |
| `winner_team_id` | Integer | no | min_value=1, nullable |
| `participants` | list of ParticipantResultSerializer | no |  |
| `result_date` | Date | no | nullable |
| `remarks` | Char | no | max_length=2000 |
| `match_id` | Integer | yes | min_value=1 |

#### `POST /sports_management/result/verify/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `ResultVerifyView`

**Request** (`SportsIdSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |

#### `POST /sports_management/result/publish/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `ResultPublishView`

**Request** (`SportsIdSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |

#### `POST /sports_management/result/correct/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `ResultCorrectView`

**Request** (`ResultCorrectSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `team_a_score` | Decimal | no | nullable |
| `team_b_score` | Decimal | no | nullable |
| `detailed_score` | Dict | no |  |
| `result_type` | Choice | no | choices: WIN, DRAW, TIE, WALKOVER, NO_RESULT, ABANDONED |
| `winner_team_id` | Integer | no | min_value=1, nullable |
| `participants` | list of ParticipantResultSerializer | no |  |
| `result_date` | Date | no | nullable |
| `remarks` | Char | no | max_length=2000 |
| `id` | Integer | yes | min_value=1 |
| `reason` | Char | yes | max_length=2000, min_length=10 |

#### `POST /sports_management/result/retrieve/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER, STUDENT (own) (`ACADEMIC_READ`)
- **View:** `ResultRetrieveView`

**Request** (`SportsIdSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |

#### `POST /sports_management/result/revisions/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `ResultRevisionsView`

**Request** (`SportsIdSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |

### award

#### `POST /sports_management/award/create/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `AwardCreateView`

```text
POST (JSON or multipart with certificate) sports_management/award/create/
{"academic_year_id": 2, "tournament_id": 3, "award_category": "WINNER", "team_id": 4, "medal_type": "GOLD",
 "award_date": "2026-12-15", "trophy_name": "Inter-house Kabaddi Trophy"}
```

**Request** (`AwardCreateSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `tournament_id` | Integer | no | min_value=1, nullable |
| `match_id` | Integer | no | min_value=1, nullable |
| `award_category` | Choice | yes | choices: WINNER, RUNNER_UP, THIRD_PLACE, BEST_PLAYER, BEST_BATSMAN, BEST_BOWLER, PLAYER_OF_THE_MATCH, PLAYER_OF_THE_TOURNAMENT, PARTICIPATION, CUSTOM |
| `event_name` | Char | no | max_length=100 |
| `team_id` | Integer | no | min_value=1, nullable |
| `student_id` | Integer | no | min_value=1, nullable |
| `position` | Integer | no | min_value=1, nullable |
| `award_level` | Choice | no | choices: SCHOOL, TALUKA, DISTRICT, DIVISION, STATE, NATIONAL, INTERNATIONAL |
| `medal_type` | Choice | no | choices: GOLD, SILVER, BRONZE, OTHER |
| `award_name` | Char | no | max_length=255 |
| `trophy_name` | Char | no | max_length=255 |
| `certificate_number` | Char | no | max_length=100 |
| `award_date` | Date | yes |  |
| `external_reference` | Char | no | max_length=255 |
| `allow_shared_position` | Boolean | no | default False |
| `remarks` | Char | no |  |
| `academic_year_id` | Integer | yes | min_value=1 |

#### `POST /sports_management/award/update/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `AwardUpdateView`

```text
Also revokes an award: {"id": 5, "is_active": false, "remarks": "..."} (never deleted).
```

**Request** (`AwardUpdateSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `tournament_id` | Integer | no | min_value=1, nullable |
| `match_id` | Integer | no | min_value=1, nullable |
| `event_name` | Char | no | max_length=100 |
| `team_id` | Integer | no | min_value=1, nullable |
| `student_id` | Integer | no | min_value=1, nullable |
| `position` | Integer | no | min_value=1, nullable |
| `award_level` | Choice | no | choices: SCHOOL, TALUKA, DISTRICT, DIVISION, STATE, NATIONAL, INTERNATIONAL |
| `medal_type` | Choice | no | choices: GOLD, SILVER, BRONZE, OTHER |
| `award_name` | Char | no | max_length=255 |
| `trophy_name` | Char | no | max_length=255 |
| `certificate_number` | Char | no | max_length=100 |
| `external_reference` | Char | no | max_length=255 |
| `allow_shared_position` | Boolean | no | default False |
| `remarks` | Char | no |  |
| `id` | Integer | yes | min_value=1 |
| `award_category` | Choice | no | choices: WINNER, RUNNER_UP, THIRD_PLACE, BEST_PLAYER, BEST_BATSMAN, BEST_BOWLER, PLAYER_OF_THE_MATCH, PLAYER_OF_THE_TOURNAMENT, PARTICIPATION, CUSTOM |
| `award_date` | Date | no |  |
| `is_active` | Boolean | no |  |

#### `POST /sports_management/award/list/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER, STUDENT (own) (`ACADEMIC_READ`)
- **View:** `AwardListView`

**Request** (`AwardListSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `page` | Integer | no | min_value=1 |
| `page_size` | Integer | no | min_value=1, max_value=500 |
| `search` | Char | no | max_length=100 |
| `school_id` | Integer | no | min_value=1, nullable |
| `academic_year_id` | Integer | no | min_value=1, nullable |
| `is_active` | Boolean | no | default None, nullable |
| `tournament_id` | Integer | no | min_value=1, nullable |
| `award_category` | Choice | no | choices: WINNER, RUNNER_UP, THIRD_PLACE, BEST_PLAYER, BEST_BATSMAN, BEST_BOWLER, PLAYER_OF_THE_MATCH, PLAYER_OF_THE_TOURNAMENT, PARTICIPATION, CUSTOM |
| `student_id` | Integer | no | min_value=1, nullable |
| `team_id` | Integer | no | min_value=1, nullable |
| `medal_type` | Choice | no | choices: GOLD, SILVER, BRONZE, OTHER |

#### `POST /sports_management/award/certificate-upload/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `AwardCertificateUploadView`

**Request** (`SportsIdSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |

#### `POST /sports_management/award/certificate-download/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER, STUDENT (own) (`ACADEMIC_READ`)
- **View:** `AwardCertificateDownloadView`

**Request** (`SportsIdSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |

### achievement

#### `POST /sports_management/achievement/create/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `AchievementCreateView`

**Request** (`SportsAchievementCreateSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `sport_id` | Integer | no | min_value=1, nullable |
| `tournament_id` | Integer | no | min_value=1, nullable |
| `competition_level` | Choice | no | choices: SCHOOL, TALUKA, DISTRICT, DIVISION, STATE, NATIONAL, INTERNATIONAL |
| `achievement_name` | Char | yes | max_length=255 |
| `position` | Integer | no | min_value=1, nullable |
| `medal_type` | Choice | no | choices: GOLD, SILVER, BRONZE, OTHER |
| `achievement_date` | Date | yes |  |
| `coach_id` | Integer | no | min_value=1, nullable |
| `organizing_authority` | Char | no | max_length=255 |
| `external_reference` | Char | no | max_length=255 |
| `remarks` | Char | no |  |
| `academic_year_id` | Integer | yes | min_value=1 |
| `student_id` | Integer | yes | min_value=1 |

#### `POST /sports_management/achievement/update/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `AchievementUpdateView`

**Request** (`SportsAchievementUpdateSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `sport_id` | Integer | no | min_value=1, nullable |
| `tournament_id` | Integer | no | min_value=1, nullable |
| `competition_level` | Choice | no | choices: SCHOOL, TALUKA, DISTRICT, DIVISION, STATE, NATIONAL, INTERNATIONAL |
| `position` | Integer | no | min_value=1, nullable |
| `medal_type` | Choice | no | choices: GOLD, SILVER, BRONZE, OTHER |
| `coach_id` | Integer | no | min_value=1, nullable |
| `organizing_authority` | Char | no | max_length=255 |
| `external_reference` | Char | no | max_length=255 |
| `remarks` | Char | no |  |
| `id` | Integer | yes | min_value=1 |
| `achievement_name` | Char | no | max_length=255 |
| `achievement_date` | Date | no |  |
| `is_active` | Boolean | no |  |

#### `POST /sports_management/achievement/list/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER, STUDENT (own) (`ACADEMIC_READ`)
- **View:** `AchievementListView`

**Request** (`SportsAchievementListSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `page` | Integer | no | min_value=1 |
| `page_size` | Integer | no | min_value=1, max_value=500 |
| `search` | Char | no | max_length=100 |
| `school_id` | Integer | no | min_value=1, nullable |
| `academic_year_id` | Integer | no | min_value=1, nullable |
| `is_active` | Boolean | no | default None, nullable |
| `student_id` | Integer | no | min_value=1, nullable |
| `sport_id` | Integer | no | min_value=1, nullable |
| `competition_level` | Choice | no | choices: SCHOOL, TALUKA, DISTRICT, DIVISION, STATE, NATIONAL, INTERNATIONAL |

#### `POST /sports_management/achievement/certificate-upload/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `AchievementCertificateUploadView`

**Request** (`SportsIdSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |

#### `POST /sports_management/achievement/certificate-download/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER, STUDENT (own) (`ACADEMIC_READ`)
- **View:** `AchievementCertificateDownloadView`

**Request** (`SportsIdSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |

### student

#### `POST /sports_management/student/history/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER, STUDENT (own) (`ACADEMIC_READ`)
- **View:** `StudentSportsHistoryView`

**Request** (`SportsStudentHistorySerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `student_id` | Integer | yes | min_value=1 |
| `academic_year_id` | Integer | no | min_value=1, nullable |

### report

#### `POST /sports_management/report/ground-utilization/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `GroundUtilizationView`

```text
POST sports_management/report/ground-utilization/ {"date_from": "2026-06-01", "date_to": "2027-05-31", "format": "xlsx"?}
```

**Request** (`UtilizationSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `date_from` | Date | yes |  |
| `date_to` | Date | yes |  |
| `school_id` | Integer | no | min_value=1, nullable |
| `format` | Choice | no | choices: ['csv', 'xlsx', 'pdf'] |

#### `POST /sports_management/report/year-results/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `YearResultsView`

**Request** (`SportsYearSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `academic_year_id` | Integer | no | min_value=1, nullable |
| `school_id` | Integer | no | min_value=1, nullable |
| `format` | Choice | no | choices: ['csv', 'xlsx', 'pdf'] |

#### `POST /sports_management/report/winners/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `WinnerReportView`

**Request** (`SportsYearSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `academic_year_id` | Integer | no | min_value=1, nullable |
| `school_id` | Integer | no | min_value=1, nullable |
| `format` | Choice | no | choices: ['csv', 'xlsx', 'pdf'] |

#### `POST /sports_management/report/medals/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `MedalReportView`

**Request** (`SportsYearSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `academic_year_id` | Integer | no | min_value=1, nullable |
| `school_id` | Integer | no | min_value=1, nullable |
| `format` | Choice | no | choices: ['csv', 'xlsx', 'pdf'] |

#### `POST /sports_management/report/participation/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `ParticipationReportView`

**Request** (`SportsYearSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `academic_year_id` | Integer | no | min_value=1, nullable |
| `school_id` | Integer | no | min_value=1, nullable |
| `format` | Choice | no | choices: ['csv', 'xlsx', 'pdf'] |

### dashboard

#### `POST /sports_management/dashboard/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER (`TEACHER_READ`)
- **View:** `DashboardView`

**Request** (`SportsYearSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `academic_year_id` | Integer | no | min_value=1, nullable |
| `school_id` | Integer | no | min_value=1, nullable |
| `format` | Choice | no | choices: ['csv', 'xlsx', 'pdf'] |


## Response objects

`data` (or each item of `data.results`) uses these shapes:

- `SportOutputSerializer`: `id`, `school`, `sport_name`, `sport_code`, `sport_category`, `participation_type`, `scoring_format`, `minimum_players`, `maximum_players`, `description`, `rules`, `is_active`
- `GroundOutputSerializer`: `id`, `school`, `ground_name`, `ground_code`, `ground_type`, `location`, `address`, `capacity`, `supported_sports`, `facilities`, `availability_status`, `description`, `has_image`, `is_active`
- `MaintenanceOutputSerializer`: `id`, `school`, `ground_id`, `start_date`, `end_date`, `reason`, `status`
- `BookingOutputSerializer`: `id`, `school`, `academic_year_id`, `ground_id`, `ground_name`, `sport_id`, `tournament_id`, `booking_date`, `start_time`, `end_time`, `booking_purpose`, `booking_status`, `booked_by`, `remarks`
- `TeamOutputSerializer`: `id`, `school`, `academic_year_id`, `sport_id`, `sport`, `team_name`, `team_code`, `team_category`, `is_external`, `external_institution`, `standard`, `division`, `house_name`, `age_group`, `gender_category`, `coach_id`, `external_coach_name`, `captain_id`, `vice_captain_id`, `has_logo`, `description`, `is_active`
- `MemberOutputSerializer`: `id`, `school`, `academic_year_id`, `team_id`, `student`, `student_name`, `player_role`, `jersey_number`, `joining_date`, `membership_status`, `left_date`, `remarks`
- `TournamentOutputSerializer`: `id`, `school`, `academic_year_id`, `academic_year`, `sport_id`, `sport`, `tournament_name`, `tournament_code`, `tournament_level`, `tournament_type`, `participation_type`, `organizing_authority`, `is_external`, `start_date`, `end_date`, `venue`, `venue_ground_id`, `registration_deadline`, `points_for_win`, `points_for_draw`, `points_for_loss`, `tie_breakers`, `qualifiers_per_group`, `coordinator_id`, `rules`, `description`, `status`, `is_active`
- `TeamRegistrationOutputSerializer`: `id`, `school`, `tournament_id`, `team_id`, `team_name`, `is_external`, `registration_status`, `group_name`, `seed`, `roster_confirmed`, `remarks`
- `IndividualRegistrationOutputSerializer`: `id`, `school`, `tournament_id`, `student`, `student_name`, `event_name`, `registration_status`, `group_name`, `seed`, `remarks`
- `MatchOutputSerializer`: `id`, `school`, `academic_year_id`, `tournament_id`, `sport_id`, `match_number`, `round_name`, `round_number`, `group_name`, `event_name`, `team_a_id`, `team_a`, `team_b_id`, `team_b`, `ground_id`, `booking_id`, `match_date`, `start_time`, `end_time`, `referee`, `match_status`, `next_match_id`, `next_match_slot`, `remarks`
- `MatchResultOutputSerializer`: `id`, `school`, `match_id`, `team_a_score`, `team_b_score`, `detailed_score`, `result_type`, `winner_team_id`, `loser_team_id`, `result_status`, `result_date`, `remarks`, `verified_at`, `published_at`, `version`, `participants`
- `SportsRevisionOutputSerializer`: `id`, `version`, `previous_snapshot`, `changed_fields`, `reason`, `corrected_by`, `created_at`
- `AwardOutputSerializer`: `id`, `school`, `academic_year_id`, `tournament_id`, `match_id`, `award_category`, `event_name`, `team_id`, `student`, `position`, `award_level`, `medal_type`, `award_name`, `trophy_name`, `certificate_number`, `has_certificate`, `award_date`, `is_external_verified`, `external_reference`, `is_active`, `remarks`
- `SportsAchievementOutputSerializer`: `id`, `school`, `academic_year_id`, `student`, `sport_id`, `tournament_id`, `competition_level`, `achievement_name`, `position`, `medal_type`, `has_certificate`, `achievement_date`, `coach_id`, `organizing_authority`, `external_reference`, `remarks`, `is_active`

Example success reply:

```json
{"status": "success", "msg": "Results retrieved successfully.", "data": {"results": [{"id": 31}], "pagination": {"count": 1, "page": 1, "page_size": 50, "total_pages": 1}}}
```

Example validation reply:

```json
{"status": "error", "msg": "Validation failed.", "errors": {"student_id": ["The student is not studying in 2026-2027."]}}
```
