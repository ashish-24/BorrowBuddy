from django.db.models import Q
from listings.models import Category
from notifications.models import Notification
from messaging.models import Message
from core.metrics import calculate_money_saved, get_platform_metrics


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
            Q(conversation__user1=request.user) | Q(conversation__user2=request.user),
            is_read=False
        ).exclude(sender=request.user).count()

        # User personal impact from live DB records
        user_returned_qs = request.user.borrow_requests_made.filter(status='returned')
        borrows_completed = user_returned_qs.count()
        items_lent = request.user.items.filter(borrow_requests__status='returned').distinct().count()
        savings = calculate_money_saved(user_returned_qs)
        co2 = round(borrows_completed * 3.5, 1)  # 3.5kg CO2 avoided per avoided purchase
        
        user_impact = {
            'items_borrowed': borrows_completed,
            'items_shared': items_lent,
            'money_saved': savings,
            'co2_saved_kg': co2,
        }

    # Platform-wide live metrics (calculated from actual database records)
    live_metrics = get_platform_metrics()

    return {
        'nav_categories': categories,
        'unread_notifications_count': unread_notifications,
        'unread_messages_count': unread_messages,
        'user_impact': user_impact,
        'platform_metrics': {
            'total_items': live_metrics['available_items'],
            'successful_borrows': live_metrics['successful_borrowings'],
            'money_saved': live_metrics['money_saved'],
            'total_members': live_metrics['members'],
        },
        'brand_tagline': "Don't Buy It. Borrow It.",
    }
