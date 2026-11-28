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
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.permissions import BasePermission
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


# ---------------------------------------------------------------------------
# Authentication / JWT
# ---------------------------------------------------------------------------
def authenticate(username, password, role=None):
    """Returns the User or raises AuthError. `role` limits which accounts may log in."""
    if not username or not password:
        raise AuthError(AuthError.MISSING_CREDENTIALS, 'Username and password are required.')
    qs = User.objects.filter(username__iexact=str(username).strip())
    if role:
        qs = qs.filter(role__in=role if isinstance(role, (list, tuple)) else [role])
    user = qs.first()
    if user is None:
        raise AuthError(AuthError.USER_NOT_FOUND, 'User not found.')
    if not user.check_password(str(password)):
        raise AuthError(AuthError.INVALID_PASSWORD, 'Invalid credentials.')
    if not user.is_active:
        raise AuthError(AuthError.INACTIVE, 'This account is disabled.')
    update_last_login(None, user)
    return user


def issue_tokens(user):
    refresh = RefreshToken.for_user(user)
    refresh['role'] = user.role
    refresh['username'] = user.username
    refresh['school_id'] = user.school_id
    refresh['profile_id'] = getattr(user.profile, 'pk', None)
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
class OptionalJWTAuthentication(JWTAuthentication):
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
