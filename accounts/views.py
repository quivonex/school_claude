"""
Authentication endpoints, mounted at /auth/:

    POST /auth/register/         create a login (rules in RegisterAPIView)
    POST /auth/login/            {username, password, role?} -> tokens + user
    POST /auth/token/refresh/    {refresh_token}             -> new tokens (old refresh blacklisted)
    POST /auth/logout/           {refresh_token}             -> blacklists the refresh token
    GET  /auth/me/                                           -> current user
    POST /auth/change-password/  {old_password, new_password}   -> new tokens, other devices logged out
    POST /auth/logout-all/                                   -> every token of this user stops working
    POST /auth/password/forgot/  {username | email}          -> 6-digit code by e-mail (10 min)
    POST /auth/password/reset/   {username | email, otp, new_password}
    POST /auth/password/admin-reset/ {user_id | username, new_password}   (admin / super admin)

Batch 7 (audit log, DPDP):
    GET  /auth/audit-logs/                 admin: own school, super admin: all (filters below)
    GET  /auth/consent/                    my current consents + history
    POST /auth/consent/  {purpose, granted, given_by?, guardian_name?}
    GET  /auth/my-data/                    everything stored about me (JSON)
    POST /auth/data-deletion/  {reason?}   ask for my personal data to be erased
    GET  /auth/data-deletion/requests/     admin: requests of own school (?status=pending)
    POST /auth/data-deletion/process/ {id, action: approve | reject, note?}

The old role-specific login URLs (superadmin/login/, adm_login/, teacher_login/,
Student_login/, staff/login/, driver_login/) keep working and also return tokens.
"""
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer

from .models import User
from .serializers import (ChangePasswordSerializer, LoginSerializer, RefreshSerializer,
                          RegisterSerializer, UserSerializer)
from .utils import (AuthError, IsSuperAdminOrSchoolAdmin, SettingsScopedThrottle, authenticate, blacklist_refresh,
                    issue_tokens, locked_response, revoke_all_tokens, validate_admin_password)


def error(message, errors=None, http_status=status.HTTP_400_BAD_REQUEST):
    return Response({'status': 'error', 'msg': message, 'error': errors}, status=http_status)


def success(message, data=None, http_status=status.HTTP_200_OK):
    return Response({'status': 'success', 'msg': message, 'data': data}, status=http_status)


class RegisterAPIView(APIView):
    """
    Who can register whom:
      - No users in the database yet -> anyone may create the first SUPERADMIN
        (no token needed). That is how a fresh install is bootstrapped.
      - SUPERADMIN -> any role.
      - ADMIN      -> TEACHER / STUDENT / STAFF / DRIVER of their own school.
      - others     -> not allowed.
    TEACHER / STUDENT / STAFF / DRIVER need `profile_id` of an existing profile
    without a login. (Normally those logins are created by the profile create
    APIs, which still accept username/password.)
    """
    permission_classes = [AllowAny]  # rules are checked below

    def post(self, request):
        role = request.data.get('role')
        actor = request.user if request.user and request.user.is_authenticated else None
        bootstrap = not User.objects.exists()

        if bootstrap:
            if role != User.Role.SUPERADMIN:
                return error('The first account must be a SUPERADMIN.', http_status=status.HTTP_400_BAD_REQUEST)
        elif actor is None:
            return error('Authentication credentials were not provided.', http_status=status.HTTP_401_UNAUTHORIZED)
        elif actor.role == User.Role.SUPERADMIN:
            pass
        elif actor.role == User.Role.ADMIN:
            if role not in User.PROFILE_ROLES:
                return error('A school admin can only register teachers, students, staff and drivers.',
                             http_status=status.HTTP_403_FORBIDDEN)
        else:
            return error('You do not have permission to register users.', http_status=status.HTTP_403_FORBIDDEN)

        serializer = RegisterSerializer(data=request.data)
        if not serializer.is_valid():
            return error('Validation failed.', serializer.errors)

        if actor and actor.role == User.Role.ADMIN:
            school = serializer.validated_data.get('school')
            if school is None or school.pk != actor.school_id:
                return error('You can only register users of your own school.',
                             http_status=status.HTTP_403_FORBIDDEN)

        user = serializer.save()
        data = {'user': UserSerializer(user).data}
        if bootstrap:
            data.update(issue_tokens(user))  # first superadmin is logged in right away
        return success('User registered successfully.', data, status.HTTP_201_CREATED)


class LoginAPIView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []  # an old/expired token must not block login
    throttle_classes = [SettingsScopedThrottle]
    throttle_scope = 'login'

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        if not serializer.is_valid():
            return error('Username and password are required.', serializer.errors)
        data = serializer.validated_data
        try:
            user = authenticate(data['username'], data['password'], role=data.get('role'))
        except AuthError as exc:
            if exc.code == AuthError.LOCKED:
                return locked_response(exc)
            if exc.code == AuthError.INACTIVE:
                return error(exc.message, exc.code, status.HTTP_403_FORBIDDEN)
            return error('Invalid credentials.', exc.code, status.HTTP_401_UNAUTHORIZED)
        return success('Login successful.', {**issue_tokens(user), 'user': UserSerializer(user).data})


class TokenRefreshAPIView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [SettingsScopedThrottle]
    throttle_scope = 'login'

    def post(self, request):
        serializer = RefreshSerializer(data=request.data)
        if not serializer.is_valid():
            return error('refresh_token is required.', serializer.errors)
        old_token = serializer.validated_data['token']
        if not _refresh_token_current(old_token):  # batch 5: revoked by logout-all / password reset
            return error('Invalid or expired refresh token.', 'token_revoked', status.HTTP_401_UNAUTHORIZED)
        refresh_serializer = TokenRefreshSerializer(data={'refresh': old_token})
        try:
            refresh_serializer.is_valid(raise_exception=True)
        except (TokenError, Exception) as exc:  # expired / blacklisted / user inactive
            return error('Invalid or expired refresh token.', str(exc), status.HTTP_401_UNAUTHORIZED)
        tokens = refresh_serializer.validated_data
        return success('Token refreshed.', {
            'access_token': tokens['access'],
            'refresh_token': tokens.get('refresh', old_token),
        })


class LogoutAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = RefreshSerializer(data=request.data)
        if not serializer.is_valid():
            return error('refresh_token is required.', serializer.errors)
        try:
            blacklist_refresh(serializer.validated_data['token'], user=request.user)
        except AuthError as exc:
            return error('Invalid or expired refresh token.', exc.message)
        return success('Logged out successfully.')


class MeAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return success('Current user.', UserSerializer(request.user).data)


class ChangePasswordAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data)
        if not serializer.is_valid():
            return error('Validation failed.', serializer.errors)
        user = request.user
        if not user.check_password(serializer.validated_data['old_password']):
            return error('Validation failed.', {'old_password': ['Old password is incorrect.']})
        try:
            check_new_password(user, serializer.validated_data['new_password'])
        except DjangoValidationError as exc:
            return error('Validation failed.', {'new_password': exc.messages})
        user.set_password(serializer.validated_data['new_password'])
        user.save(update_fields=['password', 'updated_at'])
        # Batch 5: other devices are logged out; this device gets fresh tokens.
        revoke_all_tokens(user)
        return success('Password changed successfully.', issue_tokens(user))


# =====================================================================================
# Batch 5: forgot password (e-mail OTP), admin reset, log out everywhere
# =====================================================================================
import secrets  # noqa: E402

from django.conf import settings  # noqa: E402
from django.contrib.auth.hashers import check_password, make_password  # noqa: E402
from school_attendance.tasks import run_task, send_email_task  # noqa: E402  batch 7
from django.utils import timezone  # noqa: E402
from rest_framework_simplejwt.tokens import RefreshToken  # noqa: E402

from school_attendance.utils import logger  # noqa: E402

from .models import PasswordResetOTP  # noqa: E402

GENERIC_FORGOT_MSG = 'If an account with an e-mail address exists, a code has been sent to it.'


def check_new_password(user, password):
    """Django password validators for everyone, plus the admin rule for ADMIN / SUPERADMIN."""
    validate_password(password, user)
    if user.role in (User.Role.ADMIN, User.Role.SUPERADMIN):
        validate_admin_password(password)


def _refresh_token_current(token):
    try:
        refresh = RefreshToken(token)
    except TokenError:
        return True  # let the normal refresh flow report the error
    user = User.objects.filter(pk=refresh.get('user_id')).first()
    return user is not None and refresh.get('tv', 0) == user.token_version


def _find_user(data):
    username, email = (data.get('username') or '').strip(), (data.get('email') or '').strip()
    if username:
        return User.objects.filter(username__iexact=username).first()
    if email:
        user = User.objects.filter(email__iexact=email).first()
        if user is None:  # students: the parent's e-mail on the profile
            from student_profile.models import StudentProfile
            student = StudentProfile.objects.filter(parent_email__iexact=email, user__isnull=False).first()
            user = student.user if student else None
        return user
    return None


def reset_email_for(user):
    """Where the code goes: the account e-mail, or the parent's e-mail for students."""
    if user.email:
        return user.email
    profile = user.profile if user.role == User.Role.STUDENT else None
    return getattr(profile, 'parent_email', None) or None


class ForgotPasswordAPIView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [SettingsScopedThrottle]
    throttle_scope = 'otp'

    def post(self, request):
        if not (request.data.get('username') or request.data.get('email')):
            return error('username or email is required.')
        user = _find_user(request.data)
        email = reset_email_for(user) if user and user.is_active else None
        if email:
            since = timezone.now() - timezone.timedelta(hours=1)
            if PasswordResetOTP.objects.filter(user=user, created_at__gte=since).count() < settings.OTP_MAX_PER_HOUR:
                code = f'{secrets.randbelow(10 ** settings.OTP_LENGTH):0{settings.OTP_LENGTH}d}'
                PasswordResetOTP.objects.filter(user=user, used_at__isnull=True).update(used_at=timezone.now())
                PasswordResetOTP.objects.create(
                    user=user, code_hash=make_password(code), sent_to=email,
                    expires_at=timezone.now() + timezone.timedelta(minutes=settings.OTP_TTL_MINUTES))
                try:
                    # Batch 7: sent by the Celery worker when one is configured, else right away
                    run_task(send_email_task, 'Password reset code',
                             f'Your password reset code is {code}. It is valid for {settings.OTP_TTL_MINUTES} '
                             f'minutes. If you did not ask for it, ignore this e-mail.',
                             [email], settings.DEFAULT_FROM_EMAIL)
                except Exception as exc:  # e-mail problems must not reveal anything to the caller
                    logger.error('Password reset e-mail failed for user %s: %s', user.pk, exc)
        # Same answer whether or not the account exists (no account guessing).
        return success(GENERIC_FORGOT_MSG)


class ResetPasswordAPIView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [SettingsScopedThrottle]
    throttle_scope = 'otp'

    def post(self, request):
        otp, new_password = str(request.data.get('otp') or '').strip(), request.data.get('new_password') or ''
        if not otp or not new_password or not (request.data.get('username') or request.data.get('email')):
            return error('username or email, otp and new_password are required.')
        user = _find_user(request.data)
        record = (PasswordResetOTP.objects.filter(user=user, used_at__isnull=True,
                                                  expires_at__gt=timezone.now()).first() if user else None)
        if record is None or record.attempts >= settings.OTP_MAX_ATTEMPTS:
            return error('Invalid or expired code.', 'invalid_otp')
        if not check_password(otp, record.code_hash):
            record.attempts += 1
            record.save(update_fields=['attempts'])
            return error('Invalid or expired code.', 'invalid_otp')
        try:
            check_new_password(user, new_password)
        except DjangoValidationError as exc:
            return error('Validation failed.', {'new_password': exc.messages})
        user.set_password(new_password)
        user.failed_login_attempts, user.locked_until = 0, None
        user.save(update_fields=['password', 'failed_login_attempts', 'locked_until', 'updated_at'])
        record.used_at = timezone.now()
        record.save(update_fields=['used_at'])
        revoke_all_tokens(user)
        return success('Password has been reset. Please log in with the new password.')


class AdminResetPasswordAPIView(APIView):
    """
    For users without e-mail (most students, drivers, staff):
    SUPERADMIN -> anyone; ADMIN -> teachers / students / staff / drivers of their own school.
    """
    permission_classes = [IsSuperAdminOrSchoolAdmin]

    def post(self, request):
        new_password = request.data.get('new_password') or ''
        target = None
        if request.data.get('user_id'):
            target = User.objects.filter(pk=request.data.get('user_id')).first()
        elif request.data.get('username'):
            target = User.objects.filter(username__iexact=str(request.data.get('username')).strip()).first()
        if target is None or not new_password:
            return error('user_id (or username) of an existing user and new_password are required.')

        actor = request.user
        if actor.role != User.Role.SUPERADMIN and (target.role not in User.PROFILE_ROLES
                                                   or target.school_id != actor.school_id):
            return error('You can only reset passwords of teachers, students, staff and drivers of your school.',
                         http_status=status.HTTP_403_FORBIDDEN)
        if target.role in (User.Role.ADMIN, User.Role.SUPERADMIN):
            try:
                validate_admin_password(new_password)
            except DjangoValidationError as exc:
                return error('Validation failed.', {'new_password': exc.messages})
        target.set_password(new_password)
        target.failed_login_attempts, target.locked_until = 0, None
        target.save(update_fields=['password', 'failed_login_attempts', 'locked_until', 'updated_at'])
        revoke_all_tokens(target)
        return success('Password has been reset.', {'user_id': target.pk, 'username': target.username})


class LogoutAllAPIView(APIView):
    """Log out from every device: all access and refresh tokens of this user stop working."""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        revoke_all_tokens(request.user)
        return success('Logged out from all devices.')




# ---------------------------------------------------------------------------
# Batch 7: audit log + DPDP (consent, my data, data deletion)
# ---------------------------------------------------------------------------
from django.db import transaction  # noqa: E402

from .compliance import anonymize_user, client_ip, export_user_data  # noqa: E402
from .models import AuditLog, ConsentRecord, DataErasureRequest  # noqa: E402
from .serializers import AuditLogSerializer, ConsentRecordSerializer, DataErasureRequestSerializer  # noqa: E402

AUDIT_LOG_MAX_ROWS = 500


def _admin_school_filter(queryset, user):
    """Super admin: every school. School admin: own school only."""
    return queryset if user.role == User.Role.SUPERADMIN else queryset.filter(school_id=user.school_id)


class AuditLogListAPIView(APIView):
    """GET ?username=&role=&method=&path=&status_code=&date_from=YYYY-MM-DD&date_to=  (newest first, max 500;
    send page / page_size for more)."""
    permission_classes = [IsSuperAdminOrSchoolAdmin]

    def get(self, request):
        rows = _admin_school_filter(AuditLog.all_objects.all(), request.user)
        params = request.query_params
        for key, lookup in (('username', 'username'), ('role', 'role'), ('method', 'method__iexact'),
                            ('path', 'path__icontains'), ('status_code', 'status_code'),
                            ('date_from', 'created_at__date__gte'), ('date_to', 'created_at__date__lte')):
            if params.get(key):
                rows = rows.filter(**{lookup: params[key]})
        if request.user.role == User.Role.SUPERADMIN and params.get('school'):
            rows = rows.filter(school_id=params['school'])
        limit = AUDIT_LOG_MAX_ROWS if not (params.get('page') or params.get('page_size')) else 10000
        return success('Audit log.', AuditLogSerializer(rows[:limit], many=True).data)


def _consent_status(user):
    latest = {}
    history = ConsentRecord.all_objects.filter(user=user)
    for record in history:  # newest first
        latest.setdefault(record.purpose, record)
    purposes = {}
    for value, label in ConsentRecord.Purpose.choices:
        record = latest.get(value)
        purposes[value] = {
            'label': label,
            'granted': record.granted if record else None,
            'given_by': record.given_by if record else None,
            'guardian_name': record.guardian_name if record else '',
            'updated_at': record.created_at if record else None,
        }
    return {'policy_version': settings.PRIVACY_POLICY_VERSION, 'purposes': purposes,
            'history': ConsentRecordSerializer(history[:100], many=True).data}


class ConsentAPIView(APIView):
    """GET: my consents. POST {purpose, granted, given_by?, guardian_name?}: give / withdraw (history kept)."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return success('Consent status.', _consent_status(request.user))

    def post(self, request):
        serializer = ConsentRecordSerializer(data=request.data, context={'request': request})
        if not serializer.is_valid():
            return error('Invalid consent.', serializer.errors)
        serializer.save(user=request.user, school_id=request.user.school_id,
                        policy_version=settings.PRIVACY_POLICY_VERSION, ip_address=client_ip(request))
        return success('Consent saved.', _consent_status(request.user), status.HTTP_201_CREATED)


class MyDataAPIView(APIView):
    """GET: everything stored about the logged-in user (DPDP right to access). Not masked: it is their own data."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        data = export_user_data(request.user)
        data['consent'] = _consent_status(request.user)
        response = success('Your data.', data)
        response.skip_masking = True
        return response


class DataDeletionRequestAPIView(APIView):
    """POST {reason?}: ask for my personal data to be erased. Returns the open request if one exists."""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        user = request.user
        if user.role == User.Role.SUPERADMIN:
            return error('A super admin account cannot be erased through the app.')
        open_request = DataErasureRequest.all_objects.filter(user=user, status=DataErasureRequest.Status.PENDING).first()
        if open_request:
            return success('A deletion request is already pending.', DataErasureRequestSerializer(open_request).data)
        created = DataErasureRequest.all_objects.create(user=user, school_id=user.school_id,
                                                        reason=str(request.data.get('reason') or '')[:2000])
        return success('Deletion request sent to the school admin.', DataErasureRequestSerializer(created).data,
                       status.HTTP_201_CREATED)


class DataDeletionRequestListAPIView(APIView):
    """GET ?status=pending|rejected|completed: requests of the admin's school (super admin: all)."""
    permission_classes = [IsSuperAdminOrSchoolAdmin]

    def get(self, request):
        rows = _admin_school_filter(DataErasureRequest.all_objects.select_related('user'), request.user)
        if request.query_params.get('status'):
            rows = rows.filter(status=request.query_params['status'].upper())
        return success('Deletion requests.', DataErasureRequestSerializer(rows, many=True).data)


class DataDeletionProcessAPIView(APIView):
    """POST {id, action: approve | reject, note?}. Approve = personal data erased, login disabled;
    marks, attendance and fee records are kept (school records)."""
    permission_classes = [IsSuperAdminOrSchoolAdmin]

    def post(self, request):
        action = str(request.data.get('action') or '').lower()
        if action not in ('approve', 'reject'):
            return error('action must be approve or reject.')
        rows = _admin_school_filter(DataErasureRequest.all_objects.select_related('user'), request.user)
        erasure = rows.filter(pk=request.data.get('id'), status=DataErasureRequest.Status.PENDING).first() \
            if str(request.data.get('id') or '').isdigit() else None
        if erasure is None:
            return error('Pending request not found.', http_status=status.HTTP_404_NOT_FOUND)
        if erasure.user_id == request.user.pk:
            return error('You cannot process your own request.', http_status=status.HTTP_403_FORBIDDEN)
        if request.user.role != User.Role.SUPERADMIN and erasure.user.role == User.Role.ADMIN:
            return error('Only a super admin can erase a school admin.', http_status=status.HTTP_403_FORBIDDEN)
        with transaction.atomic():
            if action == 'approve':
                anonymize_user(erasure.user)
            erasure.status = (DataErasureRequest.Status.COMPLETED if action == 'approve'
                              else DataErasureRequest.Status.REJECTED)
            erasure.processed_by = request.user
            erasure.processed_at = timezone.now()
            erasure.note = str(request.data.get('note') or '')[:2000]
            erasure.save()
        erasure.refresh_from_db()
        return success('Request processed.', DataErasureRequestSerializer(erasure).data)
