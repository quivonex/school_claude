from django.urls import path

from . import views, login_management

urlpatterns = [
    path('accounts/', login_management.AccountListAPIView.as_view(), name='login-account-list'),
    path('accounts/summary/', login_management.AccountSummaryAPIView.as_view(), name='login-account-summary'),
    path('accounts/<int:pk>/', login_management.AccountDetailAPIView.as_view(), name='login-account-detail'),
    path('accounts/<int:pk>/status/', login_management.AccountStatusAPIView.as_view(), name='login-account-status'),
    path('register/', views.RegisterAPIView.as_view(), name='auth-register'),
    path('login/', views.LoginAPIView.as_view(), name='auth-login'),
    path('token/refresh/', views.TokenRefreshAPIView.as_view(), name='auth-token-refresh'),
    path('logout/', views.LogoutAPIView.as_view(), name='auth-logout'),
    path('me/', views.MeAPIView.as_view(), name='auth-me'),
    path('change-password/', views.ChangePasswordAPIView.as_view(), name='auth-change-password'),
    # Batch 5
    path('logout-all/', views.LogoutAllAPIView.as_view(), name='auth-logout-all'),
    path('password/forgot/', views.ForgotPasswordAPIView.as_view(), name='auth-password-forgot'),
    path('password/reset/', views.ResetPasswordAPIView.as_view(), name='auth-password-reset'),
    path('password/admin-reset/', views.AdminResetPasswordAPIView.as_view(), name='auth-password-admin-reset'),
    # Batch 7: audit log + DPDP
    path('audit-logs/', views.AuditLogListAPIView.as_view(), name='auth-audit-logs'),
    path('consent/', views.ConsentAPIView.as_view(), name='auth-consent'),
    path('my-data/', views.MyDataAPIView.as_view(), name='auth-my-data'),
    path('data-deletion/', views.DataDeletionRequestAPIView.as_view(), name='auth-data-deletion'),
    path('data-deletion/requests/', views.DataDeletionRequestListAPIView.as_view(), name='auth-data-deletion-list'),
    path('data-deletion/process/', views.DataDeletionProcessAPIView.as_view(), name='auth-data-deletion-process'),
]
