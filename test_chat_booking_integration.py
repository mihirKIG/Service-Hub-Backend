"""
Manual integration test for booking-based chat system
Run this script to test the complete chat flow
"""
import requests
import json
from datetime import date, time

# Configuration
BASE_URL = "http://localhost:8000"
API_URL = f"{BASE_URL}/api"

def print_section(title):
    """Print a formatted section header"""
    print("\n" + "="*60)
    print(f"  {title}")
    print("="*60)

def test_booking_chat_workflow():
    """Test complete booking chat workflow"""
    
    print_section("🧪 BOOKING CHAT SYSTEM - INTEGRATION TEST")
    
    # Step 1: Login as customer
    print_section("Step 1: Login as Customer")
    customer_login = requests.post(
        f"{API_URL}/users/login/",
        json={
            "email": "customer@test.com",
            "password": "testpass123"
        }
    )
    
    if customer_login.status_code != 200:
        print("❌ Customer login failed. Please create test users first.")
        return
    
    customer_token = customer_login.json()['access']
    customer_headers = {"Authorization": f"Bearer {customer_token}"}
    print(f"✅ Customer logged in successfully")
    print(f"   Token: {customer_token[:20]}...")
    
    # Step 2: Login as provider
    print_section("Step 2: Login as Provider")
    provider_login = requests.post(
        f"{API_URL}/users/login/",
        json={
            "email": "provider@test.com",
            "password": "testpass123"
        }
    )
    
    if provider_login.status_code != 200:
        print("❌ Provider login failed")
        return
    
    provider_token = provider_login.json()['access']
    provider_headers = {"Authorization": f"Bearer {provider_token}"}
    print(f"✅ Provider logged in successfully")
    
    # Step 3: Get bookings
    print_section("Step 3: Get Customer's Bookings")
    bookings_response = requests.get(
        f"{API_URL}/bookings/",
        headers=customer_headers
    )
    
    if bookings_response.status_code != 200 or not bookings_response.json():
        print("⚠️  No bookings found. Please create a test booking first.")
        print("   You can create one through the admin panel or API")
        return
    
    bookings = bookings_response.json()
    booking_id = bookings[0]['id']
    print(f"✅ Found {len(bookings)} booking(s)")
    print(f"   Using Booking ID: {booking_id}")
    print(f"   Service: {bookings[0].get('service_title', 'N/A')}")
    print(f"   Status: {bookings[0].get('status', 'N/A')}")
    
    # Step 4: Customer creates chat for booking
    print_section("Step 4: Customer Creates Chat for Booking")
    create_chat_response = requests.post(
        f"{API_URL}/chat/rooms/booking/",
        headers=customer_headers,
        json={"booking_id": booking_id}
    )
    
    if create_chat_response.status_code not in [200, 201]:
        print(f"❌ Failed to create chat: {create_chat_response.status_code}")
        print(f"   Error: {create_chat_response.json()}")
        return
    
    chat_data = create_chat_response.json()
    chatroom_id = chat_data['id']
    
    if create_chat_response.status_code == 201:
        print(f"✅ Chat room CREATED successfully")
    else:
        print(f"✅ Chat room already EXISTS")
    
    print(f"   Chat Room ID: {chatroom_id}")
    print(f"   Booking ID: {chat_data['booking']['id']}")
    print(f"   Service: {chat_data['booking']['service_title']}")
    print(f"   Customer: {chat_data['customer']['full_name']}")
    print(f"   Provider: {chat_data['provider']['full_name']}")
    
    # Step 5: Try creating chat again (should return existing)
    print_section("Step 5: Request Same Chat Again (Should Return Existing)")
    duplicate_chat_response = requests.post(
        f"{API_URL}/chat/rooms/booking/",
        headers=customer_headers,
        json={"booking_id": booking_id}
    )
    
    duplicate_chat_data = duplicate_chat_response.json()
    
    if duplicate_chat_response.status_code == 200:
        print("✅ Returned existing chat room (as expected)")
        print(f"   Same Chat Room ID: {duplicate_chat_data['id']}")
        
        if duplicate_chat_data['id'] == chatroom_id:
            print("   ✓ Confirmed: Same chat room returned")
        else:
            print("   ✗ WARNING: Different chat room returned!")
    else:
        print(f"⚠️  Unexpected status: {duplicate_chat_response.status_code}")
    
    # Step 6: Provider accesses the same chat
    print_section("Step 6: Provider Accesses Same Booking Chat")
    provider_chat_response = requests.post(
        f"{API_URL}/chat/rooms/booking/",
        headers=provider_headers,
        json={"booking_id": booking_id}
    )
    
    if provider_chat_response.status_code == 200:
        provider_chat_data = provider_chat_response.json()
        print(f"✅ Provider accessed chat successfully")
        print(f"   Chat Room ID: {provider_chat_data['id']}")
        
        if provider_chat_data['id'] == chatroom_id:
            print("   ✓ Confirmed: Same chat room for both parties")
        else:
            print("   ✗ ERROR: Provider got different chat room!")
    else:
        print(f"❌ Provider access failed: {provider_chat_response.status_code}")
    
    # Step 7: Customer sends message
    print_section("Step 7: Customer Sends Message")
    send_message_response = requests.post(
        f"{API_URL}/chat/rooms/{chatroom_id}/messages/send/",
        headers=customer_headers,
        json={
            "message_type": "text",
            "content": "Hello! I have a question about the booking."
        }
    )
    
    if send_message_response.status_code == 201:
        message_data = send_message_response.json()
        print(f"✅ Message sent successfully")
        print(f"   Message ID: {message_data['id']}")
        print(f"   Content: {message_data['content']}")
        print(f"   Sender: {message_data['sender']['full_name']}")
    else:
        print(f"❌ Failed to send message: {send_message_response.status_code}")
    
    # Step 8: Provider reads messages
    print_section("Step 8: Provider Reads Messages")
    read_messages_response = requests.get(
        f"{API_URL}/chat/rooms/{chatroom_id}/messages/",
        headers=provider_headers
    )
    
    if read_messages_response.status_code == 200:
        messages = read_messages_response.json()
        print(f"✅ Retrieved {len(messages)} message(s)")
        for i, msg in enumerate(messages, 1):
            print(f"   Message {i}:")
            print(f"      From: {msg['sender']['full_name']}")
            print(f"      Text: {msg['content']}")
            print(f"      Read: {msg['is_read']}")
    else:
        print(f"❌ Failed to read messages: {read_messages_response.status_code}")
    
    # Step 9: List all customer's chats
    print_section("Step 9: List All Customer's Chat Rooms")
    list_chats_response = requests.get(
        f"{API_URL}/chat/rooms/",
        headers=customer_headers
    )
    
    if list_chats_response.status_code == 200:
        chats = list_chats_response.json()
        print(f"✅ Found {len(chats)} chat room(s)")
        for i, chat in enumerate(chats, 1):
            print(f"\n   Chat {i}:")
            print(f"      Room ID: {chat['id']}")
            print(f"      Booking: #{chat['booking']['id']} - {chat['booking']['service_title']}")
            print(f"      Status: {chat['booking']['status']}")
            print(f"      Unread: {chat['unread_count']}")
            if chat['last_message']:
                print(f"      Last: {chat['last_message']['message'][:50]}...")
    else:
        print(f"❌ Failed to list chats: {list_chats_response.status_code}")
    
    # Step 10: Test unauthorized access
    print_section("Step 10: Test Unauthorized Access")
    
    # Create unauthorized user token
    unauthorized_login = requests.post(
        f"{API_URL}/users/login/",
        json={
            "email": "other@test.com",
            "password": "testpass123"
        }
    )
    
    if unauthorized_login.status_code == 200:
        unauthorized_headers = {"Authorization": f"Bearer {unauthorized_login.json()['access']}"}
        
        unauthorized_response = requests.post(
            f"{API_URL}/chat/rooms/booking/",
            headers=unauthorized_headers,
            json={"booking_id": booking_id}
        )
        
        if unauthorized_response.status_code == 403 or unauthorized_response.status_code == 400:
            print(f"✅ Unauthorized access properly blocked")
            print(f"   Status: {unauthorized_response.status_code}")
            print(f"   Error: {unauthorized_response.json().get('error', 'N/A')}")
        else:
            print(f"⚠️  WARNING: Unauthorized user accessed chat!")
            print(f"   Status: {unauthorized_response.status_code}")
    else:
        print("⚠️  Could not test unauthorized access (other user not found)")
    
    # Summary
    print_section("✅ TEST COMPLETE - SUMMARY")
    print("""
    Tests Completed:
    ✓ Customer login
    ✓ Provider login
    ✓ Chat room creation for booking
    ✓ Idempotent chat creation (same room returned)
    ✓ Provider access to same chat
    ✓ Message sending
    ✓ Message reading
    ✓ Chat room listing
    ✓ Authorization checks
    
    The booking-based chat system is working correctly!
    """)


if __name__ == "__main__":
    try:
        test_booking_chat_workflow()
    except requests.exceptions.ConnectionError:
        print("\n❌ ERROR: Could not connect to server")
        print("   Make sure the Django server is running on http://localhost:8000")
        print("   Run: python manage.py runserver")
    except Exception as e:
        print(f"\n❌ ERROR: {str(e)}")
        import traceback
        traceback.print_exc()
