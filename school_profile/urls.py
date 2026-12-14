from django.urls import path
from . import views

urlpatterns = [

    path('trust_create/', views.TrustCreateAPIView.as_view()),
    path('trust_retrive/', views.TrustRetrieveAPIView.as_view()),
    path('trust_update/',views.TrustUpdateAPIView.as_view(),),
    path('trust_list/', views.TrustListAPIView.as_view()),
    

    path('school_create/', views.schoolMasterCreateAPIView.as_view()),
    path('school_retrive/', views.SchoolMasterRetrieveAPIView.as_view()),
    path('school_update/',views.SchoolDetailsUpdateByIdAPIView.as_view(), name='school-update-by-id'),
    path('school_filter/', views.SchoolFilterView.as_view()),
    path('school_retriveAll/', views.SchoolFilterView.as_view()),
# SchoolDetailsListView
    # Admin Profile

    path('adm_profile/',views.CreateAdminProfileView.as_view(), name='admin-profile-create'),
    path('adm_profile_retrive/',views.AdminProfileRetrieveAPIView.as_view(), name='admin-profile-retrieve'),
    path('adm_login/', views.LoginView.as_view()),
    path('adm_filter/', views.AdminProfileFilterView.as_view()),
    path('adm_update/', views.AdminProfilePostUpdateView.as_view()),
# 
# AdminProfilePostUpdateView

    path("notice/create/", views.NoticeCreateView.as_view(), name="notice-create"),
    path("notice/update/", views.NoticeUpdateView.as_view(), name="notice-update"),
    path("notice/get/", views.NoticeRetrieveByIdView.as_view(), name="notice-get"),
    path("notice/list/", views.NoticeListView.as_view(), name="notice-list"),
    path("notice/getByRole/", views.NoticeByAudienceView.as_view(), name="notice-list-role"),
    path("notice/filter/", views.NoticeFilterView.as_view()),
    path("notice/retrive_id/", views.NoticeByMemberPostView.as_view()),
# 
    path("role/save/", views.RoleTabAccessCreateUpdateView.as_view(), name="role-save"),
    path("role/retrieve/", views.RoleTabAccessRetrieveView.as_view(), name="role-retrieve"),


    path('visitor/create/', views.VisitorCreateView.as_view(), name='visitor-create'),
    path('visitor/update/', views.VisitorUpdateView.as_view(), name='visitor-update'),
    path('visitor/retrieve/', views.VisitorRetrieveView.as_view(), name='visitor-retrieve'),
    path('visitor/list/', views.VisitorListView.as_view(), name='visitor-list'),
    path('visitor/filter/', views.VisitorFilterView.as_view()),

    # VisitorFilterView
    # VisitorFilterView

    path('tour-create/',  views.StaffTourCreateView.as_view(), name='staff-tour-create'),
    path('tour-update/',  views.StaffTourUpdateView.as_view(), name='staff-tour-update'),
    path('tour-retrieve/',  views.StaffTourRetrieveView.as_view(), name='staff-tour-retrieve'),
    path('tour-list/',  views.StaffTourListView.as_view(), name='staff-tour-list'),
    path('tour-list-teacher/',  views.StaffTourLisByTeachertView.as_view()),
    # StaffTourLisByTeachertView
    path('tour-filter/',  views.TourFilterView.as_view()),

    path('donation/create/',  views.DonationCreateView.as_view(), name='donation-create'),
    path('donation/update/',  views.DonationUpdateView.as_view(), name='donation-update'),
    path('donation/retrieve/',  views.DonationRetrieveView.as_view(), name='donation-retrieve'),
    path('donation/list/',  views.DonationListView.as_view(), name='donation-list'),

    path('create/time-master/', views.TimeMasterCreateView.as_view(), name='create-time-master'),
    path('retrieve/time-master/', views.TimeMasterRetrieveView.as_view(), name='retrieve-time-master'),
    path('update/time-master/', views.TimeMasterUpdateView.as_view(), name='update-time-master'),
    path('list/time-master/', views.TimeMasterListView.as_view(), name='list-time-master'),
    path('retrieve/time-master_by_day/', views.TimeMasterByWeekdayView.as_view(), name='list-period'),

    path('create/break-time/', views.BreakTimeCreateView.as_view(), name='create-break-time'),
    path('retrieve/break-time/', views.BreakTimeRetrieveView.as_view(), name='retrieve-break-time'),
    path('update/break-time/', views.BreakTimeUpdateView.as_view(), name='update-break-time'),
    path('list/break-time/', views.BreakTimeListView.as_view(), name='list-break-time'),

    path('create/period/', views.PeriodCreateView.as_view(), name='create-period'),
    path('retrieve/period/', views.PeriodRetrieveView.as_view(), name='retrieve-period'),
    path('update/period/', views.PeriodUpdateView.as_view(), name='update-period'),
    path('list/period/', views.PeriodListView.as_view(), name='list-period'),

    path('leave_policy_create/', views.LeavePolicyCreateView.as_view()),
    path('leave_policy_retrive/', views.LeavePolicyRetrieveView.as_view()),
    path('leave_policy_retrive_role/', views.LeavePolicyRetrieveRoleView.as_view()),
    path('leave_policy_update/',views.LeavePolicyUpdateView.as_view()),
    path('leave_policy_retriveAll/', views.LeavePolicyListView.as_view()),

    # path('leave_policy_filter/', views.SchoolFilterView.as_view()),
# LeavePolicyRetrieveRoleView



# TourFilterView
]



