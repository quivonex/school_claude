# Batch 4: Academic-year rollover

Moving the school from one academic year to the next, for **students** and **teachers**, without losing history.

---

## 1. How to apply (this batch has model changes)

1. Extract `school_backend_batch4.zip` into your repo folder (where `manage.py` is) and choose **Replace** (22 files).
2. Create and apply the migrations:
   ```bash
   python manage.py makemigrations
   python manage.py migrate
   ```
   Expected new migrations in: `marksheet`, `school_homework`, `school_profile`, `school_class_teacher`, `student_profile`.
3. Run the tests. All must pass:
   ```bash
   python scripts/run_tests.py
   python scripts/run_tests.py --check-migrations    # must print "No changes detected"
   ```
4. Commit **including the new migration files**.

### Model changes

| Model | Change |
|---|---|
| `marksheet.AcademicYear` | + `is_current` (one current year per school) |
| `student_profile.StudentEnrollment` | **new**: one row per student per year (classroom, standard, division, roll no., status) |
| `school_class_teacher.teacher_paymentDetails` | `teacher` is now a ForeignKey (was OneToOne) → one salary record **per teacher per year** |
| `school_class_teacher.TeacherLeaveBalance` | **new**: opening / closing leave balance per teacher per year |
| `school_homework.TeacherSubjectDetails` | + `academic_year` (filled from the classroom automatically) |
| `school_profile.LeavePolicy` | + `carry_forward_paid_leave` (default off), `max_carry_forward` (0 = no limit) |

### Files

| File | Change |
|---|---|
| `school_attendance/academic_year.py` | **new**: current year + year-aware classroom lookup (`find_classroom`, `get_classroom`) |
| `student_profile/views.py`, `urls.py`, `serializers.py`, `models.py` | promotion API, class history API, class history row on student create, year-aware lookups |
| `school_class_teacher/views.py`, `urls.py`, `serializers.py`, `models.py` | teacher rollover API, leave history API, salary per year, teacher login shows the current year's classes |
| `marksheet/views.py`, `urls.py`, `models.py` | set / get current year, exam classroom by the exam's year, marks rule uses the exam's class |
| `school_homework/views.py`, `models.py` | year-aware classroom lookup, `academic_year` on subject assignments |
| `teachar_student_leave_app/views.py` | student leave uses the student's own classroom (was by standard + division only) |
| `feeStucture/views.py` | a fee record shows the class it was for, not the student's current class |
| `school_profile/models.py` | leave carry-forward settings |
| `accounts/apps.py` | an inactive profile turns the login off |
| `accounts/access_policy.py` | 6 new endpoints |
| `scripts/test_batch4_rollover.py` | **new** tests |

---

## 2. Year-end steps for the school (in this order)

| # | Who | What | API |
|---|---|---|---|
| 1 | Admin | Create next year's academic year | `marksheet/year_create/` (existing) |
| 2 | Admin | Create next year's classrooms (6 A 2026-2027, …, and the same standards for detained students) | `school_class/create_classroom/` (existing) |
| 3 | Admin | Copy teachers to the new year | `teacher_profile/year_rollover/` |
| 4 | Admin or class teacher | Promote each class | `student_prof/promote/` |
| 5 | Admin | Make the new year current | `marksheet/year_set_current/` |
| 6 | Admin | New-year fee records (when ready, as before) | existing fee APIs |

The order of 3 and 4 doesn't matter. Both refuse to run if next year's classrooms don't exist yet.

---

## 3. APIs

### `POST marksheet/year_set_current/` (admin)
```json
{"id": 4}
```
Makes this `AcademicYear` the school's current year; the previous one is unset.

### `POST marksheet/year_current/` (everyone)
```json
{"school": 1}
```
Returns the current year, or `data: null`. Admins and teachers can leave out `school`.

### `POST student_prof/promote/` (admin, super admin, or the class teacher of `from_classroom`)
```json
{
  "from_classroom": 12,
  "to_classroom": 30,
  "detained": [5, 9],
  "detained_to_classroom": 31,
  "left": [7],
  "roll_number_type": "surname",
  "remarks": "Annual promotion 2026"
}
```

| Field | Meaning |
|---|---|
| `from_classroom` | this year's class (e.g. 5 A 2025-2026) |
| `to_classroom` | next year's class (e.g. 6 A 2026-2027). Must be a **different** year, same school |
| `detained` | optional. These students repeat the same standard. The teacher or admin decides; nothing is automatic |
| `detained_to_classroom` | optional. Default: same standard + division in `to_classroom`'s year |
| `left` | optional. These students left: profile inactive, **login turned off**, `school_left_date` = today |
| `roll_number_type` | `surname` (default), `first_name` or `mother_first_name`. Roll numbers are renumbered 001, 002, … in the new classes (same rule as `generate-roll-number/`) |

Every other active student in `from_classroom` is **promoted**.

What stays the same and what changes:

| Stays the same | Changes |
|---|---|
| student id, register no., login, Aadhaar, parent details, documents | classroom, standard, division, academic year, roll no. |
| all old attendance, marks, fees, leave, homework | a new class history row for the new year |

**Not done automatically:** new-year fee records (the admin decides).

Response:
```json
{"status": "success", "msg": "2 promoted, 1 detained, 1 left.",
 "data": {"promoted": [3, 4], "detained": [5], "left": [7], "to_classroom": 30, "detained_classroom": 31}}
```
Errors (400) leave everything unchanged:
- same-year target
- a student not in the class
- a student both detained and left
- no next-year classroom for detained students
- an invalid `roll_number_type`

### `POST student_prof/enrollment_history/` (admin, teacher, staff; a student sees only their own)
```json
{"student_id": 5}
```
→ one row per year, newest first:
`academic_year, classroom, standard, division, roll_number, status (STUDYING/PROMOTED/DETAINED/LEFT), remarks, changed_by`

### `POST teacher_profile/year_rollover/` (admin, super admin)
```json
{
  "from_year": "2025-2026",
  "to_year": "2026-2027",
  "copy_class_teachers": true,
  "copy_subject_assignments": true,
  "reset_leave": true,
  "copy_salary": true
}
```
(Super admins also send `"school": 1`.) Each option defaults to `true`.

| Option | Does |
|---|---|
| `copy_class_teachers` | class teacher of 5 A (old year) → 5 A (new year), only if the new class has none |
| `copy_subject_assignments` | teacher–subject–class rows → the matching new classes (with `academic_year`) |
| `reset_leave` | saves each teacher's **closing** balance, then sets sick / casual / paid from the school's `LeavePolicy` for the teacher's role. If `carry_forward_paid_leave` is on, unused paid leave is added (capped at `max_carry_forward`, 0 = no cap). Saves the **opening** balance |
| `copy_salary` | creates the new year's salary record (e.g. `year=2026`) copied from the old year's. The old record is kept |

It's safe to run twice: teachers that were already rolled over, existing assignments and existing salary rows are skipped.
The response `data` lists counts, plus `classes_without_next_year`, `teachers_without_leave_policy` and `teachers_already_rolled_over`.

### `POST teacher_profile/leave_history/` (admin, teacher, staff)
```json
{"teacher_id": 3}
```
→ opening / closing balance per year.

---

## 4. Other changes

1. **An inactive profile = no login.** Setting `is_active = false` on a teacher, student, staff or driver profile turns their login off. Setting it back to true turns it on again. Their login then returns 403 "Account is disabled".
2. **Classroom lookups are year-aware.** Wherever the code finds a class by standard + division (student create/update, roll numbers, homework, marksheet, leave), it uses the school + the `academic_year` sent in the body, else the school's current year, else the newest class. Before, it could pick a classroom from another year or another school, or crash.
3. **Marks after promotion.** The class / subject-teacher rule checks the class the exam was for, so last year's class teacher can still correct last year's marks.
4. **Fee records** show the standard of their fee structure (the year they were for).
5. **Salary records:** creating a second record for the same teacher and year → 400. Different years are allowed.
6. **Teacher login** returns only the current year's classes when a current year is set.

---

## 5. Tests (`scripts/test_batch4_rollover.py`)

- **Current year:** set / get; can't set another school's year; lookup prefers the current year, an explicit year is exact, other schools are never matched.
- **Promotion:**
  - promoted, detained and left students end up where expected; id, register no. and login stay the same; roll numbers are renumbered by surname; class history rows are created; old attendance stays linked.
  - a student who left can't log in.
  - the class teacher can promote; another teacher and another school's admin can't.
  - errors leave the data unchanged.
  - students see only their own history.
  - last year's class teacher can still correct marks.
- **Teacher rollover:**
  - class teacher and subject assignments are copied; leave is reset with the carry-forward cap; the leave history is saved; salary for the new year is copied and the old one kept.
  - a second run changes nothing; it needs next year's classrooms; only admins can run it.
- **Salary:** one record per year.
- **Login:** an inactive teacher can't log in; reactivating them restores the login.

---

## 6. Roadmap

| Batch | Content | Status |
|---|---|---|
| 1–3 | Auth, JWT, roles, school scoping | ✅ |
| **4** | Academic-year rollover | **this batch** |
| 5 | Security: forgot password, rate limits, logging, safe errors, IST time | next |
| 6 | Data correctness: misplaced `Meta`, `default=1` FKs, uniqueness per school, marksheet school lookup | |
| 7 | Per-view school filtering, pagination, indexes | |
| 8 | Background jobs (Celery), caching, health check | |
| 9 | DPDP-style data protection, audit log, Swagger, versioning, Docker / CI | |
