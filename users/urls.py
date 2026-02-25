from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView
from .views import (
    SendOTPView,
    VerifyOTPView,
    GoogleAuthView,
    UserProfileView,
    LogoutView,
    RoleStatusView,
    AdminLoginView
)

urlpatterns = [
    # Phone OTP Authentication
    path('send-otp/', SendOTPView.as_view(), name='send-otp'),
    path('verify-otp/', VerifyOTPView.as_view(), name='verify-otp'),
    
    # Google Authentication  
    path('google/', GoogleAuthView.as_view(), name='google-auth'),
    
    # Admin Login
    path('admin-login/', AdminLoginView.as_view(), name='admin-login'),
    
    # Token Management
    path('token/refresh/', TokenRefreshView.as_view(), name='token-refresh'),
    path('logout/', LogoutView.as_view(), name='logout'),
    
    # User Profile
    path('profile/', UserProfileView.as_view(), name='profile'),
    
    # Role Status
    path('role-status/', RoleStatusView.as_view(), name='role-status'),
]
