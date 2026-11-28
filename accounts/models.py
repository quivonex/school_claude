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

