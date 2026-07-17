"""
Notification utility functions for creating and sending notifications
"""
import logging

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.conf import settings

from notifications.models import Notification
from utils.email import send_email
from utils.sms import send_sms

logger = logging.getLogger(__name__)


def create_notification(user, notification_type, title, message, link_url='', data=None):
    """
    Create a notification for a user and push it in real time via WebSocket
    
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

    _send_websocket_notification(user, {
        'id': notification.id,
        'type': notification_type,
        'title': title,
        'message': message,
        'link_url': link_url,
        'data': data or {},
        'is_read': False,
        'created_at': notification.created_at.isoformat(),
    })

    return notification


def _get_provider_user(booking):
    """Get provider User from booking, with fallback"""
    if booking.provider_user:
        return booking.provider_user
    if booking.provider and booking.provider.user:
        return booking.provider.user
    return None


def _send_websocket_notification(user, notification_data):
    """Push notification to user via WebSocket in real time"""
    try:
        channel_layer = get_channel_layer()
        group_name = f'notifications_{user.id}'
        async_to_sync(channel_layer.group_send)(
            group_name,
            {
                'type': 'notification_message',
                'notification': notification_data
            }
        )
    except Exception as e:
        logger.error(f"WebSocket notification failed for user {user.id}: {e}")


def _send_email_notification(booking, provider):
    """Send new booking notification email to provider"""
    try:
        subject = f'New Booking Request - {booking.service_title}'
        message = (
            f"Hi {provider.full_name},\n\n"
            f"You have received a new booking request!\n\n"
            f"Service: {booking.service_title}\n"
            f"Customer: {booking.customer.full_name}\n"
            f"Date: {booking.booking_date}\n"
            f"Time: {booking.start_time} - {booking.end_time}\n"
            f"Location: {booking.service_address}\n"
            f"Amount: ৳{booking.total_amount}\n\n"
            f"Please log in to your account to review and confirm the booking.\n\n"
            f"Best regards,\n"
            f"ServiceHub Team"
        )
        send_email(
            subject=subject,
            message=message,
            recipient_list=[provider.email],
            user=provider
        )
    except Exception as e:
        logger.error(f"Email notification failed for provider {provider.id}: {e}")


def _send_sms_notification(booking, provider):
    """Send new booking notification SMS to provider"""
    try:
        phone = getattr(provider, 'phone', None) or getattr(provider, 'phone_number', None)
        if not phone:
            return
        sms_message = (
            f"New Booking: {booking.service_title} by "
            f"{booking.customer.full_name} on {booking.booking_date} "
            f"at {booking.start_time}. Login to confirm."
        )
        send_sms(
            phone_number=phone,
            message=sms_message,
            user=provider
        )
    except Exception as e:
        logger.error(f"SMS notification failed for provider {provider.id}: {e}")


def notify_new_booking(booking):
    """
    Notify provider when a new booking is created
    
    Sends notification through all channels:
    - In-app notification (DB record)
    - Real-time WebSocket push
    - Email
    - SMS
    
    Args:
        booking: Booking object
    
    Returns:
        Notification object or None if provider not found
    """
    provider = _get_provider_user(booking)
    if not provider:
        logger.warning(f"No provider user found for booking {booking.id}. "
                       f"provider_user={getattr(booking, 'provider_user', None)}, "
                       f"provider={getattr(booking, 'provider', None)}")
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

    link_url = f'/provider/orders'

    # 1. Create in-app notification (also pushes via WebSocket)
    try:
        notification = create_notification(
            user=provider,
            notification_type='booking_created',
            title=title,
            message=message,
            link_url=link_url,
            data=data
        )
        logger.info(f"In-app notification created for provider {provider.id} on booking {booking.id}")
    except Exception as e:
        logger.error(f"Failed to create in-app notification for booking {booking.id}: {e}")
        notification = None

    # 2. Send email notification
    try:
        _send_email_notification(booking, provider)
    except Exception as e:
        logger.error(f"Email notification failed for booking {booking.id}: {e}")

    # 3. Send SMS notification
    try:
        _send_sms_notification(booking, provider)
    except Exception as e:
        logger.error(f"SMS notification failed for booking {booking.id}: {e}")

    return notification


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
