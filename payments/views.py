from django.db.models import Sum
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from django.conf import settings
from decimal import Decimal
import uuid
from datetime import datetime
import requests

from .models import Payment
from .serializers import PaymentSerializer, PaymentInitiateSerializer
from bookings.models import Booking


class PaymentViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing payments with SSLCommerz integration
    """
    queryset = Payment.objects.all()
    serializer_class = PaymentSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Payment.objects.filter(user=self.request.user)

    @action(detail=False, methods=['post'])
    def initiate(self, request):
        """
        Initiate SSLCommerz payment for 10% advance
        """
        serializer = PaymentInitiateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        data = serializer.validated_data
        total_amount = Decimal(data['total_amount'])
        advance_amount = total_amount * Decimal('0.10')  # 10% advance
        
        # Use frontend-provided redirect URLs if available, otherwise fall back to settings
        success_url = data.get('success_url') or settings.PAYMENT_SUCCESS_URL
        fail_url = data.get('fail_url') or settings.PAYMENT_FAIL_URL
        cancel_url = data.get('cancel_url') or settings.PAYMENT_CANCEL_URL
        
        # Generate unique transaction ID
        tran_id = f"TXN{uuid.uuid4().hex[:12].upper()}{int(datetime.now().timestamp())}"
        
        # Create payment record
        payment = Payment.objects.create(
            user=request.user,
            transaction_id=tran_id,
            tran_id=tran_id,
            payment_type='advance',
            amount=advance_amount,
            payment_method=data.get('payment_method', 'bkash'),
            status='pending'
        )
        
        # SSLCommerz API endpoint
        if settings.SSLCZ_IS_SANDBOX:
            api_url = 'https://sandbox.sslcommerz.com/gwprocess/v3/api.php'
        else:
            api_url = 'https://securepay.sslcommerz.com/gwprocess/v3/api.php'
        
        # Prepare payment data
        post_data = {
            'store_id': settings.SSLCZ_STORE_ID,
            'store_passwd': settings.SSLCZ_STORE_PASSWORD,
            'total_amount': float(advance_amount),
            'currency': 'BDT',
            'tran_id': tran_id,
            'success_url': f"{success_url}?tran_id={tran_id}",
            'fail_url': f"{fail_url}?tran_id={tran_id}",
            'cancel_url': f"{cancel_url}?tran_id={tran_id}",
            'ipn_url': settings.PAYMENT_IPN_URL,
            'cus_name': data['customer_name'],
            'cus_email': data['customer_email'],
            'cus_add1': data['customer_address'],
            'cus_city': 'Dhaka',
            'cus_country': 'Bangladesh',
            'cus_phone': data['customer_phone'],
            'shipping_method': 'NO',
            'product_name': 'Service Booking Advance Payment',
            'product_category': 'Service',
            'product_profile': 'general',
        }
        
        # Test mode - bypass actual payment gateway
        if settings.PAYMENT_TEST_MODE:
            payment.payment_response = {
                'status': 'SUCCESS',
                'tran_id': tran_id,
                'GatewayPageURL': f"{success_url}?tran_id={tran_id}",
                'test_mode': True
            }
            payment.save()
            
            return Response({
                'success': True,
                'payment_id': payment.id,
                'gateway_url': f"{success_url}?tran_id={tran_id}",
                'tran_id': tran_id,
                'amount': float(advance_amount),
                'total_amount': float(total_amount),
                'advance_percentage': 10,
                'test_mode': True,
                'message': 'Test mode - payment gateway bypassed'
            })
        
        try:
            # Make request to SSLCommerz
            response = requests.post(api_url, data=post_data, timeout=10)
            
            # Log raw response for debugging
            if response.status_code != 200:
                payment.status = 'failed'
                payment.save()
                return Response({
                    'success': False,
                    'message': f'Payment gateway returned status {response.status_code}: {response.text[:200]}'
                }, status=status.HTTP_502_BAD_GATEWAY)
            
            # Try to parse JSON response
            try:
                response_data = response.json()
            except ValueError:
                payment.status = 'failed'
                payment.save()
                return Response({
                    'success': False,
                    'message': f'Invalid response from payment gateway. Response: {response.text[:200]}'
                }, status=status.HTTP_502_BAD_GATEWAY)
            
            if response_data.get('status') == 'SUCCESS':
                payment.payment_response = response_data
                payment.save()
                
                return Response({
                    'success': True,
                    'payment_id': payment.id,
                    'gateway_url': response_data.get('GatewayPageURL'),
                    'tran_id': tran_id,
                    'amount': float(advance_amount),
                    'total_amount': float(total_amount),
                    'advance_percentage': 10
                })
            else:
                payment.status = 'failed'
                payment.save()
                return Response({
                    'success': False,
                    'message': response_data.get('failedreason', 'Failed to initiate payment')
                }, status=status.HTTP_400_BAD_REQUEST)
                
        except requests.exceptions.Timeout:
            payment.status = 'failed'
            payment.save()
            return Response({
                'success': False,
                'message': 'Payment gateway timeout. Please try again later or contact support.'
            }, status=status.HTTP_504_GATEWAY_TIMEOUT)
        except requests.exceptions.ConnectionError:
            payment.status = 'failed'
            payment.save()
            return Response({
                'success': False,
                'message': 'Cannot connect to payment gateway. Please check your internet connection or try again later.'
            }, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        except Exception as e:
            payment.status = 'failed'
            payment.save()
            return Response({
                'success': False,
                'message': f'Payment gateway error: {str(e)}'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    @action(detail=False, methods=['post'], permission_classes=[AllowAny], authentication_classes=[])
    def validate(self, request):
        """
        Validate payment after successful transaction
        """
        tran_id = request.data.get('tran_id')
        val_id = request.data.get('val_id')
        
        if not tran_id:
            return Response({
                'success': False,
                'message': 'Missing transaction ID'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            payment = Payment.objects.get(tran_id=tran_id)
            
            # Test mode - auto validate
            if settings.PAYMENT_TEST_MODE:
                payment.status = 'completed'
                payment.val_id = val_id or f'TEST_{tran_id}'
                payment.card_type = 'VISA'
                payment.card_issuer = 'TEST BANK'
                payment.bank_tran_id = f'TEST_BANK_{tran_id}'
                payment.payment_response = {
                    **payment.payment_response,
                    'validation_status': 'VALIDATED',
                    'test_mode': True
                }
                payment.save()
                
                # Update booking if exists
                booking_id = request.data.get('booking_id')
                if booking_id:
                    try:
                        booking = Booking.objects.get(id=booking_id)
                        booking.payment_status = 'advance_paid'
                        booking.advance_payment = payment.amount
                        payment.booking = booking
                        payment.save()
                        booking.save()
                    except Booking.DoesNotExist:
                        pass
                
                return Response({
                    'success': True,
                    'message': 'Payment validated successfully (Test Mode)',
                    'payment': PaymentSerializer(payment).data
                })
            
            # Validate with SSLCommerz
            if settings.SSLCZ_IS_SANDBOX:
                validation_url = 'https://sandbox.sslcommerz.com/validator/api/validationserverAPI.php'
            else:
                validation_url = 'https://securepay.sslcommerz.com/validator/api/validationserverAPI.php'
            
            validation_data = {
                'val_id': val_id,
                'store_id': settings.SSLCZ_STORE_ID,
                'store_passwd': settings.SSLCZ_STORE_PASSWORD,
                'format': 'json'
            }
            
            try:
                response = requests.get(validation_url, params=validation_data, timeout=10)
                validation_response = response.json()
                
                if validation_response.get('status') in ['VALID', 'VALIDATED']:
                    payment.status = 'completed'
                    payment.val_id = val_id
                    payment.card_type = validation_response.get('card_type', '')
                    payment.card_issuer = validation_response.get('card_issuer', '')
                    payment.bank_tran_id = validation_response.get('bank_tran_id', '')
                    payment.payment_response = validation_response
                    payment.save()
                    
                    # Update booking if exists
                    booking_id = request.data.get('booking_id')
                    if booking_id:
                        try:
                            booking = Booking.objects.get(id=booking_id)
                            booking.payment_status = 'advance_paid'
                            booking.advance_payment = payment.amount
                            payment.booking = booking
                            payment.save()
                            booking.save()
                        except Booking.DoesNotExist:
                            pass
                    
                    return Response({
                        'success': True,
                        'message': 'Payment validated successfully',
                        'payment': PaymentSerializer(payment).data
                    })
                else:
                    payment.status = 'failed'
                    payment.save()
                    return Response({
                        'success': False,
                        'message': 'Payment validation failed'
                    }, status=status.HTTP_400_BAD_REQUEST)
                    
            except Exception as e:
                return Response({
                    'success': False,
                    'message': f'Validation error: {str(e)}'
                }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
                
        except Payment.DoesNotExist:
            return Response({
                'success': False,
                'message': 'Payment not found'
            }, status=status.HTTP_404_NOT_FOUND)

    @action(detail=False, methods=['post'], permission_classes=[AllowAny])
    def ipn(self, request):
        """
        IPN (Instant Payment Notification) handler from SSLCommerz
        """
        tran_id = request.data.get('tran_id')
        val_id = request.data.get('val_id')
        status_ipn = request.data.get('status')
        
        try:
            payment = Payment.objects.get(tran_id=tran_id)
            
            if status_ipn in ['VALID', 'VALIDATED']:
                payment.status = 'completed'
                payment.val_id = val_id
                payment.card_type = request.data.get('card_type', '')
                payment.bank_tran_id = request.data.get('bank_tran_id', '')
                payment.payment_response = request.data
                payment.save()
                
            elif status_ipn == 'FAILED':
                payment.status = 'failed'
                payment.save()
                
            elif status_ipn == 'CANCELLED':
                payment.status = 'failed'
                payment.save()
            
            return Response({'status': 'success'})
            
        except Payment.DoesNotExist:
            return Response({'status': 'not_found'}, status=status.HTTP_404_NOT_FOUND)

    @action(detail=False, methods=['get'])
    def my_payments(self, request):
        """Get all payments for the authenticated user"""
        payments = Payment.objects.filter(user=request.user).order_by('-created_at')
        serializer = PaymentSerializer(payments, many=True)
        return Response({
            'success': True,
            'payments': serializer.data
        })

    @action(detail=False, methods=['get'], url_path='stats')
    def payment_stats(self, request):
        """Get payment statistics for the authenticated user"""
        user_payments = Payment.objects.filter(user=request.user)
        stats = {
            'total': user_payments.count(),
            'completed': user_payments.filter(status='completed').count(),
            'pending': user_payments.filter(status='pending').count(),
            'failed': user_payments.filter(status='failed').count(),
            'total_amount': float(user_payments.aggregate(Sum('amount'))['amount__sum'] or 0),
        }
        return Response(stats, status=status.HTTP_200_OK)

    @action(detail=False, methods=['get'], url_path='by-tran/(?P<tranId>[^/.]+)')
    def by_tran(self, request, tranId=None):
        """Get payment by transaction ID"""
        try:
            payment = Payment.objects.get(tran_id=tranId)
            serializer = PaymentSerializer(payment)
            return Response(serializer.data, status=status.HTTP_200_OK)
        except Payment.DoesNotExist:
            return Response(
                {'error': 'Payment not found'},
                status=status.HTTP_404_NOT_FOUND
            )

    @action(detail=True, methods=['post'])
    def refund(self, request, pk=None):
        """Process refund for a payment"""
        try:
            payment = Payment.objects.get(pk=pk, user=request.user)
        except Payment.DoesNotExist:
            return Response(
                {'error': 'Payment not found'},
                status=status.HTTP_404_NOT_FOUND
            )

        if payment.status != 'completed':
            return Response(
                {'error': 'Only completed payments can be refunded'},
                status=status.HTTP_400_BAD_REQUEST
            )

        reason = request.data.get('reason', '')
        if not reason:
            return Response(
                {'error': 'Refund reason is required'},
                status=status.HTTP_400_BAD_REQUEST
            )

        refund_id = f"REF{uuid.uuid4().hex[:12].upper()}"

        payment.status = 'refunded'
        payment.payment_response = {
            **payment.payment_response,
            'refund_id': refund_id,
            'refund_reason': reason,
        }
        payment.save()

        return Response({
            'refund_id': refund_id,
            'status': 'pending',
            'amount': float(payment.amount),
            'message': 'Refund request submitted',
        }, status=status.HTTP_200_OK)    
    @action(detail=False, methods=['post'], permission_classes=[])
    def test_complete(self, request):
        """
        Complete a test payment (only works in test mode)
        """
        if not settings.PAYMENT_TEST_MODE:
            return Response({
                'success': False,
                'message': 'Test mode is not enabled'
            }, status=status.HTTP_403_FORBIDDEN)
        
        tran_id = request.data.get('tran_id')
        
        if not tran_id:
            return Response({
                'success': False,
                'message': 'Missing transaction ID'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            payment = Payment.objects.get(tran_id=tran_id)
            
            # Mark as completed in test mode
            payment.status = 'completed'
            payment.val_id = f'TEST_{tran_id}'
            payment.card_type = 'VISA'
            payment.card_issuer = 'TEST BANK'
            payment.bank_tran_id = f'TEST_BANK_{tran_id}'
            payment.payment_response = {
                **payment.payment_response,
                'validation_status': 'VALIDATED',
                'test_completed': True
            }
            payment.save()
            
            # Update booking if exists
            booking_id = request.data.get('booking_id')
            if booking_id:
                try:
                    booking = Booking.objects.get(id=booking_id)
                    booking.payment_status = 'advance_paid'
                    booking.advance_payment = payment.amount
                    payment.booking = booking
                    payment.save()
                    booking.save()
                except Booking.DoesNotExist:
                    pass
            
            return Response({
                'success': True,
                'message': 'Test payment completed successfully',
                'payment': PaymentSerializer(payment).data
            })
            
        except Payment.DoesNotExist:
            return Response({
                'success': False,
                'message': 'Payment not found'
            }, status=status.HTTP_404_NOT_FOUND)