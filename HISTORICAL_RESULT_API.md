# Historical Result API (Batch 9)

Finalized academic results (exam, annual, supplementary), grading schemes, verification, publication, corrections with version history, year-wise and student-wise search, merit lists, alumni, the unified student history, marksheet PDFs, historical imports, reports, multi-year comparison, exports and the dashboard. All under `marksheet/history/`. The existing marksheet APIs are unchanged.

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

1. `history/grading/create/`: create a grading scheme (pass percentage and grade bands) and mark one as the default.
2. Teachers enter marks with the existing `marksheet/marksheet_update/`.
3. Calculate DRAFT results:
   - `history/result/preview/` shows the calculation without saving.
   - `history/result/finalize/` saves DRAFT results (admin, or the class teacher).
   - `history/result/finalize-annual/` builds the annual result from verified exam results.
4. Fix drafts: `history/result/subject-update/` (absent subjects, marks entered late).
5. `history/result/verify/`, then `history/result/publish/` (admin; by `result_ids`, or by year with optional exam and classroom filters).
6. Students read their own published results: `history/result/list/`, `history/result/retrieve/`, `history/student/complete-history/` and `history/marksheet/download/`.
7. Corrections:
   - `history/result/correct/` (reason required; CORRECTED, version + 1; the previous version is in `history/result/revisions/`).
   - In a CLOSED year only a SUPERADMIN can correct, and the reason is stored.
8. Old years: create the year (`marksheet/year_create/`, e.g. 2016-2017), then import with `history/import/*` (see HISTORICAL_DATA_IMPORT_GUIDE.md), then verify and publish.
9. Reports:
   - `history/report/academic-performance/`, `history/report/subject-performance/`.
   - `history/result/merit-list/`.
   - `history/report/comparison/` with `last` 5 or 10, or a custom year range.
   - `history/report/export/` (csv, xlsx or pdf).
   - `history/dashboard/`.

Example request (`history/result/list/`):

```json
{"school_id": 1, "academic_year_id": 5, "standard": "10", "division": "A", "search": "Rahul", "page": 1, "page_size": 20}
```

## Endpoints

### history

#### `POST /marksheet/history/grading/create/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `GradingCreateView`

```text
POST marksheet/history/grading/create/ {"name": "Board 2026", "passing_percentage": "35",
"rules": [{"min_percentage": 75, "grade": "A+"}, {"min_percentage": 60, "grade": "A"}], "is_default": true}
```

**Request** (`GradingSchemeSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `school_id` | Integer | no | min_value=1, nullable |
| `name` | Char | yes | max_length=100 |
| `passing_percentage` | Decimal | yes | min_value=0, max_value=100 |
| `rules` | List | no |  |
| `is_default` | Boolean | no | default False |

#### `POST /marksheet/history/grading/update/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `GradingUpdateView`

**Request** (`GradingSchemeUpdateSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |
| `name` | Char | no | max_length=100 |
| `passing_percentage` | Decimal | no | min_value=0, max_value=100 |
| `rules` | List | no |  |
| `is_default` | Boolean | no |  |
| `is_active` | Boolean | no |  |

#### `POST /marksheet/history/grading/list/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER (`TEACHER_READ`)
- **View:** `GradingListView`

#### `POST /marksheet/history/result/preview/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER* (`TEACHER_WRITE`)
- **View:** `FinalizePreviewView`

```text
POST marksheet/history/result/preview/ (same body as result/finalize/) -> calculated rows, nothing saved.
```

**Request** (`FinalizeSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `academic_year_id` | Integer | yes | min_value=1 |
| `examination_id` | Integer | yes | min_value=1 |
| `classroom_id` | Integer | no | min_value=1, nullable |
| `result_type` | Choice | no | default 'EXAM', choices: ['EXAM', 'SUPPLEMENTARY'] |
| `grading_scheme_id` | Integer | no | min_value=1, nullable |

#### `POST /marksheet/history/result/finalize/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER* (`TEACHER_WRITE`)
- **View:** `FinalizeView`

```text
POST marksheet/history/result/finalize/
    {"academic_year_id": 2, "examination_id": 7, "classroom_id": 8?, "result_type": "EXAM", "grading_scheme_id": 1?}
Calculates DRAFT results from the marks already entered (MarksEntry). Admin, or the class teacher for
their own class. Verified / published results are never recalculated.
```

**Request** (`FinalizeSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `academic_year_id` | Integer | yes | min_value=1 |
| `examination_id` | Integer | yes | min_value=1 |
| `classroom_id` | Integer | no | min_value=1, nullable |
| `result_type` | Choice | no | default 'EXAM', choices: ['EXAM', 'SUPPLEMENTARY'] |
| `grading_scheme_id` | Integer | no | min_value=1, nullable |

#### `POST /marksheet/history/result/finalize-annual/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `FinalizeAnnualView`

```text
POST marksheet/history/result/finalize-annual/ {"academic_year_id": 2, "exam_ids": [7, 9]}
```

**Request** (`FinalizeAnnualSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `academic_year_id` | Integer | yes | min_value=1 |
| `exam_ids` | List | yes | max_length=20, min_length=1 |
| `classroom_id` | Integer | no | min_value=1, nullable |
| `grading_scheme_id` | Integer | no | min_value=1, nullable |

#### `POST /marksheet/history/result/subject-update/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER* (`TEACHER_WRITE`)
- **View:** `SubjectUpdateView`

```text
POST marksheet/history/result/subject-update/ {"id": 41, "subjects": [{"subject_name": "Maths", "is_absent": true}]}
```

**Request** (`SubjectUpdateSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |
| `subjects` | list of SubjectChangeSerializer | yes |  |

#### `POST /marksheet/history/result/verify/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `VerifyView`

**Request** (`SelectionSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `result_ids` | List | no | max_length=5000 |
| `academic_year_id` | Integer | no | min_value=1, nullable |
| `examination_id` | Integer | no | min_value=1, nullable |
| `classroom_id` | Integer | no | min_value=1, nullable |
| `result_type` | Choice | no | choices: RESULT_TYPES |
| `import_job_id` | Integer | no | min_value=1, nullable |

#### `POST /marksheet/history/result/publish/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `PublishView`

**Request** (`SelectionSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `result_ids` | List | no | max_length=5000 |
| `academic_year_id` | Integer | no | min_value=1, nullable |
| `examination_id` | Integer | no | min_value=1, nullable |
| `classroom_id` | Integer | no | min_value=1, nullable |
| `result_type` | Choice | no | choices: RESULT_TYPES |
| `import_job_id` | Integer | no | min_value=1, nullable |

#### `POST /marksheet/history/result/withhold/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `WithholdView`

**Request** (`HistoryWithholdSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |
| `reason` | Char | yes | max_length=2000, min_length=5 |

#### `POST /marksheet/history/result/correct/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `CorrectView`

```text
POST marksheet/history/result/correct/
    {"id": 41, "reason": "Re-totalling approved on 2027-05-02", "subjects": [{"subject_name": "Maths", "obtained_marks": "68"}]}
Admin only; the previous version is kept (result/revisions/).
```

**Request** (`CorrectionSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |
| `reason` | Char | yes | max_length=2000, min_length=10 |
| `subjects` | list of SubjectChangeSerializer | no |  |
| `remarks` | Char | no |  |
| `roll_number_snapshot` | Char | no | max_length=20 |
| `student_name_snapshot` | Char | no | max_length=255 |

#### `POST /marksheet/history/result/revisions/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER (`TEACHER_READ`)
- **View:** `RevisionsView`

**Request** (`HistoryIdSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |

#### `POST /marksheet/history/result/list/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER, STUDENT (own) (`ACADEMIC_READ`)
- **View:** `ResultListView`

```text
POST marksheet/history/result/list/
    {"school_id": 1, "academic_year_id": 5, "standard": "10", "division": "A", "search": "Rahul", "page": 1, "page_size": 20}
Year-wise / standard-wise / division-wise / examination-wise result list. Students: own published only.
```

**Request** (`HistoryResultListSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `page` | Integer | no | min_value=1 |
| `page_size` | Integer | no | min_value=1, max_value=500 |
| `school_id` | Integer | no | min_value=1, nullable |
| `academic_year_id` | Integer | no | min_value=1, nullable |
| `standard` | Char | no | max_length=50 |
| `division` | Char | no | max_length=50 |
| `examination_id` | Integer | no | min_value=1, nullable |
| `classroom_id` | Integer | no | min_value=1, nullable |
| `student_id` | Integer | no | min_value=1, nullable |
| `result_type` | Choice | no | choices: RESULT_TYPES |
| `publication_status` | Choice | no | choices: DRAFT, VERIFIED, PUBLISHED, CORRECTED, WITHHELD |
| `result_status` | Choice | no | choices: RESULT_STATUSES |
| `search` | Char | no | max_length=100 |

#### `POST /marksheet/history/result/retrieve/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER, STUDENT (own) (`ACADEMIC_READ`)
- **View:** `ResultRetrieveView`

**Request** (`HistoryIdSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |

#### `POST /marksheet/history/result/subject-list/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER (`TEACHER_READ`)
- **View:** `SubjectListView`

```text
POST marksheet/history/result/subject-list/ {"academic_year_id": 5, "subject_name": "Science", "standard": "10"}
```

**Request** (`SubjectListSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `page` | Integer | no | min_value=1 |
| `page_size` | Integer | no | min_value=1, max_value=500 |
| `school_id` | Integer | no | min_value=1, nullable |
| `academic_year_id` | Integer | no | min_value=1, nullable |
| `standard` | Char | no | max_length=50 |
| `division` | Char | no | max_length=50 |
| `examination_id` | Integer | no | min_value=1, nullable |
| `classroom_id` | Integer | no | min_value=1, nullable |
| `student_id` | Integer | no | min_value=1, nullable |
| `result_type` | Choice | no | choices: RESULT_TYPES |
| `publication_status` | Choice | no | choices: DRAFT, VERIFIED, PUBLISHED, CORRECTED, WITHHELD |
| `result_status` | Choice | no | choices: RESULT_STATUSES |
| `search` | Char | no | max_length=100 |
| `subject_name` | Char | no | max_length=255 |

#### `POST /marksheet/history/result/student-history/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER, STUDENT (own) (`ACADEMIC_READ`)
- **View:** `StudentResultHistoryView`

```text
POST marksheet/history/result/student-history/ {"student_id": 12} -> every year, also after leaving.
```

**Request** (`StudentSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `student_id` | Integer | yes | min_value=1 |
| `academic_year_id` | Integer | no | min_value=1, nullable |

#### `POST /marksheet/history/result/merit-list/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER, STUDENT (own) (`ACADEMIC_READ`)
- **View:** `MeritListView`

```text
POST marksheet/history/result/merit-list/ {"academic_year_id": 5, "result_type": "ANNUAL", "standard": "10", "limit": 10}
```

**Request** (`MeritSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `page` | Integer | no | min_value=1 |
| `page_size` | Integer | no | min_value=1, max_value=500 |
| `school_id` | Integer | no | min_value=1, nullable |
| `standard` | Char | no | max_length=50 |
| `division` | Char | no | max_length=50 |
| `examination_id` | Integer | no | min_value=1, nullable |
| `classroom_id` | Integer | no | min_value=1, nullable |
| `student_id` | Integer | no | min_value=1, nullable |
| `result_type` | Choice | no | choices: RESULT_TYPES |
| `publication_status` | Choice | no | choices: DRAFT, VERIFIED, PUBLISHED, CORRECTED, WITHHELD |
| `result_status` | Choice | no | choices: RESULT_STATUSES |
| `search` | Char | no | max_length=100 |
| `academic_year_id` | Integer | yes | min_value=1 |
| `limit` | Integer | no | min_value=1, max_value=1000 |

#### `POST /marksheet/history/alumni/search/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `AlumniSearchView`

```text
POST marksheet/history/alumni/search/ {"name": "Patil", "gr_number": "", "academic_year_id": 3, "standard": "10"}
Former, transferred, left and completed students; no login account needed.
```

**Request** (`AlumniSearchSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `page` | Integer | no | min_value=1 |
| `page_size` | Integer | no | min_value=1, max_value=500 |
| `school_id` | Integer | no | min_value=1, nullable |
| `student_id` | Integer | no | min_value=1, nullable |
| `name` | Char | no | max_length=150 |
| `gr_number` | Char | no | max_length=50 |
| `admission_number` | Char | no | max_length=50 |
| `academic_year_id` | Integer | no | min_value=1, nullable |
| `standard` | Char | no | max_length=50 |
| `division` | Char | no | max_length=50 |
| `format` | Choice | no | choices: ['csv', 'xlsx', 'pdf'] |

#### `POST /marksheet/history/student/complete-history/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER, STUDENT (own) (`ACADEMIC_READ`)
- **View:** `StudentCompleteHistoryView`

```text
POST marksheet/history/student/complete-history/ {"student_id": 12, "academic_year_id": 5?}
Read-only: enrollment, academic results, competitive exams, sports, achievements, promotions.
```

**Request** (`StudentSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `student_id` | Integer | yes | min_value=1 |
| `academic_year_id` | Integer | no | min_value=1, nullable |

#### `POST /marksheet/history/marksheet/upload/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `DocumentUploadView`

```text
POST (multipart) marksheet/history/marksheet/upload/ academic_year_id, student_id, file=<pdf|jpg|png> (max 10 MB)
```

**Request** (`DocumentUploadSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `academic_year_id` | Integer | yes | min_value=1 |
| `student_id` | Integer | yes | min_value=1 |
| `final_result_id` | Integer | no | min_value=1, nullable |
| `remarks` | Char | no | max_length=2000 |

#### `POST /marksheet/history/marksheet/generate/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `DocumentGenerateView`

```text
POST marksheet/history/marksheet/generate/ {"id": <published result id>} -> PDF stored as a new version.
```

**Request** (`HistoryIdSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |

#### `POST /marksheet/history/marksheet/list/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER, STUDENT (own) (`ACADEMIC_READ`)
- **View:** `DocumentListView`

**Request** (`DocumentListSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `page` | Integer | no | min_value=1 |
| `page_size` | Integer | no | min_value=1, max_value=500 |
| `school_id` | Integer | no | min_value=1, nullable |
| `student_id` | Integer | no | min_value=1, nullable |
| `academic_year_id` | Integer | no | min_value=1, nullable |
| `current_only` | Boolean | no | default False |

#### `POST /marksheet/history/marksheet/download/`

- **Roles:** SUPERADMIN, ADMIN, TEACHER, STUDENT (own) (`ACADEMIC_READ`)
- **View:** `DocumentDownloadView`

**Request** (`HistoryIdSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |

#### `POST /marksheet/history/import/template/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `ImportTemplateView`

```text
POST marksheet/history/import/template/ {"import_type": "ACADEMIC_RESULTS", "format": "xlsx"}
```

**Request** (`ImportTemplateSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `import_type` | Choice | yes | choices: ACADEMIC_RESULTS, COMPETITIVE_RESULTS, SPORTS_WINNERS, ENROLLMENT_HISTORY |
| `format` | Choice | no | default 'csv', choices: ['csv', 'xlsx'] |

#### `POST /marksheet/history/import/upload/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `ImportUploadView`

```text
POST (multipart) marksheet/history/import/upload/
    import_type=ACADEMIC_RESULTS, academic_year_id=3 (optional), file=<.csv|.xlsx>
Validates everything and stores the preview; nothing is imported until import/confirm/.
```

**Request** (`ImportUploadSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `import_type` | Choice | yes | choices: ACADEMIC_RESULTS, COMPETITIVE_RESULTS, SPORTS_WINNERS, ENROLLMENT_HISTORY |
| `academic_year_id` | Integer | no | min_value=1, nullable |
| `school_id` | Integer | no | min_value=1, nullable |
| `allow_closed_year` | Boolean | no | default False |
| `override_reason` | Char | no | max_length=2000 |

#### `POST /marksheet/history/import/preview/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `ImportPreviewView`

**Request** (`HistoryIdSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |

#### `POST /marksheet/history/import/confirm/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `ImportConfirmView`

**Request** (`ImportConfirmSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |
| `grading_scheme_id` | Integer | no | min_value=1, nullable |

#### `POST /marksheet/history/import/status/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `ImportStatusView`

**Request** (`HistoryIdSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |

#### `POST /marksheet/history/import/list/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `ImportListView`

**Request** (`ImportListSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `page` | Integer | no | min_value=1 |
| `page_size` | Integer | no | min_value=1, max_value=500 |
| `school_id` | Integer | no | min_value=1, nullable |
| `import_type` | Choice | no | choices: ACADEMIC_RESULTS, COMPETITIVE_RESULTS, SPORTS_WINNERS, ENROLLMENT_HISTORY |
| `status` | Char | no | max_length=25 |

#### `POST /marksheet/history/import/error-report/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `ImportErrorReportView`

**Request** (`HistoryIdSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `id` | Integer | yes | min_value=1 |

#### `POST /marksheet/history/report/academic-performance/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `AcademicPerformanceView`

```text
POST marksheet/history/report/academic-performance/ {"academic_year_id": 5, "result_type": "ANNUAL", "format": "pdf"?}
```

**Request** (`ReportSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `academic_year_id` | Integer | yes | min_value=1 |
| `result_type` | Choice | no | choices: RESULT_TYPES |
| `examination_id` | Integer | no | min_value=1, nullable |
| `standard` | Char | no | max_length=50 |
| `division` | Char | no | max_length=50 |
| `format` | Choice | no | choices: ['csv', 'xlsx', 'pdf'] |

#### `POST /marksheet/history/report/subject-performance/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `SubjectPerformanceView`

**Request** (`ReportSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `academic_year_id` | Integer | yes | min_value=1 |
| `result_type` | Choice | no | choices: RESULT_TYPES |
| `examination_id` | Integer | no | min_value=1, nullable |
| `standard` | Char | no | max_length=50 |
| `division` | Char | no | max_length=50 |
| `format` | Choice | no | choices: ['csv', 'xlsx', 'pdf'] |

#### `POST /marksheet/history/report/comparison/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `ComparisonView`

```text
POST marksheet/history/report/comparison/
    {"last": 5}  or  {"last": 10}  or  {"from_academic_year_id": 1, "to_academic_year_id": 9}
Academic, competitive exam and sports figures per year; unavailable data = null + data_available false.
```

**Request** (`ComparisonSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `school_id` | Integer | no | min_value=1, nullable |
| `last` | Choice | no | choices: [5, 10] |
| `from_academic_year_id` | Integer | no | min_value=1, nullable |
| `to_academic_year_id` | Integer | no | min_value=1, nullable |
| `result_type` | Choice | no | choices: RESULT_TYPES |
| `format` | Choice | no | choices: ['csv', 'xlsx', 'pdf'] |

#### `POST /marksheet/history/report/export/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `ResultExportView`

```text
POST marksheet/history/report/export/ (result/list/ filters) + {"format": "csv|xlsx|pdf", "include_subjects": true}
```

**Request** (`ExportSerializer`):

| Field | Type | Required | Rules |
|---|---|---|---|
| `page` | Integer | no | min_value=1 |
| `page_size` | Integer | no | min_value=1, max_value=500 |
| `school_id` | Integer | no | min_value=1, nullable |
| `academic_year_id` | Integer | no | min_value=1, nullable |
| `standard` | Char | no | max_length=50 |
| `division` | Char | no | max_length=50 |
| `examination_id` | Integer | no | min_value=1, nullable |
| `classroom_id` | Integer | no | min_value=1, nullable |
| `student_id` | Integer | no | min_value=1, nullable |
| `result_type` | Choice | no | choices: RESULT_TYPES |
| `publication_status` | Choice | no | choices: DRAFT, VERIFIED, PUBLISHED, CORRECTED, WITHHELD |
| `result_status` | Choice | no | choices: RESULT_STATUSES |
| `search` | Char | no | max_length=100 |
| `format` | Choice | yes | choices: ['csv', 'xlsx', 'pdf'] |
| `include_subjects` | Boolean | no | default False |

#### `POST /marksheet/history/dashboard/`

- **Roles:** SUPERADMIN, ADMIN (`ADMINS`)
- **View:** `DashboardView`


## Response objects

`data` (or each item of `data.results`) uses these shapes:

- `GradingSchemeOutputSerializer`: `id`, `school`, `name`, `passing_percentage`, `rules`, `is_default`, `is_active`
- `ResultSubjectOutputSerializer`: `subject_name`, `subject_id`, `maximum_marks`, `obtained_marks`, `passing_marks`, `grade`, `result_status`, `is_absent`, `remarks`
- `HistoryResultOutputSerializer`: `id`, `school`, `academic_year_id`, `academic_year`, `student`, `student_enrollment_id`, `examination_id`, `examination`, `classroom_id`, `result_type`, `standard`, `division`, `roll_number`, `student_name`, `admission_number`, `total_marks`, `obtained_marks`, `percentage`, `grade`, `result_status`, `rank`, `publication_status`, `source`, `version`, `published_at`, `remarks`
- `ResultDetailSerializer`: `id`, `school`, `academic_year_id`, `academic_year`, `student`, `student_enrollment_id`, `examination_id`, `examination`, `classroom_id`, `result_type`, `standard`, `division`, `roll_number`, `student_name`, `admission_number`, `total_marks`, `obtained_marks`, `percentage`, `grade`, `result_status`, `rank`, `publication_status`, `source`, `version`, `published_at`, `remarks`, `subjects`
- `HistoryRevisionOutputSerializer`: `id`, `version`, `previous_snapshot`, `changed_fields`, `reason`, `corrected_by`, `created_at`
- `DocumentOutputSerializer`: `id`, `school`, `academic_year_id`, `student`, `final_result_id`, `document_type`, `original_filename`, `content_type`, `file_size`, `version`, `is_current`, `remarks`, `uploaded_by`, `created_at`
- `ImportJobOutputSerializer`: `id`, `school`, `academic_year_id`, `import_type`, `original_filename`, `total_rows`, `valid_rows`, `invalid_rows`, `imported_rows`, `skipped_rows`, `status`, `allow_closed_year`, `override_reason`, `result_summary`, `imported_by`, `created_at`, `completed_at`

Example success reply:

```json
{"status": "success", "msg": "Results retrieved successfully.", "data": {"results": [{"id": 31}], "pagination": {"count": 1, "page": 1, "page_size": 50, "total_pages": 1}}}
```

Example validation reply:

```json
{"status": "error", "msg": "Validation failed.", "errors": {"student_id": ["The student is not studying in 2026-2027."]}}
```
