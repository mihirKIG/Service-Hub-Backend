from rest_framework import generics, status, permissions
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from django.contrib.auth import get_user_model
from .serializers import (
    UserSerializer,
    SendOTPSerializer,
    VerifyOTPSerializer,
    GoogleAuthSerializer,
    UserProfileUpdateSerializer
)

User = get_user_model()


def get_tokens_for_user(user):
    """Generate JWT tokens for user"""
    refresh = RefreshToken.for_user(user)
    return {
        'refresh': str(refresh),
        'access': str(refresh.access_token),
    }


# class SendOTPView(APIView):
#     """
#     POST /api/auth/send-otp/
#     Send 6-digit OTP to phone number (stored in Redis/Cache for 2 minutes)
#     """
#     permission_classes = [permissions.AllowAny]
    
#     def post(self, request):
#         serializer = SendOTPSerializer(data=request.data)
        
#         if not serializer.is_valid():
#             return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
#         result = serializer.save()
        
#         # TODO: In production, send OTP via SMS (Twilio, AWS SNS, etc.)
#         # For development/testing, we return the OTP
        
#         return Response({
#             'success': True,
#             'message': 'OTP sent successfully',
#             'phone': result['phone'],
#             'otp': result['otp'],  # REMOVE THIS IN PRODUCTION
#             'expires_in_seconds': result['expires_in_seconds']
#         }, status=status.HTTP_200_OK)


class SendOTPView(APIView):
    """
    POST /api/users/send-otp/
    Send 6-digit OTP to phone number via BulkSMSBD
    OTP stored in cache for 120 seconds
    """
    permission_classes = [permissions.AllowAny]
    # A logged-out visitor has no JWT to send here by definition - if they
    # happen to carry a stray Django session cookie (e.g. from an earlier
    # /admin/ visit on the same domain), SessionAuthentication would enforce
    # CSRF on this POST and block login/signup entirely in production. This
    # view never touches request.user, so authentication is irrelevant here.
    authentication_classes = []

    def post(self, request):
        serializer = SendOTPSerializer(data=request.data)

        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        result = serializer.save()
        return Response(result, status=status.HTTP_200_OK)


class VerifyOTPView(APIView):
    """
    POST /api/auth/verify-otp/
    Verify OTP and login user (auto-register if new phone)
    Returns JWT access & refresh tokens
    """
    permission_classes = [permissions.AllowAny]
    # See SendOTPView - same CSRF-vs-stray-session-cookie reasoning applies.
    authentication_classes = []

    def post(self, request):
        serializer = VerifyOTPSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        phone = serializer.validated_data['phone']
        first_name = serializer.validated_data.get('first_name', '')
        last_name = serializer.validated_data.get('last_name', '')
        email = serializer.validated_data.get('email', None)
        
        # Check if user exists
        user, created = User.objects.get_or_create(
            phone=phone,
            defaults={
                'first_name': first_name,
                'last_name': last_name,
                'email': email,
                'is_verified': True,
            }
        )
        
        # Update verification status if user already exists
        if not created and not user.is_verified:
            user.is_verified = True
            user.save(update_fields=['is_verified'])
        
        # ✅ Check if user is a provider (check BOTH tables)
        from providers.models import ProviderProfile, Provider
        
        is_provider = False
        
        # Check in ProviderProfile table (new system)
        if ProviderProfile.objects.filter(user=user).exists():
            print(f"✅ OTP Login: User {user.phone} EXISTS in ProviderProfile table")
            is_provider = True
        # Also check in Provider table (legacy/old system)
        elif Provider.objects.filter(user=user, status='approved').exists():
            print(f"✅ OTP Login: User {user.phone} EXISTS in Provider table (legacy)")
            is_provider = True
        else:
            print(f"ℹ️ OTP Login: User {user.phone} is NOT in any Provider table")
        
        # Update user role based on provider status
        if is_provider:
            if user.role != 'provider' or user.provider_status != 'approved':
                user.role = 'provider'
                user.provider_status = 'approved'
                user.save()
                print(f"✅ Updated user {user.phone} to PROVIDER role")
        else:
            if user.role != 'user' or user.provider_status != 'none':
                user.role = 'user'
                user.provider_status = 'none'
                user.save()
        
        # Generate JWT tokens
        tokens = get_tokens_for_user(user)
        
        return Response({
            'success': True,
            'message': 'Login successful' if not created else 'Registration successful',
            'created': created,
            'user': UserSerializer(user).data,
            'tokens': tokens
        }, status=status.HTTP_200_OK)


class GoogleAuthView(APIView):
    """
    POST /api/users/google/
    Firebase Google Sign-In authentication
    Creates user if new, returns JWT tokens
    """
    permission_classes = [permissions.AllowAny]
    # See SendOTPView - same CSRF-vs-stray-session-cookie reasoning applies.
    authentication_classes = []

    def post(self, request):
        try:
            serializer = GoogleAuthSerializer(data=request.data, context={'request': request})
            
            if not serializer.is_valid():
                return Response({
                    'success': False,
                    'error': serializer.errors
                }, status=status.HTTP_400_BAD_REQUEST)
            
            # Get verified Google user info from serializer context
            google_info = serializer.context['google_user_info']
            google_uid = google_info['google_uid']
            
            # Check if user exists by google_uid
            try:
                user = User.objects.get(google_uid=google_uid)
                created = False
                
                # Update profile if data changed
                updated = False
                if google_info.get('email') and user.email != google_info['email']:
                    user.email = google_info['email']
                    updated = True
                if google_info.get('profile_picture') and user.profile_picture != google_info['profile_picture']:
                    user.profile_picture = google_info['profile_picture']
                    updated = True
                if updated:
                    user.save()
                
            except User.DoesNotExist:
                # Create new user with Google account
                # Use Firebase UID as phone placeholder
                phone = f"+google_{google_uid[:10]}"
                
                user = User.objects.create(
                    # phone=phone,
                    google_uid=google_uid,
                    email=google_info.get('email'),
                    first_name=google_info.get('first_name', ''),
                    last_name=google_info.get('last_name', ''),
                    profile_picture=google_info.get('profile_picture'),
                    is_verified=True,  # Firebase accounts are pre-verified
                )
                created = True
            
            # ✅ CRITICAL: Check if user is a provider (check BOTH tables)
            from providers.models import ProviderProfile, Provider
            
            is_provider = False
            
            # Check in ProviderProfile table (new system)
            if ProviderProfile.objects.filter(user=user).exists():
                print(f"✅ User {user.email} EXISTS in ProviderProfile table")
                is_provider = True
            # Also check in Provider table (legacy/old system)
            elif Provider.objects.filter(user=user, status='approved').exists():
                print(f"✅ User {user.email} EXISTS in Provider table (legacy)")
                is_provider = True
            else:
                print(f"ℹ️ User {user.email} is NOT in any Provider table - keeping as USER")
            
            # Update user role based on provider status
            if is_provider:
                if user.role != 'provider' or user.provider_status != 'approved':
                    user.role = 'provider'
                    user.provider_status = 'approved'
                    user.save()
                    print(f"✅ Updated user {user.email} to PROVIDER role")
            else:
                if user.role != 'user' or user.provider_status != 'none':
                    user.role = 'user'
                    user.provider_status = 'none'
                    user.save()
            
            # Generate JWT tokens
            tokens = get_tokens_for_user(user)
            
            return Response({
                'success': True,
                'message': 'Login successful' if not created else 'Registration successful',
                'created': created,
                'user': UserSerializer(user).data,
                'tokens': tokens
            }, status=status.HTTP_200_OK)
            
        except Exception as e:
            print(f"❌ Google Auth Error: {str(e)}")
            import traceback
            traceback.print_exc()
            return Response({
                'success': False,
                'error': str(e),
                'detail': 'An error occurred during Google authentication'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class UserProfileView(generics.RetrieveUpdateAPIView):
    """
    GET /api/auth/profile/
    PATCH /api/auth/profile/
    View and update authenticated user profile
    """
    serializer_class = UserSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_object(self):
        return self.request.user
    
    def update(self, request, *args, **kwargs):
        serializer = UserProfileUpdateSerializer(
            self.get_object(),
            data=request.data,
            partial=True
        )
        
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        serializer.save()
        
        return Response({
            'success': True,
            'message': 'Profile updated successfully',
            'user': UserSerializer(self.get_object()).data
        }, status=status.HTTP_200_OK)


class LogoutView(APIView):
    """
    POST /api/users/logout/
    Logout user by blacklisting refresh token (optional)
    If no refresh token provided, just returns success (frontend will clear tokens)
    """
    permission_classes = [permissions.IsAuthenticated]
    
    def post(self, request):
        try:
            refresh_token = request.data.get('refresh')
            
            # If refresh token provided, blacklist it
            if refresh_token:
                try:
                    token = RefreshToken(refresh_token)
                    token.blacklist()
                except Exception as e:
                    # Token might already be blacklisted or invalid
                    # Don't fail the logout, just log it
                    print(f"⚠️ Token blacklist error: {str(e)}")
            
            # Always return success - frontend will clear tokens
            return Response({
                'success': True,
                'message': 'Logout successful'
            }, status=status.HTTP_200_OK)
            
        except Exception as e:
            return Response({
                'success': False,
                'error': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)


class RoleStatusView(APIView):
    """
    GET /api/users/role-status
    Get user's current role and provider status
    """
    permission_classes = [permissions.IsAuthenticated]
    
    def get(self, request):
        user = request.user
        
        return Response({
            'success': True,
            'data': {
                'role': user.role,
                'providerStatus': user.provider_status,
                'hasProviderAccess': user.role == 'provider' and user.provider_status == 'approved',
                'isUser': user.role == 'user',
                'isProvider': user.role == 'provider' and user.provider_status == 'approved',
                'isPending': user.provider_status == 'pending',
                'user': {
                    'id': user.id,
                    'phone': user.phone,
                    'email': user.email,
                    'first_name': user.first_name,
                    'last_name': user.last_name,
                    'full_name': user.full_name
                }
            }
        }, status=status.HTTP_200_OK)


class AdminLoginView(APIView):
    """
    POST /api/users/admin-login/
    Admin login with phone number and password
    Only allows login for staff/superuser accounts
    """
    permission_classes = [permissions.AllowAny]
    # See SendOTPView - same CSRF-vs-stray-session-cookie reasoning applies.
    authentication_classes = []

    def post(self, request):
        phone = request.data.get('phone')
        password = request.data.get('password')
        
        # Validation
        if not phone or not password:
            return Response({
                'message': 'Phone number and password are required',
                'error': 'Missing credentials'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            # Find user by phone number
            user = User.objects.get(phone=phone)
            
            # Check if user is staff or superuser
            if not (user.is_staff or user.is_superuser):
                return Response({
                    'message': 'Access denied',
                    'error': 'This account does not have admin privileges'
                }, status=status.HTTP_403_FORBIDDEN)
            
            # Verify password
            if not user.check_password(password):
                return Response({
                    'message': 'Invalid credentials',
                    'error': 'Phone number or password is incorrect'
                }, status=status.HTTP_401_UNAUTHORIZED)
            
            # Update last login
            from django.utils import timezone
            user.last_login = timezone.now()
            user.save(update_fields=['last_login'])
            
            # Generate JWT tokens
            refresh = RefreshToken.for_user(user)
            
            # Prepare user data
            user_data = {
                'id': user.id,
                'phone': user.phone,
                'email': user.email or '',
                'full_name': user.full_name or 'Admin User',
                'first_name': user.first_name,
                'last_name': user.last_name,
                'user_type': 'admin',
                'is_staff': user.is_staff,
                'is_superuser': user.is_superuser,
                'profile_image': user.profile_picture or None,
            }
            
            return Response({
                'access': str(refresh.access_token),
                'refresh': str(refresh),
                'user': user_data,
                'message': 'Admin login successful'
            }, status=status.HTTP_200_OK)
            
        except User.DoesNotExist:
            return Response({
                'message': 'Invalid credentials',
                'error': 'Phone number or password is incorrect'
            }, status=status.HTTP_401_UNAUTHORIZED)
            
        except Exception as e:
            return Response({
                'message': 'Admin login failed',
                'error': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

