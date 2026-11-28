from django.urls import path
from . import views
urlpatterns = [
    path('superadmin/create/', views.SuperAdminCreateAPIView.as_view(), name='create_superadmin'),
    path('superadmin/update/', views.SuperAdminUpdateAPIView.as_view(), name='update_superadmin'),
    path('superadmin/retrieve/', views.SuperAdminRetrieveAPIView.as_view(), name='retrieve_superadmin'),
    path('superadmin/login/', views.SuperAdminLoginAPIView.as_view(), name='superadmin-login'),

    path('Treporting-retrieveAll/', views.TeacherReportingRequestListView.as_view(), name='reporting-requests-list'),
    path('Treporting-request/retrieve/', views.TeacherReportingRequestDetailView.as_view(), name='reporting-request-detail'),
    path('Treporting-request/update/', views.TeacherReportingRequestUpdateView.as_view(), name='reporting-request-update'),


    
    path("school_notice/create/", views.schoolNoticeCreateView.as_view(), name="notice-create"),
    path("school_notice/update/", views.schoolNoticeUpdateView.as_view(), name="notice-update"),
    path('school_notice/retrieve/',views.school_noticeRetrieveView.as_view(), name='school_notice-retrieve'),
    path('school_notice/retrieveId/',views.SingleSchoolNoticeAPIView.as_view(), name='school_notice-retrieve'),
    path('school_notice/retrieveAll/',views.AllSchoolNoticesAPIView.as_view(), name='school_notice-retrieve'),
    path('school_notice/delete/',views.school_noticeDeleteView.as_view(), name='school_notice-delete'),


    path('send_notification/',views.SendNotificationView.as_view()),


    path('cast/create/', views.CreateCastAPIView.as_view()),
    path('cast/update/', views.UpdateCastAPIView.as_view()),
    path('cast/get/', views.RetrieveCastByIdAPIView.as_view()),
    path('cast/list/', views.RetrieveAllCastsBySchoolAPIView.as_view()),

    path('religion/create/', views.CreateReligionAPIView.as_view()),
    path('religion/update/', views.UpdateReligionAPIView.as_view()),
    path('religion/get/', views.RetrieveReligionByIdAPIView.as_view()),
    path('religion/list/', views.RetrieveAllReligionsBySchoolAPIView.as_view()),

    path('category/create/', views.CreateCategoryAPIView.as_view()),
    path('category/update/', views.UpdateCategoryAPIView.as_view()),
    path('category/get/', views.RetrieveCategoryByIdAPIView.as_view()),
    path('category/list/', views.RetrieveAllCategoriesBySchoolAPIView.as_view()),

# SendNotificationView(APIView)
]
