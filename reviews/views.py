from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from borrowing.models import BorrowRequest
from notifications.models import Notification
from .models import Review


@login_required
def leave_review_view(request, request_id):
    borrow_req = get_object_or_404(BorrowRequest, id=request_id)

    if request.user != borrow_req.borrower and request.user != borrow_req.item.owner:
        messages.error(request, "You were not a party to this borrowing transaction.")
        return redirect('accounts:dashboard')

    if borrow_req.status != 'returned':
        messages.error(request, "Reviews can only be submitted after the item has been returned safely.")
        return redirect('borrowing:request_detail', request_id=borrow_req.id)

    # Check if this user already reviewed
    existing_review = Review.objects.filter(borrow_request=borrow_req, reviewer=request.user).first()
    if existing_review:
        messages.info(request, "You have already submitted a review for this transaction.")
        return redirect('borrowing:request_detail', request_id=borrow_req.id)

    # Determine role and reviewee
    if request.user == borrow_req.borrower:
        reviewee = borrow_req.item.owner
        role = 'borrower_to_owner'
    else:
        reviewee = borrow_req.borrower
        role = 'owner_to_borrower'

    if request.method == 'POST':
        try:
            rating = int(request.POST.get('rating', 5))
            rating = max(1, min(5, rating))
        except (ValueError, TypeError):
            rating = 5

        comment = request.POST.get('comment', '').strip()
        if not comment:
            messages.error(request, "Please enter written feedback for your peer review.")
            return render(request, 'reviews/leave_review.html', {'req': borrow_req, 'reviewee': reviewee})

        review = Review.objects.create(
            borrow_request=borrow_req,
            reviewer=request.user,
            reviewee=reviewee,
            item=borrow_req.item,
            rating=rating,
            comment=comment,
            role=role
        )

        Notification.objects.create(
            recipient=reviewee,
            sender=request.user,
            title="New Peer Review Received",
            message=f"{request.user.display_name} gave you a {rating}★ review for '{borrow_req.item.title}'.",
            notification_type='review_new',
            link_url=f"/accounts/profile/{reviewee.username}/"
        )

        messages.success(request, f"Thank you! Your {rating}★ review for {reviewee.display_name} has been published.")
        return redirect('listings:detail', slug=borrow_req.item.slug)

    return render(request, 'reviews/leave_review.html', {
        'req': borrow_req,
        'reviewee': reviewee,
    })
