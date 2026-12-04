from django.shortcuts import render, redirect
from django.contrib import messages
from listings.models import Item, Category
from communities.models import Community
from borrowing.models import BorrowRequest
from reviews.models import Review
from core.metrics import calculate_money_saved, get_platform_metrics


def home_view(request):
    categories = Category.objects.all()[:8]
    featured_items = Item.objects.filter(
        is_available=True, is_paused=False
    ).select_related('owner', 'category').order_by('-is_featured', '-created_at')[:5]

    popular_communities = Community.objects.all()[:4]
    metrics = get_platform_metrics()
    latest_review = Review.objects.select_related('reviewer', 'reviewee').order_by('-created_at').first()

    context = {
        'categories': categories,
        'featured_items': featured_items,
        'popular_communities': popular_communities,
        'metrics': metrics,
        'latest_review': latest_review,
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
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        email = request.POST.get('email', '').strip()
        message_text = request.POST.get('message', '').strip()
        if not name or not email or not message_text:
            messages.error(request, "Please fill in your name, email address, and message.")
        else:
            messages.success(request, "Thank you! Your message has been received by the BorrowBuddy team.")
            return redirect('core:contact')
    return render(request, 'core/contact.html')


def privacy_policy_view(request):
    return render(request, 'core/privacy_policy.html')


def terms_view(request):
    return render(request, 'core/terms.html')


def impact_tracker_view(request):
    # Personal & platform impact from live DB records
    returned_qs = BorrowRequest.objects.filter(status='returned')
    total_borrows = returned_qs.count()
    total_savings = calculate_money_saved(returned_qs)
    total_co2 = round(total_borrows * 3.5, 1)

    user_impact = None
    if request.user.is_authenticated:
        u_returned_qs = request.user.borrow_requests_made.filter(status='returned')
        u_borrows = u_returned_qs.count()
        u_lent = request.user.items.filter(borrow_requests__status='returned').distinct().count()
        user_impact = {
            'borrows': u_borrows,
            'lent': u_lent,
            'savings': calculate_money_saved(u_returned_qs),
            'co2': round(u_borrows * 3.5, 1)
        }

    return render(request, 'core/impact.html', {
        'active_tab': 'impact',
        'total_borrows': total_borrows,
        'total_savings': total_savings,
        'total_co2': total_co2,
        'user_impact': user_impact,
    })
