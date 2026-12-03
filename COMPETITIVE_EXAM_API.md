# Competitive Examination API (Batch 9)

Competitive examinations: NMMS, scholarship, Olympiad, Navodaya, MTS, talent search, drawing, GK and any exam the school adds. Covers exam masters, year-wise exams, papers, eligibility, registrations, fees, hall tickets, marks, results, merit lists, publication, corrections, certificates, history and the dashboard.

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

1. `master/create/`: add the exam type, once per school (e.g. NMMS).
2. `exam/create/`: schedule it for an academic year (`eligible_standards`, dates, fee, `qualifying_marks`, `coordinator_id`).
3. `paper/create/`: add the papers (marks per paper, optional per-paper qualifying marks, negative marking).
4. `exam/status/`: change the status to `REGISTRATION_OPEN`.
5. Register students:
   - `registration/eligible-students/` lists the eligible students.
   - `registration/create/` registers one student; `registration/bulk-create/` takes `student_ids` or a `classroom_id`.
6. Approve the registrations:
   - `registration/fee/` records the payment (admin; a reference is required) or a waiver.
   - `registration/approve/` approves or rejects.
7. Hall tickets:
   - `exam/status/` changes the status to `REGISTRATION_CLOSED`, then `SCHEDULED`.
   - `hall-ticket/generate/` assigns hall ticket and seat numbers.
   - Students use `hall-ticket/download/` (PDF).
8. Marks: `marks/entry/` (admin or coordinator; a single entry or a list).
9. Results:
   - `result/preview/`, then `result/calculate/` creates DRAFT results with ranks.
   - `result/verify/` marks them VERIFIED.
   - `exam/status/` changes the exam to `COMPLETED`, then `result/publish/` publishes.
10. External results: `result/external/`, with the verified reference (taluka, district, state and national ranks).
11. Corrections: `result/correct/` (reason required; the old version goes to `result/revisions/`).
12. Certificates: `achievement/create/` and `achievement/certificate-upload/`.
13. History and reports: `student/history/`, `report/year/` and `dashboard/`.

**School rank tie-break rule:**
1. Higher total obtained marks.
2. Then higher marks paper by paper, in paper order (`sequence`).
3. Still equal: the same rank (1, 2, 2, 4).

Absent students get no rank. District, state and national ranks are never calculated from school data.

## Endpoints

### master

#### `POST /competitive_exam/master/create/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `MasterCreateView`

```text
POST competitive_exam/master/create/ {"exam_name": "NMMS", "exam_code": "NMMS", "exam_category": "SCHOLARSHIP"}
```

**Request** (`MasterCreateSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `school_id` | Integer | no | min_value=1, nullable |
| `exam_name` | Char | yes | max_length=200 |
| `exam_code` | Char | yes | max_length=50 |
| `exam_category` | Choice | no | default 'OTHER', choices: SCHOLARSHIP, OLYMPIAD, ENTRANCE, TALENT_SEARCH, ART, GENERAL_KNOWLEDGE, OTHER |
| `organizing_authority` | Char | no | max_length=255 |
| `description` | Char | no |  |
| `eligibility_details` | Char | no |  |

#### `POST /competitive_exam/master/retrieve/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER (`TEACHER_READ`)
- **View:** `MasterRetrieveView`

**Request** (`CexIdSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |

#### `POST /competitive_exam/master/list/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER (`TEACHER_READ`)
- **View:** `MasterListView`

```text
POST competitive_exam/master/list/ {"search": "olymp", "exam_category": "OLYMPIAD", "is_active": true}
```

**Request** (`MasterListSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `page` | Integer | no | min_value=1 |
| `page_size` | Integer | no | min_value=1, max_value=500 |
| `search` | Char | no | max_length=100 |
| `school_id` | Integer | no | min_value=1, nullable |
| `exam_category` | Choice | no | choices: SCHOLARSHIP, OLYMPIAD, ENTRANCE, TALENT_SEARCH, ART, GENERAL_KNOWLEDGE, OTHER |
| `is_active` | Boolean | no | default None, nullable |

#### `POST /competitive_exam/master/update/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `MasterUpdateView`

**Request** (`MasterUpdateSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |
| `exam_name` | Char | no | max_length=200 |
| `exam_code` | Char | no | max_length=50 |
| `exam_category` | Choice | no | choices: SCHOLARSHIP, OLYMPIAD, ENTRANCE, TALENT_SEARCH, ART, GENERAL_KNOWLEDGE, OTHER |
| `organizing_authority` | Char | no | max_length=255 |
| `description` | Char | no |  |
| `eligibility_details` | Char | no |  |

#### `POST /competitive_exam/master/status/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `MasterStatusView`

```text
POST competitive_exam/master/status/ {"id": 3, "is_active": false} -> activate / deactivate (never deleted).
```

**Request** (`ExamActiveSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |
| `is_active` | Boolean | yes |  |

### exam

#### `POST /competitive_exam/exam/create/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `ExamCreateView`

```text
POST competitive_exam/exam/create/
    {"academic_year_id": 2, "exam_master_id": 1, "exam_title": "NMMS 2026", "exam_level": "STATE",
     "exam_date": "2026-12-20", "registration_start_date": "2026-09-01", "registration_end_date": "2026-10-15",
     "eligible_standards": ["8"], "exam_fee": "100.00", "qualifying_marks": "40"}
```

**Request** (`ExamCreateSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `exam_title` | Char | yes | max_length=255 |
| `exam_level` | Choice | no | default 'SCHOOL', choices: SCHOOL, TALUKA, DISTRICT, DIVISION, STATE, NATIONAL, INTERNATIONAL |
| `exam_date` | Date | no | nullable |
| `registration_start_date` | Date | no | nullable |
| `registration_end_date` | Date | no | nullable |
| `result_date` | Date | no | nullable |
| `exam_center` | Char | no | max_length=255 |
| `is_external_center` | Boolean | no |  |
| `examination_mode` | Choice | no | default 'OFFLINE', choices: ONLINE, OFFLINE, HYBRID |
| `eligible_standards` | List | no |  |
| `total_marks` | Decimal | no | min_value=0, nullable |
| `qualifying_marks` | Decimal | no | min_value=0, nullable |
| `exam_fee` | Decimal | no | min_value=0 |
| `grading_rules` | List | no |  |
| `instructions` | Char | no |  |
| `coordinator_id` | Integer | no | min_value=1, nullable |
| `academic_year_id` | Integer | yes | min_value=1 |
| `exam_master_id` | Integer | yes | min_value=1 |

#### `POST /competitive_exam/exam/retrieve/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER (`TEACHER_READ`)
- **View:** `ExamRetrieveView`

**Request** (`CexIdSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |

#### `POST /competitive_exam/exam/list/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER (`TEACHER_READ`)
- **View:** `ExamListView`

```text
POST competitive_exam/exam/list/ {"academic_year_id": 2, "status": "REGISTRATION_OPEN", "search": "NMMS"}
```

**Request** (`ExamListSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `page` | Integer | no | min_value=1 |
| `page_size` | Integer | no | min_value=1, max_value=500 |
| `search` | Char | no | max_length=100 |
| `school_id` | Integer | no | min_value=1, nullable |
| `academic_year_id` | Integer | no | min_value=1, nullable |
| `exam_master_id` | Integer | no | min_value=1, nullable |
| `exam_level` | Choice | no | choices: SCHOOL, TALUKA, DISTRICT, DIVISION, STATE, NATIONAL, INTERNATIONAL |
| `status` | Choice | no | choices: DRAFT, REGISTRATION_OPEN, REGISTRATION_CLOSED, SCHEDULED, COMPLETED, RESULT_PUBLISHED, CANCELLED |

#### `POST /competitive_exam/exam/update/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `ExamUpdateView`

**Request** (`ExamUpdateSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `exam_date` | Date | no | nullable |
| `registration_start_date` | Date | no | nullable |
| `registration_end_date` | Date | no | nullable |
| `result_date` | Date | no | nullable |
| `exam_center` | Char | no | max_length=255 |
| `is_external_center` | Boolean | no |  |
| `eligible_standards` | List | no |  |
| `total_marks` | Decimal | no | min_value=0, nullable |
| `qualifying_marks` | Decimal | no | min_value=0, nullable |
| `exam_fee` | Decimal | no | min_value=0 |
| `grading_rules` | List | no |  |
| `instructions` | Char | no |  |
| `coordinator_id` | Integer | no | min_value=1, nullable |
| `id` | Integer | yes | min_value=1 |
| `exam_title` | Char | no | max_length=255 |
| `exam_level` | Choice | no | choices: SCHOOL, TALUKA, DISTRICT, DIVISION, STATE, NATIONAL, INTERNATIONAL |
| `examination_mode` | Choice | no | choices: ONLINE, OFFLINE, HYBRID |
| `is_active` | Boolean | no |  |

#### `POST /competitive_exam/exam/status/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `ExamStatusView`

```text
POST competitive_exam/exam/status/ {"id": 5, "status": "REGISTRATION_OPEN"} (allowed transitions only).
```

**Request** (`ExamStatusSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |
| `status` | Choice | yes | choices: DRAFT, REGISTRATION_OPEN, REGISTRATION_CLOSED, SCHEDULED, COMPLETED, RESULT_PUBLISHED, CANCELLED |

### paper

#### `POST /competitive_exam/paper/create/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `PaperCreateView`

**Request** (`PaperCreateSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `paper_name` | Char | yes | max_length=200 |
| `subject_name` | Char | no | max_length=200 |
| `paper_date` | Date | no | nullable |
| `start_time` | Time | no | nullable |
| `end_time` | Time | no | nullable |
| `total_marks` | Decimal | yes |  |
| `qualifying_marks` | Decimal | no | min_value=0, nullable |
| `negative_marking` | Decimal | no | min_value=0 |
| `instructions` | Char | no |  |
| `sequence` | Integer | no | min_value=1, max_value=100 |
| `competitive_exam_id` | Integer | yes | min_value=1 |

#### `POST /competitive_exam/paper/retrieve/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER (`TEACHER_READ`)
- **View:** `PaperRetrieveView`

**Request** (`CexIdSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |

#### `POST /competitive_exam/paper/list/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER (`TEACHER_READ`)
- **View:** `PaperListView`

**Request** (`ExamIdSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `competitive_exam_id` | Integer | yes | min_value=1 |

#### `POST /competitive_exam/paper/update/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `PaperUpdateView`

**Request** (`PaperUpdateSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `subject_name` | Char | no | max_length=200 |
| `paper_date` | Date | no | nullable |
| `start_time` | Time | no | nullable |
| `end_time` | Time | no | nullable |
| `qualifying_marks` | Decimal | no | min_value=0, nullable |
| `negative_marking` | Decimal | no | min_value=0 |
| `instructions` | Char | no |  |
| `sequence` | Integer | no | min_value=1, max_value=100 |
| `id` | Integer | yes | min_value=1 |
| `paper_name` | Char | no | max_length=200 |
| `total_marks` | Decimal | no |  |
| `is_active` | Boolean | no |  |

### registration

#### `POST /competitive_exam/registration/eligible-students/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER* (`TEACHER_WRITE`)
- **View:** `EligibleStudentsView`

```text
POST competitive_exam/registration/eligible-students/ {"competitive_exam_id": 5, "classroom_id": 8?}
```

**Request** (`EligibleSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `competitive_exam_id` | Integer | yes | min_value=1 |
| `classroom_id` | Integer | no | min_value=1, nullable |
| `standard` | Char | no |  |
| `division` | Char | no |  |
| `search` | Char | no | max_length=100 |
| `page` | Integer | no | min_value=1 |
| `page_size` | Integer | no | min_value=1, max_value=500 |

#### `POST /competitive_exam/registration/create/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER* (`TEACHER_WRITE`)
- **View:** `RegistrationCreateView`

```text
POST competitive_exam/registration/create/ {"competitive_exam_id": 5, "student_id": 12}
```

**Request** (`RegistrationCreateSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `competitive_exam_id` | Integer | yes | min_value=1 |
| `student_id` | Integer | yes | min_value=1 |
| `roll_number` | Char | no | max_length=30 |
| `registration_date` | Date | no | nullable |
| `remarks` | Char | no | max_length=2000 |

#### `POST /competitive_exam/registration/bulk-create/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER* (`TEACHER_WRITE`)
- **View:** `RegistrationBulkView`

```text
POST competitive_exam/registration/bulk-create/
    {"competitive_exam_id": 5, "student_ids": [12, 13]}  or  {"competitive_exam_id": 5, "classroom_id": 8}
All or nothing; already registered students are reported, not duplicated.
```

**Request** (`RegistrationBulkSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `competitive_exam_id` | Integer | yes | min_value=1 |
| `student_ids` | List | no | max_length=500 |
| `classroom_id` | Integer | no | min_value=1, nullable |
| `remarks` | Char | no | max_length=2000 |

#### `POST /competitive_exam/registration/list/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER, STUDENT (own) (`ACADEMIC_READ`)
- **View:** `RegistrationListView`

**Request** (`RegistrationListSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `page` | Integer | no | min_value=1 |
| `page_size` | Integer | no | min_value=1, max_value=500 |
| `search` | Char | no | max_length=100 |
| `school_id` | Integer | no | min_value=1, nullable |
| `competitive_exam_id` | Integer | no | min_value=1, nullable |
| `academic_year_id` | Integer | no | min_value=1, nullable |
| `student_id` | Integer | no | min_value=1, nullable |
| `registration_status` | Choice | no | choices: PENDING, REGISTERED, APPROVED, REJECTED, CANCELLED, APPEARED, ABSENT |
| `payment_status` | Choice | no | choices: NOT_REQUIRED, PENDING, PAID, WAIVED |
| `standard` | Char | no |  |
| `division` | Char | no |  |

#### `POST /competitive_exam/registration/retrieve/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER, STUDENT (own) (`ACADEMIC_READ`)
- **View:** `RegistrationRetrieveView`

**Request** (`CexIdSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |

#### `POST /competitive_exam/registration/approve/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `RegistrationApproveView`

```text
POST competitive_exam/registration/approve/ {"id": 9, "approve": true | false, "remarks": "..."}
```

**Request** (`RegistrationDecisionSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |
| `approve` | Boolean | yes |  |
| `remarks` | Char | no | max_length=2000 |

#### `POST /competitive_exam/registration/cancel/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `RegistrationCancelView`

**Request** (`RegistrationCancelSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |
| `remarks` | Char | yes | max_length=2000 |

#### `POST /competitive_exam/registration/fee/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `RegistrationFeeView`

```text
POST competitive_exam/registration/fee/
    {"id": 9, "payment_status": "PAID", "amount": "100.00", "payment_reference": "RCPT-2026-117",
     "payment_date": "2026-09-05"}   or   {"id": 9, "payment_status": "WAIVED", "remarks": "RTE student"}
Admin only: a fee is never marked paid without a recorded reference.
```

**Request** (`FeeSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |
| `payment_status` | Choice | yes | choices: ['PAID', 'WAIVED', 'PENDING', 'NOT_REQUIRED'] |
| `amount` | Decimal | no | min_value=0, nullable |
| `payment_reference` | Char | no | max_length=100 |
| `payment_date` | Date | no | nullable |
| `remarks` | Char | no | max_length=2000 |

#### `POST /competitive_exam/registration/attendance/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER* (`TEACHER_WRITE`)
- **View:** `RegistrationAttendanceView`

**Request** (`AttendanceSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |
| `registration_status` | Choice | yes | choices: ['APPEARED', 'ABSENT'] |

### hall-ticket

#### `POST /competitive_exam/hall-ticket/generate/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `HallTicketGenerateView`

```text
POST competitive_exam/hall-ticket/generate/ {"competitive_exam_id": 5, "registration_ids": [9, 10]?}
```

**Request** (`HallTicketGenerateSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `competitive_exam_id` | Integer | yes | min_value=1 |
| `registration_ids` | List | no |  |

#### `POST /competitive_exam/hall-ticket/retrieve/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER, STUDENT (own) (`ACADEMIC_READ`)
- **View:** `HallTicketRetrieveView`

**Request** (`CexIdSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |

#### `POST /competitive_exam/hall-ticket/download/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER, STUDENT (own) (`ACADEMIC_READ`)
- **View:** `HallTicketDownloadView`

```text
POST competitive_exam/hall-ticket/download/ {"id": 9} -> PDF (the uploaded external file if there is one).
```

**Request** (`CexIdSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |

#### `POST /competitive_exam/hall-ticket/upload/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `HallTicketUploadView`

```text
POST (multipart) competitive_exam/hall-ticket/upload/ id=9, file=<pdf|jpg|png> (external hall ticket).
```

**Request** (`CexIdSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |

### marks

#### `POST /competitive_exam/marks/entry/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER* (`TEACHER_WRITE`)
- **View:** `MarksEntryView`

```text
POST competitive_exam/marks/entry/  (also marks/bulk-entry/)
    {"competitive_exam_id": 5, "entries": [{"registration_id": 9, "paper_id": 2, "marks_obtained": "78.5"},
                                           {"registration_id": 10, "paper_id": 2, "is_absent": true}]}
Admin or the exam coordinator. All or nothing.
```

**Request** (`MarksSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `competitive_exam_id` | Integer | yes | min_value=1 |
| `entries` | list of MarkEntrySerializer | yes |  |

#### `POST /competitive_exam/marks/bulk-entry/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER* (`TEACHER_WRITE`)
- **View:** `MarksEntryView`

```text
POST competitive_exam/marks/entry/  (also marks/bulk-entry/)
    {"competitive_exam_id": 5, "entries": [{"registration_id": 9, "paper_id": 2, "marks_obtained": "78.5"},
                                           {"registration_id": 10, "paper_id": 2, "is_absent": true}]}
Admin or the exam coordinator. All or nothing.
```

**Request** (`MarksSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `competitive_exam_id` | Integer | yes | min_value=1 |
| `entries` | list of MarkEntrySerializer | yes |  |

#### `POST /competitive_exam/marks/list/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER* (`TEACHER_WRITE`)
- **View:** `MarksListView`

**Request** (`MarksListSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `competitive_exam_id` | Integer | yes | min_value=1 |
| `paper_id` | Integer | no | min_value=1, nullable |

### result

#### `POST /competitive_exam/result/preview/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER* (`TEACHER_WRITE`)
- **View:** `ResultPreviewView`

```text
POST competitive_exam/result/preview/ {"competitive_exam_id": 5} -> calculated results, nothing saved.
```

**Request** (`ExamIdSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `competitive_exam_id` | Integer | yes | min_value=1 |

#### `POST /competitive_exam/result/calculate/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER* (`TEACHER_WRITE`)
- **View:** `ResultCalculateView`

```text
POST competitive_exam/result/calculate/ -> saves DRAFT results (verified / published ones are kept).
```

**Request** (`ExamIdSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `competitive_exam_id` | Integer | yes | min_value=1 |

#### `POST /competitive_exam/result/verify/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `ResultVerifyView`

**Request** (`ExamIdSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `competitive_exam_id` | Integer | yes | min_value=1 |

#### `POST /competitive_exam/result/publish/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `ResultPublishView`

**Request** (`ExamIdSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `competitive_exam_id` | Integer | yes | min_value=1 |

#### `POST /competitive_exam/result/correct/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `ResultCorrectView`

```text
POST competitive_exam/result/correct/
    {"id": 31, "reason": "Re-evaluation letter 12/2026", "paper_marks": [{"paper_id": 2, "marks_obtained": "81"}]}
Admin only; the previous version is kept in result/revisions/.
```

**Request** (`ResultCorrectionSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |
| `reason` | Char | yes | max_length=2000, min_length=10 |
| `paper_marks` | list of CorrectionPaperMarkSerializer | no |  |
| `qualification_status` | Choice | no | choices: QUALIFIED, NOT_QUALIFIED, ABSENT, PENDING |
| `merit_status` | Char | no | max_length=50 |
| `grade` | Char | no | max_length=10 |
| `remarks` | Char | no |  |
| `taluka_rank` | Integer | no | min_value=1, nullable |
| `district_rank` | Integer | no | min_value=1, nullable |
| `division_rank` | Integer | no | min_value=1, nullable |
| `state_rank` | Integer | no | min_value=1, nullable |
| `national_rank` | Integer | no | min_value=1, nullable |
| `external_result_reference` | Char | no | max_length=255 |

#### `POST /competitive_exam/result/withhold/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `ResultWithholdView`

**Request** (`ExamWithholdSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |
| `reason` | Char | yes | max_length=2000, min_length=5 |

#### `POST /competitive_exam/result/external/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `ResultExternalView`

```text
POST competitive_exam/result/external/
    {"registration_id": 9, "external_result_reference": "MSCE merit list 2027 p.14", "district_rank": 12,
     "qualification_status": "QUALIFIED"}
The only way to record taluka / district / state / national ranks.
```

**Request** (`ExternalResultSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `registration_id` | Integer | yes | min_value=1 |
| `external_result_reference` | Char | yes | max_length=255 |
| `external_rank_source` | Char | no | max_length=255 |
| `obtained_marks` | Decimal | no | nullable |
| `total_marks` | Decimal | no | nullable |
| `qualification_status` | Choice | no | choices: QUALIFIED, NOT_QUALIFIED, ABSENT, PENDING |
| `merit_status` | Char | no | max_length=50 |
| `grade` | Char | no | max_length=10 |
| `remarks` | Char | no |  |
| `taluka_rank` | Integer | no | min_value=1, nullable |
| `district_rank` | Integer | no | min_value=1, nullable |
| `division_rank` | Integer | no | min_value=1, nullable |
| `state_rank` | Integer | no | min_value=1, nullable |
| `national_rank` | Integer | no | min_value=1, nullable |

#### `POST /competitive_exam/result/document-upload/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `ResultDocumentUploadView`

```text
POST (multipart) competitive_exam/result/document-upload/ id=31, file=<pdf|jpg|png>.
```

**Request** (`CexIdSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |

#### `POST /competitive_exam/result/document-download/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER, STUDENT (own) (`ACADEMIC_READ`)
- **View:** `ResultDocumentDownloadView`

**Request** (`CexIdSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |

#### `POST /competitive_exam/result/list/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER, STUDENT (own) (`ACADEMIC_READ`)
- **View:** `ResultListView`

**Request** (`ExamResultListSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `page` | Integer | no | min_value=1 |
| `page_size` | Integer | no | min_value=1, max_value=500 |
| `search` | Char | no | max_length=100 |
| `school_id` | Integer | no | min_value=1, nullable |
| `competitive_exam_id` | Integer | no | min_value=1, nullable |
| `academic_year_id` | Integer | no | min_value=1, nullable |
| `student_id` | Integer | no | min_value=1, nullable |
| `result_status` | Choice | no | choices: DRAFT, VERIFIED, PUBLISHED, CORRECTED, WITHHELD |
| `qualification_status` | Choice | no | choices: QUALIFIED, NOT_QUALIFIED, ABSENT, PENDING |

#### `POST /competitive_exam/result/retrieve/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER, STUDENT (own) (`ACADEMIC_READ`)
- **View:** `ResultRetrieveView`

**Request** (`CexIdSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |

#### `POST /competitive_exam/result/revisions/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `ResultRevisionsView`

**Request** (`CexIdSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |

### merit-list

#### `POST /competitive_exam/merit-list/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER, STUDENT (own) (`ACADEMIC_READ`)
- **View:** `MeritListView`

```text
POST competitive_exam/merit-list/ {"competitive_exam_id": 5, "include_unpublished": false}
```

**Request** (`ExamIdSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `competitive_exam_id` | Integer | yes | min_value=1 |

### achievement

#### `POST /competitive_exam/achievement/create/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `AchievementCreateView`

```text
POST (JSON or multipart with certificate_file) competitive_exam/achievement/create/
```

**Request** (`ExamAchievementCreateSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `achievement_type` | Choice | yes | choices: PARTICIPATION, QUALIFICATION, MERIT, SCHOLARSHIP, AWARD |
| `award_name` | Char | yes | max_length=255 |
| `award_level` | Choice | no | default 'SCHOOL', choices: SCHOOL, TALUKA, DISTRICT, DIVISION, STATE, NATIONAL, INTERNATIONAL |
| `rank` | Integer | no | min_value=1, nullable |
| `scholarship_amount` | Decimal | no | min_value=0, nullable |
| `certificate_number` | Char | no | max_length=100 |
| `achievement_date` | Date | yes |  |
| `remarks` | Char | no |  |
| `competitive_exam_id` | Integer | no | min_value=1, nullable |
| `academic_year_id` | Integer | yes | min_value=1 |
| `student_id` | Integer | yes | min_value=1 |

#### `POST /competitive_exam/achievement/update/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `AchievementUpdateView`

**Request** (`ExamAchievementUpdateSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `rank` | Integer | no | min_value=1, nullable |
| `scholarship_amount` | Decimal | no | min_value=0, nullable |
| `certificate_number` | Char | no | max_length=100 |
| `remarks` | Char | no |  |
| `competitive_exam_id` | Integer | no | min_value=1, nullable |
| `id` | Integer | yes | min_value=1 |
| `achievement_type` | Choice | no | choices: PARTICIPATION, QUALIFICATION, MERIT, SCHOLARSHIP, AWARD |
| `award_name` | Char | no | max_length=255 |
| `award_level` | Choice | no | choices: SCHOOL, TALUKA, DISTRICT, DIVISION, STATE, NATIONAL, INTERNATIONAL |
| `achievement_date` | Date | no |  |
| `is_active` | Boolean | no |  |

#### `POST /competitive_exam/achievement/list/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER, STUDENT (own) (`ACADEMIC_READ`)
- **View:** `AchievementListView`

**Request** (`ExamAchievementListSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `page` | Integer | no | min_value=1 |
| `page_size` | Integer | no | min_value=1, max_value=500 |
| `search` | Char | no | max_length=100 |
| `school_id` | Integer | no | min_value=1, nullable |
| `academic_year_id` | Integer | no | min_value=1, nullable |
| `student_id` | Integer | no | min_value=1, nullable |
| `competitive_exam_id` | Integer | no | min_value=1, nullable |
| `achievement_type` | Choice | no | choices: PARTICIPATION, QUALIFICATION, MERIT, SCHOLARSHIP, AWARD |

#### `POST /competitive_exam/achievement/certificate-upload/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `CertificateUploadView`

```text
POST (multipart) competitive_exam/achievement/certificate-upload/ id=4, certificate_file=<pdf|jpg|png>
```

**Request** (`CexIdSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |

#### `POST /competitive_exam/achievement/certificate-download/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER, STUDENT (own) (`ACADEMIC_READ`)
- **View:** `CertificateDownloadView`

**Request** (`CexIdSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |

### student

#### `POST /competitive_exam/student/history/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER, STUDENT (own) (`ACADEMIC_READ`)
- **View:** `StudentExamHistoryView`

```text
POST competitive_exam/student/history/ {"student_id": 12, "academic_year_id": 2?}
```

**Request** (`ExamStudentHistorySerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `student_id` | Integer | yes | min_value=1 |
| `academic_year_id` | Integer | no | min_value=1, nullable |

### report

#### `POST /competitive_exam/report/year/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER (`TEACHER_READ`)
- **View:** `YearReportView`

```text
POST competitive_exam/report/year/ {"academic_year_id": 2, "format": "xlsx"?} (JSON, csv, xlsx or pdf).
```

**Request** (`ExamYearSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `academic_year_id` | Integer | no | min_value=1, nullable |
| `school_id` | Integer | no | min_value=1, nullable |

### dashboard

#### `POST /competitive_exam/dashboard/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER (`TEACHER_READ`)
- **View:** `DashboardView`

**Request** (`ExamYearSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `academic_year_id` | Integer | no | min_value=1, nullable |
| `school_id` | Integer | no | min_value=1, nullable |


## Response objects

`data` (or each item of `data.results`) uses these shapes:

- `MasterOutputSerializer`: `id`, `school`, `exam_name`, `exam_code`, `exam_category`, `organizing_authority`, `description`, `eligibility_details`, `is_active`, `created_at`, `updated_at`
- `ExamOutputSerializer`: `id`, `school`, `academic_year_id`, `academic_year`, `exam_master_id`, `exam_name`, `exam_code`, `exam_title`, `exam_level`, `exam_date`, `registration_start_date`, `registration_end_date`, `result_date`, `exam_center`, `is_external_center`, `examination_mode`, `eligible_standards`, `total_marks`, `qualifying_marks`, `exam_fee`, `grading_rules`, `instructions`, `status`, `coordinator_id`, `is_active`, `created_at`, `updated_at`
- `PaperOutputSerializer`: `id`, `school`, `competitive_exam_id`, `paper_name`, `subject_name`, `paper_date`, `start_time`, `end_time`, `total_marks`, `qualifying_marks`, `negative_marking`, `instructions`, `sequence`, `is_active`
- `RegistrationOutputSerializer`: `id`, `school`, `academic_year_id`, `competitive_exam_id`, `student`, `student_name`, `student_enrollment_id`, `registration_number`, `registration_date`, `roll_number`, `seat_number`, `standard`, `division`, `fee_amount`, `payment_status`, `payment_reference`, `payment_date`, `registration_status`, `hall_ticket_number`, `hall_ticket_generated_at`, `has_external_hall_ticket`, `remarks`, `created_at`
- `ExamResultOutputSerializer`: `id`, `school`, `academic_year_id`, `competitive_exam_id`, `registration_id`, `student`, `student_name`, `standard`, `division`, `total_marks`, `obtained_marks`, `percentage`, `grade`, `school_rank`, `taluka_rank`, `district_rank`, `division_rank`, `state_rank`, `national_rank`, `external_rank_source`, `external_result_reference`, `qualification_status`, `merit_status`, `result_status`, `source`, `published_at`, `has_result_document`, `remarks`, `version`
- `ExamRevisionOutputSerializer`: `id`, `version`, `previous_snapshot`, `changed_fields`, `reason`, `corrected_by`, `created_at`
- `ExamAchievementOutputSerializer`: `id`, `school`, `academic_year_id`, `student`, `competitive_exam_id`, `result_id`, `achievement_type`, `award_name`, `award_level`, `rank`, `scholarship_amount`, `certificate_number`, `has_certificate`, `achievement_date`, `remarks`, `is_active`

Example success reply:

```json
{"status": "success", "msg": "Results retrieved successfully.", "data": {"results": [{"id": 31}], "pagination": {"count": 1, "page": 1, "page_size": 50, "total_pages": 1}}}
```

Example validation reply:

```json
{"status": "error", "msg": "Validation failed.", "errors": {"student_id": ["The student is not studying in 2026-2027."]}}
```
