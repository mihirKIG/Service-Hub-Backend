"""
Comprehensive tests for booking-based chat system
Tests the complete flow of creating and accessing chat rooms tied to bookings
"""
from django.test import TestCase
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework import status
from bookings.models import Booking
from providers.models import Provider, ServiceCategory
from .models import ChatRoom, Message
from datetime import date, time
from decimal import Decimal

User = get_user_model()


class BookingChatTestCase(TestCase):
    """Test suite for booking-based chat functionality"""
    
    def setUp(self):
        """Set up test data"""
        # Create users
        self.customer = User.objects.create_user(
            email='customer@test.com',
            password='testpass123',
            full_name='Test Customer',
            role='customer'
        )
        
        self.provider_user = User.objects.create_user(
            email='provider@test.com',
            password='testpass123',
            full_name='Test Provider',
            role='provider'
        )
        
        self.other_user = User.objects.create_user(
            email='other@test.com',
            password='testpass123',
            full_name='Other User',
            role='customer'
        )
        
        # Create category
        self.category = ServiceCategory.objects.create(
            name='Cleaning',
            description='Cleaning services'
        )
        
        # Create provider profile
        self.provider = Provider.objects.create(
            user=self.provider_user,
            business_name='Test Cleaning Service',
            description='Professional cleaning',
            hourly_rate=50.00,
            service_radius=10,
            is_verified=True
        )
        self.provider.categories.add(self.category)
        
        # Create a test booking
        self.booking = Booking.objects.create(
            customer=self.customer,
            provider=self.provider,
            provider_user=self.provider_user,
            service_title='House Cleaning',
            service_description='Deep cleaning service',
            booking_date=date.today(),
            start_time=time(10, 0),
            end_time=time(12, 0),
            duration_hours=Decimal('2.0'),
            service_address='123 Test St',
            city='Test City',
            postal_code='12345',
            hourly_rate=Decimal('50.00'),
            total_amount=Decimal('100.00'),
            status='confirmed'
        )
        
        # Set up API client
        self.client = APIClient()
    
    def test_create_chat_room_for_booking_customer(self):
        """Test customer can create chat room for their booking"""
        self.client.force_authenticate(user=self.customer)
        
        response = self.client.post(
            '/api/chat/rooms/booking/',
            {'booking_id': self.booking.id},
            format='json'
        )
        
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn('id', response.data)
        self.assertEqual(response.data['booking']['id'], self.booking.id)
        self.assertEqual(response.data['customer']['id'], self.customer.id)
        self.assertEqual(response.data['provider']['id'], self.provider_user.id)
        
        # Verify chat room exists in database
        self.assertTrue(ChatRoom.objects.filter(booking=self.booking).exists())
    
    def test_create_chat_room_for_booking_provider(self):
        """Test provider can create chat room for their booking"""
        self.client.force_authenticate(user=self.provider_user)
        
        response = self.client.post(
            '/api/chat/rooms/booking/',
            {'booking_id': self.booking.id},
            format='json'
        )
        
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['booking']['id'], self.booking.id)
    
    def test_get_existing_chat_room(self):
        """Test requesting chat room twice returns same room"""
        self.client.force_authenticate(user=self.customer)
        
        # First request - creates room
        response1 = self.client.post(
            '/api/chat/rooms/booking/',
            {'booking_id': self.booking.id},
            format='json'
        )
        self.assertEqual(response1.status_code, status.HTTP_201_CREATED)
        room_id_1 = response1.data['id']
        
        # Second request - returns same room
        response2 = self.client.post(
            '/api/chat/rooms/booking/',
            {'booking_id': self.booking.id},
            format='json'
        )
        self.assertEqual(response2.status_code, status.HTTP_200_OK)
        room_id_2 = response2.data['id']
        
        # Should be the same chat room
        self.assertEqual(room_id_1, room_id_2)
        
        # Should only have one chat room for this booking
        self.assertEqual(ChatRoom.objects.filter(booking=self.booking).count(), 1)
    
    def test_unauthorized_user_cannot_access_booking_chat(self):
        """Test unauthorized user cannot create chat for someone else's booking"""
        self.client.force_authenticate(user=self.other_user)
        
        response = self.client.post(
            '/api/chat/rooms/booking/',
            {'booking_id': self.booking.id},
            format='json'
        )
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('error', response.data)
    
    def test_booking_not_found(self):
        """Test error when booking doesn't exist"""
        self.client.force_authenticate(user=self.customer)
        
        response = self.client.post(
            '/api/chat/rooms/booking/',
            {'booking_id': 99999},
            format='json'
        )
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
    
    def test_missing_booking_id(self):
        """Test error when booking_id is not provided"""
        self.client.force_authenticate(user=self.customer)
        
        response = self.client.post(
            '/api/chat/rooms/booking/',
            {},
            format='json'
        )
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('error', response.data)
    
    def test_camelcase_booking_id(self):
        """Test accepting bookingId in camelCase format"""
        self.client.force_authenticate(user=self.customer)
        
        response = self.client.post(
            '/api/chat/rooms/booking/',
            {'bookingId': self.booking.id},  # camelCase
            format='json'
        )
        
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['booking']['id'], self.booking.id)
    
    def test_chat_room_booking_details(self):
        """Test chat room response includes comprehensive booking details"""
        self.client.force_authenticate(user=self.customer)
        
        response = self.client.post(
            '/api/chat/rooms/booking/',
            {'booking_id': self.booking.id},
            format='json'
        )
        
        # Verify booking details in response
        booking_data = response.data['booking']
        self.assertEqual(booking_data['id'], self.booking.id)
        self.assertEqual(booking_data['service_title'], 'House Cleaning')
        self.assertEqual(booking_data['status'], 'confirmed')
        self.assertIn('booking_date', booking_data)
        self.assertIn('total_amount', booking_data)
    
    def test_different_bookings_get_different_chat_rooms(self):
        """Test different bookings create separate chat rooms"""
        # Create another booking
        booking2 = Booking.objects.create(
            customer=self.customer,
            provider=self.provider,
            provider_user=self.provider_user,
            service_title='Window Cleaning',
            service_description='Window service',
            booking_date=date.today(),
            start_time=time(14, 0),
            end_time=time(16, 0),
            duration_hours=Decimal('2.0'),
            service_address='456 Test Ave',
            city='Test City',
            postal_code='12345',
            hourly_rate=Decimal('50.00'),
            total_amount=Decimal('100.00'),
            status='pending'
        )
        
        self.client.force_authenticate(user=self.customer)
        
        # Create chat for first booking
        response1 = self.client.post(
            '/api/chat/rooms/booking/',
            {'booking_id': self.booking.id},
            format='json'
        )
        room_id_1 = response1.data['id']
        
        # Create chat for second booking
        response2 = self.client.post(
            '/api/chat/rooms/booking/',
            {'booking_id': booking2.id},
            format='json'
        )
        room_id_2 = response2.data['id']
        
        # Should be different rooms
        self.assertNotEqual(room_id_1, room_id_2)
        
        # Should have two separate chat rooms
        self.assertEqual(ChatRoom.objects.count(), 2)
    
    def test_unauthenticated_access_denied(self):
        """Test unauthenticated users cannot access chat endpoint"""
        response = self.client.post(
            '/api/chat/rooms/booking/',
            {'booking_id': self.booking.id},
            format='json'
        )
        
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
    
    def test_chat_room_list_includes_booking_chats(self):
        """Test chat room list endpoint includes booking information"""
        # Create a chat room
        chatroom = ChatRoom.objects.create(
            booking=self.booking,
            customer=self.customer,
            provider=self.provider_user
        )
        
        self.client.force_authenticate(user=self.customer)
        
        response = self.client.get('/api/chat/rooms/', format='json')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]['id'], chatroom.id)
        self.assertIn('booking', response.data[0])
        self.assertEqual(response.data[0]['booking']['id'], self.booking.id)
    
    def test_unread_count_in_chat_room(self):
        """Test unread message count in chat room response"""
        # Create chat room
        chatroom = ChatRoom.objects.create(
            booking=self.booking,
            customer=self.customer,
            provider=self.provider_user
        )
        
        # Create some messages
        Message.objects.create(
            chatroom=chatroom,
            sender=self.provider_user,
            content='Hello customer',
            is_read=False
        )
        Message.objects.create(
            chatroom=chatroom,
            sender=self.provider_user,
            content='How can I help?',
            is_read=False
        )
        
        self.client.force_authenticate(user=self.customer)
        
        response = self.client.post(
            '/api/chat/rooms/booking/',
            {'booking_id': self.booking.id},
            format='json'
        )
        
        # Customer should see 2 unread messages from provider
        self.assertEqual(response.data['unread_count'], 2)
    
    def test_last_message_in_chat_room(self):
        """Test last message is included in chat room response"""
        # Create chat room
        chatroom = ChatRoom.objects.create(
            booking=self.booking,
            customer=self.customer,
            provider=self.provider_user
        )
        
        # Create messages
        Message.objects.create(
            chatroom=chatroom,
            sender=self.customer,
            content='First message'
        )
        last_msg = Message.objects.create(
            chatroom=chatroom,
            sender=self.provider_user,
            content='Last message'
        )
        
        self.client.force_authenticate(user=self.customer)
        
        response = self.client.post(
            '/api/chat/rooms/booking/',
            {'booking_id': self.booking.id},
            format='json'
        )
        
        # Should include last message
        self.assertIn('last_message', response.data)
        self.assertEqual(response.data['last_message']['message'], 'Last message')
        self.assertEqual(response.data['last_message']['sender']['id'], self.provider_user.id)


class ChatRoomAccessTestCase(TestCase):
    """Test access control for chat rooms"""
    
    def setUp(self):
        """Set up test data"""
        self.customer = User.objects.create_user(
            email='customer@test.com',
            password='testpass123',
            full_name='Customer'
        )
        
        self.provider_user = User.objects.create_user(
            email='provider@test.com',
            password='testpass123',
            full_name='Provider'
        )
        
        self.category = ServiceCategory.objects.create(
            name='Test Category',
            description='Test'
        )
        
        self.provider = Provider.objects.create(
            user=self.provider_user,
            business_name='Test Service',
            hourly_rate=50.00,
            service_radius=10
        )
        
        self.booking = Booking.objects.create(
            customer=self.customer,
            provider=self.provider,
            provider_user=self.provider_user,
            service_title='Test Service',
            service_description='Test',
            booking_date=date.today(),
            start_time=time(10, 0),
            end_time=time(12, 0),
            duration_hours=Decimal('2.0'),
            service_address='123 Test',
            city='Test',
            postal_code='12345',
            hourly_rate=Decimal('50.00'),
            total_amount=Decimal('100.00')
        )
        
        self.chatroom = ChatRoom.objects.create(
            booking=self.booking,
            customer=self.customer,
            provider=self.provider_user
        )
        
        self.client = APIClient()
    
    def test_customer_can_access_their_chat(self):
        """Test customer can access their booking's chat"""
        self.client.force_authenticate(user=self.customer)
        
        response = self.client.get(f'/api/chat/rooms/{self.chatroom.id}/', format='json')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['id'], self.chatroom.id)
    
    def test_provider_can_access_their_chat(self):
        """Test provider can access their booking's chat"""
        self.client.force_authenticate(user=self.provider_user)
        
        response = self.client.get(f'/api/chat/rooms/{self.chatroom.id}/', format='json')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['id'], self.chatroom.id)
    
    def test_unauthorized_user_cannot_access_chat(self):
        """Test unauthorized user cannot access chat room"""
        other_user = User.objects.create_user(
            email='other@test.com',
            password='testpass123',
            full_name='Other'
        )
        
        self.client.force_authenticate(user=other_user)
        
        response = self.client.get(f'/api/chat/rooms/{self.chatroom.id}/', format='json')
        
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
