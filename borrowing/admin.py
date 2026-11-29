from django.contrib import admin
from .models import BorrowRequest, HandoverVerification, BorrowPassport


@admin.register(BorrowRequest)
class BorrowRequestAdmin(admin.ModelAdmin):
    list_display = ('id', 'item', 'borrower', 'start_date', 'end_date', 'status', 'total_price', 'created_at')
    list_filter = ('status', 'start_date', 'end_date')
    search_fields = ('item__title', 'borrower__username', 'handover_code', 'return_code')


@admin.register(HandoverVerification)
class HandoverVerificationAdmin(admin.ModelAdmin):
    list_display = ('borrow_request', 'pickup_verified_by_owner', 'pickup_verified_by_borrower', 'return_verified_by_owner', 'return_verified_by_borrower')


@admin.register(BorrowPassport)
class BorrowPassportAdmin(admin.ModelAdmin):
    list_display = ('item', 'event_type', 'title', 'condition_at_event', 'logged_at')
    list_filter = ('event_type', 'condition_at_event')
    search_fields = ('item__title', 'title', 'description')
