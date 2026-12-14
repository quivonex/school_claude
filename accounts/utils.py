"""
Shared login helpers used by every app's login/create views:

    create_account / update_account    -> rows in accounts.User (hashed password)
    authenticate                       -> check username + password (+ role)
    issue_tokens / blacklist_refresh   -> JWT access/refresh
    IsSuperAdmin, IsSchoolAdmin, ...   -> DRF permission classes
    OptionalJWTAuthentication          -> for public endpoints (token optional)
    own_profile_id / audit_kwargs      -> take the acting user from the token
"""
from django.apps import apps
from django.contrib.auth.models import update_last_login
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import F
from rest_framework.exceptions import AuthenticationFailed, ParseError, UnsupportedMediaType
from rest_framework.permissions import BasePermission
from rest_framework.throttling import ScopedRateThrottle
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from .models import User

# Profile model for each role that has one (used by register + signals).
PROFILE_MODELS = {
    'TEACHER': 'school_class_teacher.teacherProfile',
    'STUDENT': 'student_profile.StudentProfile',
    'STAFF': 'staff.SchoolStaffProfile',
    'DRIVER': 'bus.Driver',
}


def get_profile_model(role):
    label = PROFILE_MODELS.get(role)
    return apps.get_model(label) if label else None


# ---------------------------------------------------------------------------
# Errors
# ---------------------------------------------------------------------------
class AuthError(Exception):

    MISSING_CREDENTIALS = 'missing_credentials'
    USER_NOT_FOUND = 'user_not_found'
    INVALID_PASSWORD = 'invalid_password'
    INACTIVE = 'inactive'
    INVALID_TOKEN = 'invalid_token'
    LOCKED = 'locked'
    INVALID_ROLE = 'invalid_role'

    def __init__(self, code, message=''):
        self.code = code
        self.message = message or code
        super().__init__(self.message)


class AccountError(Exception):
    """errors has the same shape as serializer.errors: {"field": ["msg"]}"""

    def __init__(self, errors):
        self.errors = errors
        super().__init__(str(errors))


# ---------------------------------------------------------------------------
# Accounts
# ---------------------------------------------------------------------------
def username_taken(username, exclude_user_id=None):
    qs = User.objects.filter(username__iexact=(username or '').strip())
    if exclude_user_id:
        qs = qs.exclude(pk=exclude_user_id)
    return qs.exists()


def _full_clean(user):
    try:
        user.full_clean(exclude=['password', 'school', 'profile_image'])
    except DjangoValidationError as exc:
        raise AccountError(exc.message_dict)


@transaction.atomic
def create_account(*, role, username, password, school=None, email=None,
                   first_name='', last_name='', **extra):
    username = (username or '').strip()
    errors = {}
    if not username:
        errors['username'] = ['This field is required.']
    elif username_taken(username):
        errors['username'] = ['A user with this username already exists.']
    if not password:
        errors['password'] = ['This field is required.']
    if errors:
        raise AccountError(errors)

    user = User(username=username, role=role, school=school, email=email or None,
                first_name=first_name or '', last_name=last_name or '', **extra)
    user.set_password(password)
    _full_clean(user)
    user.save()
    return user


@transaction.atomic
def update_account(user, *, username=None, password=None, **fields):
    if username is not None:
        username = username.strip()
        if not username:
            raise AccountError({'username': ['This field may not be blank.']})
        if username_taken(username, exclude_user_id=user.pk):
            raise AccountError({'username': ['A user with this username already exists.']})
        user.username = username
    # Old clients sometimes send the stored hash back on update: ignore that.
    if password and password != user.password:
        user.set_password(password)
    for name, value in fields.items():
        setattr(user, name, value)
    _full_clean(user)
    user.save()
    return user


def authenticate(username, password, role=None):

    from django.conf import settings
    from django.utils import timezone

    if not username or not password:
        raise AuthError(
            AuthError.MISSING_CREDENTIALS,
            'Username and password are required.'
        )

    # Find user by username
    user = User.objects.filter(
        username__iexact=str(username).strip()
    ).first()

    if user is None:
        raise AuthError(
            AuthError.USER_NOT_FOUND,
            'Invalid credentials.'
        )

    now = timezone.now()

    # Check account lock
    if user.locked_until and user.locked_until > now:

        minutes = max(
            1,
            int(
                (user.locked_until - now).total_seconds() // 60
            ) + 1
        )

        raise AuthError(
            AuthError.LOCKED,
            f'Too many failed attempts. '
            f'Try again in {minutes} minute(s).'
        )

    # Validate password
    if not user.check_password(str(password)):

        user.failed_login_attempts += 1

        fields = ['failed_login_attempts']

        if user.failed_login_attempts >= settings.LOGIN_MAX_FAILED:

            user.locked_until = now + timezone.timedelta(
                minutes=settings.LOGIN_LOCK_MINUTES
            )

            user.failed_login_attempts = 0

            fields.append('locked_until')

            User.objects.filter(pk=user.pk).update(
                **{
                    field: getattr(user, field)
                    for field in fields
                }
            )

            raise AuthError(
                AuthError.LOCKED,
                f'Too many failed attempts. Try again in '
                f'{settings.LOGIN_LOCK_MINUTES} minute(s).'
            )

        User.objects.filter(pk=user.pk).update(
            **{
                field: getattr(user, field)
                for field in fields
            }
        )

        raise AuthError(
            AuthError.INVALID_PASSWORD,
            'Invalid credentials.'
        )

    # Check active account
    if not user.is_active:
        raise AuthError(
            AuthError.INACTIVE,
            'This account is disabled.'
        )

    # Validate selected role
    if role is not None:

        allowed_roles = (
            role if isinstance(role, (list, tuple))
            else [role]
        )

        if user.role not in allowed_roles:
            raise AuthError(
                AuthError.INVALID_ROLE,
                'Incorrect role selected. '
                'Please select your correct role.'
            )

    # Reset failed login attempts
    if user.failed_login_attempts or user.locked_until:

        User.objects.filter(pk=user.pk).update(
            failed_login_attempts=0,
            locked_until=None
        )

        user.failed_login_attempts = 0
        user.locked_until = None

    # Update last login
    update_last_login(None, user)

    return user


def issue_tokens(user):
    refresh = RefreshToken.for_user(user)
    refresh['role'] = user.role
    refresh['username'] = user.username
    refresh['school_id'] = user.school_id
    refresh['profile_id'] = getattr(user.profile, 'pk', None)
    refresh['tv'] = user.token_version  # batch 5: bumping token_version revokes this token
    return {'access_token': str(refresh.access_token), 'refresh_token': str(refresh)}


def blacklist_refresh(refresh_token, user=None):
    try:
        token = RefreshToken(refresh_token)
    except TokenError as exc:
        raise AuthError(AuthError.INVALID_TOKEN, str(exc))
    if user is not None and str(token.get('user_id')) != str(user.pk):
        raise AuthError(AuthError.INVALID_TOKEN, 'Token does not belong to this user.')
    token.blacklist()


# ---------------------------------------------------------------------------
# Permissions (use in any APIView: permission_classes = [IsSchoolAdmin])
# ---------------------------------------------------------------------------
class HasRole(BasePermission):
    allowed_roles = ()

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.role in self.allowed_roles)

    @classmethod
    def of(cls, *roles):
        """HasRole.of('ADMIN', 'TEACHER')"""
        return type(f"HasRole_{'_'.join(roles)}", (cls,), {'allowed_roles': roles})


class IsSuperAdmin(HasRole):
    allowed_roles = ('SUPERADMIN',)


class IsSchoolAdmin(HasRole):
    allowed_roles = ('ADMIN',)


class IsSuperAdminOrSchoolAdmin(HasRole):
    allowed_roles = ('SUPERADMIN', 'ADMIN')


# ---------------------------------------------------------------------------
# Batch 2: public endpoints + acting user from the token
# ---------------------------------------------------------------------------
class VersionedJWTAuthentication(JWTAuthentication):
    """
    Batch 5 default authentication: a token is refused once the user's
    token_version changed (log out everywhere, password reset, admin reset).
    """

    def get_user(self, validated_token):
        user = super().get_user(validated_token)
        if validated_token.get('tv', 0) != user.token_version:
            raise AuthenticationFailed('Token has been revoked. Please log in again.', code='token_revoked')
        return user


class OptionalJWTAuthentication(VersionedJWTAuthentication):
    """
    Used on PUBLIC endpoints together with permission_classes = [AllowAny]:
    a valid token still sets request.user, but a missing, expired or invalid
    token never blocks the request.
    """

    def authenticate(self, request):
        try:
            return super().authenticate(request)
        except (InvalidToken, AuthenticationFailed):
            return None


def own_profile_id(request, role):
    """
    If the caller is logged in with `role` (e.g. 'TEACHER'), return the id of
    their own profile, else None. Self-service views use it so a teacher,
    student or driver always acts as themselves:

        user_id = own_profile_id(request, 'TEACHER') or request.data.get('user')
    """
    user = getattr(request, 'user', None)
    if user is not None and user.is_authenticated and user.role == role:
        return getattr(user.profile, 'pk', None)
    return None


def audit_kwargs(request, *fields):
    """
    {'created_by': request.user} (or updated_by) when the caller is an admin or
    super admin, else {}. Use it when saving: serializer.save(**audit_kwargs(request, 'created_by'))
    """
    user = getattr(request, 'user', None)
    if user is not None and user.is_authenticated and user.role in ('ADMIN', 'SUPERADMIN'):
        return {field: user for field in fields}
    return {}


def is_admin(request):
    user = getattr(request, 'user', None)
    return bool(user and user.is_authenticated and user.role in ('ADMIN', 'SUPERADMIN'))


# ---------------------------------------------------------------------------
# Batch 3: role table + school / self scoping
# ---------------------------------------------------------------------------
SCHOOL_KEYS = ('school', 'school_id')
SELF_KEYS = {  # role -> body/response keys that must hold the caller's OWN profile id
    'STUDENT': ('student', 'student_id', 'student_user'),
    'DRIVER': ('driver', 'driver_id'),
}
TEACHER_KEYS = ('teacher', 'teacher_id', 'teacher_user')


def _ids(value):
    """Ids found in a body/response value: 5, "5", {"id": 5}, [5, 6] ... Non-ids are ignored."""
    if isinstance(value, bool) or value is None:
        return []
    if isinstance(value, int):
        return [value]
    if isinstance(value, str):
        return [int(value)] if value.strip().isdigit() else []
    if isinstance(value, dict):
        return _ids(value.get('id'))
    if isinstance(value, (list, tuple)):
        return [i for v in value for i in _ids(v)]
    return []


def _body_value(data, key):
    if hasattr(data, 'getlist'):  # QueryDict (form / multipart)
        values = data.getlist(key)
        return values if len(values) > 1 else (values[0] if values else None)
    return data.get(key) if isinstance(data, dict) else None


def _body_mismatch(data, keys, allowed_id):
    """True if any of `keys` in the body holds an id other than `allowed_id`."""
    for key in keys:
        ids = _ids(_body_value(data, key))
        if ids and any(i != allowed_id for i in ids):
            return True
    return False


API_VERSION_PREFIXES = ('api/v1/',)  # batch 7: /api/v1/<old url> uses the old URL's row in the role table


def policy_route(request):
    """URL pattern of the request without the /api/v1/ prefix, e.g. 'student_prof/student_retrieve/'."""
    route = request.resolver_match.route if getattr(request, 'resolver_match', None) else None
    for prefix in API_VERSION_PREFIXES:
        if route and route.startswith(prefix):
            return route[len(prefix):]
    return route


class RolePolicyPermission(BasePermission):
    """
    Default permission (settings.py). For the requested URL it:
      1. checks the caller's role against accounts/access_policy.py
      2. refuses a body that names another school (school / school_id)
      3. refuses a student/driver body that names another student/driver
      4. refuses a teacher sending another teacher's id on teacher-write endpoints
    SUPERADMIN always passes.
    """

    def has_permission(self, request, view):
        from .access_policy import POLICY, SCHOOL_ID_KEYS_BY_URL, TEACHER_SELF_URLS

        from school_attendance.utils import set_current_school

        user = request.user
        set_current_school(None)
        if not (user and user.is_authenticated):
            return False
        if user.role == 'SUPERADMIN':
            return True

        route = policy_route(request)
        roles = POLICY.get(route)
        if roles is None:
            self.message = 'This endpoint is not in the access policy.'
            return False
        if user.role not in roles:
            self.message = 'Your role is not allowed to use this endpoint.'
            return False

        try:
            data = request.data
        except (ParseError, UnsupportedMediaType):
            data = {}  # the view reports the bad body itself, as before
        if user.school_id:
            keys = SCHOOL_KEYS + SCHOOL_ID_KEYS_BY_URL.get(route, ())
            if _body_mismatch(data, keys, user.school_id):
                self.message = "You do not have access to another school's data."
                return False

        own_id = getattr(user.profile, 'pk', None)
        if user.role in SELF_KEYS and _body_mismatch(data, SELF_KEYS[user.role], own_id):
            self.message = 'You can only access your own records.'
            return False
        if user.role == 'TEACHER' and route in TEACHER_SELF_URLS and _body_mismatch(data, TEACHER_KEYS, own_id):
            self.message = 'You can only change your own records.'
            return False
        # Batch 6: from here on, Model.objects only sees this school's rows (SchoolScopedManager)
        set_current_school(user.school_id)
        return True


_DROP = object()


def _scrub(obj, school_id, self_keys, own_id):
    """
    Remove list items that belong to another school (or, for students/drivers,
    to another student/driver). Returns _DROP if `obj` itself is foreign.
    """
    if isinstance(obj, dict):
        for key in SCHOOL_KEYS:
            ids = _ids(obj.get(key)) if school_id else []
            if ids and school_id not in ids:
                return _DROP
        for key in self_keys:
            ids = _ids(obj.get(key))
            if ids and own_id not in ids:
                return _DROP
        cleaned = {}
        for key, value in obj.items():
            value = _scrub(value, school_id, self_keys, own_id)
            if value is _DROP:
                return _DROP  # a foreign object nested inside a single record
            cleaned[key] = value
        return cleaned
    if isinstance(obj, list):
        return [item for item in (_scrub(v, school_id, self_keys, own_id) for v in obj) if item is not _DROP]
    return obj


class SchoolScopeMiddleware:
    """
    Safety net after the view runs (settings.MIDDLEWARE). If the response holds
    records of ANOTHER school (or, for students/drivers, another student/driver):
      - the request wrote to the database -> everything it wrote is rolled back
        and the caller gets 403 (e.g. updating another school's classroom by id)
      - read-only request                 -> those records are removed from the
        response (lists keep only the caller's own school rows)
    SUPERADMIN, anonymous (public) requests and error responses are not touched.
    Each request runs inside a database transaction so the rollback is possible.
    Batch 6: also clears the per-request school scope (SchoolScopedManager).
    """

    WRITE_SQL = ('INSERT', 'UPDATE', 'DELETE')

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        from django.db import connection, transaction
        from django.http import JsonResponse
        from school_attendance.utils import set_current_school

        writes = []

        def track_writes(execute, sql, params, many, context):
            if sql.lstrip()[:6].upper() in self.WRITE_SQL:
                writes.append(True)
            return execute(sql, params, many, context)

        from school_attendance.closed_year import blocked_message, reset_blocked

        set_current_school(None)
        reset_blocked()
        try:
            with transaction.atomic(), connection.execute_wrapper(track_writes):
                response = self.get_response(request)
                # Batch 8: a write to a CLOSED / ARCHIVED academic year was refused somewhere in this
                # request (even if a legacy view caught it): undo everything and answer 409.
                message = blocked_message()
                if message:
                    transaction.set_rollback(True)
                    return JsonResponse({'status': 'error', 'msg': message}, status=409)
                return self._check_response(request, response, writes)
        finally:
            set_current_school(None)  # never leak the school scope to the next request
            reset_blocked()

    def _check_response(self, request, response, writes):
        from django.db import transaction
        from django.http import JsonResponse

        user = getattr(request, 'user', None)
        data = getattr(response, 'data', None)
        if (data is None or not 200 <= response.status_code < 300 or user is None
                or not user.is_authenticated or user.role == 'SUPERADMIN'):
            return response

        self_keys = SELF_KEYS.get(user.role, ())
        own_id = getattr(user.profile, 'pk', None) if self_keys else None
        if not user.school_id and not self_keys:
            return response

        cleaned = _scrub(data, user.school_id, self_keys, own_id)
        if cleaned == data:
            return response
        if writes or cleaned is _DROP:
            transaction.set_rollback(True)
            return JsonResponse({'detail': 'You do not have access to this record.'}, status=403)
        response.data = cleaned
        response._is_rendered = False
        response.render()
        return response


# ---------------------------------------------------------------------------
# Batch 5: token revocation, rate limits, admin password rule, lockout reply
# ---------------------------------------------------------------------------
def revoke_all_tokens(user):
    """Log the user out everywhere: every access + refresh token stops working."""
    from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

    User.objects.filter(pk=user.pk).update(token_version=F('token_version') + 1)
    user.refresh_from_db(fields=['token_version'])
    for token in OutstandingToken.objects.filter(user=user):
        BlacklistedToken.objects.get_or_create(token=token)


class SettingsScopedThrottle(ScopedRateThrottle):
    """
    Rate limit per IP (or per user when logged in). Rates come from
    settings.API_THROTTLE_RATES at request time, e.g. {'login': '20/min', 'otp': '10/min'}.
    Use in a view:  throttle_classes = [SettingsScopedThrottle]; throttle_scope = 'login'
    """

    def get_rate(self):
        from django.conf import settings
        return getattr(settings, 'API_THROTTLE_RATES', {}).get(self.scope)


def validate_admin_password(password):
    """Batch 5: ADMIN / SUPERADMIN passwords: at least 8 characters with letters and numbers."""
    password = password or ''
    if len(password) < 8 or not any(c.isalpha() for c in password) or not any(c.isdigit() for c in password):
        raise DjangoValidationError('Admin passwords need at least 8 characters, including letters and numbers.')


def locked_response(exc):
    from rest_framework import status
    from rest_framework.response import Response
    return Response({'status': 'error', 'msg': exc.message, 'error': 'account_locked'},
                    status=status.HTTP_429_TOO_MANY_REQUESTS)

