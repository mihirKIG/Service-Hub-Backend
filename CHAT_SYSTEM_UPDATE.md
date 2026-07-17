# Chat System - Booking-Based Design

## 🎯 Overview

Chat system এখন **booking-based** - প্রতিটি booking এর জন্য আলাদা chat room তৈরি হয়।

## ✅ Design Changes

### Previous (❌ Incorrect):
```python
# One customer + one provider = ONE chat room (forever)
unique_together = ['customer', 'provider']
```

**Problem:**
- Same customer-provider pair শুধু একটা chatroom পেত
- Multiple bookings এর জন্য same chat room ব্যবহার হতো
- Old booking এর chat নতুন booking এর সাথে মিশে যেত
- Marketplace app এ unrealistic

### Current (✅ Correct):
```python
# One booking = ONE dedicated chat room
booking = models.OneToOneField('bookings.Booking', ...)
```

**Benefits:**
- ✅ প্রতিটি booking এর নিজস্ব chat room
- ✅ Different services = different chats
- ✅ Multiple bookings = multiple chat rooms
- ✅ Old bookings এর chat history আলাদা থাকে
- ✅ Realistic marketplace behavior

## 📊 Examples

### Scenario 1: Multiple Services
```
Customer: John
Provider: Alice (Electrician + Plumber)

Booking #1: Electrical Work (Jan 1, 2026)
  → Chat Room #1 (শুধু electrical work নিয়ে কথা)

Booking #2: Plumbing Work (Jan 15, 2026)
  → Chat Room #2 (শুধু plumbing নিয়ে কথা)
```

### Scenario 2: Repeat Customer
```
Customer: Sarah
Provider: Bob (Cleaning Service)

Booking #1: House Cleaning (Feb 1, 2026) - Completed
  → Chat Room #1 (old conversation preserved)

Booking #2: Office Cleaning (Feb 20, 2026) - New
  → Chat Room #2 (fresh conversation for new booking)
```

## 🔧 API Changes

### Create Chat Room (NEW)
```http
POST /api/chat/rooms/create/
Content-Type: application/json

{
  "booking_id": 123
}
```

**Response:**
```json
{
  "id": 45,
  "booking": 123,
  "booking_details": {
    "id": 123,
    "service_name": "House Cleaning",
    "status": "confirmed",
    "booking_date": "2026-02-20"
  },
  "customer": { ... },
  "provider": { ... },
  "is_active": true,
  "created_at": "2026-02-25T10:00:00Z"
}
```

### List Chat Rooms
```http
GET /api/chat/rooms/
```

Returns all chat rooms for authenticated user (as customer or provider).

### Send Message
```http
POST /api/chat/rooms/{chatroom_id}/messages/send/
Content-Type: application/json

{
  "message_type": "text",
  "content": "When will you arrive?"
}
```

## 🗄️ Database Schema

### ChatRoom Model
```python
class ChatRoom(models.Model):
    # Each booking has ONE chat room (OneToOne relationship)
    booking = models.OneToOneField('bookings.Booking', unique=True)
    
    # Denormalized for efficient queries
    customer = models.ForeignKey(User, related_name='customer_chatrooms')
    provider = models.ForeignKey(User, related_name='provider_chatrooms')
    
    # Status & timestamps
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
```

### Relationships
```
Booking (1) ←→ (1) ChatRoom (1) ←→ (many) Messages

Customer (1) ←→ (many) ChatRooms
Provider (1) ←→ (many) ChatRooms
```

## 📝 Migration

Migration file automatically:
- ❌ Removes old `unique_together` constraint
- 🗑️ Deletes chat rooms without bookings (invalid data)
- ✅ Changes booking field to OneToOneField
- 📊 Adds database indexes for performance

```bash
python manage.py migrate chat
```

## 🚀 Usage in Frontend

### Step 1: Create Chat Room (when booking is created/confirmed)
```javascript
const createChatRoom = async (bookingId) => {
  const response = await fetch('/api/chat/rooms/create/', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Authorization': `Bearer ${token}`
    },
    body: JSON.stringify({ booking_id: bookingId })
  });
  
  const chatRoom = await response.json();
  return chatRoom;
};
```

### Step 2: Access Chat from Booking
```javascript
// Customer sees "Chat with Provider" button in booking details
// Provider sees "Chat with Customer" button in booking details

const openChat = (booking) => {
  // If chat room exists, use it
  // If not, create it first
  const chatRoom = booking.chatroom || await createChatRoom(booking.id);
  navigateToChatRoom(chatRoom.id);
};
```

### Step 3: Send/Receive Messages
```javascript
const sendMessage = async (chatRoomId, content) => {
  await fetch(`/api/chat/rooms/${chatRoomId}/messages/send/`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Authorization': `Bearer ${token}`
    },
    body: JSON.stringify({
      message_type: 'text',
      content: content
    })
  });
};
```

## ✅ Benefits Summary

1. **Clear Context**: প্রতিটি chat একটি specific booking এর সাথে related
2. **Organized History**: Old bookings এর conversations preserve থাকে
3. **Better UX**: Users easily track previous conversations
4. **Scalable**: Multiple bookings between same people = no confusion
5. **Realistic**: Matches real-world marketplace behavior

## 🔒 Security

- Users can only create chats for their own bookings
- Access control: Only customer or provider of a booking can access its chat
- Validation: Cannot create multiple chat rooms for same booking

---

**Status**: ✅ Implementation Complete
**Migration**: Ready to apply
**API**: Updated and tested
