# Historical data import guide (Batch 9)

Use this to load results and records from earlier years (for example 2016-2017 onwards) from CSV or Excel files. The import validates everything first and changes nothing until you confirm it.

## 1. Before importing
1. **Create the academic year** if it does not exist (`POST marksheet/year_create/`, e.g. `{"year_range": "2016-2017"}`). The import never creates years.
2. **Academic results:**
   - Create the examination for that year with the existing exam APIs (e.g. "Final 2017"). An `ANNUAL` row needs no examination.
   - Make sure a grading scheme exists (`marksheet/history/grading/create/`, mark one `is_default`).
3. **Students:** every student must already exist in the school. Use `student_id` or `gr_number` (the register number).
4. **Competitive results** need the competitive exam of that year. **Sports winners** need the tournament (and the team) of that year, or an `external_reference` for an achievement outside a tournament.

## 2. Templates
Download from `POST marksheet/history/import/template/` with `{"import_type": "...", "format": "csv" | "xlsx"}`, or use the files in `docs/import_templates/`. The import types are `ACADEMIC_RESULTS`, `ENROLLMENT_HISTORY`, `COMPETITIVE_RESULTS` and `SPORTS_WINNERS`.

| Type | One row per | Required columns |
|---|---|---|
| ACADEMIC_RESULTS | Subject of a student's result | `standard`, `subject_name`, `maximum_marks`, plus `student_id` or `gr_number` |
| ENROLLMENT_HISTORY | Student and year | `standard`, `division`, plus `student_id` or `gr_number` |
| COMPETITIVE_RESULTS | Student and exam | `exam_code`, plus `student_id` or `gr_number` |
| SPORTS_WINNERS | Award | `award_category`, `award_date`, plus `team_code` or the student |

Also needed:
- **`academic_year`:** in every row, unless the upload names `academic_year_id` (then every row must be that year).
- **ACADEMIC_RESULTS:** `obtained_marks` unless `is_absent` is TRUE; `examination_name` unless the `result_type` is ANNUAL.
- **COMPETITIVE_RESULTS:** `external_result_reference` when any taluka, district, state or national rank is given.
- **SPORTS_WINNERS:** `external_reference` when there is no `tournament_code`.

Formats: dates as `YYYY-MM-DD`; booleans as `TRUE` / `FALSE`; years like `2016-2017` (`2016-17` is accepted).

## 3. Steps
1. **Upload** (multipart) to `POST marksheet/history/import/upload/`:
   - Send `import_type`, `file`, and optionally `academic_year_id`.
   - The reply shows `valid_rows`, `invalid_rows` and the first errors.
   - Status VALIDATED means at least one row is valid; FAILED means none is.
2. **Preview** with `POST marksheet/history/import/preview/` and `{"id": <job>}`:
   - The valid rows, each with `action` CREATE or SKIP_EXISTS.
   - The row errors, as row number, field and message.
3. **Fix** the invalid rows in your file and upload it again (a changed file is a new import). You can also confirm the valid rows now and import the corrected rows later in a smaller file.
4. **Confirm** with `POST marksheet/history/import/confirm/` and `{"id": <job>, "grading_scheme_id": 1?}`:
   - Imports the valid rows, once only.
   - Status COMPLETED means every row was imported. PARTIALLY_COMPLETED means some rows were skipped or invalid. FAILED means nothing was imported.
5. **Check** with `import/status/` and `import/list/` (history), and `import/error-report/` (CSV of every row error).
6. **Publish:** imported academic and competitive results are **DRAFT**. Verify and publish them with the normal APIs. For example, `marksheet/history/result/verify/` and `result/publish/` with `{"academic_year_id": ..., "import_job_id": <job>}`.

## 4. Safety rules
- **Files:**
  - Only `.csv` (UTF-8) and `.xlsx`, at most 5 MB and 5000 data rows.
  - Excel formulas are refused.
  - Text cells starting with `=`, `+`, `-` or `@` are refused (spreadsheet formula injection).
  - Exports put a leading `'` in front of such text.
- **The same file cannot be imported twice:** the SHA-256 of the content is checked per school and import type.
- **Existing records are never overwritten:**
  - A result for the same student, year and exam is skipped.
  - So is an enrollment for the same student and year, a competitive result for the same student and exam, and an identical award.
- **Nothing is invented:**
  - An unknown student, year, exam, tournament or team is a row error.
  - Empty marks stay empty.
  - If the file gives an official historical grade or result status, it is kept as recorded. Otherwise both are calculated from the grading scheme.
- **Closed academic years:** only a SUPERADMIN can import into one. They must send `allow_closed_year=true` and an `override_reason` of at least 10 characters. Both are stored on the import job, and the year stays closed.
- **Audit:** every job keeps the source file (private storage), its hash, who uploaded and confirmed it, the counts, the row errors and the completion time.

## 5. Scanned marksheets
Old printed marksheets can be stored without typing the marks: `POST marksheet/history/marksheet/upload/` (multipart: `academic_year_id`, `student_id`, `file`; PDF, JPG or PNG up to 10 MB). Each upload becomes a new version, and the previous ones are kept. Structured marks are **never** read from a PDF automatically. Type them or import them as above, then verify them.
