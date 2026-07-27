from rest_framework import serializers
from .models import Payment, ProviderEarnings


class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = '__all__'
        read_only_fields = ['user', 'created_at', 'updated_at']


class PaymentInitiateSerializer(serializers.Serializer):
    booking_id = serializers.IntegerField(required=False, allow_null=True)
    total_amount = serializers.DecimalField(max_digits=10, decimal_places=2)
    customer_name = serializers.CharField(max_length=100)
    customer_email = serializers.EmailField()
    customer_phone = serializers.CharField(max_length=15)
    customer_address = serializers.CharField(max_length=255)
    payment_method = serializers.CharField(max_length=50, required=False, default='bkash')
    success_url = serializers.URLField(required=False, allow_blank=True)
    fail_url = serializers.URLField(required=False, allow_blank=True)
    cancel_url = serializers.URLField(required=False, allow_blank=True)


# ============================================================================
# NEW SERIALIZERS FOR PROVIDER EARNINGS
# ============================================================================

class ProviderEarningsSerializer(serializers.ModelSerializer):
    """Serializer for ProviderEarnings model"""
    provider_name = serializers.CharField(source='provider.full_name', read_only=True)
    booking_id = serializers.IntegerField(source='booking.id', read_only=True)
    booking_service = serializers.CharField(source='booking.service_title', read_only=True)
    
    class Meta:
        model = ProviderEarnings
        fields = '__all__'
        read_only_fields = (
            'provider', 'booking', 'net_amount',
            'paid_at', 'created_at'
        )


class ProviderEarningsSummarySerializer(serializers.Serializer):
    """Serializer for earnings summary"""
    total_earnings = serializers.DecimalField(max_digits=10, decimal_places=2)
    pending_payments = serializers.DecimalField(max_digits=10, decimal_places=2)
    paid_amount = serializers.DecimalField(max_digits=10, decimal_places=2)
    this_month_earnings = serializers.DecimalField(max_digits=10, decimal_places=2)
    last_month_earnings = serializers.DecimalField(max_digits=10, decimal_places=2)

