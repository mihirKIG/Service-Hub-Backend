from django.urls import path
from .views import (
    ChatRoomListView,
    ChatRoomDetailView,
    ChatRoomCreateView,
    MessageListView,
    MessageCreateView,
    unread_messages_count,
    mark_messages_read,
    get_or_create_booking_chat,
    delete_chat_room,
    delete_message,
)

urlpatterns = [
    # Chat Rooms
    path('rooms/', ChatRoomListView.as_view(), name='chatroom-list'),
    path('rooms/booking/', get_or_create_booking_chat, name='chatroom-booking'),  # NEW: Dedicated booking endpoint
    path('rooms/create/', ChatRoomCreateView.as_view(), name='chatroom-create'),  # Legacy endpoint
    path('rooms/<int:pk>/', ChatRoomDetailView.as_view(), name='chatroom-detail'),
    path('rooms/<int:pk>/delete/', delete_chat_room, name='chatroom-delete'),

    # Messages
    path('rooms/<int:chatroom_id>/messages/', MessageListView.as_view(), name='message-list'),
    path('rooms/<int:chatroom_id>/messages/send/', MessageCreateView.as_view(), name='message-create'),
    path('rooms/<int:chatroom_id>/messages/<int:message_id>/delete/', delete_message, name='message-delete'),
    path('rooms/<int:chatroom_id>/mark-read/', mark_messages_read, name='messages-mark-read'),

    # Unread Count
    path('unread-count/', unread_messages_count, name='unread-messages-count'),
]
