/**
 * BorrowBuddy Interactive Frontend Script
 */

document.addEventListener('DOMContentLoaded', () => {
  // Initialize Lucide icons
  if (window.lucide) {
    window.lucide.createIcons();
  }

  // Toast / alert auto dismissal
  const alerts = document.querySelectorAll('.bb-alert-dismissible');
  alerts.forEach(alert => {
    setTimeout(() => {
      alert.style.opacity = '0';
      alert.style.transform = 'translateY(-10px)';
      alert.style.transition = 'all 0.4s ease';
      setTimeout(() => alert.remove(), 400);
    }, 5000);
  });

  // Booking date calculation on listing detail page
  const startDateInput = document.getElementById('id_start_date');
  const endDateInput = document.getElementById('id_end_date');
  const dailyRateElem = document.getElementById('bb_item_daily_rate');
  const totalPriceElem = document.getElementById('bb_calculated_total_price');
  const totalDaysElem = document.getElementById('bb_calculated_days');

  function calculateBookingTotal() {
    if (!startDateInput || !endDateInput || !dailyRateElem) return;
    const start = new Date(startDateInput.value);
    const end = new Date(endDateInput.value);
    const rate = parseFloat(dailyRateElem.dataset.rate || 0);

    if (start && end && end >= start) {
      const diffTime = Math.abs(end - start);
      const diffDays = Math.max(Math.ceil(diffTime / (1000 * 60 * 60 * 24)), 1);
      const total = diffDays * rate;
      if (totalPriceElem) totalPriceElem.textContent = `₹${total.toLocaleString('en-IN')}`;
      if (totalDaysElem) totalDaysElem.textContent = `${diffDays} day${diffDays > 1 ? 's' : ''}`;
    }
  }

  if (startDateInput && endDateInput) {
    startDateInput.addEventListener('change', calculateBookingTotal);
    endDateInput.addEventListener('change', calculateBookingTotal);
  }

  // AI Assistant Widget Toggle & Enhanced Chat
  const aiTrigger = document.getElementById('bb_ai_trigger');
  const aiModal = document.getElementById('bb_ai_modal');
  const aiClose = document.getElementById('bb_ai_close');
  const aiForm = document.getElementById('bb_ai_form');
  const aiInput = document.getElementById('bb_ai_input');
  const aiChatArea = document.getElementById('bb_ai_chat_area');
  const aiVoiceBtn = document.getElementById('bb_ai_voice_btn');

  // Quick Chips in Assistant Modal
  document.querySelectorAll('.bb-quick-chip').forEach(chip => {
    chip.addEventListener('click', () => {
      if (aiInput && aiForm) {
        aiInput.value = chip.dataset.text;
        aiForm.dispatchEvent(new Event('submit'));
      }
    });
  });

  // Voice Input for Assistant
  if (aiVoiceBtn && ('webkitSpeechRecognition' in window || 'SpeechRecognition' in window)) {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    const recognition = new SpeechRecognition();
    recognition.continuous = false;
    recognition.interimResults = false;

    aiVoiceBtn.addEventListener('click', () => {
      recognition.start();
      aiVoiceBtn.classList.add('mic-recording');
    });

    recognition.onresult = (event) => {
      const transcript = event.results[0][0].transcript;
      if (aiInput) {
        aiInput.value = transcript;
        aiVoiceBtn.classList.remove('mic-recording');
        aiForm.dispatchEvent(new Event('submit'));
      }
    };

    recognition.onerror = () => aiVoiceBtn.classList.remove('mic-recording');
    recognition.onend = () => aiVoiceBtn.classList.remove('mic-recording');
  }

  // Listing Form AI Autofill Button
  const aiAutofillBtn = document.getElementById('ai_autofill_btn');
  if (aiAutofillBtn) {
    aiAutofillBtn.addEventListener('click', async () => {
      const titleInput = document.getElementById('id_title');
      const catInput = document.getElementById('id_category');
      const condInput = document.getElementById('id_condition');
      const descInput = document.getElementById('id_description');
      const rulesInput = document.getElementById('id_rules');
      const pickupInput = document.getElementById('id_pickup_instructions');
      const priceInput = document.getElementById('id_daily_price');
      const depositInput = document.getElementById('id_security_deposit');

      if (!titleInput || !titleInput.value.trim()) {
        alert('Please enter an Item Title first (e.g. Sony A6400 Camera or Casio ClassWiz) so AI knows what to write!');
        titleInput.focus();
        return;
      }

      aiAutofillBtn.disabled = true;
      aiAutofillBtn.innerHTML = '<span>✨ AI is generating description...</span>';

      try {
        const res = await fetch('/ai/generate-listing/', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCookie('csrftoken')
          },
          body: JSON.stringify({
            title: titleInput.value.trim(),
            category_id: catInput ? catInput.value : '',
            condition: condInput ? condInput.value : 'good'
          })
        });
        const data = await res.json();

        if (descInput && data.description) descInput.value = data.description;
        if (rulesInput && data.rules) rulesInput.value = data.rules;
        if (pickupInput && data.pickup_instructions) pickupInput.value = data.pickup_instructions;
        if (priceInput && (priceInput.value === '0' || priceInput.value === '0.00' || !priceInput.value)) {
          priceInput.value = data.suggested_price || 0;
        }
        if (depositInput && (depositInput.value === '0' || depositInput.value === '0.00' || !depositInput.value)) {
          depositInput.value = data.suggested_deposit || 0;
        }

        aiAutofillBtn.innerHTML = '<span>✓ AI Auto-Filled Successfully!</span>';
        setTimeout(() => {
          aiAutofillBtn.disabled = false;
          aiAutofillBtn.innerHTML = `<i data-lucide="sparkles" style="width:14px;height:14px;color:var(--color-accent-terracotta);"></i><span>✨ AI Auto-Generate Description & Pricing</span>`;
          if (window.lucide) window.lucide.createIcons();
        }, 2500);
      } catch (err) {
        alert('Could not auto-generate details. Please fill manually.');
        aiAutofillBtn.disabled = false;
        aiAutofillBtn.innerHTML = `<span>✨ AI Auto-Generate</span>`;
      }
    });
  }

  if (aiTrigger && aiModal) {
    aiTrigger.addEventListener('click', () => {
      const isVisible = aiModal.style.display === 'flex';
      aiModal.style.display = isVisible ? 'none' : 'flex';
      if (!isVisible && aiInput) aiInput.focus();
    });
  }

  if (aiClose && aiModal) {
    aiClose.addEventListener('click', () => {
      aiModal.style.display = 'none';
    });
  }

  if (aiForm && aiInput && aiChatArea) {
    aiForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      const message = aiInput.value.trim();
      if (!message) return;

      // Append user message
      const userBubble = document.createElement('div');
      userBubble.className = 'bb-msg-bubble bb-msg-outgoing';
      userBubble.textContent = message;
      aiChatArea.appendChild(userBubble);
      aiInput.value = '';
      aiChatArea.scrollTop = aiChatArea.scrollHeight;

      // Loading indicator
      const loader = document.createElement('div');
      loader.className = 'bb-msg-bubble bb-msg-incoming';
      loader.innerHTML = '<em>BorrowBuddy is thinking...</em>';
      aiChatArea.appendChild(loader);
      aiChatArea.scrollTop = aiChatArea.scrollHeight;

      try {
        const response = await fetch('/ai/assistant/chat/', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCookie('csrftoken')
          },
          body: JSON.stringify({ query: message })
        });
        const data = await response.json();
        loader.remove();

        const botBubble = document.createElement('div');
        botBubble.className = 'bb-msg-bubble bb-msg-incoming';
        botBubble.innerHTML = data.reply_html || data.reply || 'I am ready to help you discover items to borrow.';
        aiChatArea.appendChild(botBubble);
        aiChatArea.scrollTop = aiChatArea.scrollHeight;
        if (window.lucide) window.lucide.createIcons();
      } catch (err) {
        loader.textContent = 'Sorry, unable to connect to the assistant right now.';
      }
    });
  }

  // CSRF helper
  function getCookie(name) {
    let cookieValue = null;
    if (document.cookie && document.cookie !== '') {
      const cookies = document.cookie.split(';');
      for (let i = 0; i < cookies.length; i++) {
        const cookie = cookies[i].trim();
        if (cookie.substring(0, name.length + 1) === (name + '=')) {
          cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
          break;
        }
      }
    }
    return cookieValue;
  }
});
