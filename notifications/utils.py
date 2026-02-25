"""
Notification utility functions for creating and sending notifications
"""
from notifications.models import Notification


def create_notification(user, notification_type, title, message, link_url='', data=None):
    """
    Create a notification for a user
    
    Args:
        user: User object who will receive the notification
        notification_type: Type of notification (from Notification.TYPE_CHOICES)
        title: Notification title
        message: Notification message
        link_url: Optional URL to link to
        data: Optional JSON data
    
    Returns:
        Notification object
    """
    notification = Notification.objects.create(
        user=user,
        notification_type=notification_type,
        title=title,
        message=message,
        link_url=link_url,
        data=data or {}
    )
    return notification


def notify_new_booking(booking):
    """
    Notify provider when a new booking is created
    
    Args:
        booking: Booking object
    """
    # Try to get provider user from new field first, then fall back to old field
    provider = None
    if booking.provider_user:
        provider = booking.provider_user
    elif booking.provider and booking.provider.user:
        provider = booking.provider.user
    
    if not provider:
        return None
    
    customer_name = booking.customer.full_name if hasattr(booking.customer, 'full_name') else str(booking.customer)
    
    title = f"নতুন বুকিং: {booking.service_title}"
    message = (
        f"{customer_name} আপনার '{booking.service_title}' সার্ভিসের জন্য বুকিং করেছে। "
        f"তারিখ: {booking.booking_date}, সময়: {booking.start_time}"
    )
    
    data = {
        'booking_id': booking.id,
        'service_title': booking.service_title,
        'customer_name': customer_name,
        'customer_phone': str(booking.customer.phone) if hasattr(booking.customer, 'phone') else '',
        'booking_date': str(booking.booking_date),
        'start_time': str(booking.start_time),
        'end_time': str(booking.end_time),
        'total_amount': str(booking.total_amount),
        'service_address': booking.service_address,
        'city': booking.city,
        'status': booking.status,
    }
    
    link_url = f'/provider/bookings/{booking.id}'
    
    return create_notification(
        user=provider,
        notification_type='booking_created',
        title=title,
        message=message,
        link_url=link_url,
        data=data
    )


def notify_booking_confirmed(booking):
    """
    Notify customer when provider confirms booking
    
    Args:
        booking: Booking object
    """
    if not booking.customer:
        return None
    
    provider_name = booking.provider.business_name if booking.provider else 'Provider'
    
    title = f"বুকিং নিশ্চিত করা হয়েছে: {booking.service_title}"
    message = (
        f"{provider_name} আপনার বুকিং নিশ্চিত করেছে। "
        f"তারিখ: {booking.booking_date}, সময়: {booking.start_time}"
    )
    
    data = {
        'booking_id': booking.id,
        'service_title': booking.service_title,
        'provider_name': provider_name,
        'booking_date': str(booking.booking_date),
        'start_time': str(booking.start_time),
    }
    
    link_url = f'/bookings/{booking.id}'
    
    return create_notification(
        user=booking.customer,
        notification_type='booking_confirmed',
        title=title,
        message=message,
        link_url=link_url,
        data=data
    )


def notify_booking_cancelled(booking, cancelled_by='customer'):
    """
    Notify relevant party when booking is cancelled
    
    Args:
        booking: Booking object
        cancelled_by: Who cancelled the booking ('customer' or 'provider')
    """
    if cancelled_by == 'customer' and booking.provider and booking.provider.user:
        # Notify provider
        user = booking.provider.user
        title = f"বুকিং বাতিল: {booking.service_title}"
        message = f"Customer {booking.customer.full_name if hasattr(booking.customer, 'full_name') else 'একজন customer'} বুকিং বাতিল করেছে।"
        link_url = f'/provider/bookings/{booking.id}'
    elif cancelled_by == 'provider' and booking.customer:
        # Notify customer
        user = booking.customer
        provider_name = booking.provider.business_name if booking.provider else 'Provider'
        title = f"বুকিং বাতিল: {booking.service_title}"
        message = f"{provider_name} আপনার বুকিং বাতিল করেছে।"
        link_url = f'/bookings/{booking.id}'
    else:
        return None
    
    data = {
        'booking_id': booking.id,
        'service_title': booking.service_title,
        'cancelled_by': cancelled_by,
    }
    
    return create_notification(
        user=user,
        notification_type='booking_cancelled',
        title=title,
        message=message,
        link_url=link_url,
        data=data
    )


def notify_booking_completed(booking):
    """
    Notify customer when booking is completed
    
    Args:
        booking: Booking object
    """
    if not booking.customer:
        return None
    
    title = f"সার্ভিস সম্পন্ন: {booking.service_title}"
    message = f"আপনার সার্ভিস সম্পন্ন হয়েছে। রিভিউ দিতে ভুলবেন না!"
    
    data = {
        'booking_id': booking.id,
        'service_title': booking.service_title,
    }
    
    link_url = f'/bookings/{booking.id}/review'
    
    return create_notification(
        user=booking.customer,
        notification_type='booking_completed',
        title=title,
        message=message,
        link_url=link_url,
        data=data
    )


def notify_payment_received(booking):
    """
    Notify provider when payment is received
    
    Args:
        booking: Booking object
    """
    if not booking.provider or not booking.provider.user:
        return None
    
    title = f"পেমেন্ট পাওয়া গেছে: ৳{booking.total_amount}"
    message = f"{booking.service_title} এর জন্য ৳{booking.total_amount} টাকা পেমেন্ট পাওয়া গেছে।"
    
    data = {
        'booking_id': booking.id,
        'amount': str(booking.total_amount),
    }
    
    link_url = f'/provider/earnings'
    
    return create_notification(
        user=booking.provider.user,
        notification_type='payment_received',
        title=title,
        message=message,
        link_url=link_url,
        data=data
    )
