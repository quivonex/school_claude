# Batch 3: Roles and school scoping (last auth batch)

After batch 2 every API needed a token. After batch 3:
- **each endpoint allows only certain roles**, listed in one table: `accounts/access_policy.py`
- **a school admin only works with their own school**, a **student** only with their own records, a **driver** only with their own
- **marks** can be entered only by the class teacher or the subject teacher
- **fee records**: teachers and staff can view them, only admins create or change them
- **brochure payments**: only an admin can mark one `Completed`

Model changes: one manager line on 4 profile models (performance). **No migrations** (managers aren't stored in the database).

---

## 1. How to apply

1. Extract `school_backend_batch3.zip` **into your repo folder** (where `manage.py` is) and choose **Replace**.
   The zip contains only the 14 changed or new files.
2. Run the tests. All must pass:
   ```bash
   python scripts/run_tests.py
   python scripts/run_tests.py --check-migrations    # must print "No changes detected"
   ```
3. Commit.

| File | Change |
|---|---|
| `accounts/access_policy.py` | **new**: the role table, one line per endpoint (348 endpoints) |
| `accounts/utils.py` | + `RolePolicyPermission` (checks the table + request body) and `SchoolScopeMiddleware` (checks responses) |
| `accounts/models.py` | + `ProfileManager` (joins the login row) |
| `school_attendance/settings.py` | adds `RolePolicyPermission` to the default permissions and `SchoolScopeMiddleware` to `MIDDLEWARE` |
| `marksheet/views.py` | marks entry: class teacher or subject teacher only |
| `school_brochure/views.py` | `payment_create` / `payment_update`: `Completed` only by an admin |
| `school_class_teacher/models.py`, `student_profile/models.py`, `staff/models.py`, `bus/models.py` | `objects = ProfileManager()` |
| `scripts/helpers.py` | + `make_student`, `make_driver` |
| `scripts/test_batch3_access.py` | **new** tests |
| `BATCH_3.md`, `README.md` | docs |

---

## 2. Who can do what

| Role | Can do |
|---|---|
| **SUPERADMIN** | everything, every school |
| **ADMIN** | everything for **their own school** |
| **TEACHER** | read school data. Write own: attendance, leave, homework, daily lectures, staff tours, student attendance (group photo), approve class students' leave, **marks (class or subject teacher)** |
| **STAFF** | read school data (incl. fees). Write: visitors, items/stock/day menu, library, food log |
| **STUDENT** | own profile, attendance, leave (apply + view), fees, marks/exams, homework, timetable, notices, holidays, events, library books, bus info |
| **DRIVER** | buses, routes, stops, bus location (post + read), own attendance |

### The table: `accounts/access_policy.py`

One line per endpoint:
```python
'school_class/create_classroom/':  ADMINS,
'school_homework/homework_create/': TEACHER_WRITE,
'marksheet/get_student_marksheet/': SCHOOL_ALL_READ,
```
Groups (defined at the top of the file):

| Group | Roles |
|---|---|
| `SUPERADMIN_ONLY` | super admin |
| `ADMINS` | super admin, admin |
| `STAFF_READ` | + teacher, staff |
| `SCHOOL_ALL_READ` | + teacher, staff, student |
| `EVERYONE_READ` / `EVERYONE` | + teacher, staff, student, driver |
| `TEACHER_WRITE` | admins + teacher (a teacher may only send their own `teacher` / `teacher_id`) |
| `STAFF_WRITE` | admins + staff |
| `SCHOOL_WRITE` | admins + teacher + staff |
| `STUDENT_WRITE` / `DRIVER_WRITE` | admins + student / driver |

**To change access, edit one line.** For example, to let staff read marks: `'marksheet/marksheet_retrieveAll/': STAFF_READ` is already like that; to restrict it to admins change it to `ADMINS`.

**New endpoint?** Add a line. If you forget, the endpoint returns 403 and `test_batch3_access.py` fails, listing the missing URL.

Not in the table, because they set `permission_classes` in the view: the public endpoints (batch 2), `/auth/*`, the legacy login URLs, and super admin management (`superuser/superadmin/*`, `school/adm_profile/`, `superuser/Treporting-request/update/`).

---

## 3. School and self scoping: three layers

1. **Role table.** The wrong role gets `403 {"detail": "Your role is not allowed to use this endpoint."}`.
2. **Request body check** (before the view runs):
   - `school` / `school_id` naming another school → 403. For `school/school_update/` and `school/school_retrive/` the `id` field is checked too.
   - A student sending another `student` / `student_id` / `student_user` → 403.
   - A driver sending another `driver` / `driver_id` → 403.
   - A teacher sending another `teacher` / `teacher_id` / `teacher_user` on `TEACHER_WRITE` / `SCHOOL_WRITE` endpoints → 403.
3. **Response safety net** (after the view runs, `SchoolScopeMiddleware`). If the reply contains another school's records (or, for a student/driver, another student's/driver's):
   - read request → those rows are **removed** from the reply (lists only show your school)
   - request that **wrote** to the database → **everything it wrote is rolled back** and the reply is 403.
     Example: an admin of school A calls `update_classroom/` with the `id` of a school B classroom → 403 and the classroom is unchanged.

Super admins are never filtered. Public (logged-out) requests are not touched.

**Known limit:** layer 3 can only see what a reply contains. A write by `id` whose reply has no `school` field (e.g. a delete that only returns a message) isn't caught by it. Layer 2 still catches it when the client sends `school`, which the frontends usually do.

---

## 4. The three rules you asked for

| Rule | Where | Behaviour |
|---|---|---|
| Marks only by class / subject teacher | `marksheet/views.py` → `MarksBulkEntryView` | For each student in `marks_data`: allowed if the teacher is the **class teacher** of the student's classroom, or has a `TeacherSubjectDetails` row for **that subject + classroom** (Homework → teacher-subject). Otherwise 403 and nothing is saved. Admins are unrestricted |
| Teachers / staff can see fees | `access_policy.py` | all `feeStucture` reads include TEACHER + STAFF. Create / update are `ADMINS` |
| Only admins mark a payment Completed | `school_brochure/views.py` → `CreatePaymentAPIView`, `UpdatePaymentAPIView` | `payment_status = Completed` without an admin token → 403. Parents can still create and update a payment with any other status |

---

## 5. Decisions you may want to change (one line each in `access_policy.py`)

- **Principal:** a teacher with role `Principal` is a `TEACHER` account, so it has teacher rights. If principals should act as admins, give them an `ADMIN` login, or tell me and I'll add a rule.
- **State / district / taluka edits:** `SUPERADMIN_ONLY` (shared master data for all schools).
- **Teacher salary (`teacher_payment/*`), PF deduction, donations, admin profiles:** `ADMINS` only, including reads.
- **`superuser/send_notification/`:** `ADMINS`.
- **App update records (`update_app/create*`), school create, trust create/update:** `SUPERADMIN_ONLY`.
- **Library and items:** staff can write (librarian, kitchen / store).

---

## 6. Frontend impact

- No URL, request or response format changed.
- New possible reply: `403` when the role or school doesn't match. Show "You don't have access" instead of a generic error.
- Lists may contain fewer rows for an admin, because other schools' rows are removed.

---

## 7. Tests in this batch (`scripts/test_batch3_access.py`)

- Every policed URL is in the table, and every table row is a real URL.
- Fee reads include teacher + staff, and fee writes are admin only.
- Roles: teacher can't create a classroom; student / driver can't list all students; teacher can't create a fee structure; student can't fetch another student's fees or leave; teacher can't create homework as another teacher; student can't add library books; driver can't create a bus; super admin can do anything.
- Schools: another school's id in the body → 403; another school's record by id → empty data; updating another school's record → 403 + rolled back; notice list shows only own-school notices; an admin can still update their own school's records.
- Marks: other teacher 403 (nothing saved); class teacher, subject teacher and admin succeed.
- Payments: a parent can't set Completed (create or update) but can submit other details; an admin can set Completed.
- Profile lists join the login table.

---

## 8. Status: all batches done

| Batch | Content | Status |
|---|---|---|
| 1 | One `AbstractUser` table, JWT logins, register, S3 storage | ✅ |
| 2 | JWT required on every API, public list, acting user from the token | ✅ |
| 3 | Role table, school / self scoping, marks / fees / payment rules | this batch |

All 24 apps are covered by the role table and the school checks. `laboratory` is empty and not installed.
After this batch passes, the authentication work is complete. Optional follow-ups: per-view queryset filtering for the "known limit" above, and an admin-like rule for principals.
