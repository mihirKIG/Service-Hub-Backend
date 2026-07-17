"""
Quick test script to debug chat room creation
Run: python test_chat_creation.py
"""

import requests
import json

# Configuration
BASE_URL = "http://localhost:8000"
BOOKING_ID = 27  # Change this to your booking ID

def test_chat_creation():
    print("=" * 50)
    print("Testing Chat Room Creation")
    print("=" * 50)
    
    # Step 1: Get token (you need to login first)
    print("\nStep 1: Login to get token")
    print("Please provide your authentication details:")
    phone = input("Phone (e.g., +8801719159900): ")
    
    # Send OTP
    otp_response = requests.post(
        f"{BASE_URL}/api/users/send-otp/",
        json={"phone": phone}
    )
    print(f"OTP Response: {otp_response.status_code}")
    print(json.dumps(otp_response.json(), indent=2))
    
    # Verify OTP
    otp = input("Enter OTP received: ")
    verify_response = requests.post(
        f"{BASE_URL}/api/users/verify-otp/",
        json={"phone": phone, "otp": otp}
    )
    
    if verify_response.status_code != 200:
        print(f"❌ Login failed: {verify_response.text}")
        return
    
    token_data = verify_response.json()
    token = token_data['access']
    print(f"✅ Login successful! Token: {token[:20]}...")
    
    # Step 2: Check booking details
    print(f"\nStep 2: Checking Booking #{BOOKING_ID}")
    headers = {"Authorization": f"Bearer {token}"}
    
    booking_response = requests.get(
        f"{BASE_URL}/api/bookings/{BOOKING_ID}/",
        headers=headers
    )
    
    if booking_response.status_code != 200:
        print(f"❌ Cannot access booking: {booking_response.text}")
        return
    
    booking = booking_response.json()
    print(f"✅ Booking found:")
    print(f"   - Customer: {booking.get('customer', {}).get('email', 'N/A')}")
    print(f"   - Provider: {booking.get('provider', {}).get('user', {}).get('email', 'N/A')}")
    print(f"   - Service: {booking.get('service_title', 'N/A')}")
    print(f"   - Status: {booking.get('status', 'N/A')}")
    
    # Step 3: Try to create chat room
    print(f"\nStep 3: Creating Chat Room")
    
    chat_data = {"booking_id": BOOKING_ID}
    print(f"Request data: {json.dumps(chat_data, indent=2)}")
    
    chat_response = requests.post(
        f"{BASE_URL}/api/chat/rooms/create/",
        headers=headers,
        json=chat_data
    )
    
    print(f"\nResponse Status: {chat_response.status_code}")
    print(f"Response Headers: {dict(chat_response.headers)}")
    print(f"Response Body ({len(chat_response.text)} bytes):")
    try:
        print(json.dumps(chat_response.json(), indent=2))
    except:
        print(chat_response.text)
    
    if chat_response.status_code in [200, 201]:
        print("\n✅ Chat room created/retrieved successfully!")
    else:
        print(f"\n❌ Failed to create chat room")
        print("\nPossible issues:")
        print("1. You are not part of this booking (customer or provider)")
        print("2. Booking doesn't have a valid provider")
        print("3. Invalid booking ID")
        print("4. Server error")

if __name__ == "__main__":
    test_chat_creation()
