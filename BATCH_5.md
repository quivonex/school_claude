# Batch 5: Security

Forgot password by **e-mail OTP**, **admin reset** for users without e-mail, **login lockout**, **rate limits**, **log out from all devices**, the **admin password rule**, a safer **brochure OTP**, **logging** instead of `print()` (passwords masked), **safe error messages** and **Indian time** everywhere.

---

## 1. How to apply (this batch has model changes)

1. Extract `school_backend_batch5.zip` into your repo folder and choose **Replace** (39 files).
2. Migrations:
   ```bash
   python manage.py makemigrations
   python manage.py migrate
   ```
   Expected: `accounts` (User lockout + token fields, `PasswordResetOTP`) and `school_brochure` (`EmailOTP.attempts`).
3. Add the new optional settings to your `.env` (see `.env.example`, section "Batch 5"). The defaults work without them.
   For password e-mails, `EMAIL_HOST_USER` / `EMAIL_HOST_PASSWORD` must be set.
4. Run the tests. All must pass:
   ```bash
   python scripts/run_tests.py
   python scripts/run_tests.py --check-migrations
   ```
5. Commit, including the new migrations.

---

## 2. New endpoints

| Method | URL | Who | Body |
|---|---|---|---|
| POST | `/auth/password/forgot/` | public | `{"username": "..."}` or `{"email": "..."}` |
| POST | `/auth/password/reset/` | public | `{"username" or "email", "otp": "123456", "new_password": "..."}` |
| POST | `/auth/password/admin-reset/` | admin, super admin | `{"user_id": 12}` or `{"username": "..."}`, `"new_password"` |
| POST | `/auth/logout-all/` | logged in | – |

### Forgot password (e-mail OTP)
- A **6-digit code**, valid for **10 minutes**, is sent to:
  - the account e-mail (admins, super admins, anyone with an e-mail), or
  - for **students**, the **parent's e-mail** on the student profile (`parent_email`). A student can also start the reset with `{"email": "<parent e-mail>"}`.
- At most **3 codes per hour** per user. A new code replaces the old one.
- **5 wrong tries** → the code stops working (ask for a new one).
- Only a **hash** of the code is stored.
- The reply is always the same ("If an account with an e-mail address exists, a code has been sent"), so nobody can find out which usernames exist.
- After a successful reset, **every device is logged out** and the lockout is cleared.
- New password: Django's password rules, plus the admin rule for admins.

### Admin reset (for teachers, students, staff and drivers without e-mail)
- **ADMIN**: teachers / students / staff / drivers of **their own school** only.
- **SUPER ADMIN**: anyone. A new admin password must follow the admin rule.
- The user is logged out everywhere.

### Log out from all devices
Every access **and** refresh token of the user stops working immediately (a `token_version` on the user is increased; tokens carry it as the `tv` claim).

**Change password** (`/auth/change-password/`) now also logs out other devices and returns fresh `access_token` / `refresh_token` for the current device:
```json
{"status": "success", "msg": "Password changed successfully.", "data": {"access_token": "...", "refresh_token": "..."}}
```

---

## 3. Login protection

| Rule | Default | Setting |
|---|---|---|
| Wrong passwords before lockout | 5 | `LOGIN_MAX_FAILED` |
| Lock time | 15 minutes | `LOGIN_LOCK_MINUTES` |
| Login requests per minute per IP (all 7 login endpoints + token refresh) | 20 | `THROTTLE_LOGIN` |
| Forgot / reset / brochure OTP requests per minute per IP | 10 | `THROTTLE_OTP` |

- While locked, even the right password is refused: **429** `{"status": "error", "msg": "Too many failed attempts. Try again in N minute(s).", "error": "account_locked"}`.
- Over the rate limit: **429** `{"detail": "Request was throttled. Expected available in N seconds."}`.
- A successful login, a password reset or an admin reset clears the counter.

The frontends should show the `msg` on 429.

Rate-limit counters live in the server's memory for now (per process). Batch 8 moves them to Redis so all server processes share them. The lockout counter is already in the database.

---

## 4. Admin password rule

ADMIN and SUPERADMIN passwords need **at least 8 characters with letters and numbers**. This applies to:
- `school/adm_profile/` and `adm_update/`
- `superuser/superadmin/create/` and `update/`
- `/auth/register/` for those roles
- the reset endpoints

Teachers, students, staff and drivers keep the existing rules.
`/auth/change-password/` and `/auth/password/reset/` also apply Django's standard password validators, for every role.

---

## 5. Brochure OTP (`school_brochure/send-otp/`, `verify-otp/`)
- The code is generated with a secure random generator (was `random`).
- At most **3 codes per hour** per e-mail → then **429** `{"error": "Too many OTP requests. Try again later."}`.
- **5 wrong tries** → the code stops working (same "Invalid OTP" reply as before).
- Only the latest code works.
- The existing 5-minute expiry is unchanged.

---

## 6. Logging, errors, time

| Before | After |
|---|---|
| 143 × `print(...)`, some printing whole request bodies incl. passwords | `debug_log(...)` → the log at DEBUG level. Passwords, OTPs, tokens, Aadhaar and PAN values are shown as `***`. Hidden unless `LOG_LEVEL=DEBUG` |
| 123 error replies with the raw Python error (`str(e)`) | `safe_error(e)`: simple validation messages are still shown. Anything else → `Something went wrong. Reference: ab12cd34ef`, with the full traceback in the log under that reference. With `DJANGO_DEBUG=True` you still see the real error |
| an unexpected crash → Django's HTML error page | JSON `500 {"detail": "Internal server error.", "reference": "..."}` (when `DEBUG=False`) |
| 21 × `datetime.now()` / `date.today()` (server clock) | `now_ist()` / `today_ist()`: always India time, so the attendance "today only" checks work on a UTC server |

The helpers are in `school_attendance/utils.py` and can be used in new code.

---

## 7. Files

| File | Change |
|---|---|
| `accounts/models.py` | User: `failed_login_attempts`, `locked_until`, `token_version`. New `PasswordResetOTP` |
| `accounts/utils.py` | lockout in `authenticate()`, `tv` claim, `VersionedJWTAuthentication`, `revoke_all_tokens()`, `SettingsScopedThrottle`, `validate_admin_password()`, `locked_response()` |
| `accounts/views.py`, `urls.py`, `serializers.py` | forgot / reset / admin reset / logout-all; change-password returns tokens; refresh refuses revoked tokens; register admin rule |
| `school_attendance/settings.py` | new auth class, exception handler, rate limits, lockout / OTP settings, cache, `LOGGING` |
| `school_attendance/utils.py` | **new**: `debug_log`, `mask`, `safe_error`, `now_ist`, `today_ist`, `api_exception_handler` |
| `superuser/`, `school_profile/`, `school_class_teacher/`, `staff/`, `bus/` views | login rate limit + lockout reply |
| `superuser/serializers.py`, `school_profile/serializers.py` | admin password rule |
| `school_brochure/models.py`, `views.py` | OTP attempts, secure codes, limits |
| 22 view / util files | `print` → `debug_log`, `str(e)` → `safe_error(e)`, IST time |
| `.env.example` | batch 5 settings |
| `scripts/test_settings.py`, `scripts/test_batch2_auth_required.py` | test rate limits; 2 new public URLs |
| `scripts/test_batch5_security.py` | **new** tests |

---

## 8. Tests (`scripts/test_batch5_security.py`)

- **Lockout:** 5 wrong passwords lock the account; the right password is refused while locked; it works again after the lock time; a successful login resets the counter; the legacy login URLs are locked too; other users are unaffected.
- **Rate limits:** the login limit per IP is shared by all login URLs; the OTP limit works.
- **Forgot password:**
  - the full flow: a code is e-mailed and only its hash stored; a wrong code, a weak password and reuse are all refused; the new password works; old sessions are logged out.
  - an unknown user gets the same answer.
  - a student's code goes to the parent's e-mail; a user without e-mail gets no mail.
  - at most 3 codes per hour; 5 wrong tries kill the code; an expired code is refused; a new code replaces the old one.
- **Admin reset:** an admin resets a teacher of their own school, and the teacher is logged out; another school's users and other admins are refused; a teacher can't use it; a super admin must follow the admin rule.
- **Sessions:** logout-all kills every access and refresh token; change-password returns new tokens and logs out other devices.
- **Admin password rule:** weak passwords are refused on all four admin paths; a strong one is accepted.
- **Brochure OTP:** 3 codes per hour; 5 wrong tries; only the latest code works.
- **Helpers:** masking; safe errors; the JSON 500 handler; India time.

---

## 9. Roadmap

| Batch | Content | Status |
|---|---|---|
| 1–4 | Auth, JWT, roles, scoping, year rollover | ✅ |
| **5** | Security | **this batch** |
| 6 | Data correctness: misplaced `Meta` / `__str__`, `default=1` creator fields, uniqueness per school, marksheet school lookup, one `AcademicYear` format | next |
| 7 | Per-view school filtering, pagination, indexes | |
| 8 | Background jobs (Celery + Redis), shared cache / rate limits, health check | |
| 9 | Data protection (DPDP), audit log, Swagger, API versioning, Docker / CI | |
