"""
Batch 3 - who may call which endpoint.

ONE line per endpoint: "url": ROLE_GROUP. Edit this table to change access.
Checked by accounts.utils.RolePolicyPermission (set as a default permission in
settings.py), so views need no permission code.

Not listed here (they set permission_classes themselves):
  - public endpoints (AllowAny, see BATCH_2.md)
  - /auth/* endpoints, legacy login URLs
  - super admin management (IsSuperAdmin): superuser/superadmin/*, school/adm_profile/,
    superuser/Treporting-request/update/

SUPERADMIN can always call everything. An endpoint missing from this table is
refused (403), and scripts/test_batch3_access.py fails, so every new URL must be
added here.
"""

SUPERADMIN, ADMIN, TEACHER, STUDENT, STAFF, DRIVER = (
    'SUPERADMIN', 'ADMIN', 'TEACHER', 'STUDENT', 'STAFF', 'DRIVER')

# ---- role groups -----------------------------------------------------------
SUPERADMIN_ONLY = (SUPERADMIN,)
ADMINS = (SUPERADMIN, ADMIN)                       # school admin (own school only)
STAFF_READ = ADMINS + (TEACHER, STAFF)             # read school data
SCHOOL_ALL_READ = STAFF_READ + (STUDENT,)          # + students (their own data only)
EVERYONE_READ = SCHOOL_ALL_READ + (DRIVER,)        # + drivers
EVERYONE = EVERYONE_READ
TEACHER_WRITE = ADMINS + (TEACHER,)                # teacher writes own records
STAFF_WRITE = ADMINS + (STAFF,)                    # clerk / librarian / security / kitchen
SCHOOL_WRITE = ADMINS + (TEACHER, STAFF)
STUDENT_WRITE = ADMINS + (STUDENT,)
DRIVER_WRITE = ADMINS + (DRIVER,)

# Body keys that hold a SCHOOL id for specific endpoints (besides school / school_id).
SCHOOL_ID_KEYS_BY_URL = {
    'school/school_update/': ('id',),
    'school/school_retrive/': ('id',),
}

POLICY = {

    # ---- school_profile ----------------------------------------------
    'school/trust_create/':                SUPERADMIN_ONLY,
    'school/trust_retrive/':               STAFF_READ,
    'school/trust_update/':                SUPERADMIN_ONLY,
    'school/school_create/':               SUPERADMIN_ONLY,
    'school/school_retrive/':              STAFF_READ,
    'school/school_update/':               ADMINS,
    'school/adm_profile_retrive/':         ADMINS,
    'school/adm_filter/':                  ADMINS,
    'school/adm_update/':                  ADMINS,
    'school/notice/create/':               ADMINS,
    'school/notice/update/':               ADMINS,
    'school/notice/get/':                  SCHOOL_ALL_READ,
    'school/notice/list/':                 STAFF_READ,
    'school/notice/getByRole/':            SCHOOL_ALL_READ,
    'school/notice/filter/':               STAFF_READ,
    'school/notice/retrive_id/':           SCHOOL_ALL_READ,
    'school/role/save/':                   ADMINS,
    'school/role/retrieve/':               EVERYONE_READ,
    'school/visitor/create/':              STAFF_WRITE,
    'school/visitor/update/':              STAFF_WRITE,
    'school/visitor/retrieve/':            STAFF_READ,
    'school/visitor/list/':                STAFF_READ,
    'school/visitor/filter/':              STAFF_READ,
    'school/tour-create/':                 TEACHER_WRITE,
    'school/tour-update/':                 TEACHER_WRITE,
    'school/tour-retrieve/':               STAFF_READ,
    'school/tour-list/':                   STAFF_READ,
    'school/tour-list-teacher/':           STAFF_READ,
    'school/tour-filter/':                 STAFF_READ,
    'school/donation/create/':             ADMINS,
    'school/donation/update/':             ADMINS,
    'school/donation/retrieve/':           ADMINS,
    'school/donation/list/':               ADMINS,
    'school/create/time-master/':          ADMINS,
    'school/retrieve/time-master/':        STAFF_READ,
    'school/update/time-master/':          ADMINS,
    'school/list/time-master/':            SCHOOL_ALL_READ,
    'school/retrieve/time-master_by_day/': SCHOOL_ALL_READ,
    'school/create/break-time/':           ADMINS,
    'school/retrieve/break-time/':         STAFF_READ,
    'school/update/break-time/':           ADMINS,
    'school/list/break-time/':             SCHOOL_ALL_READ,
    'school/create/period/':               ADMINS,
    'school/retrieve/period/':             STAFF_READ,
    'school/update/period/':               ADMINS,
    'school/list/period/':                 SCHOOL_ALL_READ,
    'school/leave_policy_create/':         ADMINS,
    'school/leave_policy_retrive/':        STAFF_READ,
    'school/leave_policy_retrive_role/':   STAFF_READ,
    'school/leave_policy_update/':         ADMINS,
    'school/leave_policy_retriveAll/':     STAFF_READ,

    # ---- school_classroom --------------------------------------------
    'school_class/create_classroom/':       ADMINS,
    'school_class/retrieve_classroom/':     SCHOOL_ALL_READ,
    'school_class/retrieve_all_classroom/': STAFF_READ,
    'school_class/update_classroom/':       ADMINS,
    'school_class/classroom_filter/':       STAFF_READ,
    'school_class/retrive_std/':            STAFF_READ,
    'school_class/retrive_div/':            STAFF_READ,
    'school_class/retrive_roll_num/':       STAFF_READ,
    'school_class/event_create/':           ADMINS,
    'school_class/event_retrieve/':         SCHOOL_ALL_READ,
    'school_class/event_update/':           ADMINS,
    'school_class/event_retrieveAll/':      SCHOOL_ALL_READ,
    'school_class/event_softdelete/':       ADMINS,
    'school_class/event_filters/':          STAFF_READ,

    # ---- school_class_teacher ----------------------------------------
    'teacher_profile/teacher_create/':                  ADMINS,
    'teacher_profile/teacher_retrieve/':                STAFF_READ,
    'teacher_profile/teacher_update/':                  ADMINS,
    'teacher_profile/teacher_delete/':                  ADMINS,
    'teacher_profile/teacher_document_upload/':         ADMINS,
    'teacher_profile/teacher_document_retrieve/':       STAFF_READ,
    'teacher_profile/teachers-by-school/':              STAFF_READ,
    'teacher_profile/Teacher/filter/':                  STAFF_READ,
    'teacher_profile/retrieveAll_teacher_name/':        STAFF_READ,
    'teacher_profile/School_retrieveAll_teacher_name/': STAFF_READ,
    'teacher_profile/teacher_payment/create/':          ADMINS,
    'teacher_profile/teacher_payment/retrieve/':        ADMINS,
    'teacher_profile/teacher_payment/update/':          ADMINS,
    'teacher_profile/teacher_payment/delete/':          ADMINS,
    'teacher_profile/teacher_payment_report/create/':   ADMINS,
    'teacher_profile/teacher_report/create/':           ADMINS,

    # ---- school_brochure ---------------------------------------------
    'school_brochure/add_brochure_adm_approve/':      ADMINS,
    'school_brochure/add_brochure_adm_approve_list/': ADMINS,
    'school_brochure/add_brochure_adm_pending/':      STAFF_READ,
    'school_brochure/retrieve_brochure_all/':         STAFF_READ,
    'school_brochure/retrieve_single/':               STAFF_READ,
    'school_brochure/update_brochure/':               ADMINS,
    'school_brochure/brochure_filter/':               STAFF_READ,
    'school_brochure/delete_brochure/':               ADMINS,
    'school_brochure/payment_retrieve_ID/':           STAFF_READ,
    'school_brochure/payment_update_list/':           ADMINS,
    'school_brochure/payment_retrieveAll/':           STAFF_READ,
    'school_brochure/pf_deduction/create/':           ADMINS,
    'school_brochure/pf_deduction/retrieve/':         ADMINS,
    'school_brochure/pf_deduction/update/':           ADMINS,
    'school_brochure/pf_deduction/delete/':           ADMINS,
    'school_brochure/broucherFee_create/':            ADMINS,
    'school_brochure/broucherFee_update':             ADMINS,
    'school_brochure/broucherFee_retrieveAll/':       STAFF_READ,

    # ---- teachar_attendance ------------------------------------------
    'teach_atte/tech_att_create/':           TEACHER_WRITE,
    'teach_atte/tech_att_retrive_by_date/':  STAFF_READ,
    'teach_atte/tech_att_update/':           TEACHER_WRITE,
    'teach_atte/tech_att_retrive_by_month/': STAFF_READ,
    'teach_atte/tech_att_filter/':           STAFF_READ,
    'teach_atte/tech_att_retrive_all/':      STAFF_READ,

    # ---- school_leave_calendar ---------------------------------------
    'school_leave_cal/create/':             ADMINS,
    'school_leave_cal/retrieve/':           SCHOOL_ALL_READ,
    'school_leave_cal/retrieve_all/':       SCHOOL_ALL_READ,
    'school_leave_cal/update/':             ADMINS,
    'school_leave_cal/soft_delete/':        ADMINS,
    'school_leave_cal/schoolLeave_filter/': STAFF_READ,

    # ---- student_addmission ------------------------------------------
    'student_addmission/admission_retrieve/':     STAFF_READ,
    'student_addmission/admission_update/':       ADMINS,
    'student_addmission/admission_delete/':       ADMINS,
    'student_addmission/admission_retrieve_All/': STAFF_READ,

    # ---- student_profile ---------------------------------------------
    'student_prof/student_profile_create/':   ADMINS,
    'student_prof/student_retrieve/':         SCHOOL_ALL_READ,
    'student_prof/student_prof_retrive/':     SCHOOL_ALL_READ,
    'student_prof/student_update/':           ADMINS,
    'student_prof/student_retrieveall/':      STAFF_READ,
    'student_prof/student_retrievebyGender/': STAFF_READ,
    'student_prof/student_filter/':           STAFF_READ,
    'student_prof/generate_student_qr/':      SCHOOL_ALL_READ,
    'student_prof/generate_student_br/':      SCHOOL_ALL_READ,
    'student_prof/generate-roll-number/':     ADMINS,
    'student_prof/generate-bonafide/':        STAFF_READ,
    'student_prof/former_bonafide_filter/':   STAFF_READ,
    'student_prof/bonafide_filter/':          STAFF_READ,
    'student_prof/create-bonafide/':          ADMINS,
    'student_prof/get_student_by_std_div/':   STAFF_READ,
    'student_prof/generate-TC/':              STAFF_READ,
    'student_prof/generate-RollNo/':          ADMINS,
    'student_prof/getSchoolData/':            SCHOOL_ALL_READ,
    'student_prof/foodlog/create/':           SCHOOL_WRITE,
    'student_prof/foodlog/update/':           SCHOOL_WRITE,
    'student_prof/foodlog/retrieve/':         STAFF_READ,
    'student_prof/foodlog/login/':            STAFF_READ,

    # ---- student_attendance ------------------------------------------
    'student_attendance/mark_attendance/':         TEACHER_WRITE,
    'student_attendance/retrieve_attendance/':     SCHOOL_ALL_READ,
    'student_attendance/student_att_retrive_all/': STAFF_READ,
    'student_attendance/student_filter/':          STAFF_READ,
    'student_attendance/student_att_by_std_div/':  STAFF_READ,
    'student_attendance/attendance/summary/':      SCHOOL_ALL_READ,

    # ---- teachar_student_leave_app -----------------------------------
    'leave_app/create/':                 TEACHER_WRITE,
    'leave_app/retrieve/':               STAFF_READ,
    'leave_app/update/':                 TEACHER_WRITE,
    'leave_app/pending_requests/':       STAFF_READ,
    'leave_app/leave_approval/':         ADMINS,
    'leave_app/leave_list/':             STAFF_READ,
    'leave_app/teacher_leave_filter/':   STAFF_READ,
    'leave_app/student_lev_create/':     STUDENT_WRITE,
    'leave_app/leave_retrieve_teacher/': STAFF_READ,
    'leave_app/leave_retrieve_student/': SCHOOL_ALL_READ,
    'leave_app/leave_approve/':          TEACHER_WRITE,
    'leave_app/student_leave_filter/':   STAFF_READ,

    # ---- school_contact_us -------------------------------------------
    'school_contact_us/contact_us_create/': ADMINS,
    'school_contact_us/contact_us_update/': ADMINS,
    'school_contact_us/contact_us_delete/': ADMINS,

    # ---- school_homework ---------------------------------------------
    'school_homework/subject_create/':                 ADMINS,
    'school_homework/subject_retrieve/':               SCHOOL_ALL_READ,
    'school_homework/subject_update/':                 ADMINS,
    'school_homework/subject_delete/':                 ADMINS,
    'school_homework/subject_retrieveAll/':            SCHOOL_ALL_READ,
    'school_homework/subject_filter/':                 STAFF_READ,
    'school_homework/homework_create/':                TEACHER_WRITE,
    'school_homework/homework_retrieveAll/':           STAFF_READ,
    'school_homework/homework_retrieve_id/':           SCHOOL_ALL_READ,
    'school_homework/homework_retrieve_classroom_id/': SCHOOL_ALL_READ,
    'school_homework/homework_retrieve_teacher_id/':   STAFF_READ,
    'school_homework/homework_update/':                TEACHER_WRITE,
    'school_homework/homework_filter/':                STAFF_READ,
    'school_homework/teacher-subject/create/':         ADMINS,
    'school_homework/teacher-subject/all/':            STAFF_READ,
    'school_homework/teacher-subject/retrieve/':       STAFF_READ,
    'school_homework/teacher-subject/retrieve_class/': SCHOOL_ALL_READ,
    'school_homework/teacher-subject/update/':         ADMINS,
    'school_homework/timetable/create/':               ADMINS,
    'school_homework/timetable/update/':               ADMINS,
    'school_homework/timetable/retrive/':              SCHOOL_ALL_READ,
    'school_homework/timetable/retrive_id/':           SCHOOL_ALL_READ,
    'school_homework/timetable/retrive_teacher/':      STAFF_READ,
    'school_homework/timetable/list/':                 STAFF_READ,
    'school_homework/timetable/list/App/':             SCHOOL_ALL_READ,

    # ---- update_app --------------------------------------------------
    'update_app/create/':                SUPERADMIN_ONLY,
    'update_app/create_student_update/': SUPERADMIN_ONLY,
    'update_app/create_driver_update/':  SUPERADMIN_ONLY,
    'update_app/save-fcm-token/':        EVERYONE,

    # ---- school_emergency_numbers ------------------------------------
    'school_help/help_num_create/':  ADMINS,
    'school_help/help_num_retrive/': SCHOOL_ALL_READ,
    'school_help/help_num_update/':  ADMINS,
    'school_help/help_num_delete/':  ADMINS,

    # ---- bus ---------------------------------------------------------
    'school_bus/bus_create/':                        ADMINS,
    'school_bus/bus_retrieve/':                      EVERYONE_READ,
    'school_bus/bus_update/':                        ADMINS,
    'school_bus/bus_delete/':                        ADMINS,
    'school_bus/bus_retrieveAll_by_school/':         STAFF_READ,
    'school_bus/bus_filter/':                        STAFF_READ,
    'school_bus/driver_create/':                     ADMINS,
    'school_bus/driver_retrieve/':                   EVERYONE_READ,
    'school_bus/driver_update/':                     ADMINS,
    'school_bus/driver_delete/':                     ADMINS,
    'school_bus/driver_retrieveAll_by_school/':      STAFF_READ,
    'school_bus/driver_buses/':                      EVERYONE_READ,
    'school_bus/driver_filter/':                     STAFF_READ,
    'school_bus/route_create/':                      ADMINS,
    'school_bus/route_retrieve/':                    EVERYONE_READ,
    'school_bus/route_update/':                      ADMINS,
    'school_bus/route_delete/':                      ADMINS,
    'school_bus/route_retrieveAll/':                 EVERYONE_READ,
    'school_bus/route_filter/':                      STAFF_READ,
    'school_bus/busstop_create/':                    ADMINS,
    'school_bus/busstop_retrieve/':                  EVERYONE_READ,
    'school_bus/busstop_update/':                    ADMINS,
    'school_bus/busstop_delete/':                    ADMINS,
    'school_bus/busstop_retrieveAll/':               EVERYONE_READ,
    'school_bus/busstop_filter/':                    STAFF_READ,
    'school_bus/buslocation_create/':                DRIVER_WRITE,
    'school_bus/buslocation_retrieve/':              EVERYONE_READ,
    'school_bus/buslocation_retrieve_busid/':        EVERYONE_READ,
    'school_bus/buslocation_update/':                DRIVER_WRITE,
    'school_bus/buslocation_delete/':                ADMINS,
    'school_bus/buslocation_filter/':                STAFF_READ,
    'school_bus/buslocation_retrieveAll_by_school/': STAFF_READ,
    'school_bus/driver_atte_create/':                DRIVER_WRITE,
    'school_bus/driver_atte_retrive_by_date/':       EVERYONE_READ,
    'school_bus/driver_atte_update/':                DRIVER_WRITE,
    'school_bus/driver_atte_retrive_by_month/':      EVERYONE_READ,
    'school_bus/driver_attendance_filter/':          STAFF_READ,

    # ---- items -------------------------------------------------------
    'item/items_create/':         STAFF_WRITE,
    'item/items_name_retrieve/':  STAFF_READ,
    'item/stock_create/':         STAFF_WRITE,
    'item/waste_create/':         STAFF_WRITE,
    'item/items_retrive/':        STAFF_READ,
    'item/item_update/':          STAFF_WRITE,
    'item/item_use/':             STAFF_WRITE,
    'item/item_used_data/':       STAFF_READ,
    'item/item_month_used_data/': STAFF_READ,
    'item/stock_retrieve/':       STAFF_READ,
    'item/monthly_stock_pdf/':    STAFF_READ,
    'item/item_filter/':          STAFF_READ,
    'item/item_monthly_filter/':  STAFF_READ,
    'item/Daymenu/create/':       STAFF_WRITE,
    'item/Daymenu/update/':       STAFF_WRITE,
    'item/Daymenu/retrieve/':     SCHOOL_ALL_READ,
    'item/Daymenu/retrieve_All/': SCHOOL_ALL_READ,

    # ---- marksheet ---------------------------------------------------
    'marksheet/exam_create/':             ADMINS,
    'marksheet/exam_retrieve/':           SCHOOL_ALL_READ,
    'marksheet/exam_retrieveAll/':        SCHOOL_ALL_READ,
    'marksheet/exam_retrieveAllBYyear/':  SCHOOL_ALL_READ,
    'marksheet/exam_update/':             ADMINS,
    'marksheet/examsub_create/':          ADMINS,
    'marksheet/examsub_retrieve/':        SCHOOL_ALL_READ,
    'marksheet/examsub_retrieveAll/':     SCHOOL_ALL_READ,
    'marksheet/examsub_update/':          ADMINS,
    'marksheet/examsub_delete/':          ADMINS,
    'marksheet/year_create/':             ADMINS,
    'marksheet/year_retrieve/':           SCHOOL_ALL_READ,
    'marksheet/year_retrieveAll/':        SCHOOL_ALL_READ,
    'marksheet/year_update/':             ADMINS,
    'marksheet/year_delete/':             ADMINS,
    'marksheet/marksheet_retrieveAll/':   STAFF_READ,
    'marksheet/marksheet_update/':        TEACHER_WRITE,
    'marksheet/get_student_marksheet/':   SCHOOL_ALL_READ,
    'marksheet/get_pdf_std_marksheet/':   SCHOOL_ALL_READ,
    'marksheet/timetable_create/':        ADMINS,
    'marksheet/timetable_retrieve/':      SCHOOL_ALL_READ,
    'marksheet/timetable_retrieveAll/':   SCHOOL_ALL_READ,
    'marksheet/timetable_update/':        ADMINS,
    'marksheet/examsub_retrieve_by_sub/': SCHOOL_ALL_READ,
    'marksheet/exam_timetable_filter/':   SCHOOL_ALL_READ,

    # ---- library -----------------------------------------------------
    'library/category/create/':        STAFF_WRITE,
    'library/category/update/':        STAFF_WRITE,
    'library/category/get-by-id/':     STAFF_READ,
    'library/category/get-by-school/': STAFF_READ,
    'library/category/delete/':        STAFF_WRITE,
    'library/book/create/':            STAFF_WRITE,
    'library/book/update/':            STAFF_WRITE,
    'library/book/get-by-id/':         SCHOOL_ALL_READ,
    'library/book/get-by-school/':     SCHOOL_ALL_READ,
    'library/book/delete/':            STAFF_WRITE,
    'library/book/filter/':            STAFF_READ,
    'library/issue/create/':           STAFF_WRITE,
    'library/issue/update/':           STAFF_WRITE,
    'library/issue/get-by-id/':        SCHOOL_ALL_READ,
    'library/issue/get-by-school/':    STAFF_READ,
    'library/issue/delete/':           STAFF_WRITE,
    'library/issue_filter/':           STAFF_READ,

    # ---- Daily_Teacher -----------------------------------------------
    'DT/dailyteacher/save/':             TEACHER_WRITE,
    'DT/dailyteacher/detail/':           STAFF_READ,
    'DT/dailyteacher/retriveByDate/':    STAFF_READ,
    'DT/dailyteacher/retriveByDatePDF/': STAFF_READ,
    'DT/dailyteacher/list/':             STAFF_READ,
    'DT/dailyteacher/delete/':           TEACHER_WRITE,
    'DT/dailyteacher/filter/':           STAFF_READ,

    # ---- superuser ---------------------------------------------------
    'superuser/Treporting-retrieveAll/':      SUPERADMIN_ONLY,
    'superuser/Treporting-request/retrieve/': SUPERADMIN_ONLY,
    'superuser/school_notice/create/':        SUPERADMIN_ONLY,
    'superuser/school_notice/update/':        SUPERADMIN_ONLY,
    'superuser/school_notice/retrieve/':      SCHOOL_ALL_READ,
    'superuser/school_notice/retrieveId/':    SCHOOL_ALL_READ,
    'superuser/school_notice/retrieveAll/':   SCHOOL_ALL_READ,
    'superuser/school_notice/delete/':        SUPERADMIN_ONLY,
    'superuser/send_notification/':           ADMINS,
    'superuser/cast/create/':                 ADMINS,
    'superuser/cast/update/':                 ADMINS,
    'superuser/cast/get/':                    STAFF_READ,
    'superuser/cast/list/':                   SCHOOL_ALL_READ,
    'superuser/religion/create/':             ADMINS,
    'superuser/religion/update/':             ADMINS,
    'superuser/religion/get/':                STAFF_READ,
    'superuser/religion/list/':               SCHOOL_ALL_READ,
    'superuser/category/create/':             ADMINS,
    'superuser/category/update/':             ADMINS,
    'superuser/category/get/':                STAFF_READ,
    'superuser/category/list/':               SCHOOL_ALL_READ,

    # ---- staff -------------------------------------------------------
    'staff/staff/create/': ADMINS,
    'staff/staff/update/': ADMINS,
    'staff/staff/get/':    STAFF_READ,
    'staff/staff/list/':   STAFF_READ,

    # ---- state -------------------------------------------------------
    'state/state_create/':   SUPERADMIN_ONLY,
    'state/state_update/':   SUPERADMIN_ONLY,
    'state/state_delete/':   SUPERADMIN_ONLY,
    'state/distict_create/': SUPERADMIN_ONLY,
    'state/distict_update/': SUPERADMIN_ONLY,
    'state/distict_delete/': SUPERADMIN_ONLY,
    'state/taluka_create/':  SUPERADMIN_ONLY,
    'state/taluka_update/':  SUPERADMIN_ONLY,
    'state/taluka_delete/':  SUPERADMIN_ONLY,

    # ---- feeStucture -------------------------------------------------
    'feeStucture/fee-structure-create/':        ADMINS,
    'feeStucture/fee-structure-retrieve/':      SCHOOL_ALL_READ,
    'feeStucture/fee-structure-retrieve-all/':  STAFF_READ,
    'feeStucture/update-fee-structure/':        ADMINS,
    'feeStucture/fee-structure-retrieve-id/':   SCHOOL_ALL_READ,
    'feeStucture/fee-record/create/':           ADMINS,
    'feeStucture/fee-record/update/':           ADMINS,
    'feeStucture/fee-record/retrieve_student/': SCHOOL_ALL_READ,
    'feeStucture/fee-record/retrieveId/':       STAFF_READ,
    'feeStucture/fee-record/retrieve-all/':     STAFF_READ,
    'feeStucture/fee-records-pdf/':             SCHOOL_ALL_READ,
    'feeStucture/installment/create/':          ADMINS,
    'feeStucture/installment/update/':          ADMINS,
    'feeStucture/installment/get/':             SCHOOL_ALL_READ,
    'feeStucture/installment/all/':             STAFF_READ,
    'feeStucture/fee-history/':                 SCHOOL_ALL_READ,

    # ---- college -----------------------------------------------------
    'college/Department/save/':       SUPERADMIN_ONLY,
    'college/Department/update/':     SUPERADMIN_ONLY,
    'college/Department/retrive/':    STAFF_READ,
    'college/Department/retriveAll/': STAFF_READ,

    # ---- batch 4: academic-year rollover -------------------------------------
    'marksheet/year_set_current/':           ADMINS,
    'marksheet/year_current/':               EVERYONE_READ,
    # Batch 8: promotion is an admin decision (was TEACHER_WRITE: class teachers could promote)
    'student_prof/promote/':                 ADMINS,
    'student_prof/enrollment_history/':      SCHOOL_ALL_READ,  # students: own history only
    'teacher_profile/year_rollover/':        ADMINS,
    'teacher_profile/leave_history/':        STAFF_READ,

    # ---- batch 8: academic-year lifecycle ----------------------------------
    'marksheet/year_open/':                  ADMINS,
    'marksheet/year_close/':                 ADMINS,
    'marksheet/year_archive/':               ADMINS,
    'marksheet/year_reopen/':                SUPERADMIN_ONLY,  # exceptional correction, reason logged
    'marksheet/year_summary/':               STAFF_READ,

    # ---- batch 8: year-wise classrooms -------------------------------------
    'school_class/year/create/':             ADMINS,
    'school_class/year/copy_previous/':      ADMINS,
    'school_class/year/list/':               STAFF_READ,       # teachers: assigned classrooms only
    'school_class/year/standards/':          STAFF_READ,
    'school_class/year/divisions/':          STAFF_READ,
    'school_class/year/student_count/':      STAFF_READ,       # teachers: assigned classrooms only

    # ---- batch 8: yearly enrollment ----------------------------------------
    'student_prof/enrollment/create/':            ADMINS,
    'student_prof/enrollment/update/':            ADMINS,
    'student_prof/enrollment/bulk-create/':       ADMINS,
    'student_prof/enrollment/transfer-division/': ADMINS,
    'student_prof/enrollment/retrieve/':          SCHOOL_ALL_READ,  # teacher: assigned classes; student: own
    'student_prof/enrollment/list/':              STAFF_READ,       # teacher: assigned classes
    'student_prof/enrollment/history/':           SCHOOL_ALL_READ,  # student: own
    'student_prof/enrollment/current/':           SCHOOL_ALL_READ,  # student: own

    # ---- batch 8: promotion workflow (admins decide; students see their own history) ----
    'student_prof/promotion/eligible-students/':  ADMINS,
    'student_prof/promotion/preview/':            ADMINS,
    'student_prof/promotion/create/':             ADMINS,
    'student_prof/promotion/bulk/':               ADMINS,
    'student_prof/promotion/classroom/':          ADMINS,
    'student_prof/promotion/history/':            SCHOOL_ALL_READ,  # student: own
    'student_prof/promotion/summary/':            STAFF_READ,
}

# Endpoints where a TEACHER may only send their OWN teacher id (teacher / teacher_id):
# every endpoint whose group is TEACHER_WRITE or SCHOOL_WRITE (compared by identity,
# because SCHOOL_WRITE and STAFF_READ contain the same roles).
TEACHER_SELF_URLS = {url for url, group in POLICY.items() if group is TEACHER_WRITE or group is SCHOOL_WRITE}
