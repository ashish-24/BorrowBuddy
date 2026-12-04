import os
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from .models import Item, Category, ItemImage, SavedItem
from .forms import ItemForm
from reviews.models import Review


def _sync_session_item_snapshot(request, item, remove=False):
    """Keep user's recent items in signed session cookie for serverless SQLite."""
    if not (os.environ.get('VERCEL') and not os.environ.get('DATABASE_URL')):
        return
    items = [it for it in request.session.get('_bb_user_items', []) if it.get('slug') != item.slug]
    if not remove:
        items.insert(0, {
            'slug': item.slug,
            'title': item.title[:200],
            'category_id': item.category_id,
            'description': (item.description or '')[:240],
            'condition': item.condition,
            'daily_price': str(item.daily_price),
            'is_free': bool(item.is_free),
            'security_deposit': str(item.security_deposit),
            'location_name': (item.location_name or '')[:120],
            'distance_km': float(item.distance_km or 1.5),
            'rules': (item.rules or '')[:120],
            'pickup_instructions': (item.pickup_instructions or '')[:120],
            'min_duration_days': int(item.min_duration_days or 1),
            'max_duration_days': int(item.max_duration_days or 14),
            'is_available': bool(item.is_available),
            'is_paused': bool(item.is_paused),
        })
    request.session['_bb_user_items'] = items[:5]
    request.session.modified = True


def explore_view(request):
    query = request.GET.get('q', '').strip()
    category_slug = request.GET.get('category', '').strip()
    location_filter = request.GET.get('location', '').strip()
    max_distance = request.GET.get('distance', '').strip()
    availability = request.GET.get('available', '').strip()
    sort_by = request.GET.get('sort', 'newest').strip()
    view_mode = request.GET.get('view', 'grid').strip()

    items = Item.objects.filter(is_paused=False).select_related('category', 'owner')

    if query:
        items = items.filter(
            Q(title__icontains=query) |
            Q(description__icontains=query) |
            Q(location_name__icontains=query) |
            Q(category__name__icontains=query)
        )

    if category_slug:
        items = items.filter(category__slug=category_slug)

    if location_filter and location_filter != 'all':
        items = items.filter(location_name__icontains=location_filter)

    if max_distance:
        try:
            items = items.filter(distance_km__lte=float(max_distance))
        except ValueError:
            pass

    if availability == 'yes':
        items = items.filter(is_available=True)
    elif availability == 'free':
        items = items.filter(Q(is_free=True) | Q(daily_price=0))

    # Sorting
    if sort_by == 'price_low':
        items = items.order_by('daily_price')
    elif sort_by == 'price_high':
        items = items.order_by('-daily_price')
    elif sort_by == 'nearest':
        items = items.order_by('distance_km')
    elif sort_by == 'popular':
        items = items.order_by('-views_count')
    else:  # newest
        items = items.order_by('-created_at')

    paginator = Paginator(items, 12)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    categories = Category.objects.all()

    context = {
        'items': page_obj,
        'page_obj': page_obj,
        'categories': categories,
        'selected_category': category_slug,
        'query': query,
        'location_filter': location_filter,
        'max_distance': max_distance,
        'availability': availability,
        'sort_by': sort_by,
        'view_mode': view_mode,
        'total_count': items.count(),
    }
    return render(request, 'listings/explore.html', context)


def item_detail_view(request, slug):
    item = get_object_or_404(Item.objects.select_related('owner', 'category', 'community'), slug=slug)
    
    # Increment view count
    Item.objects.filter(pk=item.pk).update(views_count=item.views_count + 1)
    item.refresh_from_db(fields=['views_count'])

    reviews = Review.objects.filter(item=item).select_related('reviewer')
    is_saved = False
    if request.user.is_authenticated:
        is_saved = SavedItem.objects.filter(user=request.user, item=item).exists()

    # Similar items in same category
    similar_items = Item.objects.filter(
        category=item.category, is_available=True, is_paused=False
    ).exclude(pk=item.pk)[:4]

    context = {
        'item': item,
        'reviews': reviews,
        'is_saved': is_saved,
        'similar_items': similar_items,
        'is_owner': (request.user == item.owner),
    }
    return render(request, 'listings/detail.html', context)


@login_required
def item_create_view(request):
    if request.method == 'POST':
        form = ItemForm(request.POST, request.FILES)
        if form.is_valid():
            item = form.save(commit=False)
            item.owner = request.user
            item.save()

            if 'primary_image' in request.FILES:
                ItemImage.objects.create(
                    item=item,
                    image=request.FILES['primary_image'],
                    is_primary=True
                )

            _sync_session_item_snapshot(request, item)
            messages.success(request, f"'{item.title}' is now listed for community borrowing!")
            return redirect('listings:detail', slug=item.slug)
    else:
        initial = {}
        for field in ['title', 'category', 'description', 'condition', 'daily_price', 'security_deposit', 'rules', 'pickup_instructions']:
            if field in request.GET:
                initial[field] = request.GET.get(field)
        form = ItemForm(initial=initial)

    return render(request, 'listings/create.html', {'form': form})


@login_required
def item_edit_view(request, slug):
    item = get_object_or_404(Item, slug=slug, owner=request.user)
    if request.method == 'POST':
        form = ItemForm(request.POST, request.FILES, instance=item)
        if form.is_valid():
            item = form.save()
            if 'primary_image' in request.FILES:
                # Set as primary or create
                ItemImage.objects.filter(item=item, is_primary=True).update(is_primary=False)
                ItemImage.objects.create(item=item, image=request.FILES['primary_image'], is_primary=True)
            _sync_session_item_snapshot(request, item)
            messages.success(request, "Your listing has been updated.")
            return redirect('listings:detail', slug=item.slug)
    else:
        form = ItemForm(instance=item)

    return render(request, 'listings/edit.html', {'form': form, 'item': item})


@login_required
def item_toggle_pause_view(request, slug):
    item = get_object_or_404(Item, slug=slug, owner=request.user)
    item.is_paused = not item.is_paused
    item.save(update_fields=['is_paused'])
    _sync_session_item_snapshot(request, item)
    status = "paused" if item.is_paused else "activated"
    messages.info(request, f"Listing '{item.title}' has been {status}.")
    return redirect('listings:my_listings')


@login_required
def item_delete_view(request, slug):
    item = get_object_or_404(Item, slug=slug, owner=request.user)
    if request.method == 'POST':
        title = item.title
        _sync_session_item_snapshot(request, item, remove=True)
        item.delete()
        messages.success(request, f"Listing '{title}' has been deleted.")
        return redirect('listings:my_listings')
    return render(request, 'listings/confirm_delete.html', {'item': item})


@login_required
def my_listings_view(request):
    items = request.user.items.all().order_by('-created_at')
    return render(request, 'listings/my_listings.html', {
        'active_tab': 'my_listings',
        'items': items,
    })


@login_required
def toggle_save_item_view(request, slug):
    item = get_object_or_404(Item, slug=slug)
    saved, created = SavedItem.objects.get_or_create(user=request.user, item=item)
    if not created:
        saved.delete()
        messages.info(request, f"Removed '{item.title}' from saved items.")
    else:
        messages.success(request, f"Saved '{item.title}' to your saved items.")
    referer = request.META.get('HTTP_REFERER')
    if referer:
        return redirect(referer)
    return redirect('listings:detail', slug=item.slug)


@login_required
def saved_items_view(request):
    saved = request.user.saved_items.select_related('item', 'item__owner', 'item__category')
    return render(request, 'listings/saved_items.html', {
        'active_tab': 'saved_items',
        'saved_items': saved,
    })
