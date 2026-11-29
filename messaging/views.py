from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.views.decorators.http import require_POST, require_GET
from django.db.models import Q
from accounts.models import User
from listings.models import Item
from borrowing.models import BorrowRequest
from notifications.models import Notification
from .models import Conversation, Message


@login_required
def inbox_view(request):
    user = request.user
    conversations = list(Conversation.objects.filter(
        Q(user1=user) | Q(user2=user)
    ).select_related('user1', 'user2', 'item').prefetch_related('messages'))

    for conv in conversations:
        conv.other_party = conv.get_other_user(user)

    active_conv = conversations[0] if conversations else None
    if active_conv:
        return redirect('messaging:conversation', conversation_id=active_conv.id)

    return render(request, 'messaging/inbox.html', {
        'active_tab': 'messages',
        'conversations': conversations,
        'active_conv': None,
    })


@login_required
def conversation_view(request, conversation_id):
    user = request.user
    conversation = get_object_or_404(
        Conversation.objects.select_related('user1', 'user2', 'item', 'item__owner', 'item__category', 'borrow_request'),
        id=conversation_id
    )

    if user != conversation.user1 and user != conversation.user2:
        messages.error(request, "You cannot access this conversation.")
        return redirect('messaging:inbox')

    if request.method == 'POST':
        content = request.POST.get('content', '').strip()
        attachment = request.FILES.get('attachment')
        if content or attachment:
            msg = Message.objects.create(
                conversation=conversation,
                sender=user,
                content=content or "(Attachment)",
                attachment=attachment
            )
            conversation.save()  # update timestamp

            # Notify the recipient
            other_user = conversation.get_other_user(user)
            Notification.objects.create(
                recipient=other_user,
                sender=user,
                title=f"New Message from {user.display_name}",
                message=f"{content[:70]}",
                notification_type='message_new',
                link_url=f"/messages/{conversation.id}/"
            )
            return redirect('messaging:conversation', conversation_id=conversation.id)

    # Mark incoming messages as read
    conversation.messages.filter(is_read=False).exclude(sender=user).update(is_read=True)

    conversations = list(Conversation.objects.filter(
        Q(user1=user) | Q(user2=user)
    ).select_related('user1', 'user2', 'item').order_by('-updated_at'))

    for conv in conversations:
        conv.other_party = conv.get_other_user(user)

    other_user = conversation.get_other_user(user)
    is_seller = bool(conversation.item and conversation.item.owner == other_user)

    from django.core.cache import cache
    cache.set(f"user_online_{user.id}", True, timeout=75)
    other_online = bool(cache.get(f"user_online_{other_user.id}"))

    # Check for active borrow request between these two users for this item
    borrow_req = conversation.borrow_request
    if not borrow_req and conversation.item:
        borrow_req = BorrowRequest.objects.filter(
            item=conversation.item,
            borrower=(user if other_user == conversation.item.owner else other_user)
        ).order_by('-created_at').first()

    handover_qr = None
    return_qr = None
    if borrow_req:
        try:
            from core.utils import generate_qr_code_base64
            if borrow_req.handover_code:
                handover_qr = generate_qr_code_base64(borrow_req.handover_code)
            if borrow_req.return_code:
                return_qr = generate_qr_code_base64(borrow_req.return_code)
        except Exception:
            pass

    return render(request, 'messaging/conversation.html', {
        'active_tab': 'messages',
        'conversation': conversation,
        'conversations': conversations,
        'other_user': other_user,
        'other_online': other_online,
        'is_seller': is_seller,
        'item': conversation.item,
        'borrow_req': borrow_req,
        'handover_qr': handover_qr,
        'return_qr': return_qr,
        'chat_messages': conversation.messages.all(),
    })


@login_required
@require_POST
def send_message_api(request, conversation_id):
    """
    AJAX endpoint for instant real-time messaging without full page refresh.
    """
    conversation = get_object_or_404(Conversation, id=conversation_id)
    if request.user != conversation.user1 and request.user != conversation.user2:
        return JsonResponse({'error': 'Unauthorized'}, status=403)

    content = request.POST.get('content', '').strip()
    attachment = request.FILES.get('attachment')

    if not content and not attachment:
        return JsonResponse({'error': 'Message content or attachment required'}, status=400)

    msg = Message.objects.create(
        conversation=conversation,
        sender=request.user,
        content=content or "(Attachment)",
        attachment=attachment
    )
    conversation.save()

    from django.core.cache import cache
    cache.set(f"user_online_{request.user.id}", True, timeout=75)

    other_user = conversation.get_other_user(request.user)
    Notification.objects.create(
        recipient=other_user,
        sender=request.user,
        title=f"New Message from {request.user.display_name}",
        message=f"{content[:70]}",
        notification_type='message_new',
        link_url=f"/messages/{conversation.id}/"
    )

    return JsonResponse({
        'status': 'sent',
        'message': {
            'id': msg.id,
            'content': msg.content,
            'sender_id': msg.sender_id,
            'sender_name': msg.sender.display_name,
            'avatar_url': msg.sender.avatar_url,
            'is_outgoing': True,
            'attachment_url': msg.attachment.url if msg.attachment else None,
            'created_at': msg.created_at.strftime('%I:%M %p')
        }
    })


@login_required
@require_GET
def poll_messages_api(request, conversation_id):
    """
    Polls for new incoming messages since last seen message ID.
    """
    conversation = get_object_or_404(Conversation, id=conversation_id)
    if request.user != conversation.user1 and request.user != conversation.user2:
        return JsonResponse({'error': 'Unauthorized'}, status=403)

    since_id = request.GET.get('since_id')
    messages_query = conversation.messages.filter(is_read=False).exclude(sender=request.user)
    
    if since_id:
        try:
            messages_query = conversation.messages.filter(id__gt=int(since_id)).exclude(sender=request.user)
        except ValueError:
            pass

    new_messages = []
    for m in messages_query:
        m.is_read = True
        m.save(update_fields=['is_read'])
        new_messages.append({
            'id': m.id,
            'content': m.content,
            'sender_id': m.sender_id,
            'sender_name': m.sender.display_name,
            'avatar_url': m.sender.avatar_url,
            'is_outgoing': False,
            'attachment_url': m.attachment.url if m.attachment else None,
            'created_at': m.created_at.strftime('%I:%M %p')
        })

    from django.core.cache import cache
    cache.set(f"user_online_{request.user.id}", True, timeout=75)

    other_user = conversation.get_other_user(request.user)
    other_online = bool(cache.get(f"user_online_{other_user.id}"))

    return JsonResponse({
        'messages': new_messages,
        'other_online': other_online
    })


@login_required
def start_chat_view(request, username):
    target_user = get_object_or_404(User, username=username)
    if target_user == request.user:
        messages.info(request, "You cannot start a chat with yourself.")
        return redirect('accounts:dashboard')

    item_id = request.GET.get('item')
    request_id = request.GET.get('request')

    item = None
    borrow_req = None
    if item_id:
        item = Item.objects.filter(id=item_id).first()
    if request_id:
        borrow_req = BorrowRequest.objects.filter(id=request_id).first()
        if borrow_req and not item:
            item = borrow_req.item

    # Find existing conversation
    conv = Conversation.objects.filter(
        (Q(user1=request.user, user2=target_user) | Q(user1=target_user, user2=request.user))
    ).first()

    if not conv:
        conv = Conversation.objects.create(
            user1=request.user,
            user2=target_user,
            item=item,
            borrow_request=borrow_req
        )
    else:
        if item and not conv.item:
            conv.item = item
            conv.save(update_fields=['item'])
        if borrow_req and not conv.borrow_request:
            conv.borrow_request = borrow_req
            conv.save(update_fields=['borrow_request'])

    # Support JSON return for interactive slide-over drawer
    if request.headers.get('x-requested-with') == 'XMLHttpRequest' or request.GET.get('format') == 'json':
        return JsonResponse({
            'conversation_id': conv.id,
            'other_user': {
                'name': target_user.display_name,
                'username': target_user.username,
                'avatar': target_user.avatar_url,
                'trust_score': target_user.trust_score,
                'trust_level': target_user.trust_level
            },
            'item': {
                'title': item.title if item else None,
                'price': item.display_price if item else None,
                'image': item.primary_image_url if item else None
            }
        })

    return redirect('messaging:conversation', conversation_id=conv.id)
