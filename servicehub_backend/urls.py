"""
URL configuration for servicehub_backend project.
"""
from django.contrib import admin
from django.urls import path, include, re_path
from django.conf import settings
from django.conf.urls.static import static
from rest_framework import permissions
from drf_yasg.views import get_schema_view
from drf_yasg import openapi
from utils.views import FileUploadView
from django.views.generic import TemplateView

schema_view = get_schema_view(
    openapi.Info(
        title="ServiceHub API",
        default_version='v1',
        description="API documentation for ServiceHub platform",
        terms_of_service="https://www.servicehub.com/terms/",
        contact=openapi.Contact(email="contact@servicehub.com"),
        license=openapi.License(name="BSD License"),
    ),
    public=True,
    permission_classes=(permissions.AllowAny,),
)

urlpatterns = [
    path('admin/', admin.site.urls),
    
    # API Documentation
    path('swagger/', schema_view.with_ui('swagger', cache_timeout=0), name='schema-swagger-ui'),
    path('redoc/', schema_view.with_ui('redoc', cache_timeout=0), name='schema-redoc'),
    
    # API endpoints
    path('api/users/', include('users.urls')),
    path('api/services/', include('services.urls')),
    path('api/bookings/', include('bookings.urls')),
    path('api/payments/', include('payments.urls')),
    path('api/reviews/', include('reviews.urls')),
    path('api/notifications/', include('notifications.urls')),
    path('api/chat/', include('chat.urls')),
    path('api/ai-chat/', include('ai_chat.urls')),
    
    # File Upload
    path('api/upload/', FileUploadView.as_view(), name='file-upload'),
    
    # Provider system routes (must be after more specific routes)
    path('api/', include('providers.urls_provider_system')),
    path('api/providers/', include('providers.urls')),
]

# Serve media files in development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)

# Serve SPA index for non-API routes so client-side routing works
# Exclude admin, api and docs paths from this catch-all
urlpatterns += [
    re_path(r'^(?!api|admin|swagger|redoc).*$', TemplateView.as_view(template_name='index.html')),
]
