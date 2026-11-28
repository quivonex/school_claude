from django.urls import path
from . import views

urlpatterns = [

    #  For Teacher


    path('create/',views.teacher_leave_appCreateView.as_view(), name='teacher_leave_app_create'),
    path('retrieve/',views.TeacherLeaveAppRetrieveView.as_view(), name='teacher_leave_app_retrieve'),
    path('update/',views.teacher_leave_appUpdateView.as_view(), name='teacher_leave_app_update'),
    path('pending_requests/',views.PendingLeaveRequestsView.as_view(), name='pending_leave_requests'),
    path('leave_approval/',views.LeaveApprovalView.as_view(), name='leave_approval'),
    path('leave_list/',views.LeaveListView.as_view(), name='leave_list'), 
    path('teacher_leave_filter/',views.teacher_leave_FilterView.as_view(), name='leave_list'), 




    path('student_lev_create/',views.student_leave_appCreateView.as_view(), name='student_leave_app_create'),
    path('leave_retrieve_teacher/',views.TeacherLeaveRequestsView.as_view(), name='student_leave_app_retrieve'),
    path('leave_retrieve_student/',views.student_leave_appRetrieveView.as_view(), name='student_leave_app_retrieve'),
    path('leave_approve/',views.ClassTeacherLeaveApprovalView.as_view(), name='approve_reject_leave'),
    path('student_leave_filter/',views.student_leave_FilterView.as_view(), name='leave_list'), 
# 
]


