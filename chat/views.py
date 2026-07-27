from rest_framework import generics, status, permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from django.db.models import Q, Max
from django.contrib.auth import get_user_model
from bookings.models import Booking
from .models import ChatRoom, Message
from .serializers import (
    ChatRoomSerializer,
    ChatRoomCreateSerializer,
    MessageSerializer,
    MessageCreateSerializer
)
import logging

User = get_user_model()
logger = logging.getLogger(__name__)


class ChatRoomListView(generics.ListAPIView):
    """List all chat rooms for authenticated user"""
    serializer_class = ChatRoomSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        user = self.request.user
        return ChatRoom.objects.filter(
            Q(customer=user) | Q(provider=user),
            is_active=True
        ).annotate(
            last_message_time=Max('messages__created_at')
        ).order_by('-last_message_time')


class ChatRoomDetailView(generics.RetrieveAPIView):
    """Retrieve chat room details"""
    serializer_class = ChatRoomSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        user = self.request.user
        return ChatRoom.objects.filter(
            Q(customer=user) | Q(provider=user)
        )


class ChatRoomCreateView(generics.CreateAPIView):
    """Create chat room for a specific booking (legacy endpoint)"""
    serializer_class = ChatRoomCreateSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def create(self, request, *args, **kwargs):
        """Create or get existing chat room for a booking"""
        logger.info("📨 Chat room request via /create/ endpoint from user: %s", request.user.email)
        
        # Validate request
        serializer = self.get_serializer(data=request.data)
        if not serializer.is_valid():
            logger.error("❌ Validation errors: %s", serializer.errors)
            return Response(
                {
                    "error": "Validation failed",
                    "details": serializer.errors
                },
                status=status.HTTP_400_BAD_REQUEST
            )
        
        booking_id = serializer.validated_data['booking_id']
        
        # Get booking
        try:
            booking = Booking.objects.select_related('customer', 'provider', 'provider_user').get(id=booking_id)
            logger.info("✅ Found booking #%s", booking.id)
        except Booking.DoesNotExist:
            logger.error("❌ Booking #%s not found", booking_id)
            return Response(
                {"error": "Booking not found"},
                status=status.HTTP_404_NOT_FOUND
            )
        
        # Authorization check
        provider_user = booking.provider_user or (booking.provider.user if booking.provider else None)
        is_customer = booking.customer == request.user
        is_provider = provider_user == request.user
        
        if not (is_customer or is_provider):
            logger.error("❌ User %s not authorized for booking #%s", request.user.email, booking.id)
            return Response(
                {"error": "You are not authorized to access this booking"},
                status=status.HTTP_403_FORBIDDEN
            )
        
        # Get or create chat room
        try:
            chatroom, created = ChatRoom.objects.get_or_create(
                booking=booking,
                defaults={
                    'customer': booking.customer,
                    'provider': provider_user,
                }
            )
            
            if created:
                logger.info("✅ Chat room created: ID=%s", chatroom.id)
                response_status = status.HTTP_201_CREATED
            else:
                logger.info("♻️  Chat room exists: ID=%s", chatroom.id)
                response_status = status.HTTP_200_OK
            
            return Response(
                ChatRoomSerializer(chatroom, context={'request': request}).data,
                status=response_status
            )
            
        except Exception as e:
            logger.error("❌ Error creating chat room: %s", str(e))
            return Response(
                {"error": f"Failed to create chat room: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def get_or_create_booking_chat(request):
    """
    Get existing or create new chat room for a booking.
    Each booking has exactly ONE chat room.
    
    POST /api/chat/rooms/booking/
    Body: { "booking_id": 123 } or { "bookingId": 123 }
    
    Returns:
        200 OK - Existing or newly created chat room
        400 Bad Request - Invalid data
        403 Forbidden - Not authorized for this booking
        404 Not Found - Booking not found
    """
    logger.info("📨 Chat room request from user: %s (ID: %s)", request.user.email, request.user.id)
    logger.info("   Request data: %s", request.data)
    
    # Validate request
    serializer = ChatRoomCreateSerializer(data=request.data, context={'request': request})
    if not serializer.is_valid():
        logger.error("❌ Validation errors: %s", serializer.errors)
        return Response(
            {
                "error": "Validation failed",
                "details": serializer.errors
            },
            status=status.HTTP_400_BAD_REQUEST
        )
    
    booking_id = serializer.validated_data['booking_id']
    
    # Get booking
    try:
        booking = Booking.objects.select_related('customer', 'provider', 'provider_user').get(id=booking_id)
        logger.info("✅ Found booking #%s", booking.id)
    except Booking.DoesNotExist:
        logger.error("❌ Booking #%s not found", booking_id)
        return Response(
            {"error": "Booking not found"},
            status=status.HTTP_404_NOT_FOUND
        )
    
    # Authorization check (already done in serializer, but double-check for security)
    user = request.user
    provider_user = booking.provider_user or (booking.provider.user if booking.provider else None)
    is_customer = booking.customer == user
    is_provider = provider_user == user
    
    if not (is_customer or is_provider):
        logger.error("❌ User %s not authorized for booking #%s", user.email, booking.id)
        return Response(
            {"error": "You are not authorized to access this booking"},
            status=status.HTTP_403_FORBIDDEN
        )
    
    # Get or create chat room for this booking
    try:
        chatroom, created = ChatRoom.objects.get_or_create(
            booking=booking,
            defaults={
                'customer': booking.customer,
                'provider': provider_user,
            }
        )
        
        if created:
            logger.info("✅ Chat room created: ID=%s for booking #%s", chatroom.id, booking.id)
            response_status = status.HTTP_201_CREATED
        else:
            logger.info("♻️  Chat room already exists: ID=%s for booking #%s", chatroom.id, booking.id)
            response_status = status.HTTP_200_OK
        
        return Response(
            ChatRoomSerializer(chatroom, context={'request': request}).data,
            status=response_status
        )
        
    except Exception as e:
        logger.error("❌ Error creating/getting chat room: %s", str(e))
        return Response(
            {"error": f"Failed to create chat room: {str(e)}"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


class MessageListView(generics.ListAPIView):
    """List messages in a chat room"""
    serializer_class = MessageSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        chatroom_id = self.kwargs.get('chatroom_id')
        user = self.request.user
        
        # Verify user has access to this chatroom
        chatroom = ChatRoom.objects.filter(
            id=chatroom_id
        ).filter(
            Q(customer=user) | Q(provider=user)
        ).first()
        
        if not chatroom:
            return Message.objects.none()
        
        # Mark all messages as read for the current user
        Message.objects.filter(
            chatroom=chatroom,
            is_read=False
        ).exclude(sender=user).update(is_read=True)
        
        return Message.objects.filter(
            chatroom_id=chatroom_id,
            is_deleted=False
        )


class MessageCreateView(generics.CreateAPIView):
    """Send a message in a chat room"""
    serializer_class = MessageCreateSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def create(self, request, *args, **kwargs):
        chatroom_id = kwargs.get('chatroom_id')
        
        # Verify user has access to this chatroom
        chatroom = ChatRoom.objects.filter(
            id=chatroom_id
        ).filter(
            Q(customer=request.user) | Q(provider=request.user)
        ).first()
        
        if not chatroom:
            return Response(
                {'error': 'Chat room not found or access denied'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        message = Message.objects.create(
            chatroom=chatroom,
            sender=request.user,
            **serializer.validated_data
        )
        
        # Update chatroom timestamp
        chatroom.save()
        
        return Response(
            MessageSerializer(message).data,
            status=status.HTTP_201_CREATED
        )


@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def unread_messages_count(request):
    """Get total unread messages count"""
    user = request.user
    
    # Get all chatrooms for user
    chatrooms = ChatRoom.objects.filter(
        Q(customer=user) | Q(provider=user),
        is_active=True
    )
    
    # Count unread messages
    unread_count = Message.objects.filter(
        chatroom__in=chatrooms,
        is_read=False,
        is_deleted=False
    ).exclude(sender=user).count()
    
    return Response({'unread_count': unread_count})


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def mark_messages_read(request, chatroom_id):
    """Mark all messages in a chatroom as read"""
    user = request.user
    
    # Verify user has access to this chatroom
    chatroom = ChatRoom.objects.filter(
        id=chatroom_id
    ).filter(
        Q(customer=user) | Q(provider=user)
    ).first()
    
    if not chatroom:
        return Response(
            {'error': 'Chat room not found or access denied'},
            status=status.HTTP_404_NOT_FOUND
        )
    
    from django.utils import timezone
    count = Message.objects.filter(
        chatroom=chatroom,
        is_read=False
    ).exclude(sender=user).update(is_read=True, read_at=timezone.now())
    
    return Response(
        {'message': f'{count} messages marked as read'},
        status=status.HTTP_200_OK
    )


@api_view(['DELETE'])
@permission_classes([permissions.IsAuthenticated])
def delete_chat_room(request, pk):
    """
    DELETE /api/chat/rooms/{id}/delete/
    Delete a chat room (only owner can delete)
    """
    try:
        chatroom = ChatRoom.objects.get(
            pk=pk,
        )
    except ChatRoom.DoesNotExist:
        return Response(
            {'error': 'Chat room not found'},
            status=status.HTTP_404_NOT_FOUND
        )

    user = request.user
    if chatroom.customer != user and chatroom.provider != user:
        return Response(
            {'error': 'You do not have permission to delete this chat room'},
            status=status.HTTP_403_FORBIDDEN
        )

    chatroom.is_active = False
    chatroom.save(update_fields=['is_active'])

    return Response(
        {'message': 'Room deleted'},
        status=status.HTTP_200_OK
    )


@api_view(['DELETE'])
@permission_classes([permissions.IsAuthenticated])
def delete_message(request, chatroom_id, message_id):
    """
    DELETE /api/chat/rooms/{chatroom_id}/messages/{message_id}/delete/
    Delete a message (only sender can delete)
    """
    try:
        message = Message.objects.get(
            pk=message_id,
            chatroom_id=chatroom_id,
        )
    except Message.DoesNotExist:
        return Response(
            {'error': 'Message not found'},
            status=status.HTTP_404_NOT_FOUND
        )

    if message.sender != request.user:
        return Response(
            {'error': 'You can only delete your own messages'},
            status=status.HTTP_403_FORBIDDEN
        )

    message.is_deleted = True
    message.content = 'This message has been deleted'
    message.save(update_fields=['is_deleted', 'content'])

    return Response(
        {'message': 'Message deleted'},
        status=status.HTTP_200_OK
    )
