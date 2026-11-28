from django.contrib.auth.models import AbstractUser
from django.contrib.auth.models import UserManager as DjangoUserManager
from django.db import models

from school_attendance.utils import SchoolScopedManager


class UserManager(DjangoUserManager):
    """`createsuperuser` creates a platform SUPERADMIN."""

    def create_user(self, username, email=None, password=None, **extra_fields):
        return super().create_user(username, email or None, password, **extra_fields)

    def create_superuser(self, username, email=None, password=None, **extra_fields):
        extra_fields.setdefault('role', User.Role.SUPERADMIN)
        return super().create_superuser(username, email or None, password, **extra_fields)


class RoleUserManager(UserManager):
    """
    Manager that only returns users of one role. Used by the proxy models
    SuperAdmin (superuser app) and AdminProfile (school_profile app), so old
    code like AdminProfile.objects.get(username=...) keeps working.
    """
    role = None
    use_in_migrations = False

    def get_queryset(self):
        return super().get_queryset().filter(role=self.role)

    def create_user(self, username, email=None, password=None, **extra_fields):
        extra_fields['role'] = self.role
        return super().create_user(username, email, password, **extra_fields)


class User(AbstractUser):
    """
    The ONE login table for every role.

        SuperAdmin   -> proxy of User      (superuser.models)
        AdminProfile -> proxy of User      (school_profile.models)
        teacherProfile.user      OneToOne  (school_class_teacher.models)
        StudentProfile.user      OneToOne  (student_profile.models)
        SchoolStaffProfile.user  OneToOne  (staff.models)
        Driver.user              OneToOne  (bus.models)
    """

    class Role(models.TextChoices):
        SUPERADMIN = 'SUPERADMIN', 'Super Admin'
        ADMIN = 'ADMIN', 'School Admin'
        TEACHER = 'TEACHER', 'Teacher'
        STUDENT = 'STUDENT', 'Student'
        STAFF = 'STAFF', 'Staff'
        DRIVER = 'DRIVER', 'Driver'

    # Roles whose details live in a separate profile table.
    PROFILE_ROLES = ('TEACHER', 'STUDENT', 'STAFF', 'DRIVER')

    role = models.CharField(max_length=20, choices=Role.choices, db_index=True)
    # Optional, but unique when given (NULL = no email, so blanks don't collide).
    email = models.EmailField('email address', max_length=255, unique=True, blank=True, null=True)
    school = models.ForeignKey('school_profile.schoolDetails', on_delete=models.SET_NULL,
                               null=True, blank=True, related_name='users')

    # Fields carried over from the old SuperAdmin / AdminProfile tables.
    full_name = models.CharField(max_length=255, blank=True, default='')
    contact_number = models.CharField(max_length=15, blank=True, null=True)
    address = models.TextField(blank=True, null=True)
    profile_image = models.ImageField(upload_to='superadmin_profiles/', blank=True, null=True)
    flag = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # Batch 5: login lockout + "log out everywhere"
    failed_login_attempts = models.PositiveSmallIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)
    token_version = models.PositiveIntegerField(default=0)  # +1 = every issued token stops working

    objects = UserManager()
    REQUIRED_FIELDS = ['email']

    class Meta:
        db_table = 'accounts_user'
        verbose_name = 'User'
        verbose_name_plural = 'Users'

    def __str__(self):
        return self.full_name or self.get_full_name() or self.username

    def save(self, *args, **kwargs):
        if self.email == '':
            self.email = None
        super().save(*args, **kwargs)

    @property
    def profile(self):
        """Role profile (teacher/student/staff/driver) or the user itself for admins."""
        attr = {
            'TEACHER': 'teacher_profile',
            'STUDENT': 'student_profile',
            'STAFF': 'staff_profile',
            'DRIVER': 'driver_profile',
        }.get(self.role)
        return self if attr is None else getattr(self, attr, None)


class ProfileManager(models.Manager):
    """
    Manager for teacher/student/staff/driver profiles: always joins the login
    row, so `profile.username` in list APIs costs no extra query per row.
    (No migration needed: managers are not stored in the database.)
    """

    def get_queryset(self):
        return super().get_queryset().select_related('user')


class ScopedProfileManager(SchoolScopedManager):
    """Batch 6: profile manager that is also scoped to the request's school."""

    def get_queryset(self):
        return super().get_queryset().select_related('user')


class PasswordResetOTP(models.Model):
    """Batch 5: one-time code e-mailed for "forgot password". Only a hash is stored."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='password_reset_otps')
    code_hash = models.CharField(max_length=128)
    sent_to = models.EmailField(max_length=255)
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    used_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'accounts_password_reset_otp'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.user} - {self.created_at:%Y-%m-%d %H:%M}'



# ---------------------------------------------------------------------------
# Batch 7: audit log + DPDP (consent, data deletion)
# ---------------------------------------------------------------------------
class AuditLog(models.Model):
    """One row per API call (method, path, who, result). Request bodies are never stored."""

    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='audit_logs')
    username = models.CharField(max_length=150, blank=True, default='')
    role = models.CharField(max_length=20, blank=True, default='')
    school = models.ForeignKey('school_profile.schoolDetails', on_delete=models.SET_NULL, null=True, blank=True,
                               related_name='audit_logs')
    method = models.CharField(max_length=10)
    path = models.CharField(max_length=255)
    status_code = models.PositiveSmallIntegerField()
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=255, blank=True, default='')
    duration_ms = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    objects = SchoolScopedManager()
    all_objects = models.Manager()

    class Meta:
        db_table = 'accounts_audit_log'
        ordering = ['-created_at']
        indexes = [models.Index(fields=['school', 'created_at']), models.Index(fields=['user', 'created_at'])]

    def __str__(self):
        return f'{self.created_at:%Y-%m-%d %H:%M:%S} {self.username or "-"} {self.method} {self.path}'


class ConsentRecord(models.Model):
    """Every consent given or withdrawn (history is kept; the latest row per purpose counts)."""

    class Purpose(models.TextChoices):
        DATA_PROCESSING = 'data_processing', 'Processing of personal data for school administration'
        NOTIFICATIONS = 'notifications', 'Push notifications / SMS / e-mail'
        FACE_ATTENDANCE = 'face_attendance', 'Face photo for attendance'
        PHOTO_PUBLICATION = 'photo_publication', 'Photos in school publications / app'

    class GivenBy(models.TextChoices):
        SELF = 'SELF', 'Self'
        PARENT = 'PARENT', 'Parent'
        GUARDIAN = 'GUARDIAN', 'Guardian'

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='consents')
    school = models.ForeignKey('school_profile.schoolDetails', on_delete=models.SET_NULL, null=True, blank=True,
                               related_name='consents')
    purpose = models.CharField(max_length=40, choices=Purpose.choices)
    granted = models.BooleanField()
    given_by = models.CharField(max_length=10, choices=GivenBy.choices, default=GivenBy.SELF)
    guardian_name = models.CharField(max_length=255, blank=True, default='')
    policy_version = models.CharField(max_length=20, blank=True, default='')
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = SchoolScopedManager()
    all_objects = models.Manager()

    class Meta:
        db_table = 'accounts_consent_record'
        ordering = ['-created_at', '-id']
        indexes = [models.Index(fields=['user', 'purpose', 'created_at'])]

    def __str__(self):
        return f'{self.user} {self.purpose} {"granted" if self.granted else "withdrawn"}'


class DataErasureRequest(models.Model):
    """Right to erasure: the user asks, the school admin (or super admin) approves or rejects."""

    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        REJECTED = 'REJECTED', 'Rejected'
        COMPLETED = 'COMPLETED', 'Completed'

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='erasure_requests')
    school = models.ForeignKey('school_profile.schoolDetails', on_delete=models.SET_NULL, null=True, blank=True,
                               related_name='erasure_requests')
    reason = models.TextField(blank=True, default='')
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True)
    processed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True,
                                     related_name='processed_erasure_requests')
    processed_at = models.DateTimeField(null=True, blank=True)
    note = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    objects = SchoolScopedManager()
    all_objects = models.Manager()

    class Meta:
        db_table = 'accounts_data_erasure_request'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.user} {self.status}'
