# Batch 8: API coverage summary

All endpoints are `POST` and also available under `/api/v1/`. Every endpoint is listed in `accounts/access_policy.py`, and the batch 3 table test checks this. "Test" names the test in `scripts/test_batch8_academic.py` that calls the endpoint.

**Test execution: written, NOT executed** (Django could not be installed here; see BATCH_8.md §13).

| # | Endpoint | Status | Roles (policy group) | Test |
|---|---|---|---|---|
| 1 | `marksheet/year_create/` | Enhanced | ADMINS | `test_admin_creates_year_for_own_school`, `test_duplicate_year_is_refused_in_any_format`, `test_format_and_date_validation`, `test_superadmin_must_name_the_school` |
| 2 | `marksheet/year_retrieve/` | Unchanged | SCHOOL_ALL_READ | Covered by the batch 4 tests |
| 3 | `marksheet/year_retrieveAll/` | Enhanced (filters; same list reply) | SCHOOL_ALL_READ | `test_year_list_keeps_its_shape` |
| 4 | `marksheet/year_update/` | Enhanced | ADMINS | `test_status_cannot_be_changed_through_update`, `test_other_school_year_is_forbidden` |
| 5 | `marksheet/year_delete/` | Enhanced (soft delete; refuses current or closed years) | ADMINS | `test_current_year_cannot_be_soft_deleted` |
| 6 | `marksheet/year_current/` | Enhanced (`school_id`) | EVERYONE_READ | `test_one_current_year_per_school` |
| 7 | `marksheet/year_set_current/` | Enhanced (lock; OPEN only) | ADMINS | `test_one_current_year_per_school`, `test_only_open_year_can_be_current` |
| 8 | `marksheet/year_open/` | New | ADMINS | `test_only_open_year_can_be_current`, `test_invalid_transitions` |
| 9 | `marksheet/year_close/` | New | ADMINS | `test_close_needs_confirmation_and_decisions`, `test_close_archive_and_reopen`, `test_pending_marks_must_be_acknowledged` |
| 10 | `marksheet/year_archive/` | New | ADMINS | `test_close_archive_and_reopen`, `test_invalid_transitions` |
| 11 | `marksheet/year_reopen/` | New | SUPERADMIN_ONLY | `test_close_archive_and_reopen` |
| 12 | `marksheet/year_summary/` | New | STAFF_READ | `test_summary` |
| 13 | `school_class/year/create/` | New | ADMINS | `test_create_year_classroom`, `test_teacher_from_another_school_is_refused` |
| 14 | `school_class/year/list/` | New | STAFF_READ | `test_lists_standards_divisions_counts`, `test_teacher_sees_only_assigned_classrooms` |
| 15 | `school_class/year/standards/` | New | STAFF_READ | `test_lists_standards_divisions_counts` |
| 16 | `school_class/year/divisions/` | New | STAFF_READ | `test_lists_standards_divisions_counts` |
| 17 | `school_class/year/copy_previous/` | New | ADMINS | `test_copy_previous_year` |
| 18 | `school_class/year/student_count/` | New | STAFF_READ | `test_lists_standards_divisions_counts` |
| 19 | `school_class/create_classroom/` | Enhanced (`2025-26` = `2025-2026` duplicate check) | ADMINS | `test_same_class_in_another_year_is_fine_but_not_twice_in_one_year` |
| 20 | `school_class/update_classroom/` | Enhanced (duplicate check; closed-year 409) | ADMINS | Same test, plus `test_legacy_classroom_update_is_refused_and_rolled_back` |
| 21 | `student_prof/enrollment/create/` | New | ADMINS | `test_create_and_duplicates`, `test_roll_number_unique_in_classroom`, `test_classroom_must_belong_to_the_year_and_school` |
| 22 | `student_prof/enrollment/retrieve/` | New | SCHOOL_ALL_READ | `test_other_school_admin_sees_nothing` |
| 23 | `student_prof/enrollment/update/` | New | ADMINS | `test_enrollment_of_a_closed_year_cannot_change` |
| 24 | `student_prof/enrollment/list/` | New | STAFF_READ | `test_list_filters_and_pagination`, `test_teacher_reads_only_assigned_classes` |
| 25 | `student_prof/enrollment/history/` | New | SCHOOL_ALL_READ | `test_history_and_current_for_the_student_only` |
| 26 | `student_prof/enrollment/current/` | New | SCHOOL_ALL_READ | `test_history_and_current_for_the_student_only` |
| 27 | `student_prof/enrollment/bulk-create/` | New | ADMINS | `test_bulk_create_is_all_or_nothing` |
| 28 | `student_prof/enrollment/transfer-division/` | New | ADMINS | `test_transfer_division` |
| 29 | `student_prof/promotion/eligible-students/` | New | ADMINS | `test_eligible_history_summary` |
| 30 | `student_prof/promotion/preview/` | New | ADMINS | `test_preview_writes_nothing` |
| 31 | `student_prof/promotion/create/` | New | ADMINS | `test_no_automatic_pass_without_results_or_decision`, `test_promote_with_verified_results`, `test_idempotent_and_conflicting_repeats`, `test_target_year_must_be_later_and_class_consistent`, `test_leave_keeps_history_and_turns_login_off`, `test_roles`, `test_closed_source_year_cannot_be_promoted` |
| 32 | `student_prof/promotion/bulk/` | New | ADMINS | `test_bulk_is_all_or_nothing` |
| 33 | `student_prof/promotion/classroom/` | New | ADMINS | `test_whole_classroom_with_legacy_student_and_renumbering` |
| 34 | `student_prof/promotion/history/` | New | SCHOOL_ALL_READ | `test_eligible_history_summary` |
| 35 | `student_prof/promotion/summary/` | New | STAFF_READ | `test_eligible_history_summary` |
| 36 | `student_prof/promote/` (batch 4) | Same body and reply; now ADMINS only; also writes history | ADMINS | `test_legacy_promote_also_records_history`, batch 4 `test_teachers_cannot_promote` |
| 37 | `student_prof/enrollment_history/` (batch 4) | Unchanged | SCHOOL_ALL_READ | Batch 4 tests |
| 38 | `student_addmission/admission_delete/` | Enhanced (409 when a student profile exists) | ADMINS | `test_admission_with_student_is_not_deleted` |
| 39 | `marksheet/marksheet_update/` (existing) | Closed year: 409 and rollback (guard) | TEACHER_WRITE | `test_marks_of_a_closed_year_cannot_change` |

Totals:
- **26 new endpoints:** 5 academic year, 6 year-wise classroom, 8 enrollment, 7 promotion.
- **11 existing endpoints changed:** rows 1, 3–7, 19, 20, 36, 38 and 39. Their reply shape is unchanged.
- **2 unchanged:** rows 2 and 37.

The Postman collection (`postman/`) has 33 batch 8 requests plus a login request that sets `{{access_token}}`. It covers every new endpoint and every academic-year endpoint.
