from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q

from .forms import RegistrationForm, LoginForm, ProfileUpdateForm
from .models import User
from borrowing.models import BorrowRequest
from listings.models import Item
from reviews.models import Review


def register_view(request):
    if request.user.is_authenticated:
        return redirect('accounts:dashboard')

    if request.method == 'POST':
        form = RegistrationForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.is_email_verified = True
            user.is_active = True
            user.save()
            user.recalculate_trust_score()

            login(request, user, backend='django.contrib.auth.backends.ModelBackend')
            messages.success(request, f"Welcome to BorrowBuddy, {user.first_name or user.username}!")
            return redirect('accounts:dashboard')
        else:
            messages.error(request, "Please correct the errors below to create your account.")
    else:
        form = RegistrationForm()

    return render(request, 'accounts/register.html', {'form': form})


def verify_otp_view(request):
    """Email OTP verification is disabled; redirect to dashboard or login."""
    if request.user.is_authenticated:
        return redirect('accounts:dashboard')
    return redirect('accounts:login')


def login_view(request):
    if request.user.is_authenticated:
        return redirect('accounts:dashboard')

    redirect_to = request.GET.get('next', 'accounts:dashboard')

    if request.method == 'POST':
        form = LoginForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            messages.success(request, f"Welcome back, {user.first_name or user.username}!")
            return redirect(redirect_to)
        else:
            # Activate any legacy account that was created while email verification was enabled
            username = request.POST.get('username', '').strip()
            try:
                candidate = User.objects.filter(Q(username=username) | Q(email=username)).first()
                if candidate and candidate.check_password(request.POST.get('password', '')) and not candidate.is_email_verified:
                    candidate.is_email_verified = True
                    candidate.is_active = True
                    candidate.save(update_fields=['is_email_verified', 'is_active'])
                    login(request, candidate, backend='django.contrib.auth.backends.ModelBackend')
                    messages.success(request, f"Welcome back, {candidate.first_name or candidate.username}!")
                    return redirect(redirect_to)
            except Exception:
                pass

            messages.error(request, "Invalid username or password. Please try again.")
    else:
        form = LoginForm()

    return render(request, 'accounts/login.html', {'form': form, 'next': redirect_to})


def logout_view(request):
    logout(request)
    messages.info(request, "You have been logged out safely.")
    return redirect('core:home')


@login_required
def dashboard_view(request):
    user = request.user

    # Active borrowings
    active_borrowings = user.borrow_requests_made.filter(
        status__in=['accepted', 'ready_for_pickup', 'borrowed', 'return_requested']
    ).select_related('item', 'item__owner')

    # Pending requests received by this user for their items
    pending_received = BorrowRequest.objects.filter(
        item__owner=user, status='pending'
    ).select_related('item', 'borrower')

    # Listed items count
    items_count = user.items.filter(is_paused=False).count()

    # Upcoming returns
    upcoming_returns = user.borrow_requests_made.filter(
        status__in=['borrowed', 'ready_for_pickup']
    ).order_by('end_date')[:3]

    # Completed transactions for impact metrics
    completed_borrows = user.borrow_requests_made.filter(status='returned').count()
    money_saved = completed_borrows * 1200
    co2_saved = round(completed_borrows * 3.5, 1)

    context = {
        'active_tab': 'overview',
        'active_borrowings': active_borrowings,
        'active_borrowings_count': active_borrowings.count(),
        'pending_requests_count': pending_received.count(),
        'items_listed_count': items_count,
        'money_saved': money_saved,
        'co2_saved': co2_saved,
        'upcoming_returns': upcoming_returns,
        'recent_requests': pending_received[:5],
    }
    return render(request, 'accounts/dashboard.html', context)


@login_required
def profile_view(request):
    if request.method == 'POST':
        form = ProfileUpdateForm(request.POST, request.FILES, instance=request.user)
        if form.is_valid():
            form.save()
            request.user.recalculate_trust_score()
            messages.success(request, "Your profile has been updated successfully.")
            return redirect('accounts:profile')
    else:
        form = ProfileUpdateForm(instance=request.user)

    reviews_received = Review.objects.filter(reviewee=request.user).select_related('reviewer', 'item')

    return render(request, 'accounts/profile.html', {
        'active_tab': 'profile',
        'form': form,
        'reviews_received': reviews_received,
    })


def public_profile_view(request, username):
    profile_user = get_object_or_404(User, username=username)
    items = profile_user.items.filter(is_available=True, is_paused=False)
    reviews = Review.objects.filter(reviewee=profile_user).select_related('reviewer', 'item')

    return render(request, 'accounts/public_profile.html', {
        'profile_user': profile_user,
        'items': items,
        'reviews': reviews,
    })


@login_required
def settings_view(request):
    if request.method == 'POST' and 'delete_account' in request.POST:
        user = request.user
        logout(request)
        user.delete()
        messages.info(request, "Your account has been deleted permanently.")
        return redirect('core:home')

    return render(request, 'accounts/settings.html', {'active_tab': 'settings'})
