# Batch 2: JWT required on every API

After this batch **every API needs** `Authorization: Bearer <access_token>`, except the public list below.
The acting user (who approves, who reviews, who creates, who marks their own attendance) now comes from the token instead of the request body.

No model changes, so **no new migrations**.

---

## 1. How to apply

1. Download `school_backend_batch2.zip`.
2. Extract it **into your repo folder** (`school_claude/`, the folder that has `manage.py`).
   Choose **Replace** when asked. The zip only contains the 24 changed or new files, with their folder paths.
3. Run the tests. All must pass before batch 3:
   ```bash
   python scripts/run_tests.py
   python scripts/run_tests.py --check-migrations    # must print "No changes detected"
   ```
4. Commit.

Nothing to install, no `.env` changes, no migrations.

### Files in this batch

| File | Change |
|---|---|
| `school_attendance/settings.py` | default permission → `IsAuthenticated` |
| `accounts/utils.py` | + `OptionalJWTAuthentication`, `own_profile_id()`, `audit_kwargs()`, `is_admin()` |
| `student_addmission/views.py` | admission form submission is public |
| `school_brochure/views.py` | 11 brochure / enquiry / payment views are public |
| `state/views.py` | 9 state/district/taluka read views are public |
| `school_profile/views.py` | school list public. Creating admins needs a super admin. An admin can only update themselves |
| `update_app/views.py` | 3 app-update checks public. FCM token endpoint now needs login. 3 function views → APIView |
| `school_contact_us/views.py` | contact details readable publicly. Updating needs login. `created_by`/`updated_by` from token |
| `superuser/views.py` | super admin create/update/retrieve → super admins only. Reporting review uses the logged-in super admin. Push-notification sender no longer public |
| `teachar_student_leave_app/views.py` | leave approval uses the logged-in admin. Teachers/students apply for and see their own leave |
| `teachar_attendance/views.py` | a teacher marks/reads their own attendance |
| `bus/views.py` | a driver marks/reads their own attendance |
| `marksheet/views.py` | `get_pdf_std_marksheet/` was a plain Django view (no auth). Now an APIView |
| `school_classroom/views.py`, `school_leave_calendar/views.py`, `school_emergency_numbers/views.py`, `student_profile/views.py`, `school_class_teacher/views.py` | `created_by` / `updated_by` filled from the token |
| `scripts/helpers.py`, `scripts/test_batch1_role_logins.py` | batch 1 tests now log in before calling protected APIs |
| `scripts/test_batch2_auth_required.py` | **new**: walks every URL and checks auth |
| `scripts/test_batch2_public_and_actor.py` | **new**: public endpoints + acting user from the token |
| `BATCH_2.md` | this file |
| `README.md` | one line pointing to this file |

---

## 2. Public endpoints (no login)

These use `permission_classes = [AllowAny]` and `authentication_classes = [OptionalJWTAuthentication]`.
A valid token is still read if sent (e.g. the app-update check uses it), but a missing or expired token never blocks them.

| # | Your answer | Endpoints |
|---|---|---|
| – | login / account | `auth/register/`, `auth/login/`, `auth/token/refresh/`, `superuser/superadmin/login/`, `school/adm_login/`, `teacher_profile/teacher_login/`, `teacher_profile/Student_login/`, `staff/staff/login/`, `school_bus/driver_login/` |
| 1 | admission form | `student_addmission/admission_create/` |
| 2 | brochure, enquiry, fee payment | `school_brochure/create_brochure/`, `add_brochure_status/`, `retrieve_brochure_id/`, `payment_create/`, `payment_update`, `payment_retrieve_BID/`, `school_qr/`, `send-otp/`, `verify-otp/`, `broucherFee_retrieve_std/`, `broucherFee_retrieve_ID/` |
| 3 | states / districts / talukas | `state/state_retrieve/`, `state_retrieveAll/`, `state_retrieveAll_Active/`, `distict_retrieve/`, `distict_retrieveAll/`, `distict_retrieveAll_Active/`, `taluka_retrieve/`, `taluka_retrieveAll/`, `taluka_retrieveAll_Active/` |
| 4 | school list | `school/school_retriveAll/` and `school/school_filter/` (same view) |
| 5 | app update check | `update_app/get_force_update/`, `get_student_update/`, `get_driver_update/` |
| 6 | contact us | `school_contact_us/contact_us_retrieve/` |

Kept **behind login** on purpose (they're the admin side of the same features):
- Admission: retrieve / update / delete / list.
- Brochure: admin approve, pending list, list / filter / update / delete, all payments, PF deduction, brochure-fee create / update / list.
- State, district, taluka: create / update / delete.
- Contact us: create / update / delete.
- App update: the three `create…` endpoints.

**About "contact us":** in the code it isn't a visitor form. It's the school's own contact details, which an admin manages. So reading them is public and changing them needs login. The same `contact_us_retrieve/` URL also updates when an `id` is sent, and that update path now needs a token.

**About `payment_update`:** it's public as agreed, but it can mark a brochure payment `Completed`. Batch 3 should let only an admin set the `Completed` status.

---

## 3. Acting user from the token

| Where | Before | Now |
|---|---|---|
| `leave_app/leave_approval/` | admin `username` in body | logged-in ADMIN / SUPERADMIN. Others get 403 |
| `superuser/Treporting-request/update/` | `reviewed_by` in body | logged-in SUPERADMIN (body value ignored). Others 403 |
| `superuser/superadmin/create/`, `update/`, `retrieve/` | open | SUPERADMIN only |
| `school/adm_profile/` (create admin) | open | SUPERADMIN only |
| `school/adm_update/` | anyone, any admin | SUPERADMIN: any admin. ADMIN: only own profile |
| `leave_app/create/`, `retrieve/` | teacher id in body | a TEACHER always uses their own id |
| `leave_app/student_lev_create/`, `leave_retrieve_student/` | student id in body | a STUDENT always uses their own id |
| `leave_app/leave_retrieve_teacher/`, `leave_approve/` | teacher id in body | a TEACHER (class teacher) uses their own id |
| `teach_atte/…` create, update, retrieve-by-date | `user` in body | a TEACHER uses their own id |
| `school_bus/…` driver attendance create, update, retrieve-by-date | `user` in body | a DRIVER uses their own id |
| `update_app/save-fcm-token/` | open, any id | login required. Teacher/student saves their own token |
| `update_app/get_*_update/` | id in body | own id when a token is sent |
| `created_by` / `updated_by` (classroom, contact us, holiday calendar, emergency numbers, student, teacher) | defaulted to user id 1 | the logged-in admin / super admin |

Admins and super admins still pass ids in the body as before, so admin screens keep working.
Read-only lookups by id ("show teacher 12's homework") are unchanged here. Limiting what each role can see is batch 3.

---

## 4. What the frontend / mobile apps must do

1. After login, store `access_token` and `refresh_token`.
2. Send `Authorization: Bearer <access_token>` on **every** request except the public list.
3. On **401**, call `POST /auth/token/refresh/` with `{"refresh_token": "..."}`. Store both new tokens and retry once.
   If refresh also fails, send the user to the login screen.
4. On logout, call `POST /auth/logout/` with the refresh token.

Error shape for a missing or invalid token: `401 {"detail": "Authentication credentials were not provided."}`.
Wrong role: `403 {"detail": "You do not have permission to perform this action."}`.

---

## 5. Tests in this batch

| Test file | Covers |
|---|---|
| `scripts/test_batch2_auth_required.py` | walks **every URL**: all are DRF views, the public set is exactly the list above, every other URL returns 401 without a token |
| `scripts/test_batch2_public_and_actor.py` | public endpoints work without (or with an expired) token, admin/super admin restrictions, leave approval, reporting review, `created_by`, self-service leave, FCM |
| batch 1 files | unchanged behaviour. They now log in before calling protected APIs |

If you add a new view later, `test_batch2_auth_required.py` checks it automatically. It fails if the view is public by mistake, or if it should be public and isn't in `PUBLIC_URLS`.

---

## 6. App status after batch 2

✅ done · 🔁 batch 3 (roles + school scoping) · ➖ nothing to do

| App | Batch 2 | Batch 3 left |
|---|---|---|
| `accounts` | helpers added | ➖ |
| `superuser` | ✅ super-admin-only management, reviewer from token, notifications protected | 🔁 |
| `school_profile` | ✅ admin management locked, school list public | 🔁 |
| `school_class_teacher` | ✅ `created_by`/`updated_by` | 🔁 |
| `student_profile` | ✅ `created_by`/`updated_by` | 🔁 |
| `staff` | ✅ token required | 🔁 |
| `bus` | ✅ driver = self | 🔁 |
| `teachar_attendance` | ✅ teacher = self | 🔁 |
| `student_attendance` | ✅ token required | 🔁 |
| `student_addmission` | ✅ submission public | 🔁 |
| `teachar_student_leave_app` | ✅ approver from token, self-service | 🔁 |
| `update_app` | ✅ public checks, FCM, APIViews | 🔁 |
| `school_brochure` | ✅ public parent flow | 🔁 `payment_update` status |
| `school_contact_us` | ✅ public read | 🔁 |
| `state` | ✅ public read | 🔁 |
| `marksheet` | ✅ PDF view now protected | 🔁 |
| `school_homework`, `feeStucture`, `Daily_Teacher`, `school_classroom`, `school_emergency_numbers`, `school_leave_calendar`, `items`, `library`, `college` | ✅ token required (+ `created_by` where the model has it) | 🔁 |
| `laboratory` | ➖ | ➖ |

**Left: 1 batch (batch 3)**, covering 24 apps: role checks per view (e.g. only admins edit fees), school scoping (an admin sees only their school), restricting `payment_update`, `select_related('user')` on list APIs.
