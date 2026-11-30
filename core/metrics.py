from listings.models import Item
from borrowing.models import BorrowRequest
from accounts.models import User


def calculate_money_saved(borrow_qs):
    """Calculate total money saved from a queryset of returned BorrowRequest records."""
    total_saved = 0.0
    for br in borrow_qs.select_related('item'):
        deposit = float(br.item.security_deposit or 0)
        daily = float(br.item.daily_price or 0)
        paid = float(br.total_price or 0)
        estimated_retail = deposit if deposit > 0 else (daily * 5 if daily > 0 else 500.0)
        total_saved += max(estimated_retail - paid, 0.0)
    return int(round(total_saved))


def get_platform_metrics():
    """Return live platform-wide metrics directly from database records."""
    returned_qs = BorrowRequest.objects.filter(status='returned')
    return {
        'items_shared': Item.objects.count(),
        'available_items': Item.objects.filter(is_available=True, is_paused=False).count(),
        'successful_borrowings': returned_qs.count(),
        'money_saved': calculate_money_saved(returned_qs),
        'members': User.objects.filter(is_active=True, is_staff=False, is_superuser=False).count(),
    }
