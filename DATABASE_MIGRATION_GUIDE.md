# Database migration guide (Batches 8 and 9)

## Migrations in order
| Batch | Migration | What it does |
|---|---|---|
| 8 | `marksheet/0005`, `0006` | Academic-year lifecycle columns. A duplicate check, then unique (school, year_range) |
| 8 | `school_classroom/0004`, `0005` | Classroom to academic year link (backfilled). A duplicate check, then a unique classroom per year |
| 8 | `student_profile/0005`, `0006` | Enrollment columns and promotion history. Enrollment year links backfilled |
| 8 | `feeStucture/0004` | CASCADE to PROTECT on the fee year (no SQL) |
| 9 | `marksheet/0007_batch9_historical_results` | 6 new tables: grading schemes, import jobs, final results, subjects, revisions, marksheet documents |
| 9 | `competitive_exam/0001_initial` | 8 new tables |
| 9 | `sports_management/0001_initial` | 16 new tables (plus the ground-to-sport M2M table) |

The Batch 9 migrations only **create tables**. They do not touch existing tables, columns, primary keys or rows. All constraints are plain unique constraints (MySQL compatible), and every index name is at most 30 characters.

## Production procedure (only with explicit authorization)
```bash
# 1. backup
mysqldump --single-transaction --routines --triggers school_db > backup_$(date +%F).sql
# 2. data report (read only): duplicate years / classrooms, unlinked rows
python manage.py academic_year_report
# 3. review the plan
python manage.py migrate --plan
# 4. apply
python manage.py migrate
# 5. optional: link classrooms / enrollments created meanwhile
python manage.py academic_year_report --link
```

If a Batch 8 pre-check stops the migration (duplicates):
1. Fix the listed rows by hand.
2. Run `migrate` again.

Nothing is merged or deleted automatically.

## Rollback
- **Batch 9 only:**

  ```bash
  python manage.py migrate competitive_exam zero
  python manage.py migrate sports_management zero
  python manage.py migrate marksheet 0006
  ```

  This drops only the Batch 9 tables, and their data with them, so restore the backup if you need that data again. Then remove `competitive_exam` and `sports_management` from `INSTALLED_APPS` and `school_attendance/urls.py`, or deploy the previous release.
- **Batch 8:** see BATCH_8.md section 3.

## Cascade review
| Relation | Rule |
|---|---|
| Every Batch 9 row to its academic year, student, exam, team, tournament or result | PROTECT, so a referenced row cannot be deleted |
| Batch 9 rows to the school | CASCADE, the same as every existing school-owned table |
| Optional references (enrollment snapshot, coach, captain, booking of a match) | SET_NULL |
| `FinalAcademicResultSubject` to its result | CASCADE. Results are never deleted by any API, and the closed-year guard blocks deletes in closed years |
| Revision rows | PROTECT, and never updated |

Students are never deleted by any API (Batch 8). DPDP erasure anonymizes instead (Batch 7).
