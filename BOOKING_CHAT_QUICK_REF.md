# Booking Chat API - Quick Reference

## Endpoint

```
POST /api/chat/rooms/booking/
```

## Authentication

Required: Bearer Token

```
Authorization: Bearer <your_jwt_token>
```

## Request Body

```json
{
  "booking_id": 123
}
```

## Response Examples

### Success (201 Created - New Chat)
```json
{
  "id": 456,
  "booking": {
    "id": 123,
    "service_title": "House Cleaning",
    "booking_date": "2026-02-25",
    "status": "confirmed",
    "total_amount": "100.00"
  },
  "customer": {
    "id": 1,
    "full_name": "John Doe",
    "email": "john@example.com"
  },
  "provider": {
    "id": 2,
    "full_name": "Jane Smith",
    "email": "jane@example.com"
  },
  "unread_count": 0,
  "last_message": null
}
```

### Success (200 OK - Existing Chat)
Same structure, but status code 200 indicates chat already existed

### Error (403 Forbidden)
```json
{
  "error": "You are not authorized to access this booking"
}
```

### Error (404 Not Found)
```json
{
  "error": "Booking not found"
}
```

## Usage

### JavaScript/TypeScript
```typescript
async function getBookingChat(bookingId: number) {
  const response = await fetch('/api/chat/rooms/booking/', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Authorization': `Bearer ${token}`
    },
    body: JSON.stringify({ booking_id: bookingId })
  });
  
  if (!response.ok) {
    throw new Error('Failed to get chat');
  }
  
  return await response.json();
}
```

### Python
```python
import requests

def get_booking_chat(booking_id, token):
    response = requests.post(
        'http://localhost:8000/api/chat/rooms/booking/',
        headers={'Authorization': f'Bearer {token}'},
        json={'booking_id': booking_id}
    )
    
    return response.json()
```

### cURL
```bash
curl -X POST http://localhost:8000/api/chat/rooms/booking/ \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -d '{"booking_id": 123}'
```

## Testing

### Run Unit Tests
```bash
python manage.py test chat.test_booking_chat
```

### Run Integration Test
```bash
# Terminal 1: Start server
python manage.py runserver

# Terminal 2: Run test
python test_chat_booking_integration.py
```

## Key Features

✅ **One booking = One chat room** (Always)  
✅ **Idempotent** - Safe to call multiple times  
✅ **Secure** - Only customer and provider can access  
✅ **Real-time** - WebSocket support included  
✅ **Complete data** - Full booking and user details  

## See Also

- Full Documentation: [BOOKING_CHAT_IMPLEMENTATION.md](BOOKING_CHAT_IMPLEMENTATION.md)
- Test File: [chat/test_booking_chat.py](chat/test_booking_chat.py)
- Integration Test: [test_chat_booking_integration.py](test_chat_booking_integration.py)
