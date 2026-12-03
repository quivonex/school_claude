# Final backend test report (Batches 1–9)

## 1. Summary
| Scope | Status |
|---|---|
| Batches 1–8 | **Verified.** GitHub CI run #3 on commit `28f411c` passed: lint, all tests, `makemigrations --check`, MySQL `migrate`, `check --deploy` |
| Batch 9 | **Not verified yet.** It was written in an environment without Django (package installs blocked). The Django commands below have **not** been executed for Batch 9 |

Batch 9 must not be treated as verified until CI passes on the commit that contains it.

## 2. Commands
| Command | Batch 9 result |
|---|---|
| `ruff check --select F821,E9 .` (the CI lint) | **Passed** (local) |
| `ruff check --select F` on every new Batch 9 module and test | **Passed** (local) |
| `python -m compileall` on the whole project | **Passed** (local) |
| Static check: every URL of the 3 changed URL modules has exactly one access-policy row, and every row a URL | **Passed** (local script) |
| `python manage.py check` | **Not executed** (Django not installable here) |
| `python manage.py makemigrations --check --dry-run` | **Not executed** |
| `python manage.py migrate --plan` | **Not executed** |
| `python scripts/run_tests.py --check-migrations` | **Not executed** |
| GitHub CI on the Batch 9 commit | **Pending.** It runs when the branch is pushed |

Run on a development machine (SQLite tests; MySQL only on an authorized development database):

```bash
pip install -r requirements.txt          # adds openpyxl
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py migrate --plan
python scripts/run_tests.py --check-migrations
```

## 3. Automated tests
| Module | Tests | Status |
|---|---|---|
| test_batch1_accounts | 28 | passed in CI (28f411c) |
| test_batch1_register | 12 | passed in CI |
| test_batch1_role_logins | 30 | passed in CI |
| test_batch1_storage | 9 | passed in CI |
| test_batch2_auth_required | 4 | passed in CI. Also covers the Batch 9 URLs once run: every route needs a JWT and is in the role table |
| test_batch2_public_and_actor | 19 | passed in CI |
| test_batch3_access | 24 | passed in CI. Its table test checks all 160 new policy rows |
| test_batch4_rollover | 20 | passed in CI |
| test_batch5_security | 29 | passed in CI |
| test_batch6_data | 22 | passed in CI |
| test_batch7_platform | 33 | passed in CI. Includes the Swagger schema build, which now includes the Batch 9 views |
| test_batch8_academic | 58 | passed in CI (Batch 8 regression) |
| **test_batch9_competitive** | **17** | **written, not executed** |
| **test_batch9_sports** | **16** | **written, not executed** |
| **test_batch9_history** | **16** | **written, not executed** |
| **Total** | **337** | 288 passed in CI, 49 new pending |

### What the Batch 9 tests cover
- **Competitive exams:**
  - master creation and duplicate code; exam date, standard and marks validation; duplicate exam;
  - status transitions; the same exam in two years with history kept;
  - cross-school 403; closed-year 409.
- **Competitive registrations:**
  - eligibility (standard, other school) and duplicate registration;
  - teacher-coordinator registration needs approval, and a non-coordinator gets 403;
  - bulk registration is all or nothing (also by classroom);
  - fee rules (reference, date and exact amount; admin only) and approval blocked while the fee is pending;
  - hall ticket generation, the student's own download (PDF), and another student's 403.
- **Competitive results:**
  - marks validation; coordinator-only marks entry;
  - totals, percentage, qualification, school rank with the documented tie-break;
  - no student visibility before publication; verify, then publish (exam must be COMPLETED);
  - marks locked after publication; merit list order; the student's own result only; student history;
  - correction with a reason (version, revision snapshot, ranks recalculated, others' revisions; teacher 403);
  - external ranks need a reference.
- **Competitive certificates and reports:**
  - certificate upload (PDF signature checked, `.exe` refused); duplicate certificate number;
  - own download, another student's 403;
  - dashboard counts; null (not 0) for missing results; CSV export; student 403.
- **Sports grounds and bookings:**
  - sport and ground creation, duplicate codes, squad-size rule, supported sports;
  - overlapping bookings refused, back-to-back allowed, invalid times;
  - a PENDING teacher booking is checked again on confirmation;
  - maintenance window and UNAVAILABLE ground refused;
  - availability endpoint; calendar; utilization hours; student 403.
- **Sports teams:**
  - team category rules (division, external institution);
  - duplicate player, jersey clash, wrong-division student, non-coach 403, squad limit;
  - external teams cannot have students;
  - captain must be a member; roles set; removal keeps history and clears the captain.
- **Tournaments:**
  - duplicate team registration; wrong sport;
  - approval needs a confirmed roster;
  - a team cannot play itself; double-booked team; taken ground.
- **Matches and results:**
  - league fixtures; score validation (negative, winner with the lower score, draw with a winner, winner not in the match, missing score);
  - DRAFT results not counted in standings; teacher cannot publish; publish needs verification;
  - draw points in standings; match completed;
  - correction keeps the old version;
  - cricket wickets and overs; badminton sets (tied set refused, sets won counted);
  - knockout fixture with a bye (seed 1 advances) and no duplicate generation.
- **Awards and achievements:**
  - winners must be approved participants; duplicate WINNER refused; shared position allowed; winner report; teacher 403;
  - individual external achievement; student history (own; another student's 403); cross-school 403.
- **Historical results:**
  - grading scheme required;
  - results calculated from MarksEntry (percentage, grade, PASS, rank, class snapshot);
  - missing marks give PENDING and the verification refusal; FAIL and absent subjects;
  - class-teacher-only finalization; teacher cannot publish; finalization never overwrites published results.
- **Historical publication and search:**
  - students see only their own published results; another student's 403;
  - the unified history contains every section;
  - results unchanged after promotion and still found under the old year and standard;
  - correction history (version, snapshot, changed fields);
  - closed year: admin 409, super admin correction allowed and audited.
- **Historical reports:**
  - merit list; pass statistics; an empty year is reported as unavailable (null), not 0;
  - 5-year comparison;
  - CSV export with subject columns; teacher export 403; cross-school 403.
- **Alumni and marksheets:**
  - alumni search by GR number (exit type, results on record), active students excluded, teacher 403;
  - marksheet upload versioning, fake PDF refused, own download, another student's 403.
- **Historical import:**
  - template download;
  - unknown student, formula, unknown year and missing marks reported per row; nothing imported before confirmation;
  - preview counts; confirm once (PARTIALLY_COMPLETED); imported results are DRAFT and IMPORTED;
  - the same file refused; error report; an existing result is skipped, not overwritten;
  - enrollment history import; closed-year import refused for an admin and the override refused for a non-super-admin;
  - migration modules importable.

## 4. Not covered by automated tests
- **True parallel requests.** SQLite in the test suite serializes them. The row-lock code (`select_for_update`) takes effect on MySQL, and the unique constraints are the second line of defence.
- **Excel (.xlsx) upload parsing.** The CSV path is tested. The Excel path uses `openpyxl` and is exercised only manually.
- **Real S3.** Tests use Django's in-memory storage, as for Batches 1–8.
- **Migrations on a copy of production data.**
