# Deployment guide

How to run the school backend in production. Batch 7 added everything this guide uses.

## 1. Architecture

```
            ┌──────────── Load balancer (HTTPS, e.g. AWS ALB / nginx) ────────────┐
            │                                                                      │
      web container × N  (gunicorn, Django)                          /health/ready/ checks
            │        │                                                             │
            │        └── Redis (ElastiCache) ── cache, rate limits, Celery broker │
            │                     │                                                │
            │               worker container × N  (celery worker: e-mail, push, audit log)
            │               beat container × 1    (celery beat: daily clean-up)
            │
       MySQL 8 (RDS, Multi-AZ, daily backups)            S3 bucket (uploads, private)
```

- **Web servers are stateless.** Add more containers as load grows. Sessions, rate limits and lockouts live in Redis and MySQL.
- **Run exactly one `beat` container.** Workers can scale.
- Uploads go to S3 (batch 1). Keep the bucket private; `S3_FILE_URL_MODE=temp` gives pre-signed links.
- For Indian data residency, use the `ap-south-1` (Mumbai) region for RDS, ElastiCache and S3.

## 2. Secrets and settings (`.env`)

Copy `.env.example` to `.env` (or put the values in AWS Secrets Manager or SSM) and set at least:

| Setting | Production value |
|---|---|
| `DJANGO_SECRET_KEY` | new long random string (**rotate the one that was in the old repo**) |
| `DJANGO_DEBUG` | `False` |
| `DJANGO_ALLOWED_HOSTS` | `api.yourdomain.in` |
| `CORS_ALLOW_ALL_ORIGINS` / `CORS_ALLOWED_ORIGINS` | `False` / your web app origins |
| `DB_*` | RDS endpoint and a dedicated DB user (not root) |
| `REDIS_URL` | `redis://<elasticache-endpoint>:6379/0` |
| `FIELD_ENCRYPTION_KEY` | generate once (command in `.env.example`); **back it up, never change it** |
| `AWS_*`, `FILE_STORAGE=s3` | bucket and IAM role |
| `EMAIL_*`, `DEFAULT_FROM_EMAIL` | SMTP / Amazon SES |
| `FIREBASE_CRED_PATH` | path of the mounted service-account file |
| `TRUST_PROXY_HEADERS` | `True` behind a load balancer |
| `CSRF_TRUSTED_ORIGINS` | `https://api.yourdomain.in` |
| `SECURE_HSTS_SECONDS` | `31536000` once HTTPS works on every domain |
| `API_DOCS_ENABLED` | `False` (turn on for staging) |
| `AUDIT_LOG_RETENTION_DAYS` | `365` (CERT-In asks for at least 180) |

Never commit `.env` or the Firebase JSON.

## 3. First deployment

```bash
docker build -t school-backend .
# or: docker compose up -d --build   (single server / staging; includes MySQL + Redis)

python manage.py migrate                     # inside the web container
python manage.py check_school_data --fix-years
python manage.py encrypt_personal_data       # after setting FIELD_ENCRYPTION_KEY (take a DB backup first)
python manage.py createsuperuser             # first super admin
python manage.py check --deploy              # Django's production checklist
```

Start the containers:
- **web:** default command (gunicorn)
- **worker:** `celery -A school_attendance worker -l info`
- **beat:** `celery -A school_attendance beat -l info`

## 4. Every release

1. CI (`.github/workflows/ci.yml`) must be green. It runs the tests, checks migrations on MySQL and runs `check --deploy`.
2. Back up the database (RDS snapshot).
3. Deploy the new image and run `python manage.py migrate` **once** (a one-off task), then roll the web and worker containers.
4. Watch `/health/ready/`, the error logs and the audit log for 15 minutes.
5. Roll back = previous image. Only roll migrations back if the release notes say so.

## 5. Monitoring

- **Liveness:** `/health/`. **Readiness:** `/health/ready/`, which checks the DB, cache and broker and returns 503 when one is down. Point the load balancer health check at it.
- **Logs:** gunicorn and Django log to stdout; send them to CloudWatch or ELK. 500 errors carry a reference id (batch 5) that you can search for in the logs.
- **Alerts:** 5xx rate, p95 latency, RDS CPU and connections, Redis memory, Celery queue length.

## 6. Data protection (DPDP Act 2023)

| Duty | Where |
|---|---|
| Notice and consent (parent / guardian for students) | `GET/POST /auth/consent/`. Bump `PRIVACY_POLICY_VERSION` when the notice changes. |
| Right to access | `GET /auth/my-data/` |
| Right to erasure | `POST /auth/data-deletion/`; the admin approves at `/auth/data-deletion/process/`. Personal fields are erased and login is disabled; marks, attendance and fee records are kept as school records. |
| Security safeguards | Aadhaar encrypted at rest and masked in replies, TLS, JWT, roles, school scoping, lockout, rate limits |
| Logs / breach investigation | `accounts_audit_log` (`GET /auth/audit-logs/`), kept `AUDIT_LOG_RETENTION_DAYS` (default 365; CERT-In asks for at least 180 days) |

Also name a grievance officer in the privacy notice, and report a breach to CERT-In within 6 hours and to the Data Protection Board as the rules require. This guide is technical help, not legal advice; have your legal adviser review the notice and processes.

## 7. Scaling notes

- Start with 2 web containers (4 gunicorn workers × 2 threads each) and 2 workers, then scale on CPU.
- Use RDS read replicas for heavy reports if needed. The indexes from batch 6 cover the busiest lookups.
- `accounts_audit_log` grows fastest. Beat deletes rows past the retention period; for very large volumes, partition the table by month.
- Ask mobile apps to send `page` and `page_size` (batch 6) on list screens.
- New clients should call `/api/v1/...`. The old URLs stay for the current apps.
