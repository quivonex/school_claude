# Batch 9 (final backend batch): competitive exams, sports, historical results

> **Test status: NOT verified yet.** This batch was written where Django cannot be installed (no network for `pip`), so the following were **not executed** here:
> - `manage.py check`
> - `makemigrations --check`
> - `migrate --plan`
> - the test suite
>
> Batch 9 counts as verified only after the GitHub CI workflow passes on the pushed commit. See FINAL_BACKEND_TEST_REPORT.md for what ran and what did not.

## 1. Starting point
- **Base:** commit `28f411c` (Batch 8, CI green). That commit was compared file by file with the delivered Batch 8 ZIP: they are identical.
- **BATCH_8.md:** updated to record the verified CI result.
- **Batch 8 functionality:** complete. Batch 9 builds on it without changes:
  - academic years with status and lock (`AcademicYear`);
  - yearly enrollment (`StudentEnrollment`, the "StudentAcademicEnrollment" of the spec);
  - promotion history (`StudentPromotionHistory`);
  - the closed-year guard.

## 2. What was added
| Area | Where | Highlights |
|---|---|---|
| Competitive examinations | new app `competitive_exam` (8 models, 51 APIs) | See below |
| Sports and grounds | new app `sports_management` (16 models, 74 APIs) | See below |
| Historical results | `marksheet` (6 new models, 35 APIs under `marksheet/history/`) | See below |
| Shared | `school_attendance/exports.py`, `school_attendance/api.py`, `school_attendance/closed_year.py` | See below |

**Competitive examinations** cover:
- configurable exam masters and year-wise exams (levels from school to international);
- papers, eligibility, single, bulk and classroom registration;
- fees, recorded by an admin only and with a reference;
- approval, hall tickets (generated PDF or an uploaded external one), paper marks;
- calculated totals, percentage, grade, qualification and school rank;
- external ranks, only with a verified reference;
- verify, publish, correct (with revisions) and withhold;
- merit list, certificates, student history, year report and dashboard.

**Sports and grounds** cover:
- sports with a scoring format; grounds, maintenance and availability;
- concurrency-safe bookings and a booking calendar;
- school, standard, division, house, age-group and external teams;
- players, captain, vice-captain, coach and jersey numbers;
- tournaments (knockout, league, round robin, groups, individual events) with team and individual entries, rosters, approval, groups and seeds;
- automatic and manual fixtures, rescheduling and referees;
- sport-specific scores; verify, publish and correct; standings and leaderboard;
- awards and medals, certificates, achievements, histories, reports and dashboard.

**Historical results** cover:
- grading schemes and finalization from the existing `MarksEntry`;
- annual and supplementary results;
- verify, publish, correct (version history) and withhold;
- year, standard, division, exam, subject and student search; merit list and statistics;
- alumni search, the unified student history and marksheet PDFs (upload and generate, versioned);
- CSV and Excel historical import;
- reports, 5-year, 10-year and custom comparison, exports (csv, xlsx, pdf) and dashboard.

**Shared helpers:**
- private file download and upload validation;
- formula-safe CSV, Excel and PDF exports;
- the generic closed-year guard for every year-bound model;
- the audited closed-year override (super admin only).

No existing model, API or reply shape was changed. Existing tables gain nothing; only new tables are created.

## 3. Design decisions
- **No duplicates of core models.** Everything references the existing `AcademicYear`, `StudentProfile`, `StudentEnrollment`, `Classroom`, `schoolDetails`, `teacherProfile`, `SubjectMaster`, `ExamMaster`, `ExamSubject` and `MarksEntry`.
- **Snapshots.** Registrations and final results store class, division, roll number, name, admission number and subject names as they were. Promotion, leaving or renaming never changes an old record.
- **Closed academic years.**
  - Every new year-bound model declares `_year_path`. A generic `pre_save` / `pre_delete` guard refuses writes to CLOSED or ARCHIVED years, and SchoolScopeMiddleware answers 409 and rolls back.
  - The only exceptions are a SUPERADMIN result correction and a SUPERADMIN historical import. Both need a reason, which is stored in the revision row or the import job.
  - These exceptions never reopen the year.
- **No invented data.**
  - Missing marks leave a result PENDING, and it cannot be verified.
  - Imports never create academic years, students, exams, tournaments or teams.
  - District, state and national ranks are only entered with an external reference.
  - Unavailable statistics are `null` with `data_available: false`, never 0.
- **No silent overwrite.**
  - Recalculation only touches DRAFT rows.
  - Published rows change only through `correct` (reason, old version kept, version + 1).
  - Imports skip existing rows.
- **Concurrency.**
  - Ground bookings, confirmations and match placement lock the ground row (`select_for_update`) before checking overlaps.
  - Competitive registrations lock the exam row.
  - Unique constraints back every "no duplicate" rule; a race returns 409.
- **Privacy.**
  - Certificates, hall tickets, result documents and marksheets are stored privately (S3) and streamed only after the permission check.
  - Students see only their own published records.
  - Exports and reports are admin-only.
- **Serializers.** New serializers are plain `serializers.Serializer` classes, as the spec asks. Views are `APIView`s through the batch 8 `ServiceAPIView` base. Business rules are in `services.py`, `history_services.py`, `import_services.py` and `report_services.py`.

## 4. Roles
Every new URL is in `accounts/access_policy.py`. 160 new rows were added, and the batch 3 table test checks that every URL is listed.

| Role | Competitive exams | Sports | Historical results |
|---|---|---|---|
| SUPERADMIN | All schools (send `school_id`) | All schools | All, plus closed-year corrections and imports with a reason |
| ADMIN | Everything in their own school: setup, fees, approval, verify, publish, correct | Everything in their own school | Grading, finalize, verify, publish, correct, imports, alumni, reports, exports |
| TEACHER | As coordinator: register students, enter marks, calculate results. Can read exams | As coach: players and roles. As coordinator: participants, fixtures, matches, scores. Can request bookings (PENDING) | As class teacher: finalize their own class and edit drafts. Can read their classes' results |
| STUDENT | Own registrations, hall tickets, published results, certificates | Own teams, participation, awards, achievements | Own published results, complete history, marksheets |
| STAFF | None | Read grounds, bookings and calendar only | None |
| DRIVER | None | None | None |

## 5. Database migrations
New tables only:
- `competitive_exam/0001_initial` (8 tables);
- `sports_management/0001_initial` (16 tables);
- `marksheet/0007_batch9_historical_results` (6 tables).

The migrations were generated by one script together with the models, so the fields match exactly. They are MySQL-compatible: there are no conditional unique constraints, and nullable keys use a computed `result_key`. Backup, order and rollback are in DATABASE_MIGRATION_GUIDE.md.

## 6. Dependencies
`requirements.txt` gains `openpyxl==3.1.5` for Excel import and export. CI installs it from `requirements.txt`. WeasyPrint (hall tickets, marksheets, PDF exports) and S3 storage were already in the project.

## 7. Known limitations
1. **Verification is pending.** See the top of this file and FINAL_BACKEND_TEST_REPORT.md.
2. **Fees are tracked on the registration.** Competitive exam fees are recorded on the registration (status, reference, date, admin), not posted into `feeStucture`. Those fee structures are per class and year, and the exam fee is per registration. Use the receipt number from the fee office as `payment_reference`.
3. **Imports run inside the request.** They are bounded at 5 MB and 5000 rows. The existing Celery setup could take them over later; it is not needed at this size.
4. **No automatic fixtures for some types.** INDIVIDUAL_EVENT and CUSTOM tournaments are scheduled manually.
5. **Age-group checks.** Age-group eligibility ("Under 14") uses the age on the academic year's start date, or 1 June. It is checked only when the student's date of birth is recorded.
6. **Bulk updates and the guard.** The batch 8 note still applies: `QuerySet.update()` bypasses the closed-year guard. Batch 9 code uses `update()` on year-bound rows in only two cases:
   - booking status after a match change;
   - roster flags.

   In both cases the year was already checked with `ensure_writable` in the same request.
7. **Frontend.** None of these APIs has screens yet. This batch is backend only, by request.
