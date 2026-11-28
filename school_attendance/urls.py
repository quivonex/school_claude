"""
URL configuration for school_attendance project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/4.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.conf import settings
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    
    path('admin/', admin.site.urls),
    # JWT auth for every role: login / token refresh / logout / me / change-password
    path('auth/', include('accounts.urls')),
    path('school/', include('school_profile.urls')),
    path('school_class/', include('school_classroom.urls')),
    path('teacher_profile/', include('school_class_teacher.urls')),
    path('school_brochure/', include('school_brochure.urls')),
    path('teach_atte/', include('teachar_attendance.urls')),
    path('school_leave_cal/', include('school_leave_calendar.urls')),
    path('student_addmission/', include('student_addmission.urls')),
    path('student_prof/', include('student_profile.urls')),
    path('student_attendance/', include('student_attendance.urls')),
    path('leave_app/', include('teachar_student_leave_app.urls')),
    path('school_contact_us/', include('school_contact_us.urls')),
    path('school_homework/', include('school_homework.urls')),
    path('update_app/', include('update_app.urls')),
    path('school_help/', include('school_emergency_numbers.urls')),
    path('school_bus/', include('bus.urls')),
    path('item/', include('items.urls')),
    path('marksheet/', include('marksheet.urls')),
    path('library/', include('library.urls')),
    path('DT/', include('Daily_Teacher.urls')),
    path('superuser/', include('superuser.urls')),
    path('staff/', include('staff.urls')),
    path('state/', include('state.urls')),
    path('feeStucture/', include('feeStucture.urls')),
    path('college/', include('college.urls')),
    
    
]
from django.conf.urls.static import static
if settings.DEBUG and settings.FILE_STORAGE == 'local':  # S3 serves files otherwise
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)