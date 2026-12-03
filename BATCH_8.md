# Batch 8: academic years, yearly enrollment, promotion and history

> **Test status, read first:** this batch was written in an environment where Django could not be installed (no network for `pip`). The following have **NOT been executed**:
> - `manage.py check`
> - `makemigrations --check --dry-run`
> - `migrate --plan`
> - the test suite
>
> Only static checks ran (section 13). Run the commands in section 13 on a development machine **before** merging. The migrations were written by hand to match the models, so `makemigrations --check` is the first thing to confirm.

## 1. What was reused (review summary)

| Spec item | Existing piece reused | Batch 8 change |
|---|---|---|
| Academic year | `marksheet.AcademicYear` (ids kept) | Added dates, lifecycle status, description, audit fields, unique (school, year_range), status-change log |
| Current year | `is_current`, `year_set_current/`, `year_current/` (batch 4) | Row lock on the school; only an OPEN year can be current |
| Yearly enrollment | `student_profile.StudentEnrollment` (batch 4 class history, one row per student and year) | Extended in place, **no new enrollment table**: year FK, enrollment date, previous enrollment, new statuses, created_by / updated_by, is_active, flag |
| Classroom per year | `school_classroom.Classroom.academic_year` (text) | Added `academic_year_ref` FK (text kept) and unique (school, year, standard, division) |
| Promotion | `student_prof/promote/` (batch 4) | Kept working, and now also writes the new history. New workflow APIs added |
| Year text format | `school_attendance/academic_year.py` (batch 6 normalization) | Used for matching `2025-26` and `2025-2026` |

## 2. Models

### `marksheet.AcademicYear` (extended)
- **New fields:** `start_date`, `end_date`, `status` (DRAFT / OPEN / CLOSED / ARCHIVED, default OPEN), `description`, `created_by`, `updated_by`, `closed_by`, `closed_at`.
- **Lifecycle:**
  - DRAFT → OPEN → CLOSED → ARCHIVED.
  - CLOSED → OPEN only through `year_reopen/` (super admin, with a reason).
- **Constraint:** unique (`school`, `year_range`). This is a plain unique constraint (MySQL has no conditional unique), so it also counts soft-deleted rows.
- **Existing rows:** they become OPEN and keep their ids. Their dates stay empty; no dates are invented.

### `marksheet.AcademicYearStatusChange` (new)
One row per create, open, close, archive, reopen or set-current. It records:
- who made the change (`changed_by`) and when;
- `from_status` and `to_status`;
- the reason;
- at closing time, the summary counts.

### `school_classroom.Classroom`
- **New field:** `academic_year_ref`, a nullable FK with PROTECT. A `pre_save` hook keeps it in step with the `academic_year` text, which is still the field the older APIs send.
- **Constraint:** unique (`school`, `academic_year`, `standard`, `division`). The same standard and division is still allowed in another year.

### `student_profile.StudentEnrollment` (extended, reused as the yearly enrollment)
- **New fields:** `academic_year_ref`, `enrollment_date`, `previous_enrollment`, `created_by`, `updated_by`, `is_active`, `flag`.
- **Statuses:**
  - New: `ENROLLED`, `PROMOTED`, `REPEATED`, `TRANSFERRED`, `LEFT`, `COMPLETED`.
  - The batch 4 values `STUDYING` (= ENROLLED) and `DETAINED` (= REPEATED) stay valid, because the existing promote API and the apps use them.
  - The new APIs return both `status` (stored value) and `enrollment_status` (normalized).
  - The status column grew from 10 to 12 characters (for `TRANSFERRED`).
- **Uniqueness:**
  - One row per student and year: the existing unique (`student`, `academic_year`).
  - The roll number is unique per classroom and year, checked in the service (`'7'` and `'007'` count as the same). The database cannot enforce it because blank roll numbers are allowed.

### `student_profile.StudentPromotionHistory` (new, table `student_promotion_history`)
- **Fields:**
  - `school`, `student`;
  - source and target enrollment, from and to academic year, from and to classroom;
  - `promotion_type` (PROMOTE / REPEAT / TRANSFER / COMPLETE / LEAVE);
  - `decision_basis` (RESULTS_VERIFIED / AUTHORIZED_DECISION);
  - `promotion_date`, `remarks`, `promoted_by`, `created_at`.
- **Unique (`student`, `from_academic_year`):** one year-end decision per student and year. This gives idempotency, and two concurrent requests cannot both write.
- Rows are never updated or deleted, and the relations use PROTECT.

## 3. Migrations (hand-written, MySQL compatible)

The migrations run in this order:

| Migration | What it does | SQL impact |
|---|---|---|
| `marksheet/0005_batch8_academic_year_lifecycle` | Adds the AcademicYear columns and indexes. ExamMaster.year changes from CASCADE to PROTECT. Creates the status-change table | ADD COLUMN / CREATE TABLE / CREATE INDEX. The PROTECT change has no SQL |
| `marksheet/0006_batch8_academic_year_unique` | **Checks the data first.** If duplicates (school + year_range) exist, it stops with their ids and changes nothing. Otherwise it adds the unique constraint | Adds a UNIQUE index |
| `school_classroom/0004_classroom_academic_year_ref` | Adds the nullable FK. Links a classroom only when **exactly one** year of its school matches its text | ADD COLUMN plus UPDATEs |
| `school_classroom/0005_classroom_unique_per_year` | Checks for duplicate classrooms first (stops if any), then adds the unique constraint | Adds a UNIQUE index |
| `student_profile/0005_batch8_enrollment_and_promotion` | Widens the status column, adds the enrollment columns and indexes, creates `student_promotion_history` | ALTER / ADD COLUMN / CREATE TABLE |
| `student_profile/0006_batch8_link_enrollment_years` | Links enrollments only when exactly one year matches (in batches of 500) | UPDATEs |
| `feeStucture/0004_protect_academic_year` | Fee `year` / `Year` change from CASCADE to PROTECT | No SQL |

The migrations follow these rules:
- No table is dropped or recreated.
- No primary key changes.
- No row is deleted.
- No year, date or result is invented.
- Rows that do not match exactly one year stay unlinked. They are listed by the report command below.

**Before migrating (production): back up first.**
```bash
mysqldump --single-transaction --routines school_db > backup_before_batch8.sql
python manage.py academic_year_report          # duplicates / unlinked rows (read only)
python manage.py migrate --plan                # review
python manage.py migrate                       # only with explicit authorization
python manage.py academic_year_report --link   # optional: link rows created meanwhile
```

**If a pre-check stops the migration:**
1. Fix the listed rows by hand (for example, rename the unused duplicate's year or division).
2. Run `migrate` again.

The earlier batch 8 steps are already applied and safe. The check never merges or deletes anything.

**Rollback:**
- `python manage.py migrate marksheet 0004 && migrate school_classroom 0003 && migrate student_profile 0004 && migrate feeStucture 0003` removes the new columns and tables.
- This loses the batch 8 data (dates, statuses, promotion history), so restore it from the backup if needed.
- The data steps are no-ops on the way back, and nothing in the older data is changed by the rollback.

## 4. APIs (all `POST`, also under `/api/v1/`)

Success replies use `{"status": "success", "msg": ..., "data": {...}}`. Validation errors use `{"status": "error", "msg": "Validation failed.", "errors": {"field": ["..."]}}`.

Status codes:
- **200 / 201:** success.
- **400:** validation failed.
- **401:** no token.
- **403:** role, or another school.
- **404:** not found.
- **409:** conflict: a duplicate, an already-decided student, or a closed year.

### Academic year: `marksheet/`
| Endpoint | Roles | Body |
|---|---|---|
| `year_create/` | Admin, super admin | `school_id` (super admin), `year_range`, `start_date`, `end_date`, `description`, `status` (DRAFT/OPEN), `is_current` |
| `year_retrieve/` (unchanged) | All school roles | `id` |
| `year_retrieveAll/` | All school roles | New optional filters: `school_id`, `status`, `include_inactive`. Still returns a list |
| `year_update/` | Admin | `id`, `description`, `start_date`, `end_date`, `year_range` (only while unused), `is_active`, `is_current: true` |
| `year_delete/` (soft) | Admin | `id`. Refused for the current year or a closed year |
| `year_current/` | Everyone | `school` / `school_id` (super admin) |
| `year_set_current/` | Admin | `id`. OPEN years only |
| `year_open/` | Admin | `id` (DRAFT → OPEN) |
| `year_close/` | Admin | `id`, `confirm: true`, `acknowledge_pending_exam_records`, `reason` |
| `year_archive/` | Admin | `id` (CLOSED → ARCHIVED) |
| `year_reopen/` | **Super admin** | `id`, `reason` (at least 10 characters) |
| `year_summary/` | Admin, teacher, staff | `id`. Returns counts plus the status history |

### Year-wise classrooms: `school_class/` (the older classroom APIs are unchanged)
| Endpoint | Roles | Body |
|---|---|---|
| `year/create/` | Admin | `academic_year_id`, `standard`, `division`, `total_students`, `class_teacher_id` |
| `year/list/` | Admin, teacher (assigned only), staff | `academic_year_id`, `standard`, `division`, `page`, `page_size` |
| `year/standards/` | Same | `academic_year_id` |
| `year/divisions/` | Same | `academic_year_id`, `standard` |
| `year/copy_previous/` | Admin | `source_academic_year_id`, `target_academic_year_id`, `copy_class_teacher`, `standards` |
| `year/student_count/` | Admin, teacher (assigned only), staff | `academic_year_id`, `classroom_id` |

### Enrollment: `student_prof/enrollment/`
| Endpoint | Roles | Body |
|---|---|---|
| `create/` | Admin | `student_id`, `academic_year_id`, `classroom_id`, `roll_number`, `enrollment_date`, `enrollment_status`, `previous_enrollment_id`, `remarks` |
| `retrieve/` | Admin; teacher (assigned); student (own) | `id` |
| `update/` | Admin | `id`, `roll_number`, `enrollment_date`, `remarks` |
| `list/` | Admin; teacher (assigned); staff | `school_id`, `academic_year_id`, `student_id`, `classroom_id`, `standard`, `division`, `enrollment_status`, `search`, `page`, `page_size` |
| `history/` | Admin; teacher (assigned); student (own) | `student_id`. Returns every year plus the decisions |
| `current/` | Same | `student_id`, `academic_year_id` (optional) |
| `bulk-create/` | Admin | `academic_year_id`, `classroom_id`, `student_ids`, `enrollment_date`. All or nothing |
| `transfer-division/` | Admin | `enrollment_id` (or `student_id` + `academic_year_id`), `to_classroom_id`, `roll_number`, `remarks` |

### Promotion: `student_prof/promotion/`
| Endpoint | Roles | Body |
|---|---|---|
| `eligible-students/` | Admin | `from_academic_year_id`, `from_classroom_id`, `standard`, `division`, `search`, `page`, `page_size` |
| `preview/` | Admin | Same body as create / bulk / classroom. Dry run, nothing saved |
| `create/` | Admin | `student_id`, `from_academic_year_id`, `to_academic_year_id`, `from_classroom_id`, `to_classroom_id`, `promotion_type`, `decision_basis`, `remarks`, `promotion_date` |
| `bulk/` | Admin | Defaults, plus `students: [{student_id, promotion_type?, to_classroom_id?, remarks?, decision_basis?}]`, `roll_number_type`. All or nothing |
| `classroom/` | Admin | `from_classroom_id`, `to_classroom_id`, `repeat_student_ids`, `repeat_to_classroom_id`, `transfer_student_ids`, `leave_student_ids`, `complete_student_ids`, `complete_all`, `decision_basis`, `remarks`, `roll_number_type` |
| `history/` | Admin, teacher, staff; student (own) | `student_id`, `from_academic_year_id`, `to_academic_year_id`, `from_classroom_id`, `to_classroom_id`, `promotion_type`, `page`, `page_size` |
| `summary/` | Admin, teacher, staff | `from_academic_year_id` |

The new list APIs paginate in the database and return `data.results` and `data.pagination`. The opt-in pagination middleware now skips replies that already carry `pagination`.

## 5. Promotion workflow
The workflow runs in this order:
1. Eligibility.
2. Preview.
3. Confirm (create / bulk / classroom).
4. Create the new ENROLLED enrollment.
5. Keep the previous one with its final status.
6. Move the student profile to the new class.
7. Write the history row.
8. Report.

| Type | Source enrollment | Target | Student profile |
|---|---|---|---|
| PROMOTE | PROMOTED | New ENROLLED row in a **later** year, **higher** standard | Moves to the new class |
| REPEAT | REPEATED | New ENROLLED row in a later year, **same** standard | Moves to the new class |
| TRANSFER (out of the school) | TRANSFERRED | None | Inactive; the login is turned off. Left date and reason are set |
| COMPLETE (alumni) | COMPLETED | None | Inactive; the login is turned off |
| LEAVE (withdrawal) | LEFT | None | Inactive; the login is turned off |

**No automatic pass.** PROMOTE, REPEAT and COMPLETE need one of these:
- **RESULTS_VERIFIED:** marks exist for every active exam subject of the student's class in that year.
- **AUTHORIZED_DECISION:** the admin's documented decision, with `remarks` required.

TRANSFER and LEAVE always need `remarks` (the reason). When no `decision_basis` is sent, RESULTS_VERIFIED is used if the marks are complete; otherwise the request is refused.

**Idempotent.** Sending the same decision again returns `already_processed` (200) and writes nothing. A different decision for the same student and year returns 409. Concurrent requests are serialized by a row lock on the student and by the unique constraint.

**Server-side checks.** The server checks:
- that the school matches for the student, years and classrooms;
- that each classroom belongs to its year;
- that the target year is later than the source and is not closed;
- the standard order for PROMOTE and REPEAT;
- that the student is not already enrolled in the target year.

Other behaviour:
- **Students without a class-history row.** This covers students created before batch 4 (or directly in the database). If the student's current classroom is in the source year, the source enrollment is created from that classroom at the time of the decision. `eligible-students/` lists such students with `enrollment_id: null`.
- **The batch 4 `promote/` API** keeps its body and reply. It now also links the two enrollments and writes `StudentPromotionHistory` when both classrooms' years exist as AcademicYear rows.

## 6. Closing a year
`year_close/` never closes silently. It works in this order:
1. **Without `confirm: true`:** returns 400, with the summary in `data.summary`.
2. **Students with no year-end decision** (`pending_decisions`): returns 409 with the summary.
3. **Missing marks** (`pending_exam_records`, counted as enrolled students per exam subject minus students with marks): returns 409 unless `acknowledge_pending_exam_records: true` is sent.
4. **Otherwise the year closes:**
   - status becomes CLOSED;
   - `closed_by` and `closed_at` are set;
   - **the current flag is removed**;
   - the summary is stored in the status history.

The summary holds counts only, with no personal data:
- enrolled students and classrooms;
- exams and completed exams;
- pending exam records;
- promoted, repeated, transferred, completed and left;
- pending decisions;
- decisions by type.

## 7. Closed-year protection (also for the older APIs)
`school_attendance/closed_year.py` connects `pre_save` and `pre_delete` guards to these models:
- Classroom
- StudentEnrollment
- ExamMaster
- ExamSubject
- MarksEntry
- Timetable

Any write to a CLOSED or ARCHIVED year raises `ClosedAcademicYearError`. `SchoolScopeMiddleware` then **rolls back the whole request and answers 409**. This also happens when a legacy view catches the error and answers 500 itself.

Effects:
- A closed year's marks, classrooms and enrollments are read-only through every API.
- Cascading deletes are blocked too. Deleting a student whose closed-year marks exist fails, and the marks stay.

**Exceptional corrections:**
1. The super admin calls `year_reopen/` with a reason. The reason is stored and audited, alongside the batch 7 API audit log.
2. The correction is made.
3. An admin closes the year again.

**Not covered** (`QuerySet.update()` and `bulk_create()` do not send signals):
- Some older bulk updates, such as the batch 4 `renumber_classroom` (`StudentEnrollment...update(roll_number=...)`). It only runs inside the legacy promote flow, which itself is blocked by the guard when the source year is closed.
- Attendance and fee records have no academic-year link (attendance is by date). They are not locked by this batch.

## 8. Cascade risks found and fixed
| Risk | Fix |
|---|---|
| Deleting an AcademicYear deleted its exams, marks (ExamMaster.year CASCADE), fee structures and fee records | PROTECT (no SQL; Django refuses the delete) |
| `student_addmission/admission_delete/` deleted the admission's **student profile** (OneToOne CASCADE), and with it the history, marks, attendance and fees | The API now refuses (409) when a student profile exists. Mark the student LEAVE instead |
| Deleting a student or exam with closed-year data | Blocked by the closed-year guard (section 7) |
| Promotion history | PROTECT on every relation |

Still CASCADE, documented and not changed in this batch: `StudentEnrollment.student`, `MarksEntry.student` and `MarksEntry.exam_subject`. No API deletes students (they become inactive), and DPDP erasure anonymizes instead of deleting.

## 9. Roles
| Role | Academic years | Classrooms by year | Enrollment | Promotion | Close / archive |
|---|---|---|---|---|---|
| SUPERADMIN | All schools (send `school_id`); reopen | All | All | All | Yes, plus reopen |
| ADMIN | Own school | Own school | Own school | Own school | Yes |
| TEACHER | View, summary | Assigned classrooms (class or subject teacher) | View assigned classrooms | **No** (summary and history view only) | No |
| STUDENT | Current year | No | Own history and current year | Own history | No |
| STAFF | View | View | View | Summary and history view | No |
| DRIVER | Current year only | No | No | No | No |

**Behaviour change:** `student_prof/promote/` is now **admin only**. In batch 4 the class teacher could promote, but the batch 8 role rules say teachers cannot. Batch 4's test was updated accordingly. The frontend's `accessPolicy.ts` still shows the Promotion tab to teachers; they now get 403 there. This is a frontend follow-up and was not changed, because this batch is backend only.

## 10. Privacy and security
- The new replies contain no Aadhaar, passwords, contact details or documents. They carry only the name, register number and roll number.
- Summaries are counts only.
- The report command prints ids and counts, never names.
- DPDP erasure now also blanks the free-text `remarks` of the student's enrollments and promotion history. The statuses are kept as school records.
- School isolation is enforced in three places:
  - the access policy (another school's `school_id` gets 403);
  - the services (each id is looked up unscoped, so another school's row gets a clear 403);
  - SchoolScopeMiddleware, as before.

## 11. Performance
- `select_related` is used on every list.
- Pagination runs in the database.
- Results are preloaded per classroom for bulk and classroom promotions.
- New indexes:
  - `(school, is_current)` and `(school, status)` on years;
  - `(school, academic_year, status)` and `(classroom, roll_number)` on enrollments;
  - `(school, from_academic_year, promotion_type)` on history.
- Bulk operations run in one transaction (all or nothing), with at most 500 students per request.

## 12. Data report command
```bash
python manage.py academic_year_report [--school ID] [--link]
```
The command lists:
- duplicate years;
- more than one current year;
- a current year that is not OPEN;
- overlapping dates;
- duplicate classrooms;
- unlinked or ambiguous classrooms and enrollments;
- students enrolled twice in a year;
- active students without a current-year enrollment.

It exits with code 1 if a problem is found. `--link` links rows that match exactly one year. Nothing is merged or deleted.

`check_school_data --fix-years` now skips (and reports) a value whose normalization would break the new unique rules, instead of crashing.

## 13. Verification
| Check | Result |
|---|---|
| `ruff check --select F821,E9 .` (the CI lint) | **Passed** |
| `python -m compileall` on the whole project | **Passed** |
| `ruff check --select F` on every new module | **Passed** |
| `python manage.py check` | **Not executed** (Django not installable here: no network) |
| `python manage.py makemigrations --check --dry-run` | **Not executed** |
| `python manage.py migrate --plan` | **Not executed** |
| `python scripts/run_tests.py --check-migrations` (batches 1–8) | **Not executed** |

Run these on a development machine, against SQLite or an authorized development MySQL database only:
```bash
pip install -r requirements.txt
python scripts/run_tests.py --check-migrations
python manage.py migrate --plan
```

New tests are in `scripts/test_batch8_academic.py` (58 tests). They cover:
- year create, validation, duplicates, overlap, historical years, super-admin school, cross-school 403;
- one current year, transitions, close (confirm, pending decisions, pending marks), archive, super-admin reopen;
- the closed-year lock through the older classroom update API, marks entry and enrollment update, rollback, and cascade protection;
- year-wise classrooms: duplicates, the same class in another year, copy previous year, lists, teacher scope;
- enrollment: create, duplicates, roll numbers, year and school checks, list filters and pagination, bulk all-or-nothing, division transfer, student and teacher scope;
- promotion: no automatic pass, verified results, idempotency and conflicts, earlier-year target, leave, preview with no writes, bulk all-or-nothing, whole classroom with a pre-batch-4 student and renumbering, then a clean year close; history, summary, roles, closed source year, and the legacy promote writing history;
- the admission delete protection and PROTECT on year deletion;
- the migration data helpers and the report command.

Existing tests changed:
- `scripts/helpers.make_classroom` accepts `academic_year=`.
- Batch 4's helper now creates classrooms directly in their year. Before, it briefly created a duplicate 5A, which the new unique rule refuses.
- Batch 4's class-teacher promotion test now expects 403 (section 9).

## 14. Files
- **New:**
  - `school_attendance/api.py`, `school_attendance/closed_year.py`
  - `marksheet/services.py`, `marksheet/management/commands/academic_year_report.py`
  - `school_classroom/services.py`
  - `student_profile/enrollment_service.py`, `student_profile/promotion_service.py`
  - the 7 migrations above
  - `scripts/test_batch8_academic.py`
  - `postman/Batch8_Academic.postman_collection.json` and `postman/Batch8.postman_environment.json`
  - `BATCH_8_API_COVERAGE.md`
- **Changed:**
  - the models and serializers of `marksheet`, `school_classroom`, `student_profile` and `feeStucture`;
  - views and URLs of `marksheet`, `school_classroom` and `student_profile`;
  - `accounts/access_policy.py`, `accounts/apps.py`, `accounts/utils.py` (409 conversion), `accounts/compliance.py` (erasure);
  - `school_attendance/utils.py` (pagination skip);
  - `student_addmission/views.py` (delete protection);
  - `check_school_data`;
  - test helpers and the batch 4 tests.

## 15. Open points
1. **Test execution (blocker):** none of the Django commands could run here (see the top of this file).
2. **Frontend follow-up:** the teacher Promotion tab (section 9). The new year, enrollment and promotion screens are for a frontend batch.
3. **Real data:** run `academic_year_report` on a copy of production first. Classrooms whose year text has no AcademicYear row stay unlinked (and editable) until the year is created. They are not locked by year closing until they are linked.
4. **Out of scope** (batch 11): historical report cards and full historical reporting. Marks are unchanged by promotion and stay on the old class's exam subjects, so the history is already independent of the current class.
