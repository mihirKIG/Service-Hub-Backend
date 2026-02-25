from django.contrib import admin
from .models import Payment, PaymentMethod, Transaction, ProviderEarnings


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = (
        'id', 'user', 'amount', 'currency', 'payment_method',
        'status', 'transaction_id', 'created_at'
    )
    list_filter = ('status', 'payment_method', 'created_at')
    search_fields = ('transaction_id', 'user__email')
    readonly_fields = ('transaction_id', 'created_at', 'updated_at')


@admin.register(PaymentMethod)
class PaymentMethodAdmin(admin.ModelAdmin):
    list_display = ('user', 'card_type', 'last_four', 'expiry_month', 'expiry_year', 'is_default', 'is_active')
    list_filter = ('card_type', 'is_default', 'is_active')
    search_fields = ('user__email', 'last_four')


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'transaction_type', 'amount', 'currency', 'created_at')
    list_filter = ('transaction_type', 'created_at')
    search_fields = ('user__email', 'reference_id', 'description')


@admin.register(ProviderEarnings)
class ProviderEarningsAdmin(admin.ModelAdmin):
    list_display = ('provider', 'booking', 'amount', 'commission', 'net_amount', 'payment_status', 'created_at')
    list_filter = ('payment_status', 'created_at')
    search_fields = ('provider__phone', 'provider__email', 'booking__id')
    readonly_fields = ('created_at',)
    
    fieldsets = (
        ('Provider & Booking', {
            'fields': ('provider', 'booking')
        }),
        ('Earnings Breakdown', {
            'fields': ('amount', 'commission', 'net_amount')
        }),
        ('Payment Status', {
            'fields': ('payment_status', 'paid_at')
        }),
        ('Timestamp', {
            'fields': ('created_at',)
        }),
    )

