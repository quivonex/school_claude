from school_attendance.utils import SchoolScopedManager  # batch 6
from django.db import models

# Create your models here.
from django.db import models
from django.contrib.auth import get_user_model
from school_homework.models import SubjectMaster
from student_profile.models import StudentProfile
from school_class_teacher.models import teacherProfile
from school_profile.models import schoolDetails
User = get_user_model()

class Category(models.Model):
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE,null=True, blank=True,)
    name = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True,null=True, blank=True,)
    updated_at = models.DateTimeField(auto_now=True,null=True, blank=True,)
    is_active = models.BooleanField(default=True)
    flag = models.BooleanField(default=True)
    

    def __str__(self):
        return self.name

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)

class Book(models.Model):
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE,null=True, blank=True,)
    title = models.CharField(max_length=255)
    author = models.CharField(max_length=255)
    isbn = models.CharField(max_length=13, unique=True)
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True)
    publisher = models.CharField(max_length=255, blank=True)
    edition = models.CharField(max_length=50, blank=True)
    price = models.DecimalField(max_digits=8, decimal_places=2, default=0.00)  # ← added price field
    subject=models.ForeignKey(SubjectMaster, on_delete=models.SET_NULL, null=True)
    language = models.CharField(max_length=50, default='English')
    total_copies = models.PositiveIntegerField(default=1)
    available_copies = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True,null=True, blank=True,)
    updated_at = models.DateTimeField(auto_now=True,null=True, blank=True,)
    is_active = models.BooleanField(default=True)
    flag = models.BooleanField(default=True)

    def __str__(self):
        return self.title

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)


class Issue(models.Model):
    name = models.CharField(max_length=100,null=True, blank=True)
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE,null=True, blank=True,)
    member_type = models.CharField(max_length=20, choices=[('student', 'Student'), ('teacher', 'Teacher'),('other', 'Other'),('Parents', 'parents')])
    student = models.ForeignKey(StudentProfile, on_delete=models.CASCADE,null=True, blank=True,)
    teacher = models.ForeignKey(teacherProfile, on_delete=models.CASCADE,null=True, blank=True,)
    # book = models.ForeignKey(Book, on_delete=models.CASCADE)
    books = models.ManyToManyField(Book)  # changed from book = ForeignKey
    issue_date = models.DateField(auto_now_add=True)
    due_date = models.DateField(null=True, blank=True)
    return_date = models.DateField(null=True, blank=True)
    fine = models.DecimalField(max_digits=6, decimal_places=2, default=0.00)
    created_at = models.DateTimeField(auto_now_add=True,null=True, blank=True,)
    updated_at = models.DateTimeField(auto_now=True,null=True, blank=True,)
    is_active = models.BooleanField(default=True)
    flag = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.book.title} → {self.book.title}"

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)


# 