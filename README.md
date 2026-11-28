# School Backend – Batch 1

> **Batch 7 applied (last):** Celery + Redis, shared cache, health checks, Aadhaar encryption + masking, consent / my data / data deletion (DPDP), audit log, Swagger, `/api/v1/`, Docker, CI. See **[BATCH_7.md](BATCH_7.md)** and **[DEPLOYMENT.md](DEPLOYMENT.md)**. Adds migrations.
>
> **Batch 6 applied:** automatic school scoping, opt-in pagination, student uniqueness rules, one academic-year format, model fixes, indexes, `check_school_data` command. See **[BATCH_6.md](BATCH_6.md)**. Adds migrations.
>
> **Batch 5 applied:** security (forgot password by e-mail OTP, admin reset, lockout, rate limits, logout-all, logging). See **[BATCH_5.md](BATCH_5.md)**. Adds migrations.
>
> **Batch 4 applied:** academic-year rollover (student promotion, teacher rollover, class history). See **[BATCH_4.md](BATCH_4.md)**. This batch adds migrations.
>
> **Batch 3 applied:** roles and school scoping. See **[BATCH_3.md](BATCH_3.md)**; the role table is `accounts/access_policy.py`.
>
> **Batch 2 applied:** every API now needs a JWT except the public list. See **[BATCH_2.md](BATCH_2.md)** for the changes, public endpoints and the updated app status. The table in section 3 below is the batch 1 status.

The old project rebuilt as a standalone repo with:
- **one login table** (`accounts.User`, an `AbstractUser`) for super admin, admin, teacher, student, staff and driver
- **JWT** on every login, plus `/auth/` endpoints (register, login, refresh, logout, me, change-password)
- **AWS S3** for every uploaded file, returning either a **temporary (pre-signed) URL** or the **main URL** (one setting)

Every app of the old project is here. Business logic and API request/response formats are unchanged.

---

## 1. Run it

```bash
python -m venv venv
source venv/bin/activate            # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                # then fill in DB_*, AWS_*, EMAIL_* and DJANGO_SECRET_KEY
# create the MySQL database named in DB_NAME (CREATE DATABASE school_backend CHARACTER SET utf8mb4;)
python manage.py makemigrations
python manage.py migrate
python manage.py createsuperuser    # first SUPERADMIN (or use POST /auth/register/ on the empty DB)
python manage.py runserver
```

System packages some of the requirements need: `cmake` and a C++ compiler (dlib / face-recognition), Pango (WeasyPrint PDFs) and `zbar` (pyzbar).
Ubuntu: `sudo apt install cmake build-essential libpango-1.0-0 libpangoft2-1.0-0 libzbar0`.

No migration files are shipped. Generate them with `makemigrations` (step above).

## 2. Run the tests (must pass before the next batch)

```bash
python scripts/run_tests.py                      # manage.py check + all tests
python scripts/run_tests.py -v 2                 # verbose
python scripts/run_tests.py scripts.test_batch1_register   # one file
python scripts/run_tests.py --check-migrations   # also checks makemigrations has nothing left
```
The tests use SQLite in memory and in-memory file storage, so MySQL and AWS aren't needed.

| Test file | Covers |
|---|---|
| `scripts/test_batch1_accounts.py` | single user table, proxies, `/auth/login`, refresh/rotation, logout/blacklist, me, change-password, Django admin |
| `scripts/test_batch1_register.py` | `/auth/register/` rules (bootstrap, super admin, school admin, forbidden roles) |
| `scripts/test_batch1_role_logins.py` | old create/login/update URLs of all 6 roles |
| `scripts/test_batch1_storage.py` | S3 storage helpers, temp vs main URL, signed URLs in API responses |

---

## 3. App status

✅ done in this batch · 🔁 needs work in a later batch · ➖ nothing to do

Counts are from the code. **Endpoints** = URL patterns. **Actor in body** = views that take the acting user (`username`, `user_id`, `teacher_id`, `created_by`, …) from the request body instead of the token. Those are batch 2 work.

| App | Endpoints | Batch 1 (this) | Auth status | Files → S3 | Later batches |
|---|---|---|---|---|---|
| `accounts` (NEW) | 6 | User table, roles, register/login/refresh/logout/me/change-password, permission classes | ✅ | ✅ | ➖ |
| `superuser` | 26 | `SuperAdmin` → proxy of User. Login returns JWT. Passwords hashed. Firebase set up on first use | ✅ login | ✅ | 🔁 B2: lock `superadmin/create` to super admins, 2 actor-in-body |
| `school_profile` | 56 | `AdminProfile` → proxy of User. `adm_login` returns JWT. Password write-only. Unused postgres import removed | ✅ login | ✅ | 🔁 B2: lock `adm_profile` create, 7 actor-in-body |
| `school_class_teacher` | 18 | Teacher linked to User. Teacher + Student login return JWT. Principal-check bug fixed | ✅ login | ✅ | 🔁 B2: 6 actor-in-body |
| `student_profile` | 23 | Student linked to User (password was plain text, now hashed) | ✅ login | ✅ | 🔁 B2: 4 actor-in-body |
| `staff` | 5 | Staff linked to User. Login returns JWT (was plain text) | ✅ login | ✅ | 🔁 B2: 1 actor-in-body |
| `bus` | 38 | Driver linked to User. Login/create/update use User. Face photo read from S3 | ✅ login | ✅ | 🔁 B2: 5 actor-in-body |
| `teachar_attendance` | 6 | Face photo read from S3 (was a local `.path`) | – | ✅ | 🔁 B2: 3 actor-in-body |
| `student_attendance` | 6 | Group-photo matching reads student photos from S3 | – | ✅ | 🔁 B2: 1 actor-in-body |
| `student_addmission` | 5 | URL helper fixed for absolute S3 URLs | – | ✅ | 🔁 B2: decide if the admission form is public |
| `teachar_student_leave_app` | 12 | – | – | ✅ | 🔁 B2: `LeaveApprovalView` reads admin `username` from body. 8 actor-in-body |
| `update_app` | 7 | – (its `request.user` lookups now work, before they crashed) | – | ✅ | 🔁 B2: 3 actor-in-body, 3 function views |
| `school_homework` | 32 | – | – | ✅ | 🔁 B2: 5 actor-in-body |
| `feeStucture` | 16 | – | – | ✅ | 🔁 B2: 4 actor-in-body |
| `Daily_Teacher` | 7 | – | – | ✅ | 🔁 B2: 4 actor-in-body |
| `marksheet` | 25 | – | – | ✅ | 🔁 B2: 1 actor-in-body |
| `school_brochure` | 29 | – | – | ✅ | 🔁 B2: decide which brochure/enquiry APIs are public |
| `school_classroom` | 14 | – | – | ✅ | 🔁 B2: token required only |
| `school_contact_us` | 4 | – | – | ✅ | 🔁 B2: token required only (or public) |
| `school_emergency_numbers` | 4 | – | – | ✅ | 🔁 B2: token required only |
| `school_leave_calendar` | 6 | – | – | ✅ | 🔁 B2: token required only |
| `items` | 17 | – | – | ✅ | 🔁 B2: token required only |
| `library` | 17 | – | – | ✅ | 🔁 B2: token required only |
| `state` | 18 | – | – | ✅ | 🔁 B2: token required only (or public master data) |
| `college` | 8 | – | – | ✅ | 🔁 B2: token required only |
| `laboratory` | 0 | copied unchanged (empty, not in `INSTALLED_APPS` in the old project either) | ➖ | ➖ | ➖ |
| `school_attendance` (project) | – | settings from `.env`, JWT config, S3 config, `storage.py`, `/auth/` URLs | ✅ | ✅ | 🔁 B2: default permission → `IsAuthenticated` |

"Token required only" apps should need no code changes in batch 2. The global default switches to `IsAuthenticated`, and they're done once their tests pass.
"Files → S3 ✅" holds for every app because all `FileField`/`ImageField` use the default storage, which is S3.

---

## 4. What changed for the frontend

### Login endpoints (same URLs and responses, plus tokens)

| Endpoint | Tokens in response |
|---|---|
| `POST /superuser/superadmin/login/` | `data.access_token`, `data.refresh_token` |
| `POST /school/adm_login/` | `data[0].access_token`, `data[0].refresh_token` |
| `POST /teacher_profile/teacher_login/` | top level `access_token`, `refresh_token` |
| `POST /teacher_profile/Student_login/` | top level |
| `POST /staff/staff/login/` | top level |
| `POST /school_bus/driver_login/` | top level |

Send `Authorization: Bearer <access_token>` on every request from now on. In batch 1 APIs still accept requests without a token (`DEFAULT_PERMISSION_CLASSES = AllowAny`), so the apps can be updated first. **Batch 2 makes the token mandatory.**

### `/auth/` endpoints

| Method | URL | Body | Notes |
|---|---|---|---|
| POST | `/auth/register/` | `username, password, role` + `email, first_name, last_name, full_name, contact_number, address, school, profile_id` | see rules below |
| POST | `/auth/login/` | `username, password, role?` | any role. Returns `access_token`, `refresh_token`, `user` |
| POST | `/auth/token/refresh/` | `refresh_token` (or `refresh`) | returns new pair. Old refresh is blacklisted |
| POST | `/auth/logout/` | `refresh_token` | needs Bearer token. Only your own refresh token |
| GET | `/auth/me/` | – | current user incl. `role`, `school`, `profile_id` |
| POST | `/auth/change-password/` | `old_password, new_password` | Django password validators apply |

**Register rules**
- Empty database → anyone can create the first **SUPERADMIN** without a token. Tokens are returned.
- **SUPERADMIN** → can register any role.
- **ADMIN** → can register TEACHER / STUDENT / STAFF / DRIVER of **their own school** only.
- Others → 403.
- TEACHER / STUDENT / STAFF / DRIVER need `profile_id` of an existing profile without a login. Normally their login is created together with the profile by the existing create APIs (`teacher_create/`, `student_profile_create/`, `staff/create/`, `driver_create/`), which still accept `username` + `password`.

JWT claims: `user_id, role, username, school_id, profile_id`. Lifetimes: access 60 min, refresh 1 day (`.env`).

### Files (S3)

| `.env` | Result in API responses |
|---|---|
| `S3_FILE_URL_MODE=temp` (default) | pre-signed URL valid for `S3_TEMP_URL_EXPIRE_SECONDS` (bucket stays private) |
| `S3_FILE_URL_MODE=main` | plain permanent URL (bucket policy or CloudFront `AWS_S3_CUSTOM_DOMAIN` must allow public read) |

Code that needs files directly uses `school_attendance/storage.py`:
`file_url(f, temp=None|True|False)`, `upload_file()`, `save_bytes()`, `read_file_bytes()`, `read_image_cv2()`, `file_exists()`, `delete_file()`.

### Behaviour changes
1. Usernames are unique across all roles, case-insensitive, and use Django's characters (letters, digits, `@ . + - _`, no spaces).
2. Teacher / student / staff create APIs require `username` + `password`. Drivers can still be created without a login, but `username` and `password` must be given together.
3. `password` is never returned. On update, a blank password (or the old hash sent back) leaves it unchanged.
4. Deleting a teacher/student/staff/driver profile deletes its login too.
5. Bug fix: creating a Principal used to crash (it queried a non-existent field). Now it enforces one Principal per school.

---

## 5. Files per app (kept simple)

Each app uses the normal Django files only: `models.py`, `serializers.py`, `views.py`, `urls.py`, `admin.py`, `apps.py`. Logic stays in `views.py`.
The only extra files:

| File | Why |
|---|---|
| `accounts/utils.py` | login/account helpers shared by the 6 login and create views, plus permission classes |
| `school_attendance/storage.py` | the reusable S3 file service |
| `scripts/` | tests, test settings, test runner |
| existing: `school_profile/filters.py`, `superuser/firebase_utils.py`, `teachar_attendance/utils.py` | unchanged from the old project |

## 6. Next batches
- **Batch 2:** `IsAuthenticated` by default. Mark the public endpoints. Replace actor-in-body with `request.user` (see the table). Restrict super admin / admin creation.
- **Batch 3:** role + school scoping per view (`accounts.utils.IsSchoolAdmin`, `HasRole.of(...)`), `select_related('user')` on list APIs, cleanup.

## Security note
The old repo has real credentials committed: Gmail app passwords, live Razorpay keys, DB passwords and the secret key. Rotate them. This repo reads everything from `.env`.
