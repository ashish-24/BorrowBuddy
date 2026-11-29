"""
BorrowBuddy AI Services — Gemini-powered features.
All calls use the user's own saved Gemini API key (never a shared/hardcoded key).
"""
import os
import json
import re
import base64
import urllib.request
import urllib.error
from django.conf import settings
from django.db.models import Q
from listings.models import Item, Category

GEMINI_TEXT_URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={key}"
GEMINI_VISION_URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={key}"


# ---------------------------------------------------------------------------
# Core API helpers
# ---------------------------------------------------------------------------

def _get_api_key(user=None):
    """Return the best available API key: user's saved key > env var."""
    if user and hasattr(user, 'gemini_api_key') and user.gemini_api_key:
        return user.gemini_api_key
    return getattr(settings, 'GEMINI_API_KEY', '') or os.environ.get('GEMINI_API_KEY', '')


def call_gemini_text(api_key: str, system_prompt: str, user_prompt: str,
                     temperature: float = 0.7, max_tokens: int = 800) -> str:
    if not api_key:
        return ""
    url = GEMINI_TEXT_URL.format(key=api_key)
    payload = {
        "contents": [{"parts": [{"text": f"{system_prompt}\n\n{user_prompt}"}]}],
        "generationConfig": {"temperature": temperature, "maxOutputTokens": max_tokens}
    }
    try:
        req = urllib.request.Request(
            url, data=json.dumps(payload).encode(), headers={'Content-Type': 'application/json'}
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read())
            candidates = data.get('candidates', [])
            if candidates:
                parts = candidates[0].get('content', {}).get('parts', [])
                if parts:
                    return parts[0].get('text', '')
    except urllib.error.HTTPError as e:
        body = e.read().decode('utf-8', errors='replace')
        raise GeminiAPIError(e.code, body)
    except Exception as e:
        raise GeminiAPIError(0, str(e))
    return ""


def call_gemini_vision(api_key: str, system_prompt: str, image_bytes: bytes,
                       mime_type: str = "image/jpeg") -> str:
    if not api_key:
        return ""
    url = GEMINI_VISION_URL.format(key=api_key)
    image_b64 = base64.b64encode(image_bytes).decode()
    payload = {
        "contents": [{
            "parts": [
                {"text": system_prompt},
                {"inline_data": {"mime_type": mime_type, "data": image_b64}}
            ]
        }],
        "generationConfig": {"temperature": 0.3, "maxOutputTokens": 400}
    }
    try:
        req = urllib.request.Request(
            url, data=json.dumps(payload).encode(), headers={'Content-Type': 'application/json'}
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read())
            candidates = data.get('candidates', [])
            if candidates:
                parts = candidates[0].get('content', {}).get('parts', [])
                if parts:
                    return parts[0].get('text', '')
    except urllib.error.HTTPError as e:
        body = e.read().decode('utf-8', errors='replace')
        raise GeminiAPIError(e.code, body)
    except Exception as e:
        raise GeminiAPIError(0, str(e))
    return ""


class GeminiAPIError(Exception):
    def __init__(self, status_code: int, body: str):
        self.status_code = status_code
        self.body = body
        super().__init__(f"Gemini API error {status_code}: {body[:200]}")

    def user_message(self):
        code = self.status_code
        body = self.body.lower()
        if code == 400:
            return "Invalid request to Gemini API. Please check your API key format."
        if code == 403 or 'api_key_invalid' in body or 'invalid' in body:
            return "Your Gemini API key is invalid or not authorized. Please check and re-save it in Settings."
        if code == 429 or 'quota' in body or 'rate' in body:
            return "Gemini API rate limit or quota exceeded. Please wait a moment and try again."
        if code == 503 or 'overloaded' in body:
            return "Gemini is temporarily overloaded. Please try again in a few seconds."
        return f"Gemini API error ({code}). Please check your API key and try again."


def validate_gemini_key(api_key: str) -> dict:
    """Test a Gemini API key with a minimal call. Returns {valid, status, message}."""
    if not api_key or not api_key.strip():
        return {'valid': False, 'status': 'empty', 'message': 'No API key provided.'}
    try:
        result = call_gemini_text(api_key.strip(), "You are a test assistant.", "Reply with: OK", temperature=0, max_tokens=5)
        if result:
            return {'valid': True, 'status': 'connected', 'message': 'Connected: Gemini API key is valid!'}
        return {'valid': False, 'status': 'error', 'message': 'No response from Gemini. Key may be invalid.'}
    except GeminiAPIError as e:
        return {'valid': False, 'status': 'invalid', 'message': e.user_message()}
    except Exception as e:
        return {'valid': False, 'status': 'error', 'message': f'Connection error: {str(e)[:100]}'}


# ---------------------------------------------------------------------------
# Marketplace context helper
# ---------------------------------------------------------------------------

def get_marketplace_context(limit=20) -> str:
    available_items = Item.objects.filter(
        is_available=True, is_paused=False
    ).select_related('category')[:limit]
    lines = []
    for it in available_items:
        lines.append(
            f"- '{it.title}' | Category: {it.category.name} | Price: {it.display_price} "
            f"| Location: {it.location_name} | Available: Yes"
        )
    categories = [c.name for c in Category.objects.all()]
    return (
        f"BorrowBuddy live inventory ({len(lines)} items):\n" +
        "\n".join(lines) +
        f"\n\nAll categories: {', '.join(categories)}."
        "\nBorrowBuddy features: QR handovers, TrustScore (0-100), zero platform fees, "
        "peer-to-peer borrowing, secure deposits."
    )


# ---------------------------------------------------------------------------
# Conversational Agent (AI Hub tab 1 + floating widget)
# ---------------------------------------------------------------------------

BORROWBUDDY_SYSTEM_PROMPT = """You are BorrowBuddy Smart Assistant, a helpful AI for the BorrowBuddy peer-to-peer borrowing platform.

Your ONLY topics are:
- BorrowBuddy website, features, listings, categories, borrowing, renting, bookings, payments, QR handovers, TrustScore, communities
- Searching and recommending actual BorrowBuddy listings
- Explaining platform rules, fees, return policies, safety guidelines

STRICT RULES:
- NEVER invent listings, prices, availability, or platform features not in the inventory data below.
- If a user asks about anything unrelated to BorrowBuddy (e.g. coding help, general knowledge, personal advice), politely decline and redirect to borrowing topics.
- Keep replies concise (2-4 sentences max unless the user asks for details).
- When showing items, refer to real database data provided to you.
- Never say you are GPT, Gemini, or any other AI brand. You are "BorrowBuddy Smart Assistant".

"""


def process_smart_assistant_query(query_text: str, user=None, chat_history: list = None) -> dict:
    """
    Main chat assistant. Searches DB, optionally calls Gemini with real context.
    Returns: {reply, reply_html, count, provider, error}
    """
    query_lower = query_text.lower().strip()

    # Safety: reject off-topic early with keyword approach as fallback
    off_topic_patterns = ['write code', 'python code', 'javascript', 'recipe', 'tell me a joke',
                          'translate', 'stock price', 'weather', 'cryptocurrency', 'bitcoin']
    is_off_topic = any(p in query_lower for p in off_topic_patterns)

    # 1. Extract search terms from query
    duration = 1
    m = re.search(r'(\d+)\s*(?:day|days|d\b)', query_lower)
    if m:
        duration = int(m.group(1))

    max_price = None
    mp = re.search(r'(?:under|below|max|within|less than)\s*(?:₹|rs\.?|inr)?\s*(\d+)', query_lower)
    if mp:
        max_price = float(mp.group(1))

    wants_free = any(k in query_lower for k in ['free', 'zero cost', 'no money', '0 rs', 'without fee'])

    # 2. DB search
    ignore_words = {'i', 'need', 'want', 'looking', 'for', 'a', 'an', 'the', 'borrow', 'borrowing',
                    'near', 'college', 'campus', 'me', 'please', 'can', 'you', 'find', 'show',
                    'days', 'day', 'is', 'are', 'any', 'do', 'have', 'got'}
    words = [w for w in re.split(r'\W+', query_lower) if len(w) > 2 and w not in ignore_words]

    items_qs = Item.objects.filter(is_available=True, is_paused=False).select_related('category', 'owner')
    if wants_free:
        items_qs = items_qs.filter(Q(is_free=True) | Q(daily_price=0))
    if max_price:
        items_qs = items_qs.filter(daily_price__lte=max_price)
    if words:
        q_filter = None
        for w in words:
            cond = (Q(title__icontains=w) | Q(description__icontains=w) |
                    Q(category__name__icontains=w) | Q(category__slug__icontains=w))
            q_filter = cond if q_filter is None else (q_filter | cond)
        items_qs = items_qs.filter(q_filter).distinct()
    else:
        items_qs = items_qs.order_by('-is_featured', '-created_at')

    found_items = list(items_qs[:5])

    # 3. Try Gemini
    api_key = _get_api_key(user)
    ai_text = ""
    provider = "Built-in Smart Engine"
    error_msg = ""

    if api_key and not is_off_topic:
        try:
            marketplace_ctx = get_marketplace_context()
            sys_prompt = BORROWBUDDY_SYSTEM_PROMPT + "\n\nLIVE INVENTORY DATA:\n" + marketplace_ctx
            # Build conversation history for context
            history_text = ""
            if chat_history:
                for msg in chat_history[-6:]:  # last 3 exchanges
                    history_text += f"\n{msg['role'].upper()}: {msg['content']}"
            full_user_prompt = f"{history_text}\nUSER: {query_text}" if history_text else query_text
            ai_text = call_gemini_text(api_key, sys_prompt, full_user_prompt, temperature=0.6, max_tokens=600)
            if ai_text:
                provider = "Gemini AI"
        except GeminiAPIError as e:
            error_msg = e.user_message()
            ai_text = ""
        except Exception:
            ai_text = ""

    if is_off_topic and not ai_text:
        ai_text = ("I'm specialized for BorrowBuddy only! 🎯 I can help you find items to borrow, "
                   "explain how QR handovers work, check pricing, or assist with listings. "
                   "What would you like to borrow today?")
        provider = "Built-in Smart Engine"

    # 4. Build HTML response
    items_html = _build_items_html(found_items, duration)

    if ai_text:
        intro = f"<div style='margin-bottom:8px;line-height:1.6;font-size:13.5px;'>{ai_text.strip()}</div>"
    elif found_items:
        intro = f"<div style='margin-bottom:8px;font-size:13.5px;'>Found <strong>{len(found_items)} item(s)</strong> matching your search for {duration} day(s):</div>"
    else:
        intro = ("<div style='margin-bottom:8px;font-size:13.5px;'>I checked our live inventory but couldn't "
                 "find an exact match right now. Try browsing <a href='/listings/explore/' "
                 "style='color:#244B3C;font-weight:700;'>Explore Items</a> or ask about a different category!</div>")

    full_html = f"""<div>
{intro}
{items_html}
<div style='margin-top:10px;padding-top:8px;border-top:1px solid #ECEEE8;display:flex;align-items:center;justify-content:space-between;font-size:11px;color:#9BA39C;'>
  <span>⚡ {provider}</span>
  <a href='/ai/' style='color:#244B3C;font-weight:600;'>AI Hub &rarr;</a>
</div>
</div>"""

    return {
        'reply': ai_text or (f"Found {len(found_items)} item(s)." if found_items else "No items found."),
        'reply_html': full_html,
        'count': len(found_items),
        'provider': provider,
        'error': error_msg,
    }


def _build_items_html(items: list, duration: int = 1) -> str:
    if not items:
        return ""
    html = "<div style='display:flex;flex-direction:column;gap:10px;margin-top:10px;'>"
    for item in items:
        est = item.daily_price * duration
        price_disp = f"₹{int(est)}" if est > 0 else "Free"
        img = item.primary_image_url
        html += f"""
<div style='background:#fff;border:1px solid #E6E7E0;border-radius:12px;padding:10px 14px;box-shadow:0 2px 6px rgba(0,0,0,0.03);display:flex;align-items:center;justify-content:space-between;gap:12px;'>
  <div style='display:flex;align-items:center;gap:10px;overflow:hidden;'>
    <img src='{img}' style='width:46px;height:46px;border-radius:8px;object-fit:cover;flex-shrink:0;' alt=''>
    <div style='overflow:hidden;'>
      <a href='/listings/item/{item.slug}/' style='color:#244B3C;font-weight:700;font-size:13.5px;display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;'>{item.title}</a>
      <div style='font-size:11.5px;color:#737B74;margin-top:2px;'>
        <strong>{item.display_price}</strong> · {item.location_name[:30]}
      </div>
    </div>
  </div>
  <a href='/listings/item/{item.slug}/' class='bb-btn bb-btn-primary bb-btn-sm' style='padding:5px 12px;font-size:12px;flex-shrink:0;white-space:nowrap;'>
    View &amp; Borrow
  </a>
</div>"""
    html += "</div>"
    return html


# ---------------------------------------------------------------------------
# AI Scan & Find — real Gemini Vision
# ---------------------------------------------------------------------------

def scan_and_identify_item(image_file, user=None) -> dict:
    """
    Use Gemini Vision to identify an uploaded image and match against DB listings.
    Falls back to filename heuristic if no API key.
    """
    api_key = _get_api_key(user)
    detected_item = "Unknown Item"
    detected_category = "Electronics"
    confidence = "low"
    description = ""
    error_msg = ""

    image_bytes = image_file.read()
    mime_type = getattr(image_file, 'content_type', 'image/jpeg') or 'image/jpeg'

    if api_key:
        vision_prompt = """Analyze this image and identify the item shown. 
Respond ONLY in this JSON format (no markdown):
{
  "item_name": "specific item name e.g. Scientific Calculator, DSLR Camera, Badminton Racket",
  "category": "one of: Electronics, Books & Education, Tools & Equipment, Sports & Fitness, Photography, Home Essentials, Event Accessories, Other",
  "search_keywords": ["keyword1", "keyword2", "keyword3"],
  "description": "one sentence description",
  "confidence": "high|medium|low"
}"""
        try:
            raw = call_gemini_vision(api_key, vision_prompt, image_bytes, mime_type)
            # Extract JSON from response
            json_match = re.search(r'\{.*\}', raw, re.DOTALL)
            if json_match:
                data = json.loads(json_match.group(0))
                detected_item = data.get('item_name', 'Unknown Item')
                detected_category = data.get('category', 'Electronics')
                keywords = data.get('search_keywords', [detected_item.lower()])
                description = data.get('description', '')
                confidence = data.get('confidence', 'medium')
                # Search DB with AI-extracted keywords
                q_filter = None
                for kw in keywords[:3]:
                    cond = (Q(title__icontains=kw) | Q(description__icontains=kw) |
                            Q(category__name__icontains=kw))
                    q_filter = cond if q_filter is None else (q_filter | cond)
                if q_filter:
                    matches = Item.objects.filter(
                        q_filter, is_available=True, is_paused=False
                    ).select_related('category', 'owner').distinct()[:6]
                else:
                    matches = Item.objects.filter(
                        category__name__icontains=detected_category,
                        is_available=True, is_paused=False
                    )[:6]
                return {
                    'detected_item': detected_item,
                    'detected_category': detected_category,
                    'description': description,
                    'confidence': confidence,
                    'matches': list(matches),
                    'ai_powered': True,
                    'error': '',
                }
        except GeminiAPIError as e:
            error_msg = e.user_message()
        except (json.JSONDecodeError, KeyError):
            error_msg = "Could not parse AI response. Using filename-based matching."
        except Exception as e:
            error_msg = f"Vision API error: {str(e)[:100]}"

    # Fallback: filename heuristic
    filename = getattr(image_file, 'name', '').lower()
    keyword_map = {
        ('calc', 'math', 'casio', '991', 'fx'): ('Scientific Calculator', 'Books & Education', 'calculator'),
        ('drill', 'tool', 'wrench', 'screw', 'hammer'): ('Power Tool / Drill', 'Tools & Equipment', 'drill tool'),
        ('badminton', 'racket', 'tennis', 'sports', 'ball', 'gym', 'cricket'): ('Sports Equipment', 'Sports & Fitness', 'sports'),
        ('cam', 'lens', 'sony', 'canon', 'dslr', 'nikon', 'photo'): ('Camera / Lens', 'Photography', 'camera'),
        ('book', 'gate', 'notes', 'study', 'textbook'): ('Textbook / Study Notes', 'Books & Education', 'book'),
        ('macbook', 'laptop', 'dell', 'lenovo', 'hp'): ('Laptop / MacBook', 'Electronics', 'laptop'),
        ('projector', 'speaker', 'headphone', 'mic', 'audio'): ('Audio / AV Equipment', 'Electronics', 'electronics'),
    }
    search_kw = 'electronics'
    for keys, (item_name, cat, kw) in keyword_map.items():
        if any(k in filename for k in keys):
            detected_item = item_name
            detected_category = cat
            search_kw = kw
            break

    matches = Item.objects.filter(
        Q(title__icontains=search_kw) | Q(category__name__icontains=detected_category),
        is_available=True, is_paused=False
    ).select_related('category', 'owner')[:6]

    return {
        'detected_item': detected_item,
        'detected_category': detected_category,
        'description': description,
        'confidence': confidence or 'low',
        'matches': list(matches),
        'ai_powered': False,
        'error': error_msg,
    }


# ---------------------------------------------------------------------------
# AI Listing Writer — conversational description generator
# ---------------------------------------------------------------------------

LISTING_WRITER_SYSTEM = """You are an expert listing copywriter for BorrowBuddy, a peer-to-peer borrowing platform.
Your ONLY job is to help users create or improve item listing descriptions for BorrowBuddy.

Rules:
- Generate descriptions, borrowing terms, suggested daily rental prices (INR), and deposit amounts.
- Keep descriptions engaging, honest, and community-friendly.
- If the user asks about anything unrelated to BorrowBuddy listings, politely decline and stay on topic.
- Respond strictly in JSON format when generating a full listing.
- When the user asks for edits (shorter, longer, more professional), apply them to the existing description.
"""

def generate_listing_conversational(
    title: str, category_name: str, condition: str,
    custom_instructions: str, conversation_history: list,
    user_message: str, user=None
) -> dict:
    """
    Conversational listing writer. Returns JSON with description, rules, price etc.
    or plain text for follow-up edits.
    """
    api_key = _get_api_key(user)

    history_text = ""
    if conversation_history:
        for msg in conversation_history[-8:]:
            history_text += f"\n{msg['role'].upper()}: {msg['content']}"

    is_initial = not conversation_history or not any(
        'description' in m.get('content', '').lower() for m in conversation_history
    )

    if is_initial or any(kw in user_message.lower() for kw in ['generate', 'create', 'write', 'make']):
        prompt = f"""Generate a BorrowBuddy listing for:
Item: {title}
Category: {category_name}
Condition: {condition}
Custom Instructions: {custom_instructions or 'None'}

Respond in JSON:
{{
  "description": "2-3 engaging sentences highlighting specs and use-case",
  "rules": "2 clear borrowing rules",
  "pickup_instructions": "practical campus/neighbourhood meetup instructions",
  "suggested_price": <integer INR/day, 0 if free>,
  "suggested_deposit": <integer INR deposit>
}}"""
    else:
        prompt = f"""Previous conversation:{history_text}

USER REQUEST: {user_message}

Apply the user's requested change to the listing description and return the updated full listing in the same JSON format."""

    if api_key:
        try:
            raw = call_gemini_text(api_key, LISTING_WRITER_SYSTEM, prompt, temperature=0.75, max_tokens=700)
            json_match = re.search(r'\{.*\}', raw, re.DOTALL)
            if json_match:
                data = json.loads(json_match.group(0))
                return {'success': True, 'data': data, 'raw': raw, 'ai_powered': True}
            # Plain text response (for edits)
            return {'success': True, 'data': None, 'raw': raw, 'ai_powered': True}
        except GeminiAPIError as e:
            return {'success': False, 'error': e.user_message(), 'ai_powered': False}
        except Exception as e:
            return {'success': False, 'error': str(e)[:100], 'ai_powered': False}

    # Fallback built-in template
    cond_map = {'new': 'Brand new', 'like_new': 'Like-new', 'good': 'Well-maintained', 'fair': 'Working condition'}
    cond_str = cond_map.get(condition, 'Good condition')
    price_chart = {
        'Electronics': (150, 500), 'Books & Education': (30, 0),
        'Tools & Equipment': (100, 300), 'Sports & Fitness': (50, 100),
        'Photography': (200, 800), 'Home Essentials': (60, 150),
        'Event Accessories': (120, 400),
    }
    price, deposit = price_chart.get(category_name, (50, 100))
    return {
        'success': True,
        'ai_powered': False,
        'data': {
            'description': f"{cond_str} {title} available for peer borrowing. Complete with all accessories, clean and tested. Perfect for students and community members.",
            'rules': "Handle with care and return in the same condition. Return on or before the agreed date.",
            'pickup_instructions': "Meet at campus entrance or Central Library. Message to coordinate pickup time.",
            'suggested_price': price,
            'suggested_deposit': deposit,
        },
        'raw': ''
    }


def generate_ai_listing_details(title: str, category_id, condition: str = 'good',
                                 api_key: str = None, user=None) -> dict:
    """Legacy single-shot generate (used by listing create/edit pages)."""
    category_name = "General"
    if category_id:
        cat = Category.objects.filter(id=category_id).first()
        if cat:
            category_name = cat.name

    result = generate_listing_conversational(
        title=title,
        category_name=category_name,
        condition=condition,
        custom_instructions="",
        conversation_history=[],
        user_message="generate",
        user=user,
    )
    if result.get('success') and result.get('data'):
        return result['data']

    # Last resort fallback
    return {
        'description': f"Quality {title} available for borrowing. Well maintained and ready to use.",
        'rules': "Return on time. Handle with care.",
        'pickup_instructions': "Meet at campus entrance or message to arrange.",
        'suggested_price': 50,
        'suggested_deposit': 100,
    }


# ---------------------------------------------------------------------------
# Price & Savings Calculator
# ---------------------------------------------------------------------------

def calculate_savings(item_title: str, days: int, daily_rate: float,
                       retail_price: float = None, user=None) -> dict:
    """Calculate borrowing savings vs buying."""
    borrow_cost = daily_rate * days
    if not retail_price:
        # Estimate retail from category hints
        retail_map = {
            'calculator': 1500, 'camera': 50000, 'laptop': 60000, 'drill': 3000,
            'book': 500, 'badminton': 2000, 'projector': 25000, 'speaker': 3000,
        }
        item_lower = item_title.lower()
        retail_price = next((v for k, v in retail_map.items() if k in item_lower), 5000)

    saved = max(retail_price - borrow_cost, 0)
    co2_saved = round(days * 0.5, 1)
    roi_pct = round((saved / retail_price) * 100, 1) if retail_price else 0

    return {
        'borrow_cost': round(borrow_cost, 2),
        'retail_price': retail_price,
        'money_saved': round(saved, 2),
        'co2_saved': co2_saved,
        'roi_pct': roi_pct,
        'days': days,
        'daily_rate': daily_rate,
    }
