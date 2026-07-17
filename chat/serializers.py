from rest_framework import serializers
from .models import ChatRoom, Message
from users.serializers import UserSerializer


class MessageSerializer(serializers.ModelSerializer):
    """Serializer for Message model"""
    sender = UserSerializer(read_only=True)
    sender_name = serializers.CharField(source='sender.full_name', read_only=True)
    
    class Meta:
        model = Message
        fields = '__all__'
        read_only_fields = ('sender', 'chatroom', 'created_at', 'read_at')


class MessageCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating messages"""
    
    class Meta:
        model = Message
        fields = ('message_type', 'content', 'file')


class ChatRoomSerializer(serializers.ModelSerializer):
    """Serializer for ChatRoom model with comprehensive booking details"""
    customer = UserSerializer(read_only=True)
    provider = UserSerializer(read_only=True)
    booking = serializers.SerializerMethodField()
    last_message = serializers.SerializerMethodField()
    unread_count = serializers.SerializerMethodField()
    
    class Meta:
        model = ChatRoom
        fields = ['id', 'booking', 'customer', 'provider', 'is_active', 
                  'created_at', 'updated_at', 'last_message', 'unread_count']
        read_only_fields = ('customer', 'provider', 'booking', 'created_at', 'updated_at')
    
    def get_booking(self, obj):
        """Get comprehensive booking details"""
        if obj.booking:
            booking = obj.booking
            return {
                'id': booking.id,
                'service_title': booking.service_title,
                'service_description': booking.service_description,
                'booking_date': booking.booking_date,
                'start_time': booking.start_time,
                'end_time': booking.end_time,
                'status': booking.status,
                'payment_status': booking.payment_status,
                'total_amount': str(booking.total_amount),
                'service_address': booking.service_address,
                'city': booking.city,
                'created_at': booking.created_at,
            }
        return None
    
    def get_last_message(self, obj):
        """Get the last message in the chat room"""
        last_message = obj.messages.filter(is_deleted=False).order_by('-created_at').first()
        if last_message:
            return {
                'id': last_message.id,
                'message': last_message.content,
                'message_type': last_message.message_type,
                'sender': {
                    'id': last_message.sender.id,
                    'full_name': last_message.sender.full_name,
                    'email': last_message.sender.email,
                },
                'created_at': last_message.created_at,
                'is_read': last_message.is_read,
            }
        return None
    
    def get_unread_count(self, obj):
        """Get count of unread messages for current user"""
        request = self.context.get('request')
        if request and request.user:
            return obj.messages.filter(
                is_read=False, 
                is_deleted=False
            ).exclude(sender=request.user).count()
        return 0


class ChatRoomCreateSerializer(serializers.Serializer):
    """Serializer for creating/getting chat rooms based on booking"""
    booking_id = serializers.IntegerField(required=False)
    bookingId = serializers.IntegerField(required=False)  # Support camelCase from frontend
    
    def create(self, validated_data):
        """Not used - chat creation handled in view"""
        raise NotImplementedError("Use get_or_create_booking_chat view instead")
    
    def update(self, instance, validated_data):
        """Not used - chat rooms are not updated via this serializer"""
        raise NotImplementedError("Chat rooms cannot be updated")
    
    def validate(self, attrs):
        """Allow both booking_id and bookingId"""
        booking_id = attrs.get('booking_id') or attrs.get('bookingId')
        
        if not booking_id:
            raise serializers.ValidationError({
                "booking_id": "This field is required. Provide either booking_id or bookingId"
            })
        
        # Store in consistent format
        attrs['booking_id'] = booking_id
        if 'bookingId' in attrs:
            del attrs['bookingId']
        
        return attrs
    
    def validate_booking_id(self, value):
        """Validate booking exists and user has access"""
        from bookings.models import Booking
        
        try:
            booking = Booking.objects.get(id=value)
        except Booking.DoesNotExist:
            raise serializers.ValidationError("Booking not found")
        
        user = self.context['request'].user
        
        # Get provider user (handle both old Provider-based and new role-based systems)
        provider_user = None
        if booking.provider_user:
            provider_user = booking.provider_user
        elif booking.provider and hasattr(booking.provider, 'user'):
            provider_user = booking.provider.user
        
        # Verify user is either customer or provider in this booking
        is_customer = booking.customer == user
        is_provider = provider_user == user
        
        if not (is_customer or is_provider):
            raise serializers.ValidationError(
                "You are not authorized to access this booking"
            )
        
        return value
