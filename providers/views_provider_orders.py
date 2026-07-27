"""
Views for Provider Order Management
Handles order acceptance, rejection, status updates, and work proof
"""
from rest_framework import generics, status, permissions
from rest_framework.response import Response
from rest_framework.views import APIView
from django.utils import timezone
from decimal import Decimal

from bookings.models import Booking
from bookings.serializers import BookingSerializer
from payments.models import ProviderEarnings
from utils.permissions import IsApprovedProvider
from notifications.utils import (
    notify_booking_confirmed,
    notify_booking_cancelled,
    notify_booking_completed,
)


class ProviderOrderListView(generics.ListAPIView):
    """
    GET /api/provider/orders?status=pending|accepted|in_progress|completed|cancelled
    Get provider's orders with filters
    """
    serializer_class = BookingSerializer
    permission_classes = [IsApprovedProvider]
    
    def get_queryset(self):
        queryset = Booking.objects.filter(
            provider_user=self.request.user
        ).select_related('customer', 'provider')
        
        # Filter by status
        status_filter = self.request.query_params.get('status')
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        
        return queryset.order_by('-created_at')


class AcceptOrderView(APIView):
    """
    POST /api/provider/orders/:id/accept
    Accept an order
    """
    permission_classes = [IsApprovedProvider]
    
    def post(self, request, pk):
        try:
            order = Booking.objects.select_related('customer').get(
                pk=pk,
                provider_user=request.user,
                status='pending'
            )
        except Booking.DoesNotExist:
            return Response({
                'success': False,
                'message': 'Order not found or cannot be accepted'
            }, status=status.HTTP_404_NOT_FOUND)
        
        order.status = 'accepted'
        order.accepted_at = timezone.now()
        order.save()
        
        # Notify customer that their order was accepted
        try:
            notify_booking_confirmed(order)
        except Exception as e:
            print(f"Failed to send order accepted notification: {e}")
        
        return Response({
            'success': True,
            'message': 'Order accepted successfully',
            'data': BookingSerializer(order).data
        }, status=status.HTTP_200_OK)


class RejectOrderView(APIView):
    """
    POST /api/provider/orders/:id/reject
    Reject an order
    """
    permission_classes = [IsApprovedProvider]
    
    def post(self, request, pk):
        try:
            order = Booking.objects.select_related('customer').get(
                pk=pk,
                provider_user=request.user,
                status='pending'
            )
        except Booking.DoesNotExist:
            return Response({
                'success': False,
                'message': 'Order not found or cannot be rejected'
            }, status=status.HTTP_404_NOT_FOUND)
        
        reason = request.data.get('reason', '')
        
        order.status = 'rejected'
        order.cancellation_reason = reason
        order.save()
        
        # Notify customer that their order was rejected
        try:
            notify_booking_cancelled(order, cancelled_by='provider')
        except Exception as e:
            print(f"Failed to send order rejected notification: {e}")
        
        return Response({
            'success': True,
            'message': 'Order rejected',
            'data': BookingSerializer(order).data
        }, status=status.HTTP_200_OK)


class UpdateOrderStatusView(APIView):
    """
    PATCH /api/provider/orders/:id/status
    Update order status (on_the_way, in_progress, completed)
    """
    permission_classes = [IsApprovedProvider]
    
    def patch(self, request, pk):
        try:
            order = Booking.objects.select_related('customer').get(
                pk=pk,
                provider_user=request.user
            )
        except Booking.DoesNotExist:
            return Response({
                'success': False,
                'message': 'Order not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        new_status = request.data.get('status')
        
        if new_status not in ['on_the_way', 'in_progress', 'completed']:
            return Response({
                'success': False,
                'message': 'Invalid status. Use on_the_way, in_progress, or completed'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Update status and timestamps
        order.status = new_status
        
        if new_status == 'in_progress' and not order.started_at:
            order.started_at = timezone.now()
        
        if new_status == 'completed':
            order.completed_at = timezone.now()
            
            # Calculate platform commission (example: 10%)
            commission_rate = Decimal('0.10')  # 10%
            commission = order.total_amount * commission_rate
            net_amount = order.total_amount - commission
            
            # Create earnings record
            ProviderEarnings.objects.create(
                provider=request.user,
                booking=order,
                amount=order.total_amount,
                commission=commission,
                net_amount=net_amount,
                payment_status='pending'
            )
            
            # Update provider profile stats
            try:
                from providers.models import ProviderProfile
                profile = ProviderProfile.objects.get(user=request.user)
                profile.total_completed_orders += 1
                profile.total_earnings += net_amount
                profile.save()
            except ProviderProfile.DoesNotExist:
                pass
        
        order.save()
        
        # Notify customer on status change
        try:
            if new_status == 'completed':
                notify_booking_completed(order)
        except Exception as e:
            print(f"Failed to send order status notification: {e}")
        
        return Response({
            'success': True,
            'message': f'Order status updated to {new_status}',
            'data': BookingSerializer(order).data
        }, status=status.HTTP_200_OK)


class UploadWorkProofView(APIView):
    """
    POST /api/provider/orders/:id/work-proof
    Upload work proof (images and notes)
    """
    permission_classes = [IsApprovedProvider]
    
    def post(self, request, pk):
        try:
            order = Booking.objects.get(
                pk=pk,
                provider_user=request.user
            )
        except Booking.DoesNotExist:
            return Response({
                'success': False,
                'message': 'Order not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        images = request.data.get('images', [])
        notes = request.data.get('notes', '')
        
        # Update work proof
        order.work_proof = images
        order.provider_notes = notes
        order.save()
        
        return Response({
            'success': True,
            'message': 'Work proof uploaded successfully',
            'data': BookingSerializer(order).data
        }, status=status.HTTP_200_OK)


class CancelOrderView(APIView):
    """
    POST /api/provider/orders/:id/cancel
    Cancel an order
    """
    permission_classes = [IsApprovedProvider]

    def post(self, request, pk):
        try:
            order = Booking.objects.get(
                pk=pk,
                provider_user=request.user
            )
        except Booking.DoesNotExist:
            return Response({
                'success': False,
                'message': 'Order not found'
            }, status=status.HTTP_404_NOT_FOUND)

        # Check if order can be cancelled
        if order.status in ['completed', 'cancelled']:
            return Response({
                'success': False,
                'message': f'Cannot cancel {order.status} order'
            }, status=status.HTTP_400_BAD_REQUEST)

        reason = request.data.get('reason', '')

        order.status = 'cancelled'
        order.cancellation_reason = reason
        order.cancelled_at = timezone.now()
        order.cancelled_by = request.user
        order.save()

        # Notify customer that order was cancelled
        try:
            notify_booking_cancelled(order, cancelled_by='provider')
        except Exception as e:
            print(f"Failed to send order cancel notification: {e}")

        return Response({
            'success': True,
            'message': 'Order cancelled',
            'data': BookingSerializer(order).data
        }, status=status.HTTP_200_OK)


class ProviderOrderDetailView(generics.RetrieveAPIView):
    """
    GET /api/provider/orders/{id}/
    Get single order details
    """
    serializer_class = BookingSerializer
    permission_classes = [IsApprovedProvider]

    def get_queryset(self):
        return Booking.objects.filter(
            provider_user=self.request.user
        ).select_related('customer', 'provider')
