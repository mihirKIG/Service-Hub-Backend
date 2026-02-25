from django.db import models
from django.contrib.auth import get_user_model
from bookings.models import Booking

User = get_user_model()


class Payment(models.Model):
    """Payment model for SSLCommerz transactions"""
    
    PAYMENT_STATUS = [
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
        ('refunded', 'Refunded'),
    ]
    
    PAYMENT_TYPE = [
        ('advance', 'Advance Payment'),
        ('full', 'Full Payment'),
        ('refund', 'Refund'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='payments')
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, related_name='payments', null=True, blank=True)
    
    # Payment Details
    transaction_id = models.CharField(max_length=100, unique=True)
    payment_type = models.CharField(max_length=20, choices=PAYMENT_TYPE, default='advance')
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=3, default='BDT')
    status = models.CharField(max_length=20, choices=PAYMENT_STATUS, default='pending')
    
    # SSLCommerz Details
    tran_id = models.CharField(max_length=100, unique=True)  # Unique transaction ID
    val_id = models.CharField(max_length=100, blank=True, null=True)  # Validation ID from SSLCommerz
    card_type = models.CharField(max_length=50, blank=True, null=True)
    card_issuer = models.CharField(max_length=100, blank=True, null=True)
    bank_tran_id = models.CharField(max_length=100, blank=True, null=True)
    
    # Metadata
    payment_method = models.CharField(max_length=50, blank=True, null=True)
    payment_response = models.JSONField(default=dict, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.tran_id} - {self.amount} {self.currency}"


class PaymentMethod(models.Model):
    """Stored payment methods for users"""
    
    CARD_TYPE_CHOICES = (
        ('visa', 'Visa'),
        ('mastercard', 'MasterCard'),
        ('amex', 'American Express'),
        ('discover', 'Discover'),
    )
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='payment_methods')
    
    # Card Details (tokenized)
    card_type = models.CharField(max_length=20, choices=CARD_TYPE_CHOICES)
    last_four = models.CharField(max_length=4)
    expiry_month = models.IntegerField()
    expiry_year = models.IntegerField()
    
    # Payment Gateway Token
    stripe_payment_method_id = models.CharField(max_length=255, blank=True)
    
    is_default = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'payment_methods'
        ordering = ['-is_default', '-created_at']
    
    def __str__(self):
        return f"{self.card_type} ending in {self.last_four}"
    
    def save(self, *args, **kwargs):
        # If this is set as default, unset all other defaults for this user
        if self.is_default:
            PaymentMethod.objects.filter(user=self.user, is_default=True).update(is_default=False)
        super().save(*args, **kwargs)


class Transaction(models.Model):
    """Transaction history for all financial activities"""
    
    TYPE_CHOICES = (
        ('payment', 'Payment'),
        ('refund', 'Refund'),
        ('payout', 'Payout'),
        ('fee', 'Platform Fee'),
    )
    
    payment = models.ForeignKey(Payment, on_delete=models.CASCADE, related_name='transactions', null=True, blank=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='transactions')
    
    transaction_type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=3, default='USD')
    description = models.TextField()
    
    reference_id = models.CharField(max_length=255, blank=True)
    metadata = models.JSONField(blank=True, null=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'transactions'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.transaction_type} - {self.amount} {self.currency} - {self.user.email}"


# ============================================================================
# NEW MODEL FOR PROVIDER EARNINGS TRACKING
# ============================================================================

class ProviderEarnings(models.Model):
    """
    Track provider earnings from completed orders
    Platform commission is deducted from total amount
    """
    PAYMENT_STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('paid', 'Paid'),
        ('failed', 'Failed'),
    )
    
    provider = models.ForeignKey(User, on_delete=models.CASCADE, related_name='provider_earnings')
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, related_name='provider_earnings')
    
    amount = models.DecimalField(max_digits=10, decimal_places=2)  # Total booking amount
    commission = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)  # Platform commission
    net_amount = models.DecimalField(max_digits=10, decimal_places=2)  # Amount provider receives
    
    payment_status = models.CharField(max_length=20, choices=PAYMENT_STATUS_CHOICES, default='pending')
    paid_at = models.DateTimeField(null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'provider_earnings'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.provider.full_name} - ৳{self.net_amount} ({self.payment_status})"
    
    def save(self, *args, **kwargs):
        # Calculate net amount if not provided
        if not self.net_amount:
            self.net_amount = self.amount - self.commission
        super().save(*args, **kwargs)

