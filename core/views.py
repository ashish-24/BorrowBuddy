from django.shortcuts import render, redirect
from listings.models import Item, Category
from communities.models import Community
from borrowing.models import BorrowRequest
from accounts.models import User
from django.db.models import Count, Sum


def home_view(request):
    categories = Category.objects.all()[:8]
    featured_items = Item.objects.filter(
        is_available=True, is_paused=False
    ).select_related('owner', 'category').order_by('-is_featured', '-created_at')[:5]

    popular_communities = Community.objects.all()[:4]

    # Live platform metrics
    total_items = max(Item.objects.count(), 1)
    successful_borrowings = max(BorrowRequest.objects.filter(status='returned').count(), 1)
    money_saved = max(successful_borrowings * 1200, 3200)
    members_count = max(User.objects.count(), 1)

    context = {
        'categories': categories,
        'featured_items': featured_items,
        'popular_communities': popular_communities,
        'metrics': {
            'items_shared': total_items,
            'successful_borrowings': successful_borrowings,
            'money_saved': money_saved,
            'members': members_count,
        }
    }
    return render(request, 'core/home.html', context)


def how_it_works_view(request):
    return render(request, 'core/how_it_works.html')


def about_view(request):
    return render(request, 'core/about.html')


def safety_guidelines_view(request):
    return render(request, 'core/safety_guidelines.html')


def community_rules_view(request):
    return render(request, 'core/community_rules.html')


def contact_view(request):
    return render(request, 'core/contact.html')


def privacy_policy_view(request):
    return render(request, 'core/privacy_policy.html')


def terms_view(request):
    return render(request, 'core/terms.html')


def impact_tracker_view(request):
    # Personal & platform impact
    total_borrows = BorrowRequest.objects.filter(status='returned').count()
    total_savings = total_borrows * 1200
    total_co2 = round(total_borrows * 3.5, 1)

    user_impact = None
    if request.user.is_authenticated:
        u_borrows = request.user.borrow_requests_made.filter(status='returned').count()
        u_lent = request.user.items.filter(borrow_requests__status='returned').distinct().count()
        user_impact = {
            'borrows': u_borrows,
            'lent': u_lent,
            'savings': u_borrows * 1200,
            'co2': round(u_borrows * 3.5, 1)
        }

    return render(request, 'core/impact.html', {
        'active_tab': 'impact',
        'total_borrows': total_borrows,
        'total_savings': total_savings,
        'total_co2': total_co2,
        'user_impact': user_impact,
    })
