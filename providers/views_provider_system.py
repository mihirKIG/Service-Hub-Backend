"""
Views for Provider & User Role Separation System
Handles service posts, applications, provider dashboard, services, and orders
"""
from rest_framework import generics, status, permissions
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.decorators import api_view, permission_classes
from django.contrib.auth import get_user_model
from django.utils import timezone
from django.db.models import Sum, Q, Count
from datetime import timedelta, datetime
from decimal import Decimal

from .models import (
    ServicePost, ProviderApplication, ProviderProfile,
    ProviderService
)
from .serializers import (
    ServicePostSerializer, ServicePostListSerializer,
    ProviderApplicationSerializer, ProviderApplicationCreateSerializer,
    ProviderApplicationReviewSerializer,
    ProviderProfileSerializer,
    ProviderServiceSerializer, ProviderServiceListSerializer,
    ProviderServiceCreateSerializer
)
from bookings.models import Booking
from payments.models import ProviderEarnings
from payments.serializers import ProviderEarningsSerializer, ProviderEarningsSummarySerializer
from utils.permissions import IsAdmin, IsApprovedProvider, IsOwnerOrAdmin

User = get_user_model()


# ============================================================================
# SERVICE POSTS - Available Provider Positions
# ============================================================================

class ServicePostListView(generics.ListAPIView):
    """
    GET /api/service-posts
    List all active service posts (available provider positions)
    """
    serializer_class = ServicePostListSerializer
    permission_classes = [permissions.AllowAny]
    
    def get_queryset(self):
        queryset = ServicePost.objects.filter(is_active=True)
        
        # Filter by category
        category = self.request.query_params.get('category')
        if category:
            queryset = queryset.filter(category__icontains=category)
        
        # Filter by location
        location = self.request.query_params.get('location')
        if location:
            queryset = queryset.filter(
                Q(location__icontains=location) | 
                Q(service_area__icontains=location)
            )
        
        return queryset


class ServicePostDetailView(generics.RetrieveAPIView):
    """
    GET /api/service-posts/:id
    Get single service post details
    """
    queryset = ServicePost.objects.all()
    serializer_class = ServicePostSerializer
    permission_classes = [permissions.AllowAny]


class ServicePostCreateView(generics.CreateAPIView):
    """
    POST /api/admin/service-posts
    Create new service post (Admin only)
    """
    queryset = ServicePost.objects.all()
    serializer_class = ServicePostSerializer
    permission_classes = [IsAdmin]


class ServicePostUpdateView(generics.UpdateAPIView):
    """
    PUT/PATCH /api/admin/service-posts/:id
    Update service post (Admin only)
    """
    queryset = ServicePost.objects.all()
    serializer_class = ServicePostSerializer
    permission_classes = [IsAdmin]


class ServicePostDeleteView(generics.DestroyAPIView):
    """
    DELETE /api/admin/service-posts/:id
    Delete service post (Admin only)
    """
    queryset = ServicePost.objects.all()
    serializer_class = ServicePostSerializer
    permission_classes = [IsAdmin]


# ============================================================================
# PROVIDER APPLICATIONS
# ============================================================================

class ProviderApplicationCreateView(generics.CreateAPIView):
    """
    POST /api/provider-applications
    Submit provider application
    """
    serializer_class = ProviderApplicationCreateSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def perform_create(self, serializer):
        serializer.save(user=self.request.user)
    
    def create(self, request, *args, **kwargs):
        # Check if user already has a pending/approved application
        existing = ProviderApplication.objects.filter(
            user=request.user,
            service_post_id=request.data.get('service_post'),
            status__in=['pending', 'approved']
        ).first()
        
        if existing:
            return Response({
                'success': False,
                'message': f'You already have a {existing.status} application for this service post.'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        
        return Response({
            'success': True,
            'message': 'Application submitted successfully',
            'data': ProviderApplicationSerializer(serializer.instance).data
        }, status=status.HTTP_201_CREATED)


class MyApplicationsView(generics.ListAPIView):
    """
    GET /api/provider-applications/my-applications
    Get user's provider applications
    """
    serializer_class = ProviderApplicationSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        return ProviderApplication.objects.filter(
            user=self.request.user
        ).select_related('service_post', 'reviewed_by')


class AllApplicationsView(generics.ListAPIView):
    """
    GET /api/admin/provider-applications
    List all applications with filters (Admin only)
    """
    serializer_class = ProviderApplicationSerializer
    permission_classes = [IsAdmin]
    
    def get_queryset(self):
        queryset = ProviderApplication.objects.all().select_related(
            'user', 'service_post', 'reviewed_by'
        )
        
        # Filter by status
        status_filter = self.request.query_params.get('status')
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        
        return queryset


class ReviewApplicationView(APIView):
    """
    PUT /api/admin/provider-applications/:id/review
    Approve or reject provider application (Admin only)
    """
    permission_classes = [IsAdmin]
    
    def put(self, request, pk):
        try:
            application = ProviderApplication.objects.select_related('user', 'service_post').get(pk=pk)
        except ProviderApplication.DoesNotExist:
            return Response({
                'success': False,
                'message': 'Application not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        serializer = ProviderApplicationReviewSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({
                'success': False,
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        new_status = serializer.validated_data['status']
        admin_notes = serializer.validated_data.get('admin_notes', '')
        
        # Update application
        application.status = new_status
        application.admin_notes = admin_notes
        application.reviewed_by = request.user
        application.reviewed_at = timezone.now()
        application.save()
        
        # If approved, update user role and create provider profile
        if new_status == 'approved':
            user = application.user
            user.role = 'provider'
            user.provider_status = 'approved'
            user.provider_approved_at = timezone.now()
            user.provider_approved_by = request.user
            user.save()
            
            # Create ProviderProfile if doesn't exist
            ProviderProfile.objects.get_or_create(
                user=user,
                defaults={
                    'business_name': application.full_name,
                    'service_category': application.service_post.category,
                }
            )
            
            # TODO: Send notification to user
        
        return Response({
            'success': True,
            'message': f'Application {new_status}',
            'data': ProviderApplicationSerializer(application).data
        }, status=status.HTTP_200_OK)


# ============================================================================
# PROVIDER DASHBOARD
# ============================================================================

class ProviderDashboardStatsView(APIView):
    """
    GET /api/provider/dashboard/stats
    Get provider dashboard statistics
    """
    permission_classes = [IsApprovedProvider]
    
    def get(self, request):
        user = request.user
        
        # Get provider profile - try both models
        provider_profile = None
        try:
            # Try ProviderProfile first (new model)
            provider_profile = ProviderProfile.objects.get(user=user)
            rating = float(provider_profile.rating)
            total_reviews = provider_profile.total_reviews
        except ProviderProfile.DoesNotExist:
            # Fallback to Provider model (old model)
            try:
                from .models import Provider
                provider = Provider.objects.get(user=user)
                rating = float(provider.average_rating)
                total_reviews = provider.total_reviews
            except Provider.DoesNotExist:
                return Response({
                    'success': False,
                    'message': 'Provider profile not found'
                }, status=status.HTTP_404_NOT_FOUND)
        
        # Get bookings stats
        all_bookings = Booking.objects.filter(provider_user=user)
        active_orders = all_bookings.filter(status__in=['pending', 'accepted', 'on_the_way', 'in_progress']).count()
        completed_orders = all_bookings.filter(status='completed').count()
        
        # Get services count
        total_services = ProviderService.objects.filter(provider=user, is_active=True).count()
        
        # Get earnings
        earnings = ProviderEarnings.objects.filter(provider=user)
        total_earnings = earnings.aggregate(total=Sum('net_amount'))['total'] or Decimal('0.00')
        
        # Weekly earnings (last 7 days)
        week_ago = timezone.now() - timedelta(days=7)
        weekly_earnings = earnings.filter(
            created_at__gte=week_ago
        ).aggregate(total=Sum('net_amount'))['total'] or Decimal('0.00')
        
        # Monthly earnings (last 30 days)
        month_ago = timezone.now() - timedelta(days=30)
        monthly_earnings = earnings.filter(
            created_at__gte=month_ago
        ).aggregate(total=Sum('net_amount'))['total'] or Decimal('0.00')
        
        # Get user details
        user_data = {
            'phone': str(user.phone) if hasattr(user, 'phone') and user.phone else '',
            'email': user.email if hasattr(user, 'email') else '',
            'full_name': user.full_name if hasattr(user, 'full_name') else '',
            'username': user.username if hasattr(user, 'username') else '',
        }
        
        return Response({
            'success': True,
            'data': {
                'user': user_data,
                'totalServices': total_services,
                'activeOrders': active_orders,
                'completedOrders': completed_orders,
                'totalEarnings': float(total_earnings),
                'weeklyEarnings': float(weekly_earnings),
                'monthlyEarnings': float(monthly_earnings),
                'rating': rating,
                'totalReviews': total_reviews
            }
        }, status=status.HTTP_200_OK)


class ProviderEarningsGraphView(APIView):
    """
    GET /api/provider/earnings/graph?period=week|month|year
    Get earnings graph data
    """
    permission_classes = [IsApprovedProvider]
    
    def get(self, request):
        period = request.query_params.get('period', 'week')
        user = request.user
        
        # Calculate date range
        today = timezone.now().date()
        if period == 'week':
            start_date = today - timedelta(days=6)
            labels = [(start_date + timedelta(days=i)).strftime('%a') for i in range(7)]
        elif period == 'month':
            start_date = today - timedelta(days=29)
            labels = [(start_date + timedelta(days=i)).strftime('%d') for i in range(30)]
        elif period == 'year':
            start_date = today - timedelta(days=364)
            labels = [(start_date + timedelta(days=i*30)).strftime('%b') for i in range(12)]
        else:
            return Response({
                'success': False,
                'message': 'Invalid period. Use week, month, or year'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Get earnings data
        earnings = ProviderEarnings.objects.filter(
            provider=user,
            created_at__date__gte=start_date
        ).values('created_at__date').annotate(
            total=Sum('net_amount')
        ).order_by('created_at__date')
        
        # Create earnings map
        earnings_map = {str(e['created_at__date']): float(e['total']) for e in earnings}
        
        # Fill in earnings for each day
        earnings_data = []
        if period == 'week':
            for i in range(7):
                date = (start_date + timedelta(days=i)).strftime('%Y-%m-%d')
                earnings_data.append(earnings_map.get(date, 0))
        elif period == 'month':
            for i in range(30):
                date = (start_date + timedelta(days=i)).strftime('%Y-%m-%d')
                earnings_data.append(earnings_map.get(date, 0))
        else:  # year
            for i in range(12):
                month_start = start_date + timedelta(days=i*30)
                month_end = month_start + timedelta(days=30)
                month_total = sum(
                    earnings_map.get((month_start + timedelta(days=j)).strftime('%Y-%m-%d'), 0)
                    for j in range(30)
                )
                earnings_data.append(month_total)
        
        return Response({
            'success': True,
            'data': {
                'labels': labels,
                'earnings': earnings_data
            }
        }, status=status.HTTP_200_OK)


# ============================================================================
# PROVIDER SERVICE MANAGEMENT
# ============================================================================

class ProviderServiceListView(generics.ListAPIView):
    """
    GET /api/provider/services
    Get provider's services
    """
    serializer_class = ProviderServiceListSerializer
    permission_classes = [IsApprovedProvider]
    
    def get_queryset(self):
        queryset = ProviderService.objects.filter(provider=self.request.user)
        
        # Filter by active status
        is_active = self.request.query_params.get('isActive')
        if is_active is not None:
            queryset = queryset.filter(is_active=is_active.lower() == 'true')
        
        return queryset


class ProviderServiceCreateView(generics.CreateAPIView):
    """
    POST /api/provider/services
    Create new service
    """
    serializer_class = ProviderServiceCreateSerializer
    permission_classes = [IsApprovedProvider]
    
    def perform_create(self, serializer):
        serializer.save(provider=self.request.user)
    
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        
        # Update provider profile service count
        try:
            profile = ProviderProfile.objects.get(user=request.user)
            profile.total_services = ProviderService.objects.filter(
                provider=request.user, is_active=True
            ).count()
            profile.save()
        except ProviderProfile.DoesNotExist:
            pass
        
        return Response({
            'success': True,
            'message': 'Service created successfully',
            'data': ProviderServiceSerializer(serializer.instance).data
        }, status=status.HTTP_201_CREATED)


class ProviderServiceUpdateView(generics.UpdateAPIView):
    """
    PUT/PATCH /api/provider/services/:id
    Update service
    """
    serializer_class = ProviderServiceCreateSerializer
    permission_classes = [IsApprovedProvider]
    
    def get_queryset(self):
        return ProviderService.objects.filter(provider=self.request.user)
    
    def update(self, request, *args, **kwargs):
        response = super().update(request, *args, **kwargs)
        return Response({
            'success': True,
            'message': 'Service updated successfully',
            'data': ProviderServiceSerializer(self.get_object()).data
        }, status=status.HTTP_200_OK)


class ProviderServiceDeleteView(generics.DestroyAPIView):
    """
    DELETE /api/provider/services/:id
    Delete service
    """
    permission_classes = [IsApprovedProvider]
    
    def get_queryset(self):
        return ProviderService.objects.filter(provider=self.request.user)
    
    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        self.perform_destroy(instance)
        
        # Update provider profile service count
        try:
            profile = ProviderProfile.objects.get(user=request.user)
            profile.total_services = ProviderService.objects.filter(
                provider=request.user, is_active=True
            ).count()
            profile.save()
        except ProviderProfile.DoesNotExist:
            pass
        
        return Response({
            'success': True,
            'message': 'Service deleted successfully'
        }, status=status.HTTP_200_OK)


class ProviderServiceToggleStatusView(APIView):
    """
    PATCH /api/provider/services/:id/toggle-status
    Toggle service active status
    """
    permission_classes = [IsApprovedProvider]
    
    def patch(self, request, pk):
        try:
            service = ProviderService.objects.get(pk=pk, provider=request.user)
        except ProviderService.DoesNotExist:
            return Response({
                'success': False,
                'message': 'Service not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        service.is_active = not service.is_active
        service.save()
        
        return Response({
            'success': True,
            'message': f'Service {"activated" if service.is_active else "deactivated"}',
            'data': ProviderServiceSerializer(service).data
        }, status=status.HTTP_200_OK)


# ============================================================================
# PROVIDER PROFILE MANAGEMENT
# ============================================================================

class ProviderProfileView(APIView):
    """
    GET /api/provider/profile
    Get provider profile
    """
    permission_classes = [IsApprovedProvider]
    
    def get(self, request):
        try:
            profile = ProviderProfile.objects.get(user=request.user)
            return Response({
                'success': True,
                'data': ProviderProfileSerializer(profile).data
            }, status=status.HTTP_200_OK)
        except ProviderProfile.DoesNotExist:
            return Response({
                'success': False,
                'message': 'Provider profile not found'
            }, status=status.HTTP_404_NOT_FOUND)


class ProviderProfileUpdateView(APIView):
    """
    PUT /api/provider/profile
    Update provider profile
    """
    permission_classes = [IsApprovedProvider]
    
    def put(self, request):
        try:
            profile = ProviderProfile.objects.get(user=request.user)
        except ProviderProfile.DoesNotExist:
            return Response({
                'success': False,
                'message': 'Provider profile not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        serializer = ProviderProfileSerializer(profile, data=request.data, partial=True)
        if not serializer.is_valid():
            return Response({
                'success': False,
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        serializer.save()
        
        return Response({
            'success': True,
            'message': 'Profile updated successfully',
            'data': serializer.data
        }, status=status.HTTP_200_OK)


# ============================================================================
# PROVIDER EARNINGS
# ============================================================================

class ProviderEarningsListView(generics.ListAPIView):
    """
    GET /api/provider/earnings
    Get earnings history
    """
    serializer_class = ProviderEarningsSerializer
    permission_classes = [IsApprovedProvider]
    
    def get_queryset(self):
        queryset = ProviderEarnings.objects.filter(
            provider=self.request.user
        ).select_related('booking')
        
        # Filter by date range
        start_date = self.request.query_params.get('startDate')
        end_date = self.request.query_params.get('endDate')
        
        if start_date:
            queryset = queryset.filter(created_at__date__gte=start_date)
        if end_date:
            queryset = queryset.filter(created_at__date__lte=end_date)
        
        # Filter by status
        payment_status = self.request.query_params.get('status')
        if payment_status:
            queryset = queryset.filter(payment_status=payment_status)
        
        return queryset


class ProviderEarningsSummaryView(APIView):
    """
    GET /api/provider/earnings/summary
    Get earnings summary
    """
    permission_classes = [IsApprovedProvider]
    
    def get(self, request):
        user = request.user
        earnings = ProviderEarnings.objects.filter(provider=user)
        
        total_earnings = earnings.aggregate(total=Sum('net_amount'))['total'] or Decimal('0.00')
        pending_payments = earnings.filter(
            payment_status='pending'
        ).aggregate(total=Sum('net_amount'))['total'] or Decimal('0.00')
        paid_amount = earnings.filter(
            payment_status='paid'
        ).aggregate(total=Sum('net_amount'))['total'] or Decimal('0.00')
        
        # This month
        today = timezone.now().date()
        month_start = today.replace(day=1)
        this_month_earnings = earnings.filter(
            created_at__date__gte=month_start
        ).aggregate(total=Sum('net_amount'))['total'] or Decimal('0.00')
        
        # Last month
        last_month_end = month_start - timedelta(days=1)
        last_month_start = last_month_end.replace(day=1)
        last_month_earnings = earnings.filter(
            created_at__date__gte=last_month_start,
            created_at__date__lte=last_month_end
        ).aggregate(total=Sum('net_amount'))['total'] or Decimal('0.00')
        
        return Response({
            'success': True,
            'data': {
                'totalEarnings': float(total_earnings),
                'pendingPayments': float(pending_payments),
                'paidAmount': float(paid_amount),
                'thisMonthEarnings': float(this_month_earnings),
                'lastMonthEarnings': float(last_month_earnings)
            }
        }, status=status.HTTP_200_OK)
