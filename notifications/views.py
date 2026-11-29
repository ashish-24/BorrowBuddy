from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .models import Notification


@login_required
def notification_list_view(request):
    user_notifications = request.user.notifications.all()
    
    if request.method == 'POST' and 'mark_all_read' in request.POST:
        user_notifications.filter(is_read=False).update(is_read=True)
        messages.success(request, "All notifications marked as read.")
        return redirect('notifications:list')

    return render(request, 'notifications/list.html', {
        'notifications': user_notifications,
        'unread_count': user_notifications.filter(is_read=False).count(),
    })


@login_required
def mark_read_and_redirect_view(request, notification_id):
    notif = get_object_or_404(Notification, id=notification_id, recipient=request.user)
    notif.is_read = True
    notif.save(update_fields=['is_read'])
    if notif.link_url:
        return redirect(notif.link_url)
    return redirect('notifications:list')
