from django.urls import path

from . import views

urlpatterns = [
    path('register/', views.RegisterAPIView.as_view(), name='auth-register'),
    path('login/', views.LoginAPIView.as_view(), name='auth-login'),
    path('token/refresh/', views.TokenRefreshAPIView.as_view(), name='auth-token-refresh'),
    path('logout/', views.LogoutAPIView.as_view(), name='auth-logout'),
    path('me/', views.MeAPIView.as_view(), name='auth-me'),
    path('change-password/', views.ChangePasswordAPIView.as_view(), name='auth-change-password'),
]
