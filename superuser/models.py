from school_attendance.utils import SchoolScopedManager  # batch 6
from django.db import models

from accounts.models import RoleUserManager
from accounts.models import User
from school_profile.models import schoolDetails


class SuperAdminManager(RoleUserManager):
    role = User.Role.SUPERADMIN


class SuperAdmin(User):
    """
    Platform super admin.

    This is a *proxy* of accounts.User: there is no separate table any more.
    All fields (username, full_name, email, contact_number, address,
    profile_image, password, is_active, created_at, updated_at) live on
    accounts.User, and `SuperAdmin.objects` only returns SUPERADMIN users, so
    existing queries such as SuperAdmin.objects.get(email=...) keep working.
    """

    objects = SuperAdminManager()

    class Meta:
        proxy = True
        verbose_name = 'Super Admin'
        verbose_name_plural = 'Super Admins'

    def save(self, *args, **kwargs):
        self.role = User.Role.SUPERADMIN
        self.is_staff = True  # allows access to the Django admin site
        super().save(*args, **kwargs)

    def __str__(self):
        return self.full_name or self.username


class TeacherReportingRequest(models.Model):
    STATUS_CHOICES = [
        ('Pending', 'Pending'),
        ('Approved', 'Approved'),
        ('Rejected', 'Rejected'),
    ]

    teacher = models.ForeignKey('school_class_teacher.teacherProfile', on_delete=models.CASCADE, related_name='reporting_requests')
    # requested_by = models.ForeignKey(SuperAdmin, on_delete=models.SET_NULL, null=True, blank=True)
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE, null=True, blank=True,)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Pending')
    requested_at = models.DateTimeField(auto_now_add=True)
    reviewed_by = models.ForeignKey(SuperAdmin, on_delete=models.SET_NULL, null=True, blank=True, related_name='reviewed_reporting_requests')
    reviewed_at = models.DateTimeField(null=True, blank=True)
    remarks = models.TextField(blank=True, null=True)

    class Meta:
        db_table = 'teacher_reporting_request'
        verbose_name = 'Teacher Reporting Request'
        verbose_name_plural = 'Teacher Reporting Requests'

    def __str__(self):
        return f"{self.teacher.first_name} {self.teacher.last_name} - {self.status}"

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)


# ///////////////////////////////////////////////////////////////////////////////////////////



class school_Notice(models.Model):
    school = models.ManyToManyField(schoolDetails, related_name='school', blank=True)
    user = models.ForeignKey(SuperAdmin, on_delete=models.CASCADE, null=True, related_name='school_notices')
    title = models.CharField(max_length=255)
    message = models.TextField()
    file = models.FileField(upload_to='notices/', blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now_add=True)
    flag = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.title} - {self.message}"
    

# /////////////////////////////////////////////////////////////////////////////////////////


class Cast(models.Model):
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE, related_name='school_cast')
    name = models.CharField(max_length=100, unique=True)  # e.g., Hindu, Muslim, Christian
    created_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now_add=True)
    flag = models.BooleanField(default=True)

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)


class Religion(models.Model):
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE, related_name='school_religion')
    name = models.CharField(max_length=100, unique=True)  # e.g., Hindu, Muslim, Christian
    created_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now_add=True)
    flag = models.BooleanField(default=True)

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)



class Category(models.Model):
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE, related_name='school_category')
    name = models.CharField(max_length=100, unique=True)  # e.g., Hindu, Muslim, Christian
    created_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now_add=True)
    flag = models.BooleanField(default=True)

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)
