"""School-scoped login account administration."""
from django.db import transaction, IntegrityError
from django.db.models import Q
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.views import APIView
from .models import User, PasswordResetOTP
from .serializers import UserSerializer
from .utils import IsSuperAdminOrSchoolAdmin, get_profile_model, revoke_all_tokens
from .views import success, error


def accounts_for(actor):
    qs = User.objects.filter(role__in=User.PROFILE_ROLES)
    if actor.role == User.Role.SUPERADMIN:
        return qs
    return qs.filter(school_id=actor.school_id) if actor.school_id else qs.none()


class AccountUpdateSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150, required=False)
    email = serializers.EmailField(required=False, allow_blank=True, allow_null=True)

    def validate_username(self, value):
        User._meta.get_field('username').run_validators(value)
        if User.objects.filter(username__iexact=value).exclude(pk=self.instance.pk).exists():
            raise serializers.ValidationError('This username is already registered.')
        return value

    def validate_email(self, value):
        if not value:
            return None
        if User.objects.filter(email__iexact=value).exclude(pk=self.instance.pk).exists():
            raise serializers.ValidationError('This email is already registered.')
        return value


class AccountStatusSerializer(serializers.Serializer):
    is_active = serializers.BooleanField()


class AccountListAPIView(APIView):
    permission_classes = [IsSuperAdminOrSchoolAdmin]

    def get(self, request):
        qs = accounts_for(request.user).select_related('school')
        role = request.query_params.get('role', '').upper()
        state = request.query_params.get('status', '').lower()
        search = request.query_params.get('search', '').strip()
        if role:
            if role not in User.PROFILE_ROLES:
                return error('Invalid role.')
            qs = qs.filter(role=role)
        if state in ('active', 'inactive'):
            qs = qs.filter(is_active=(state == 'active'))
        elif state not in ('', 'all'):
            return error('Invalid account status.')
        if search:
            qs = qs.filter(Q(username__icontains=search) | Q(email__icontains=search) |
                           Q(first_name__icontains=search) | Q(last_name__icontains=search) |
                           Q(full_name__icontains=search))
        try:
            page = max(1, int(request.query_params.get('page', 1)))
            size = min(100, max(1, int(request.query_params.get('page_size', 20))))
            school = request.query_params.get('school_id')
            if school:
                qs = qs.filter(school_id=int(school))
        except (ValueError, TypeError):
            return error('Invalid pagination or school ID.')
        count = qs.count()
        rows = qs.order_by('-created_at', '-id')[(page-1)*size:page*size]
        return success('Login accounts fetched successfully.', {
            'accounts': UserSerializer(rows, many=True).data,
            'count': count, 'page': page, 'page_size': size,
            'total_pages': (count + size - 1) // size})


class AccountSummaryAPIView(APIView):
    permission_classes = [IsSuperAdminOrSchoolAdmin]

    def get(self, request):
        actor = request.user
        qs = accounts_for(actor)
        missing = 0
        for role in User.PROFILE_ROLES:
            profiles = get_profile_model(role).objects.filter(user__isnull=True)
            if actor.role != User.Role.SUPERADMIN:
                profiles = profiles.filter(school_id=actor.school_id) if actor.school_id else profiles.none()
            missing += profiles.count()
        return success('Account summary fetched successfully.', {
            'total_accounts': qs.count(),
            'active_accounts': qs.filter(is_active=True).count(),
            'inactive_accounts': qs.filter(is_active=False).count(),
            'without_login': missing})


def invalidate_credentials(account):
    PasswordResetOTP.objects.filter(user=account, used_at__isnull=True).update(used_at=timezone.now())
    revoke_all_tokens(account)


class AccountDetailAPIView(APIView):
    permission_classes = [IsSuperAdminOrSchoolAdmin]

    def get(self, request, pk):
        account = accounts_for(request.user).filter(pk=pk).first()
        if account is None:
            return error('Login account not found.', 'account_not_found', status.HTTP_404_NOT_FOUND)
        return success('Account fetched successfully.', UserSerializer(account).data)

    def patch(self, request, pk):
        try:
            with transaction.atomic():
                account = accounts_for(request.user).select_for_update().filter(pk=pk).first()
                if account is None:
                    return error('Login account not found.', 'account_not_found', status.HTTP_404_NOT_FOUND)
                serializer = AccountUpdateSerializer(account, data=request.data, partial=True)
                if not serializer.is_valid():
                    return error('Validation failed.', serializer.errors)
                changes = serializer.validated_data
                if not changes or set(request.data) - {'username', 'email'}:
                    return error('Only username and email may be updated.')
                changed = [key for key, value in changes.items() if getattr(account, key) != value]
                for key in changed:
                    setattr(account, key, changes[key])
                if changed:
                    account.save(update_fields=changed + ['updated_at'])
                    invalidate_credentials(account)
        except IntegrityError:
            return error('Username or email is already registered.', 'duplicate_credentials')
        return success('Login account updated successfully.', UserSerializer(account).data)


class AccountStatusAPIView(APIView):
    permission_classes = [IsSuperAdminOrSchoolAdmin]

    def patch(self, request, pk):
        serializer = AccountStatusSerializer(data=request.data)
        if not serializer.is_valid():
            return error('Validation failed.', serializer.errors)
        with transaction.atomic():
            account = accounts_for(request.user).select_for_update().filter(pk=pk).first()
            if account is None:
                return error('Login account not found.', 'account_not_found', status.HTTP_404_NOT_FOUND)
            account.is_active = serializer.validated_data['is_active']
            account.failed_login_attempts = 0
            account.locked_until = None
            account.save(update_fields=['is_active', 'failed_login_attempts', 'locked_until', 'updated_at'])
            if not account.is_active:
                invalidate_credentials(account)
        return success('Login account activated successfully.' if account.is_active else
                       'Login account deactivated successfully.', UserSerializer(account).data)
