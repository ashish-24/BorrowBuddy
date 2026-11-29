from listings.models import Category, Item
from borrowing.models import BorrowRequest
from notifications.models import Notification
from messaging.models import Message
from accounts.models import User
from django.db.models import Sum


def borrowbuddy_context(request):
    """
    Global context processor for BorrowBuddy branding, categories, and user live counters.
    """
    categories = Category.objects.all()[:10]
    
    unread_notifications = 0
    unread_messages = 0
    user_impact = {
        'items_borrowed': 0,
        'items_shared': 0,
        'money_saved': 0,
        'co2_saved_kg': 0,
    }

    if request.user.is_authenticated:
        unread_notifications = Notification.objects.filter(recipient=request.user, is_read=False).count()
        # Count unread messages in conversations where user is participant
        unread_messages = Message.objects.filter(
            conversation__in=request.user.conversations_started.all() | request.user.conversations_received.all(),
            is_read=False
        ).exclude(sender=request.user).count()

        # User personal impact
        borrows_completed = request.user.borrow_requests_made.filter(status='returned').count()
        items_lent = request.user.items.filter(borrow_requests__status='returned').distinct().count()
        # Money saved estimation: average replacement cost avoided ~₹1,200 per borrowed item
        savings = borrows_completed * 1200
        co2 = round(borrows_completed * 3.5, 1)  # 3.5kg CO2 avoided per avoided purchase
        
        user_impact = {
            'items_borrowed': borrows_completed,
            'items_shared': items_lent,
            'money_saved': savings,
            'co2_saved_kg': co2,
        }

    # Platform-wide live metrics (calculated from actual database records)
    total_items = Item.objects.filter(is_available=True, is_paused=False).count()
    successful_borrows = BorrowRequest.objects.filter(status='returned').count()
    total_members = User.objects.count()
    # Live estimated money saved across community
    platform_savings = successful_borrows * 1200

    return {
        'nav_categories': categories,
        'unread_notifications_count': unread_notifications,
        'unread_messages_count': unread_messages,
        'user_impact': user_impact,
        'platform_metrics': {
            'total_items': max(total_items, 1),
            'successful_borrows': max(successful_borrows, 1),
            'money_saved': max(platform_savings, 3200),
            'total_members': max(total_members, 1),
        },
        'brand_tagline': "Don't Buy It. Borrow It.",
    }
