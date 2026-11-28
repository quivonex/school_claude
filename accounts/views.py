"""
Authentication endpoints, mounted at /auth/:

    POST /auth/register/         create a login (rules in RegisterAPIView)
    POST /auth/login/            {username, password, role?} -> tokens + user
    POST /auth/token/refresh/    {refresh_token}             -> new tokens (old refresh blacklisted)
    POST /auth/logout/           {refresh_token}             -> blacklists the refresh token
    GET  /auth/me/                                           -> current user
    POST /auth/change-password/  {old_password, new_password}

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
from .utils import AuthError, authenticate, blacklist_refresh, issue_tokens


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

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        if not serializer.is_valid():
            return error('Username and password are required.', serializer.errors)
        data = serializer.validated_data
        try:
            user = authenticate(data['username'], data['password'], role=data.get('role'))
        except AuthError as exc:
            if exc.code == AuthError.INACTIVE:
                return error(exc.message, exc.code, status.HTTP_403_FORBIDDEN)
            return error('Invalid credentials.', exc.code, status.HTTP_401_UNAUTHORIZED)
        return success('Login successful.', {**issue_tokens(user), 'user': UserSerializer(user).data})


class TokenRefreshAPIView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        serializer = RefreshSerializer(data=request.data)
        if not serializer.is_valid():
            return error('refresh_token is required.', serializer.errors)
        old_token = serializer.validated_data['token']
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
            validate_password(serializer.validated_data['new_password'], user)
        except DjangoValidationError as exc:
            return error('Validation failed.', {'new_password': exc.messages})
        user.set_password(serializer.validated_data['new_password'])
        user.save(update_fields=['password', 'updated_at'])
        return success('Password changed successfully.')

