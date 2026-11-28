from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from django.contrib.auth.forms import UserChangeForm as DjangoUserChangeForm
from django.contrib.auth.forms import UserCreationForm as DjangoUserCreationForm

from .models import AuditLog, ConsentRecord, DataErasureRequest, User


class UserCreationForm(DjangoUserCreationForm):
    class Meta(DjangoUserCreationForm.Meta):
        model = User
        fields = ('username', 'email', 'role', 'school')


class UserChangeForm(DjangoUserChangeForm):
    class Meta(DjangoUserChangeForm.Meta):
        model = User
        fields = '__all__'


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    form = UserChangeForm
    add_form = UserCreationForm
    list_display = ('id', 'username', 'role', 'email', 'school', 'is_active', 'last_login')
    list_filter = ('role', 'is_active', 'is_staff', 'is_superuser')
    search_fields = ('username', 'email', 'first_name', 'last_name', 'full_name')
    ordering = ('id',)
    fieldsets = DjangoUserAdmin.fieldsets + (
        ('School / role', {'fields': ('role', 'school', 'full_name', 'contact_number', 'address',
                                      'profile_image', 'flag')}),
    )
    add_fieldsets = (
        (None, {'classes': ('wide',), 'fields': ('username', 'password1', 'password2')}),
        ('School / role', {'fields': ('role', 'school', 'email')}),
    )


# Batch 7: read-only audit log, consent history, deletion requests
@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ('created_at', 'username', 'role', 'school', 'method', 'path', 'status_code', 'ip_address')
    list_filter = ('method', 'role', 'status_code')
    search_fields = ('username', 'path', 'ip_address')
    date_hierarchy = 'created_at'

    def get_queryset(self, request):
        return AuditLog.all_objects.all()

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(ConsentRecord)
class ConsentRecordAdmin(admin.ModelAdmin):
    list_display = ('created_at', 'user', 'purpose', 'granted', 'given_by', 'guardian_name', 'policy_version')
    list_filter = ('purpose', 'granted', 'given_by')

    def get_queryset(self, request):
        return ConsentRecord.all_objects.all()

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(DataErasureRequest)
class DataErasureRequestAdmin(admin.ModelAdmin):
    list_display = ('created_at', 'user', 'school', 'status', 'processed_by', 'processed_at')
    list_filter = ('status',)

    def get_queryset(self, request):
        return DataErasureRequest.all_objects.all()
