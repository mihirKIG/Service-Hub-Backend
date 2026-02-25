from rest_framework import serializers
from .models import (
    ServiceCategory, Provider, ProviderAvailability, ProviderPortfolio,
    ProviderProfile, ServicePost, ProviderApplication, ProviderService
)
from users.serializers import UserSerializer


class ServiceCategorySerializer(serializers.ModelSerializer):
    """Serializer for ServiceCategory model"""
    
    class Meta:
        model = ServiceCategory
        fields = '__all__'
        read_only_fields = ('created_at', 'updated_at')


class ProviderAvailabilitySerializer(serializers.ModelSerializer):
    """Serializer for ProviderAvailability model"""
    day_name = serializers.CharField(source='get_day_of_week_display', read_only=True)
    
    class Meta:
        model = ProviderAvailability
        fields = '__all__'
        read_only_fields = ('provider',)


class ProviderPortfolioSerializer(serializers.ModelSerializer):
    """Serializer for ProviderPortfolio model"""
    
    class Meta:
        model = ProviderPortfolio
        fields = '__all__'
        read_only_fields = ('provider', 'created_at')


class ProviderSerializer(serializers.ModelSerializer):
    """Serializer for Provider model"""
    user = UserSerializer(read_only=True)
    categories = ServiceCategorySerializer(many=True, read_only=True)
    category_ids = serializers.PrimaryKeyRelatedField(
        many=True,
        write_only=True,
        queryset=ServiceCategory.objects.all(),
        source='categories'
    )
    availability = ProviderAvailabilitySerializer(many=True, read_only=True)
    portfolio = ProviderPortfolioSerializer(many=True, read_only=True)
    completion_rate = serializers.ReadOnlyField()
    
    class Meta:
        model = Provider
        fields = '__all__'
        read_only_fields = (
            'user', 'average_rating', 'total_reviews',
            'total_bookings', 'completed_bookings', 'created_at', 'updated_at'
        )


class ProviderListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for provider listings"""
    user_name = serializers.CharField(source='user.full_name', read_only=True)
    categories = ServiceCategorySerializer(many=True, read_only=True)
    
    class Meta:
        model = Provider
        fields = (
            'id', 'user_name', 'business_name', 'bio', 'cover_image', 'categories',
            'hourly_rate', 'city', 'state', 'average_rating',
            'total_reviews', 'completion_rate', 'is_available'
        )


class ProviderCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating provider profile"""
    category_ids = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=ServiceCategory.objects.all(),
        source='categories'
    )
    
    class Meta:
        model = Provider
        fields = (
            'business_name', 'bio', 'cover_image', 'category_ids', 'experience_years',
            'hourly_rate', 'city', 'state', 'country', 'postal_code',
            'latitude', 'longitude', 'id_document', 'certifications'
        )
    
    def create(self, validated_data):
        categories = validated_data.pop('categories')
        user = self.context['request'].user
        provider = Provider.objects.create(user=user, **validated_data)
        provider.categories.set(categories)
        return provider


# ============================================================================
# NEW SERIALIZERS FOR PROVIDER & USER ROLE SEPARATION SYSTEM
# ============================================================================

class ProviderProfileSerializer(serializers.ModelSerializer):
    """Serializer for ProviderProfile model"""
    user_name = serializers.CharField(source='user.full_name', read_only=True)
    user_phone = serializers.CharField(source='user.phone', read_only=True)
    user_email = serializers.EmailField(source='user.email', read_only=True)
    
    class Meta:
        model = ProviderProfile
        fields = '__all__'
        read_only_fields = (
            'user', 'verified', 'rating', 'total_reviews',
            'total_earnings', 'total_services', 'total_completed_orders',
            'created_at', 'updated_at'
        )


class ServicePostSerializer(serializers.ModelSerializer):
    """Serializer for ServicePost model"""
    
    class Meta:
        model = ServicePost
        fields = '__all__'
        read_only_fields = ('created_at', 'updated_at')


class ServicePostListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for listing service posts"""
    
    class Meta:
        model = ServicePost
        fields = (
            'id', 'title', 'category', 'description',
            'location', 'service_area', 'positions_available',
            'is_active', 'created_at'
        )


class ProviderApplicationSerializer(serializers.ModelSerializer):
    """Serializer for ProviderApplication model"""
    service_post_title = serializers.CharField(source='service_post.title', read_only=True)
    service_post_category = serializers.CharField(source='service_post.category', read_only=True)
    reviewed_by_name = serializers.CharField(source='reviewed_by.full_name', read_only=True)
    
    class Meta:
        model = ProviderApplication
        fields = '__all__'
        read_only_fields = (
            'user', 'status', 'reviewed_by', 'reviewed_at',
            'created_at', 'updated_at'
        )
    
    def validate(self, attrs):
        # Check if user already has an application for this service post
        user = self.context['request'].user
        service_post = attrs.get('service_post')
        
        if ProviderApplication.objects.filter(user=user, service_post=service_post).exists():
            raise serializers.ValidationError(
                "You have already submitted an application for this service post."
            )
        
        return attrs


class ProviderApplicationCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating provider applications"""
    
    class Meta:
        model = ProviderApplication
        fields = (
            'service_post', 'full_name', 'phone', 'email',
            'skills', 'experience', 'qualifications',
            'location', 'service_area', 'documents'
        )


class ProviderApplicationReviewSerializer(serializers.Serializer):
    """Serializer for reviewing provider applications"""
    status = serializers.ChoiceField(choices=['approved', 'rejected'])
    admin_notes = serializers.CharField(required=False, allow_blank=True)


class ProviderServiceSerializer(serializers.ModelSerializer):
    """Serializer for ProviderService model"""
    provider_name = serializers.CharField(source='provider.full_name', read_only=True)
    
    class Meta:
        model = ProviderService
        fields = '__all__'
        read_only_fields = ('provider', 'created_at', 'updated_at')


class ProviderServiceListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for listing provider services"""
    
    class Meta:
        model = ProviderService
        fields = (
            'id', 'service_name', 'category', 'pricing_type',
            'price', 'estimated_delivery_time', 'is_active', 'created_at'
        )


class ProviderServiceCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating provider services"""
    
    class Meta:
        model = ProviderService
        fields = (
            'service_name', 'category', 'description',
            'pricing_type', 'price', 'estimated_delivery_time',
            'tags', 'images'
        )

