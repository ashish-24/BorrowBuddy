import secrets
from datetime import timedelta
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.mail import send_mail
from django.conf import settings
from django.utils import timezone
from django.db.models import Q

from .forms import RegistrationForm, LoginForm, ProfileUpdateForm, OTPVerificationForm
from .models import User, EmailOTP
from borrowing.models import BorrowRequest
from listings.models import Item
from reviews.models import Review


def _send_otp_email(user):
    """Generates a secure 6-digit OTP, records it, and delivers via email."""
    # Invalidate older active OTPs for this email
    EmailOTP.objects.filter(email=user.email, is_used=False).update(is_used=True)

    # 6-digit cryptographically secure code
    otp_code = str(secrets.randbelow(900000) + 100000)
    EmailOTP.objects.create(email=user.email, otp=otp_code)

    subject = f"Your BorrowBuddy Verification Code: {otp_code}"
    body = (
        f"Hi {user.first_name or user.username},\n\n"
        f"Welcome to BorrowBuddy! Your 6-digit verification code is:\n\n"
        f"      {otp_code}\n\n"
        f"This code will expire in 10 minutes.\n"
        f"If you did not initiate this registration, please ignore this email.\n\n"
        f"— The BorrowBuddy Team\n"
        f"Don't Buy It. Borrow It."
    )
    from_email = getattr(settings, 'DEFAULT_FROM_EMAIL', 'no-reply@borrowbuddy.local')
    try:
        send_mail(subject, body, from_email, [user.email], fail_silently=False)
    except Exception as e:
        # Development fallback / logging
        print(f"[BorrowBuddy EMAIL] Verification OTP for {user.email}: {otp_code} (Error: {e})")
    return otp_code


def register_view(request):
    if request.user.is_authenticated:
        return redirect('accounts:dashboard')

    if request.method == 'POST':
        form = RegistrationForm(request.POST)
        if form.is_valid():
            # Save user with is_email_verified=False and is_active=False until OTP is verified
            user = form.save(commit=False)
            user.is_email_verified = False
            user.is_active = False
            user.save()

            # Generate & send OTP
            _send_otp_email(user)
            request.session['pending_user_id'] = user.id
            request.session['otp_resend_count'] = 0
            request.session['last_otp_sent'] = timezone.now().timestamp()

            messages.success(request, f"We've sent a 6-digit verification code to {user.email}. Please enter it below to activate your account.")
            return redirect('accounts:verify_otp')
        else:
            messages.error(request, "Please correct the errors below to create your account.")
    else:
        form = RegistrationForm()

    return render(request, 'accounts/register.html', {'form': form})


def verify_otp_view(request):
    """Verifies the 6-digit OTP code before activating and logging in the user."""
    if request.user.is_authenticated:
        return redirect('accounts:dashboard')

    pending_user_id = request.session.get('pending_user_id')
    if not pending_user_id:
        messages.warning(request, "No pending registration found. Please register or log in.")
        return redirect('accounts:register')

    user = get_object_or_404(User, id=pending_user_id)

    if request.method == 'POST':
        # Check if this was a resend request
        if 'resend_otp' in request.POST:
            now_ts = timezone.now().timestamp()
            last_sent = request.session.get('last_otp_sent', 0)
            resend_count = request.session.get('otp_resend_count', 0)

            if resend_count >= 5:
                messages.error(request, "Maximum resend attempts reached. Please contact support or restart registration.")
                return render(request, 'accounts/verify_otp.html', {'user': user, 'form': OTPVerificationForm()})

            if (now_ts - last_sent) < 45:
                wait_sec = int(45 - (now_ts - last_sent))
                messages.warning(request, f"Please wait {wait_sec} seconds before requesting another code.")
                return render(request, 'accounts/verify_otp.html', {'user': user, 'form': OTPVerificationForm()})

            _send_otp_email(user)
            request.session['last_otp_sent'] = now_ts
            request.session['otp_resend_count'] = resend_count + 1
            messages.success(request, f"A fresh verification code has been dispatched to {user.email}.")
            return redirect('accounts:verify_otp')

        form = OTPVerificationForm(request.POST)
        if form.is_valid():
            entered_otp = form.cleaned_data['otp'].strip()
            otp_record = EmailOTP.objects.filter(
                email=user.email,
                is_used=False
            ).order_by('-created_at').first()

            if not otp_record:
                messages.error(request, "No active verification code found. Please request a new one.")
                return render(request, 'accounts/verify_otp.html', {'user': user, 'form': form})

            if otp_record.is_expired:
                messages.error(request, "This verification code has expired (10-minute limit). Please request a new one.")
                return render(request, 'accounts/verify_otp.html', {'user': user, 'form': form})

            if otp_record.attempts >= 5:
                messages.error(request, "Too many incorrect attempts. This code is invalidated. Please request a fresh code.")
                otp_record.is_used = True
                otp_record.save(update_fields=['is_used'])
                return render(request, 'accounts/verify_otp.html', {'user': user, 'form': form})

            if otp_record.otp == entered_otp:
                # Success! Mark OTP used, activate user, verify email
                otp_record.is_used = True
                otp_record.save(update_fields=['is_used'])

                user.is_email_verified = True
                user.is_active = True
                user.save(update_fields=['is_email_verified', 'is_active'])
                user.recalculate_trust_score()

                # Clean session
                request.session.pop('pending_user_id', None)
                request.session.pop('otp_resend_count', None)
                request.session.pop('last_otp_sent', None)

                # Log the user in
                login(request, user, backend='django.contrib.auth.backends.ModelBackend')
                messages.success(request, f"✓ Email verified! Welcome to BorrowBuddy, {user.first_name or user.username}!")
                return redirect('accounts:dashboard')
            else:
                otp_record.attempts += 1
                otp_record.save(update_fields=['attempts'])
                remaining = 5 - otp_record.attempts
                messages.error(request, f"Incorrect verification code. {remaining} attempt(s) remaining.")
    else:
        form = OTPVerificationForm()

    return render(request, 'accounts/verify_otp.html', {'user': user, 'form': form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect('accounts:dashboard')

    redirect_to = request.GET.get('next', 'accounts:dashboard')

    if request.method == 'POST':
        form = LoginForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            # Enforce email verification check
            if not user.is_email_verified and not user.is_superuser:
                # Require OTP verification before completing login
                _send_otp_email(user)
                request.session['pending_user_id'] = user.id
                request.session['otp_resend_count'] = 0
                request.session['last_otp_sent'] = timezone.now().timestamp()
                messages.warning(request, f"Your email address ({user.email}) is not yet verified. We've sent a 6-digit code to complete verification.")
                return redirect('accounts:verify_otp')

            login(request, user)
            messages.success(request, f"Welcome back, {user.first_name or user.username}!")
            return redirect(redirect_to)
        else:
            # Check if user exists but is inactive due to unverified email
            username = request.POST.get('username', '').strip()
            try:
                candidate = User.objects.filter(Q(username=username) | Q(email=username)).first()
                if candidate and candidate.check_password(request.POST.get('password', '')):
                    if not candidate.is_email_verified:
                        _send_otp_email(candidate)
                        request.session['pending_user_id'] = candidate.id
                        request.session['otp_resend_count'] = 0
                        request.session['last_otp_sent'] = timezone.now().timestamp()
                        messages.warning(request, f"Your account requires email verification. We have sent a 6-digit code to {candidate.email}.")
                        return redirect('accounts:verify_otp')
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
