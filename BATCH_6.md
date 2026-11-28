# Batch 6: data correctness, school scoping, pagination, indexes

Copy the zip over the repo and click **Replace** when asked. No business logic or API URLs changed.

## What changed

### 1. Automatic school scoping (closes the per-view gap)
- Every model with a `school` field (65 models) now has two managers:
  - `objects`: only rows of the logged-in user's school, plus rows without a school.
  - `all_objects`: unscoped, for deliberate cross-school work such as national-id checks, the data check command and super-admin tools.
- `RolePolicyPermission` sets the school for the request. The school is cleared after every request, and outside requests (shell, Celery, tests) everything is visible.
- **Super admin is never scoped.**
- Result: an admin or teacher opening another school's record by id now gets **404**. Before, only the response check (batch 3) stopped it. All ~350 views are covered without editing them.
- Profiles (teacher, student, staff, driver) keep `select_related('user')`.

### 2. Opt-in pagination
- Send `page` and/or `page_size` (query string or body) to any list API:
  - A reply shaped `{..., "data": [...]}` returns that page in `data`, plus `"pagination": {count, page, page_size, total_pages}`.
  - A plain list reply becomes `{count, page, page_size, total_pages, results}`.
- **Without these parameters every reply is exactly as before.** The default page size is 50, the maximum 500.
- Registered as `school_attendance.utils.OptInPaginationMiddleware`.

### 3. Uniqueness rules (students)
| Field | Rule | Was |
|---|---|---|
| Aadhaar number | unique **within a school** | unique in the whole DB (blocked transfers) |
| Register number | unique within a school | not checked |
| APAAR ID, PEN | unique across all schools | not checked |
| Roll number | unique in the classroom among active students | not checked |

These rules are checked in the student serializers and return a normal 400 error per field.

### 4. Academic year in one format
`2025-26`, `2025/26` and `2025 - 2026` are all stored as `2025-2026`. A pre-save hook covers the 8 year fields, and promotion and rollover inputs are normalized too.

### 5. Model fixes
- `teacher_paymentDetails`, `teacher_Payment_report` and `FormerStudentBonafide` had their `Meta` and `__str__` outside the class (ignored by Django). They are now inside, so the tables are named `teacher_payment_details`, `teacher_payment_report` and `former_details`.
- `__str__` was moved into `teacher_leave_appDetails`.
- `created_by = ForeignKey(..., default=1)` pointed every record at admin id 1. In contact-us, leave calendar, emergency numbers, classroom, student profile and admissions it is now `SET_NULL`, optional.
- The marksheet PDF and send-notification views read `request.body` after DRF had parsed it, which crashed them. They now use `request.data`, and the marksheet takes the school from the student.

### 6. Indexes
Indexes were added for the most common lookups: student attendance `(student, date)` and `(school, date)`, driver attendance `(user, date)`, marks `(student, exam_subject)`, classroom `(school, year, standard, division)`, fee records `(student, Year)`, and students `(school, standard, division)` and `(classroom, roll_number)`.

### 7. Data check command
```bash
python manage.py check_school_data              # lists duplicates; exit code 1 if any
python manage.py check_school_data --fix-years  # also rewrites old year formats
```
Duplicates are **never fixed automatically**: the command lists them so you can correct them in the apps.

## Steps

```bash
python manage.py makemigrations
python manage.py migrate
python manage.py check_school_data --fix-years   # fix any duplicates it lists, then run again
python scripts/run_tests.py                      # all batches must pass
python manage.py makemigrations --check --dry-run
```

Expected in `makemigrations`:
- `AlterModelTable` for the 3 tables in section 5. On an existing database Django renames the tables; no data is lost.
- `AlterField` for Aadhaar (unique removed), register no., and the `created_by` fields.
- `AddIndex` entries.
- Manager changes (no SQL).

## Notes
- In your own new code, use `Model.objects` as usual; it is scoped. Use `Model.all_objects` only when you really need other schools' rows.
- Rows with an empty `school` are visible to every school, as before. Set a school on them if they should be private.
- Tests: `scripts/test_batch6_data.py`. I couldn't run them here (Django isn't installed in my sandbox), so run them and send me the log.

## Next: batch 7 (last)
Celery and Redis; shared cache and rate limits; health check; DPDP (consent, Aadhaar masking and encryption, data export and delete); audit log; Swagger; `/api/v1/` alongside the old URLs; Docker, CI and the deployment guide.
