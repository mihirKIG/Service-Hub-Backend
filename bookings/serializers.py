from rest_framework import serializers
from .models import Booking, BookingAttachment
from providers.serializers import ProviderListSerializer
from users.serializers import UserSerializer


class BookingAttachmentSerializer(serializers.ModelSerializer):
    """Serializer for BookingAttachment model"""
    uploaded_by_name = serializers.CharField(source='uploaded_by.full_name', read_only=True)
    
    class Meta:
        model = BookingAttachment
        fields = '__all__'
        read_only_fields = ('booking', 'uploaded_by', 'created_at')


class BookingSerializer(serializers.ModelSerializer):
    """Serializer for Booking model"""
    customer = UserSerializer(read_only=True)
    provider = ProviderListSerializer(read_only=True)
    attachments = BookingAttachmentSerializer(many=True, read_only=True)
    
    class Meta:
        model = Booking
        fields = '__all__'
        read_only_fields = (
            'customer', 'total_amount', 'created_at', 'updated_at',
            'confirmed_at', 'completed_at', 'cancelled_at'
        )


class BookingCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating bookings"""
    provider_id = serializers.IntegerField(write_only=True)
    payment_transaction_id = serializers.CharField(write_only=True, required=False, allow_blank=True)
    payment_status = serializers.ChoiceField(
        choices=Booking.PAYMENT_STATUS,
        write_only=True,
        required=False,
        default='pending'
    )
    
    class Meta:
        model = Booking
        fields = (
            'provider_id', 'service_title', 'service_description',
            'booking_date', 'start_time', 'end_time', 'duration_hours',
            'service_address', 'city', 'postal_code', 'customer_notes',
            'payment_transaction_id', 'payment_status'
        )
    
    def validate(self, attrs):
        from providers.models import Provider
        from django.utils import timezone
        import datetime
        from decimal import Decimal
        
        # Validate provider exists
        provider_id = attrs.get('provider_id')
        try:
            provider = Provider.objects.get(id=provider_id)
        except Provider.DoesNotExist:
            raise serializers.ValidationError({"provider_id": "Provider not found"})
        
        # Validate provider is available
        if not provider.is_available or provider.status != 'approved':
            raise serializers.ValidationError({"provider_id": "Provider is not available"})
        
        # Validate booking date is in the future
        booking_datetime = datetime.datetime.combine(attrs['booking_date'], attrs['start_time'])
        if timezone.make_aware(booking_datetime) < timezone.now():
            raise serializers.ValidationError({"booking_date": "Booking date must be in the future"})
        
        # Validate end time is after start time
        if attrs['end_time'] <= attrs['start_time']:
            raise serializers.ValidationError({"end_time": "End time must be after start time"})
        
        # Ensure duration_hours is a Decimal (frontend sends string)
        if 'duration_hours' in attrs:
            attrs['duration_hours'] = Decimal(str(attrs['duration_hours']))
        
        attrs['provider'] = provider
        attrs['hourly_rate'] = provider.hourly_rate
        
        return attrs
    
    def create(self, validated_data):
        provider_id = validated_data.pop('provider_id')
        provider = validated_data.pop('provider')
        payment_transaction_id = validated_data.pop('payment_transaction_id', '')
        payment_status = validated_data.pop('payment_status', 'pending')
        customer = self.context['request'].user
        
        booking = Booking.objects.create(
            customer=customer,
            provider=provider,
            provider_user=provider.user,
            payment_status=payment_status,
            **validated_data
        )
        
        # Set advance_payment amount if payment was made
        if payment_status == 'advance_paid' and booking.total_amount:
            booking.advance_payment = booking.total_amount * 0.10
            booking.save(update_fields=['advance_payment'])
        
        # Link payment to booking if transaction ID is provided
        if payment_transaction_id:
            try:
                from payments.models import Payment
                payment = Payment.objects.get(tran_id=payment_transaction_id)
                payment.booking = booking
                payment.save(update_fields=['booking'])
            except Exception:
                pass
        
        return booking


class BookingUpdateSerializer(serializers.ModelSerializer):
    """Serializer for updating booking status"""
    
    class Meta:
        model = Booking
        fields = ('status', 'provider_notes', 'cancellation_reason')
    
    def validate_status(self, value):
        current_status = self.instance.status
        
        # Define valid status transitions
        valid_transitions = {
            'pending': ['confirmed', 'cancelled'],
            'confirmed': ['in_progress', 'cancelled'],
            'in_progress': ['completed', 'cancelled'],
            'completed': [],
            'cancelled': ['refunded'],
            'refunded': []
        }
        
        if value not in valid_transitions.get(current_status, []):
            raise serializers.ValidationError(
                f"Cannot change status from {current_status} to {value}"
            )
        
        return value
    
    def update(self, instance, validated_data):
        from django.utils import timezone
        
        status = validated_data.get('status')
        
        # Update timestamp based on status
        if status == 'confirmed' and not instance.confirmed_at:
            instance.confirmed_at = timezone.now()
        elif status == 'completed' and not instance.completed_at:
            instance.completed_at = timezone.now()
            # Update provider stats
            instance.provider.completed_bookings += 1
            instance.provider.save()
        elif status == 'cancelled' and not instance.cancelled_at:
            instance.cancelled_at = timezone.now()
            instance.cancelled_by = self.context['request'].user
        
        return super().update(instance, validated_data)
