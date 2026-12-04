from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from django.db import transaction
from django.db.models import Q
from datetime import datetime, date
from listings.models import Item
from notifications.models import Notification
from .models import BorrowRequest, HandoverVerification, BorrowPassport
from core.utils import generate_qr_code_base64


@login_required
def create_request_view(request, slug):
    item = get_object_or_404(Item, slug=slug)

    if request.user == item.owner:
        messages.error(request, "You cannot borrow your own item.")
        return redirect('listings:detail', slug=item.slug)

    if not item.is_available or item.is_paused:
        messages.error(request, "This item is currently unavailable for borrowing.")
        return redirect('listings:detail', slug=item.slug)

    if request.method == 'POST':
        start_date_str = request.POST.get('start_date')
        end_date_str = request.POST.get('end_date')
        collection_preference = request.POST.get('collection_preference', 'pickup')
        message_text = request.POST.get('message', '').strip()

        try:
            start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
            end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()
        except (ValueError, TypeError):
            messages.error(request, "Please select valid start and end dates.")
            return redirect('listings:detail', slug=item.slug)

        if start_date < date.today():
            messages.error(request, "Start date cannot be in the past.")
            return redirect('listings:detail', slug=item.slug)

        if end_date < start_date:
            messages.error(request, "Return date must be on or after the start date.")
            return redirect('listings:detail', slug=item.slug)

        duration = max((end_date - start_date).days, 1)
        if duration < item.min_duration_days:
            messages.error(request, f"Minimum borrowing duration for this item is {item.min_duration_days} day(s).")
            return redirect('listings:detail', slug=item.slug)
        if duration > item.max_duration_days:
            messages.error(request, f"Maximum borrowing duration for this item is {item.max_duration_days} days.")
            return redirect('listings:detail', slug=item.slug)

        # Transactional double-booking prevention check
        with transaction.atomic():
            overlap = BorrowRequest.objects.filter(
                item=item,
                status__in=['accepted', 'ready_for_pickup', 'borrowed'],
                start_date__lte=end_date,
                end_date__gte=start_date
            ).exists()

            if overlap:
                messages.error(request, "Sorry, this item is already booked for those dates. Please choose different dates.")
                return redirect('listings:detail', slug=item.slug)

            borrow_req = BorrowRequest.objects.create(
                item=item,
                borrower=request.user,
                start_date=start_date,
                end_date=end_date,
                collection_preference=collection_preference,
                message=message_text,
                status='pending'
            )

            # Notification to owner
            Notification.objects.create(
                recipient=item.owner,
                sender=request.user,
                title="New Borrow Request Received",
                message=f"{request.user.display_name} requested to borrow '{item.title}' from {start_date} to {end_date}.",
                notification_type='request_new',
                link_url=f"/borrowing/request/{borrow_req.id}/"
            )

            messages.success(request, f"Your request to borrow '{item.title}' has been sent to {item.owner.display_name}!")
            return redirect('borrowing:request_detail', request_id=borrow_req.id)

    return redirect('listings:detail', slug=item.slug)


@login_required
def request_detail_view(request, request_id):
    borrow_req = get_object_or_404(
        BorrowRequest.objects.select_related('item', 'item__owner', 'borrower'),
        id=request_id
    )

    # Permission check: only borrower or owner
    if request.user != borrow_req.borrower and request.user != borrow_req.item.owner:
        messages.error(request, "You do not have permission to view this request.")
        return redirect('accounts:dashboard')

    is_owner = (request.user == borrow_req.item.owner)
    is_borrower = (request.user == borrow_req.borrower)

    # Generate QR codes for handover and return
    handover_qr = generate_qr_code_base64(borrow_req.handover_code)
    return_qr = generate_qr_code_base64(borrow_req.return_code)

    from reviews.models import Review
    has_reviewed = Review.objects.filter(borrow_request=borrow_req, reviewer=request.user).exists()

    context = {
        'req': borrow_req,
        'is_owner': is_owner,
        'is_borrower': is_borrower,
        'handover_qr': handover_qr,
        'return_qr': return_qr,
        'has_reviewed': has_reviewed,
    }
    return render(request, 'borrowing/request_detail.html', context)


@login_required
def request_action_view(request, request_id, action):
    borrow_req = get_object_or_404(BorrowRequest, id=request_id)
    is_owner = (request.user == borrow_req.item.owner)
    is_borrower = (request.user == borrow_req.borrower)

    if action == 'accept' and is_owner:
        # Check overlaps once more
        with transaction.atomic():
            overlap = BorrowRequest.objects.filter(
                item=borrow_req.item,
                status__in=['accepted', 'ready_for_pickup', 'borrowed'],
                start_date__lte=borrow_req.end_date,
                end_date__gte=borrow_req.start_date
            ).exclude(pk=borrow_req.pk).exists()

            if overlap:
                messages.error(request, "Cannot accept: This item has a conflicting confirmed booking.")
                return redirect('borrowing:request_detail', request_id=borrow_req.id)

            borrow_req.status = 'accepted'
            borrow_req.save()

            Notification.objects.create(
                recipient=borrow_req.borrower,
                sender=request.user,
                title="Borrow Request Accepted!",
                message=f"Great news! {borrow_req.item.owner.display_name} accepted your request for '{borrow_req.item.title}'.",
                notification_type='request_accepted',
                link_url=f"/borrowing/request/{borrow_req.id}/"
            )
            messages.success(request, f"Request accepted! Next step: Handover via QR scan on {borrow_req.start_date}.")

    elif action == 'reject' and is_owner:
        borrow_req.status = 'rejected'
        borrow_req.save()
        Notification.objects.create(
            recipient=borrow_req.borrower,
            sender=request.user,
            title="Borrow Request Declined",
            message=f"{borrow_req.item.owner.display_name} was unable to accept your request for '{borrow_req.item.title}'.",
            notification_type='request_rejected',
            link_url=f"/borrowing/request/{borrow_req.id}/"
        )
        messages.info(request, "Request declined.")

    elif action == 'cancel' and is_borrower:
        if borrow_req.status in ['pending', 'accepted']:
            borrow_req.status = 'cancelled'
            borrow_req.save()
            messages.info(request, "Borrowing request cancelled.")
        else:
            messages.error(request, "Active or completed borrowings cannot be cancelled directly.")

    next_url = request.GET.get('next') or request.META.get('HTTP_REFERER')
    if next_url and ('/messages/' in next_url or '/borrowing/' in next_url):
        return redirect(next_url)
    return redirect('borrowing:request_detail', request_id=borrow_req.id)


@login_required
def confirm_handover_view(request, request_id):
    borrow_req = get_object_or_404(BorrowRequest, id=request_id)
    if request.user != borrow_req.item.owner and request.user != borrow_req.borrower:
        messages.error(request, "Access denied.")
        return redirect('accounts:dashboard')

    if borrow_req.status in ['accepted', 'ready_for_pickup']:
        borrow_req.status = 'borrowed'
        borrow_req.handover_confirmed_at = timezone.now()
        borrow_req.save()

        # Update item status
        borrow_req.item.is_available = False
        borrow_req.item.save(update_fields=['is_available'])

        # Create or update verification
        HandoverVerification.objects.update_or_create(
            borrow_request=borrow_req,
            defaults={
                'pickup_verified_by_owner': True,
                'pickup_verified_by_borrower': True,
                'pickup_notes': "Item handed over and verified via QR check."
            }
        )

        # Log in Borrow Passport
        BorrowPassport.objects.create(
            item=borrow_req.item,
            borrow_request=borrow_req,
            event_type='handover',
            title=f"Handover Verified to {borrow_req.borrower.display_name}",
            description=f"Item inspected and received in good condition for borrowing until {borrow_req.end_date}.",
            condition_at_event=borrow_req.item.condition
        )

        messages.success(request, f"Handover confirmed! '{borrow_req.item.title}' is now marked active.")
    
    return redirect('borrowing:request_detail', request_id=borrow_req.id)


@login_required
def confirm_return_view(request, request_id):
    borrow_req = get_object_or_404(BorrowRequest, id=request_id)
    if request.user != borrow_req.item.owner and request.user != borrow_req.borrower:
        messages.error(request, "Access denied.")
        return redirect('accounts:dashboard')

    if borrow_req.status in ['borrowed', 'return_requested']:
        borrow_req.status = 'returned'
        borrow_req.return_confirmed_at = timezone.now()
        borrow_req.save()

        # Make item available again
        borrow_req.item.is_available = True
        borrow_req.item.save(update_fields=['is_available'])

        # Update verification
        verif, _ = HandoverVerification.objects.get_or_create(borrow_request=borrow_req)
        verif.return_verified_by_owner = True
        verif.return_verified_by_borrower = True
        verif.save()

        # Log in Borrow Passport
        BorrowPassport.objects.create(
            item=borrow_req.item,
            borrow_request=borrow_req,
            event_type='return',
            title=f"Returned Safely by {borrow_req.borrower.display_name}",
            description="Item successfully inspected, verified, and returned into owner possession.",
            condition_at_event=borrow_req.item.condition
        )

        # Recalculate trust scores for both participants
        borrow_req.borrower.recalculate_trust_score()
        borrow_req.item.owner.recalculate_trust_score()

        messages.success(request, f"Return confirmed! Both parties can now leave a community review.")
        return redirect('reviews:leave_review', request_id=borrow_req.id)

    return redirect('borrowing:request_detail', request_id=borrow_req.id)


@login_required
def my_borrowings_view(request):
    borrowings = request.user.borrow_requests_made.select_related('item', 'item__owner').order_by('-created_at')
    return render(request, 'borrowing/my_borrowings.html', {
        'active_tab': 'my_borrowings',
        'borrowings': borrowings,
    })


@login_required
def requests_received_view(request):
    requests_list = BorrowRequest.objects.filter(item__owner=request.user).select_related('item', 'borrower').order_by('-created_at')
    return render(request, 'borrowing/requests_received.html', {
        'active_tab': 'requests_received',
        'requests_list': requests_list,
    })


@login_required
def calendar_view(request):
    user_requests = BorrowRequest.objects.filter(
        Q(borrower=request.user) | Q(item__owner=request.user),
        status__in=['accepted', 'ready_for_pickup', 'borrowed']
    ).select_related('item', 'borrower', 'item__owner').order_by('start_date')

    return render(request, 'borrowing/calendar.html', {
        'active_tab': 'calendar',
        'events': user_requests,
    })


@login_required
def passport_list_view(request):
    user_items = request.user.items.all().prefetch_related('passport_entries')
    return render(request, 'borrowing/passport_list.html', {
        'active_tab': 'passport',
        'items': user_items,
    })
