# Batch 7 (last): scale and compliance

Copy the zip over the repo and click **Replace** when asked. No business logic changed. The old URLs and replies stay the same, except that Aadhaar numbers are now masked for non-admins (section 5).

## 1. Install the new packages

```bash
pip install -r requirements.txt        # adds celery, redis, drf-spectacular, gunicorn
```

## 2. Background tasks (Celery + Redis)
- `school_attendance/celery.py` holds the Celery app and `school_attendance/tasks.py` the tasks:
  - password-reset e-mail
  - push notifications (all `send_push_notification` calls)
  - audit-log rows
  - a daily clean-up of old OTPs and audit rows
- **Without `REDIS_URL`, every task runs inside the request, exactly as before.** If Redis goes down, the task also runs immediately, so nothing is lost.
- With Redis: start a worker, plus exactly **one** beat process:
  ```bash
  celery -A school_attendance worker -l info
  celery -A school_attendance beat -l info
  ```
- Brochure e-mails with attachments are still sent inside the request, because the attachment file must still exist when the e-mail goes out.

## 3. Shared cache and rate limits
With `REDIS_URL` set, the Django cache is Redis, so login/OTP rate limits are shared by every server. Without it, each process keeps its own cache, as before.

Behind a load balancer, set `TRUST_PROXY_HEADERS=True` so rate limits and the audit log see the real client IP.

## 4. Health checks (no login)
| URL | Answer |
|---|---|
| `GET /health/` | 200 while the process runs |
| `GET /health/ready/` | 200 when the database, cache and (with Celery) the broker answer, else 503 |

## 5. DPDP / personal data
**Aadhaar encrypted at rest.** These 6 fields:
- student `aadhar_card_number` and `parent_aadhar`
- admission `aadhar_card_number`
- teacher `aadhar_no`
- staff `aadhar_no`
- driver `aadhar_card_number`

They are stored as `enc1:...` (AES-SIV). The same number always gives the same value, so lookups, `unique` and the batch 6 duplicate checks keep working. Python and the API still see the plain number, and the input rule (12 digits) is unchanged.

**Aadhaar masked in replies.** Admins and super admins see the full number; everyone else sees `XXXXXXXX1234`. If an app sends the masked value back unchanged (a teacher saving a form), the stored number is kept and the update doesn't fail.

**New endpoints (login needed; also under `/api/v1/`):**

| Endpoint | Who | What |
|---|---|---|
| `GET /auth/consent/` | everyone | current consent per purpose + history |
| `POST /auth/consent/` `{purpose, granted, given_by, guardian_name}` | everyone | give / withdraw. Purposes: `data_processing`, `notifications`, `face_attendance`, `photo_publication`. **Students: `given_by` must be PARENT or GUARDIAN, with the name.** |
| `GET /auth/my-data/` | everyone | everything stored about me (right to access; not masked) |
| `POST /auth/data-deletion/` `{reason}` | everyone except super admin | ask for erasure (the open request is returned if one exists) |
| `GET /auth/data-deletion/requests/?status=pending` | admin (own school), super admin | the requests |
| `POST /auth/data-deletion/process/` `{id, action: approve \| reject, note}` | admin (own school), super admin | **approve:** personal fields blanked, files deleted, login disabled; marks, attendance and fee records are kept as school records. Only a super admin can erase a school admin. |

## 6. Audit log
- One row per API call in `accounts_audit_log`: who, role, school, method, path, status, IP, user agent and time. Request bodies are never stored.
- Failed logins record the username that was tried.
- `GET /auth/audit-logs/?username=&method=&path=&status_code=&date_from=&date_to=` shows the log: admins see their own school, super admins see everything. Newest first, max 500 rows; send `page`/`page_size` to go further.
- Rows are deleted after `AUDIT_LOG_RETENTION_DAYS` (default 365).
- The log, consent records and deletion requests are also in Django admin (read-only).

## 7. `/api/v1/` and Swagger
- Every URL also works under `/api/v1/`, for example `/api/v1/auth/login/`. The views, login and role table are the same, and the old URLs stay for the current apps.
- **Swagger UI** is at `/api/docs/` (schema at `/api/schema/`). It's on when `API_DOCS_ENABLED=True`, which is the default with `DJANGO_DEBUG=True`. Click **Authorize** and paste the access token.
- Swagger lists the `/api/v1/` URLs. Old views have no serializers, so many show no request fields.

## 8. Docker, CI, deployment
- `Dockerfile` builds the web, worker and beat image (gunicorn).
- `docker-compose.yml` runs MySQL, Redis, web, worker and beat on one server.
- `.github/workflows/ci.yml` runs the tests, checks that migrations apply on MySQL and runs `check --deploy` on every push.
- **`DEPLOYMENT.md`** is the production guide: architecture, secrets, first deploy, releases, monitoring, DPDP duties and scaling.
- When `DJANGO_DEBUG=False`, secure cookies and security headers are on. Set `CSRF_TRUSTED_ORIGINS` and `SECURE_HSTS_SECONDS` in `.env` (see `.env.example`).

## Steps

```bash
pip install -r requirements.txt
# .env: add FIELD_ENCRYPTION_KEY (command in .env.example), BACK IT UP, never change it
python manage.py makemigrations
python manage.py migrate
python manage.py encrypt_personal_data     # take a DB backup first; safe to run again
python manage.py check_school_data
python scripts/run_tests.py
python manage.py makemigrations --check --dry-run
```

`makemigrations` should create:
- **accounts:** the `AuditLog`, `ConsentRecord` and `DataErasureRequest` tables.
- **AlterField** for the 6 Aadhaar fields: the column grows to 128 characters (512 for `parent_aadhar`). Data is kept.

**Without `FIELD_ENCRYPTION_KEY`,** numbers are stored as plain text, as before. But if any value is already encrypted, the key must be set: without it those rows can't be read and the app reports an error. Losing the key means the encrypted numbers are gone.

Tests: `scripts/test_batch7_platform.py`. Batch 2's public list now includes `health/` and `health/ready/`, and its route walk skips the `/api/v1/` copies, which batch 7 tests instead.
