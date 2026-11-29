from django.contrib import admin
from .models import PaymentTransaction

@admin.register(PaymentTransaction)
class PaymentTransactionAdmin(admin.ModelAdmin):
    list_display = ('id', 'borrow_request', 'payer', 'amount', 'status', 'created_at')
    list_filter = ('status',)
