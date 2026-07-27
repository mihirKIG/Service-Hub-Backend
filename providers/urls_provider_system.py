"""
URL routing for Provider & User Role Separation System
"""
from django.urls import path
from .views_provider_system import (
    # Service Posts
    ServicePostListView,
    ServicePostDetailView,
    ServicePostCreateView,
    ServicePostUpdateView,
    ServicePostDeleteView,
    # Provider Applications
    ProviderApplicationCreateView,
    MyApplicationsView,
    AllApplicationsView,
    ReviewApplicationView,
    # Provider Dashboard
    ProviderDashboardStatsView,
    ProviderEarningsGraphView,
    # Provider Services
    ProviderServiceListView,
    ProviderServiceCreateView,
    ProviderServiceUpdateView,
    ProviderServiceDeleteView,
    ProviderServiceToggleStatusView,
    # Provider Profile
    ProviderProfileView,
    ProviderProfileUpdateView,
    # Provider Earnings
    ProviderEarningsListView,
    ProviderEarningsSummaryView,
)
from .views_provider_orders import (
    ProviderOrderListView,
    ProviderOrderDetailView,
    AcceptOrderView,
    RejectOrderView,
    UpdateOrderStatusView,
    UploadWorkProofView,
    CancelOrderView,
)

# These URLs will be prefixed with 'api/' in main urls.py
provider_system_urls = [
    # ============================================================================
    # SERVICE POSTS - Available Provider Positions
    # ============================================================================
    path('service-posts/', ServicePostListView.as_view(), name='service-posts-list'),
    path('service-posts/<int:pk>/', ServicePostDetailView.as_view(), name='service-posts-detail'),
    
    # Admin routes for service posts
    path('admin/service-posts/', ServicePostCreateView.as_view(), name='admin-service-posts-create'),
    path('admin/service-posts/<int:pk>/', ServicePostUpdateView.as_view(), name='admin-service-posts-update'),
    path('admin/service-posts/<int:pk>/delete/', ServicePostDeleteView.as_view(), name='admin-service-posts-delete'),
    
    # ============================================================================
    # PROVIDER APPLICATIONS
    # ============================================================================
    path('provider-applications/', ProviderApplicationCreateView.as_view(), name='provider-applications-create'),
    path('provider-applications/my-applications/', MyApplicationsView.as_view(), name='my-applications'),
    
    # Admin routes for applications
    path('admin/provider-applications/', AllApplicationsView.as_view(), name='admin-applications-list'),
    path('admin/provider-applications/<int:pk>/review/', ReviewApplicationView.as_view(), name='admin-applications-review'),
    
    # ============================================================================
    # PROVIDER DASHBOARD
    # ============================================================================
    path('provider/dashboard/stats/', ProviderDashboardStatsView.as_view(), name='provider-dashboard-stats'),
    path('provider/earnings/graph/', ProviderEarningsGraphView.as_view(), name='provider-earnings-graph'),
    
    # ============================================================================
    # PROVIDER SERVICE MANAGEMENT
    # ============================================================================
    path('provider/services/', ProviderServiceListView.as_view(), name='provider-services-list'),
    path('provider/services/create/', ProviderServiceCreateView.as_view(), name='provider-services-create'),
    path('provider/services/<int:pk>/', ProviderServiceUpdateView.as_view(), name='provider-services-update'),
    path('provider/services/<int:pk>/delete/', ProviderServiceDeleteView.as_view(), name='provider-services-delete'),
    path('provider/services/<int:pk>/toggle-status/', ProviderServiceToggleStatusView.as_view(), name='provider-services-toggle'),
    
    # ============================================================================
    # PROVIDER PROFILE
    # ============================================================================
    path('provider/profile/', ProviderProfileView.as_view(), name='provider-profile'),
    path('provider/profile/update/', ProviderProfileUpdateView.as_view(), name='provider-profile-update'),
    
    # ============================================================================
    # PROVIDER EARNINGS
    # ============================================================================
    path('provider/earnings/', ProviderEarningsListView.as_view(), name='provider-earnings-list'),
    path('provider/earnings/summary/', ProviderEarningsSummaryView.as_view(), name='provider-earnings-summary'),
    
    # ============================================================================
    # PROVIDER ORDER MANAGEMENT
    # ============================================================================
    path('provider/orders/', ProviderOrderListView.as_view(), name='provider-orders-list'),
    path('provider/orders/<int:pk>/', ProviderOrderDetailView.as_view(), name='provider-orders-detail'),
    path('provider/orders/<int:pk>/accept/', AcceptOrderView.as_view(), name='provider-orders-accept'),
    path('provider/orders/<int:pk>/reject/', RejectOrderView.as_view(), name='provider-orders-reject'),
    path('provider/orders/<int:pk>/status/', UpdateOrderStatusView.as_view(), name='provider-orders-status'),
    path('provider/orders/<int:pk>/work-proof/', UploadWorkProofView.as_view(), name='provider-orders-work-proof'),
    path('provider/orders/<int:pk>/cancel/', CancelOrderView.as_view(), name='provider-orders-cancel'),
]

urlpatterns = provider_system_urls
