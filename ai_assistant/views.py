"""
BorrowBuddy AI Assistant views — all endpoints fully connected to real Gemini API.
"""
from django.shortcuts import render, redirect
from django.http import JsonResponse
from django.views.decorators.http import require_POST, require_GET
from django.contrib.auth.decorators import login_required
from django.views.decorators.csrf import csrf_exempt
import json

from .services import (
    process_smart_assistant_query,
    scan_and_identify_item,
    generate_ai_listing_details,
    generate_listing_conversational,
    validate_gemini_key,
    calculate_savings,
    GeminiAPIError,
    _get_api_key,
)
from .models import AiSearchQuery, ChatMessage
from listings.models import Category, Item
from accounts.models import User


# ---------------------------------------------------------------------------
# AI Hub main page
# ---------------------------------------------------------------------------

def ai_hub_view(request):
    categories = Category.objects.all()
    user = request.user if request.user.is_authenticated else None
    has_key = user and user.has_gemini_key
    recent_items = Item.objects.filter(is_available=True, is_paused=False)[:6]

    # Load chat history for authenticated users
    chat_history = []
    if user:
        msgs = ChatMessage.objects.filter(user=user).order_by('created_at')[:60]
        chat_history = [
            {'role': m.role, 'content': m.content, 'content_html': m.content_html}
            for m in msgs
        ]

    return render(request, 'ai_assistant/hub.html', {
        'categories': categories,
        'has_custom_key': has_key,
        'recent_items': recent_items,
        'chat_history_json': json.dumps(chat_history),
    })


# ---------------------------------------------------------------------------
# API Key Management
# ---------------------------------------------------------------------------

@login_required
def api_key_save_view(request):
    """Save/update/remove user's Gemini API key."""
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=405)

    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        data = request.POST

    action = data.get('action', 'save')
    key = data.get('gemini_key', '').strip()

    user = request.user

    if action == 'remove':
        user.gemini_api_key = ''
        user.save(update_fields=['_gemini_api_key_enc'])
        return JsonResponse({'status': 'removed', 'message': 'API key removed successfully.'})

    if action == 'validate':
        key_to_test = user.gemini_api_key if (key == 'saved_key' or not key) else key
        result = validate_gemini_key(key_to_test)
        return JsonResponse(result)

    if action == 'save':
        if not key:
            return JsonResponse({'status': 'error', 'message': 'Please enter an API key.'})
        # Validate before saving
        val = validate_gemini_key(key)
        if not val['valid']:
            return JsonResponse({'status': 'invalid', 'message': val['message']})
        user.gemini_api_key = key
        user.save(update_fields=['_gemini_api_key_enc'])
        return JsonResponse({'status': 'saved', 'message': 'Gemini API key saved and verified! ✓',
                             'masked': user.gemini_key_masked})

    return JsonResponse({'error': 'Unknown action'}, status=400)


@login_required
def api_key_status_view(request):
    """Return current API key status for the user."""
    user = request.user
    return JsonResponse({
        'has_key': user.has_gemini_key,
        'masked': user.gemini_key_masked if user.has_gemini_key else '',
        'status': 'connected' if user.has_gemini_key else 'none',
    })


# ---------------------------------------------------------------------------
# Conversational Agent (AI Hub tab 1)
# ---------------------------------------------------------------------------

def chat_assistant_api(request):
    """Main chat API — used by AI Hub and floating widget."""
    if request.method != 'POST':
        return JsonResponse({'error': 'POST method required'}, status=405)

    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        data = request.POST

    query = data.get('query', '').strip()
    if not query:
        return JsonResponse({'reply': 'Please enter a question or search query.'})

    user = request.user if request.user.is_authenticated else None

    # Load recent chat history for context
    chat_history = []
    if user:
        recent = ChatMessage.objects.filter(user=user).order_by('-created_at')[:8]
        chat_history = [{'role': m.role, 'content': m.content} for m in reversed(recent)]

    result = process_smart_assistant_query(query, user=user, chat_history=chat_history)

    # Persist messages for logged-in users
    if user:
        ChatMessage.objects.create(user=user, role='user', content=query)
        ChatMessage.objects.create(
            user=user, role='assistant',
            content=result.get('reply', ''),
            content_html=result.get('reply_html', '')
        )

    # Log query
    try:
        AiSearchQuery.objects.create(
            user=user, query_text=query, response_text=result.get('reply', '')
        )
    except Exception:
        pass

    return JsonResponse(result)


@login_required
def chat_history_api(request):
    """Return full chat history for the authenticated user."""
    msgs = ChatMessage.objects.filter(user=request.user).order_by('created_at')
    return JsonResponse({
        'messages': [
            {
                'role': m.role,
                'content': m.content,
                'content_html': m.content_html,
                'timestamp': m.created_at.strftime('%I:%M %p'),
            }
            for m in msgs
        ]
    })


@login_required
@require_POST
def chat_reset_api(request):
    """Delete all chat messages for the authenticated user (after confirmation)."""
    deleted, _ = ChatMessage.objects.filter(user=request.user).delete()
    return JsonResponse({'status': 'cleared', 'deleted': deleted,
                         'message': 'Chat history deleted successfully.'})


# ---------------------------------------------------------------------------
# AI Scan & Find (tab 2)
# ---------------------------------------------------------------------------

def scan_and_find_view(request):
    """Standalone page for AI Scan & Find."""
    results = None
    if request.method == 'POST' and request.FILES.get('scan_image'):
        image = request.FILES['scan_image']
        user = request.user if request.user.is_authenticated else None
        results = scan_and_identify_item(image, user=user)

        if request.user.is_authenticated:
            try:
                # Rewind after reading
                image.seek(0)
                AiSearchQuery.objects.create(
                    user=request.user,
                    image_search=image,
                    detected_category=results.get('detected_category', ''),
                    extracted_keywords=results.get('detected_item', '')
                )
            except Exception:
                pass

    return render(request, 'ai_assistant/scan_and_find.html', {'results': results})


def scan_api_view(request):
    """AJAX endpoint for AI Scan & Find from the Hub tab."""
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=405)
    if not request.FILES.get('scan_image'):
        return JsonResponse({'error': 'No image uploaded.'}, status=400)

    image = request.FILES['scan_image']
    user = request.user if request.user.is_authenticated else None
    results = scan_and_identify_item(image, user=user)

    # Serialize matches for JSON
    matches = []
    for item in results.get('matches', []):
        matches.append({
            'id': item.id,
            'title': item.title,
            'slug': item.slug,
            'display_price': item.display_price,
            'location_name': item.location_name,
            'distance_km': item.distance_km,
            'primary_image_url': item.primary_image_url,
            'average_rating': item.average_rating,
            'detail_url': f'/listings/item/{item.slug}/',
        })

    return JsonResponse({
        'detected_item': results.get('detected_item', ''),
        'detected_category': results.get('detected_category', ''),
        'description': results.get('description', ''),
        'confidence': results.get('confidence', 'low'),
        'ai_powered': results.get('ai_powered', False),
        'matches': matches,
        'match_count': len(matches),
        'error': results.get('error', ''),
    })


# ---------------------------------------------------------------------------
# AI Listing Writer (tab 3)
# ---------------------------------------------------------------------------

def listing_writer_api(request):
    """Conversational listing writer API endpoint."""
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=405)

    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        data = request.POST

    title = data.get('title', '').strip()
    category_id = data.get('category_id', '')
    condition = data.get('condition', 'good')
    custom_instructions = data.get('custom_instructions', '').strip()
    conversation_history = data.get('conversation_history', [])
    user_message = data.get('user_message', 'generate').strip()

    if not title:
        return JsonResponse({'error': 'Please provide an item title.'}, status=400)

    category_name = "General"
    if category_id:
        cat = Category.objects.filter(id=category_id).first()
        if cat:
            category_name = cat.name

    user = request.user if request.user.is_authenticated else None
    result = generate_listing_conversational(
        title=title,
        category_name=category_name,
        condition=condition,
        custom_instructions=custom_instructions,
        conversation_history=conversation_history,
        user_message=user_message,
        user=user,
    )
    return JsonResponse(result)


def generate_listing_api(request):
    """Legacy single-shot generate endpoint (used from listing create/edit pages)."""
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=405)
    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        data = request.POST

    title = data.get('title', '').strip()
    category_id = data.get('category_id')
    condition = data.get('condition', 'good')

    if not title:
        return JsonResponse({'error': 'Please provide an item title first.'}, status=400)

    user = request.user if request.user.is_authenticated else None
    result = generate_ai_listing_details(title, category_id, condition, user=user)
    return JsonResponse(result)


# ---------------------------------------------------------------------------
# Price & Savings Calculator (tab 4)
# ---------------------------------------------------------------------------

def price_calculator_api(request):
    """Calculate savings of borrowing vs buying."""
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=405)

    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        data = request.POST

    item_title = data.get('item_title', '').strip()
    try:
        days = max(1, int(data.get('days', 1)))
        daily_rate = float(data.get('daily_rate', 0))
        retail_price = float(data.get('retail_price', 0)) or None
    except (ValueError, TypeError):
        return JsonResponse({'error': 'Invalid numeric values.'}, status=400)

    if not item_title:
        return JsonResponse({'error': 'Please enter an item name.'}, status=400)

    user = request.user if request.user.is_authenticated else None
    result = calculate_savings(item_title, days, daily_rate, retail_price, user=user)
    return JsonResponse({'success': True, **result})


# ---------------------------------------------------------------------------
# AI Settings (legacy session-based, kept for backward compat)
# ---------------------------------------------------------------------------

def ai_settings_api(request):
    """Legacy: save API key to session. Redirects to proper key management for auth users."""
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=405)
    try:
        data = json.loads(request.body)
        key = data.get('gemini_key', '').strip()
    except json.JSONDecodeError:
        key = request.POST.get('gemini_key', '').strip()

    if request.user.is_authenticated:
        # Redirect to proper endpoint
        if key:
            request.user.gemini_api_key = key
            request.user.save(update_fields=['_gemini_api_key_enc'])
            return JsonResponse({'status': 'saved', 'message': 'API key saved to your account!'})
        else:
            request.user.gemini_api_key = ''
            request.user.save(update_fields=['_gemini_api_key_enc'])
            return JsonResponse({'status': 'cleared', 'message': 'API key removed.'})
    else:
        # Unauthenticated: session-based
        if key:
            request.session['user_gemini_key'] = key
            return JsonResponse({'status': 'saved', 'message': 'Free Gemini API Key connected for this session!'})
        else:
            request.session.pop('user_gemini_key', None)
            return JsonResponse({'status': 'cleared', 'message': 'Switched to Built-in Smart Engine.'})
