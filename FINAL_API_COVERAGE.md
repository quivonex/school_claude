# Final API coverage (backend, after Batch 9)

Counted from the source:
- `accounts/access_policy.py`: every protected endpoint has exactly one row, and the batch 3 test enforces this.
- `scripts/test_batch2_auth_required.py`: the agreed public endpoints.

Every endpoint is also served under `/api/v1/` and is listed in Swagger (`/api/docs/`, when `API_DOCS_ENABLED`).

## Totals

| | Count |
|---|---|
| Protected endpoints (JWT + role table) | **540** |
| of which new in Batch 9 | **160** (competitive_exam 51, sports_management 74, marksheet/history 35) |
| Public endpoints (login, OTP, registration, health ...) | 17 |

## Protected endpoints per URL prefix

| Prefix | Endpoints |
|---|---|
| `DT/` | 7 |
| `college/` | 4 |
| `competitive_exam/` | 51 |
| `feeStucture/` | 16 |
| `item/` | 17 |
| `leave_app/` | 12 |
| `library/` | 17 |
| `marksheet/` | 67 |
| `school/` | 51 |
| `school_brochure/` | 18 |
| `school_bus/` | 37 |
| `school_class/` | 20 |
| `school_contact_us/` | 3 |
| `school_help/` | 4 |
| `school_homework/` | 25 |
| `school_leave_cal/` | 6 |
| `sports_management/` | 74 |
| `staff/` | 4 |
| `state/` | 9 |
| `student_addmission/` | 4 |
| `student_attendance/` | 6 |
| `student_prof/` | 39 |
| `superuser/` | 21 |
| `teach_atte/` | 6 |
| `teacher_profile/` | 18 |
| `update_app/` | 4 |

## Batch 9 endpoints by role group

| Group | Roles | Endpoints |
|---|---|---|
| `ACADEMIC_READ` | SUPERADMIN, ADMIN, TEACHER, STUDENT (own records) | 36 |
| `ADMINS` | SUPERADMIN, ADMIN | 74 |
| `STAFF_READ` | SUPERADMIN, ADMIN, TEACHER, STAFF | 7 |
| `TEACHER_READ` | SUPERADMIN, ADMIN, TEACHER | 13 |
| `TEACHER_WRITE` | + TEACHER (coordinator / coach / class teacher, checked in the service) | 30 |

## Batch 9 requirement coverage

| Requirement (spec section) | Endpoints / implementation |
|---|---|
| 5 Competitive exams | `competitive_exam/master/*`, `exam/*`, `paper/*`, `registration/*` (incl. bulk, fee, approval), `hall-ticket/*`, `marks/*`, `result/*` (preview, calculate, verify, publish, correct, external, withhold, revisions), `merit-list/`, `achievement/*`, `student/history/` |
| 6 Sports and grounds | `sports_management/sport/*`, `ground/*` (availability, maintenance), `booking/*` (calendar, confirm, cancel), `report/ground-utilization/` |
| 7 Teams | `team/*` (roles, history), `team-member/*`, `tournament/roster-confirm/` |
| 8 Tournaments | `tournament/*` (register, decision, allocate, standings, leaderboard), `fixture/generate/`, `match/*` |
| 9 Results and winners | `result/*` (score entry, verify, publish, correct, revisions), `award/*`, `achievement/*`, `report/winners/`, `report/medals/` |
| 10 Historical results | `marksheet/history/grading/*`, `result/*` (finalize, finalize-annual, verify, publish, correct, withhold, list, subject-list, student-history, merit-list), `marksheet/generate/` |
| 11 10+ years | Any academic year of the school (no limit); `history/report/comparison/` with `last` 5 or 10, or a custom range |
| 12 Import | `marksheet/history/import/*` (template, upload, preview, confirm, status, list, error-report), `marksheet/upload/` |
| 13 Alumni | `marksheet/history/alumni/search/` (ID, name, GR number, admission number, year, standard, division; no login needed) |
| 14 Unified history | `marksheet/history/student/complete-history/` (read only, built from the existing tables) |
| 15 Reports and exports | `history/report/*`, `competitive_exam/report/year/`, `sports_management/report/*`; CSV, XLSX and PDF via `format` |
| 16 Dashboards | `competitive_exam/dashboard/`, `sports_management/dashboard/`, `marksheet/history/dashboard/` |
| 17 Roles | 160 rows in `accounts/access_policy.py`; ownership rules in the services |
| 18 Academic year integration | Every year-bound model has `_year_path` and is covered by the closed-year guard; audited super-admin override |

## Live testing

No endpoint was exercised against a running server. Endpoint behaviour is covered by the automated tests (see FINAL_BACKEND_TEST_REPORT.md), which must pass in CI.
