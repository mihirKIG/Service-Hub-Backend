from django.contrib import admin
from .models import (
    ServiceCategory, Provider, ProviderAvailability, ProviderPortfolio,
    ProviderProfile, ServicePost, ProviderApplication, ProviderService
)


@admin.register(ServiceCategory)
class ServiceCategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'is_active', 'created_at')
    list_filter = ('is_active',)
    search_fields = ('name', 'description')


@admin.register(Provider)
class ProviderAdmin(admin.ModelAdmin):
    list_display = ('business_name', 'user', 'status', 'city', 'hourly_rate', 'average_rating', 'is_available')
    list_filter = ('status', 'is_available', 'city', 'state')
    search_fields = ('business_name', 'user__phone', 'user__email', 'city')
    filter_horizontal = ('categories',)
    readonly_fields = ('average_rating', 'total_reviews', 'total_bookings', 'completed_bookings')


@admin.register(ProviderAvailability)
class ProviderAvailabilityAdmin(admin.ModelAdmin):
    list_display = ('provider', 'day_of_week', 'start_time', 'end_time', 'is_available')
    list_filter = ('day_of_week', 'is_available')


@admin.register(ProviderPortfolio)
class ProviderPortfolioAdmin(admin.ModelAdmin):
    list_display = ('provider', 'title', 'created_at')
    search_fields = ('provider__business_name', 'title')


# ============================================================================
# NEW ADMIN REGISTRATIONS FOR PROVIDER & USER ROLE SEPARATION SYSTEM
# ============================================================================

@admin.register(ProviderProfile)
class ProviderProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'business_name', 'service_category', 'verified', 'rating', 'total_completed_orders', 'total_earnings')
    list_filter = ('verified', 'service_category', 'created_at')
    search_fields = ('user__phone', 'user__email', 'business_name')
    readonly_fields = ('rating', 'total_reviews', 'total_earnings', 'total_services', 'total_completed_orders', 'created_at', 'updated_at')
    
    fieldsets = (
        ('User Information', {
            'fields': ('user',)
        }),
        ('Profile Details', {
            'fields': ('business_name', 'service_category', 'bio', 'profile_image', 'verified')
        }),
        ('Statistics', {
            'fields': ('rating', 'total_reviews', 'total_earnings', 'total_services', 'total_completed_orders')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at')
        }),
    )


@admin.register(ServicePost)
class ServicePostAdmin(admin.ModelAdmin):
    list_display = ('title', 'category', 'location', 'positions_available', 'is_active', 'created_at')
    list_filter = ('is_active', 'category', 'created_at')
    search_fields = ('title', 'category', 'location', 'description')
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('title', 'category', 'description')
        }),
        ('Requirements', {
            'fields': ('required_skills', 'qualifications', 'experience_requirements')
        }),
        ('Location & Availability', {
            'fields': ('location', 'service_area', 'positions_available', 'is_active')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    readonly_fields = ('created_at', 'updated_at')


@admin.register(ProviderApplication)
class ProviderApplicationAdmin(admin.ModelAdmin):
    list_display = ('full_name', 'service_post', 'status', 'created_at', 'reviewed_at')
    list_filter = ('status', 'created_at', 'reviewed_at')
    search_fields = ('full_name', 'email', 'phone', 'user__phone')
    readonly_fields = ('created_at', 'updated_at')
    
    fieldsets = (
        ('Application Details', {
            'fields': ('user', 'service_post', 'status')
        }),
        ('Applicant Information', {
            'fields': ('full_name', 'phone', 'email', 'location', 'service_area')
        }),
        ('Qualifications', {
            'fields': ('skills', 'experience', 'qualifications', 'documents')
        }),
        ('Review', {
            'fields': ('admin_notes', 'reviewed_by', 'reviewed_at')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def save_model(self, request, obj, form, change):
        # Auto-approve workflow
        if change and obj.status == 'approved' and not obj.reviewed_by:
            obj.reviewed_by = request.user
            from django.utils import timezone
            obj.reviewed_at = timezone.now()
            
            # Update user role
            obj.user.role = 'provider'
            obj.user.provider_status = 'approved'
            obj.user.provider_approved_at = timezone.now()
            obj.user.provider_approved_by = request.user
            obj.user.save()
            
            # Create provider profile
            ProviderProfile.objects.get_or_create(
                user=obj.user,
                defaults={
                    'business_name': obj.full_name,
                    'service_category': obj.service_post.category,
                }
            )
        
        super().save_model(request, obj, form, change)


@admin.register(ProviderService)
class ProviderServiceAdmin(admin.ModelAdmin):
    list_display = ('service_name', 'provider', 'category', 'pricing_type', 'price', 'is_active', 'created_at')
    list_filter = ('is_active', 'pricing_type', 'category', 'created_at')
    search_fields = ('service_name', 'provider__phone', 'provider__email', 'category')
    readonly_fields = ('created_at', 'updated_at')
    
    fieldsets = (
        ('Service Information', {
            'fields': ('provider', 'service_name', 'category', 'description')
        }),
        ('Pricing', {
            'fields': ('pricing_type', 'price', 'estimated_delivery_time')
        }),
        ('Media & Tags', {
            'fields': ('images', 'tags')
        }),
        ('Status', {
            'fields': ('is_active',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

