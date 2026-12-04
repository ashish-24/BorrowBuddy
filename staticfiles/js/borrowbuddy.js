/**
 * BorrowBuddy Interactive Frontend Script
 */

document.addEventListener('DOMContentLoaded', () => {
  // Initialize Lucide icons
  if (window.lucide) {
    window.lucide.createIcons();
  }

  // Mobile navigation drawer toggle
  const mobileMenuBtn = document.getElementById('bb_mobile_menu_btn');
  const mobileNav = document.getElementById('bb_mobile_nav');
  const mobileIconOpen = document.getElementById('bb_mobile_menu_icon_open');
  const mobileIconClose = document.getElementById('bb_mobile_menu_icon_close');
  if (mobileMenuBtn && mobileNav) {
    const setMenuOpen = (isOpen) => {
      mobileNav.classList.toggle('is-open', isOpen);
      mobileMenuBtn.setAttribute('aria-expanded', isOpen ? 'true' : 'false');
      if (mobileIconOpen) mobileIconOpen.style.display = isOpen ? 'none' : 'block';
      if (mobileIconClose) mobileIconClose.style.display = isOpen ? 'block' : 'none';
    };

    mobileMenuBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      setMenuOpen(!mobileNav.classList.contains('is-open'));
    });

    document.addEventListener('click', (e) => {
      if (mobileNav.classList.contains('is-open') && !mobileNav.contains(e.target) && !mobileMenuBtn.contains(e.target)) {
        setMenuOpen(false);
      }
    });

    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && mobileNav.classList.contains('is-open')) {
        setMenuOpen(false);
      }
    });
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
    if (startDateInput.value) {
      endDateInput.min = startDateInput.value;
      if (endDateInput.value && endDateInput.value < startDateInput.value) {
        endDateInput.value = startDateInput.value;
      }
    }
    if (!startDateInput.value || !endDateInput.value) return;
    const start = new Date(startDateInput.value);
    const end = new Date(endDateInput.value);
    const rate = parseFloat(dailyRateElem.dataset.rate || 0);

    if (!isNaN(start) && !isNaN(end) && end >= start) {
      const diffTime = Math.abs(end - start);
      const diffDays = Math.max(Math.ceil(diffTime / (1000 * 60 * 60 * 24)), 1);
      const total = diffDays * rate;
      if (totalPriceElem) totalPriceElem.textContent = rate === 0 ? 'Free' : `₹${total.toLocaleString('en-IN')}`;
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
  const aiResetBtn = document.getElementById('bb_ai_reset_btn');

  // Reset Modal elements
  const resetModal = document.getElementById('bb_reset_modal');
  const resetCancelBtn = document.getElementById('bb_reset_cancel_btn');
  const resetConfirmBtn = document.getElementById('bb_reset_confirm_btn');

  // AI Free API Key Settings Drawer
  const aiSettingsToggle = document.getElementById('bb_ai_settings_toggle');
  const aiKeyDrawer = document.getElementById('bb_ai_key_drawer');
  const aiKeyInput = document.getElementById('bb_ai_key_input');
  const aiKeySaveBtn = document.getElementById('bb_ai_key_save_btn');
  const aiKeyTestBtn = document.getElementById('bb_ai_key_test_btn');
  const aiKeyClearBtn = document.getElementById('bb_ai_key_clear_btn');
  const aiKeyMsg = document.getElementById('bb_ai_key_msg');
  const aiStatusBadge = document.getElementById('bb_ai_status_badge');
  const aiKeyMasked = document.getElementById('bb_ai_key_masked');

  let historyLoaded = false;

  async function loadChatHistory() {
    if (!aiChatArea || historyLoaded) return;
    try {
      const res = await fetch('/ai/assistant/history/');
      const ct = res.headers.get('content-type') || '';
      if (res.ok && !res.redirected && ct.includes('application/json')) {
        const data = await res.json();
        if (data.messages && data.messages.length > 0) {
          aiChatArea.innerHTML = '';
          data.messages.forEach(m => {
            const bubble = document.createElement('div');
            bubble.className = m.role === 'user' ? 'bb-msg-bubble bb-msg-outgoing' : 'bb-msg-bubble bb-msg-incoming';
            bubble.style.fontSize = '13.5px';
            bubble.innerHTML = m.content_html || m.content;
            aiChatArea.appendChild(bubble);
          });
          aiChatArea.scrollTop = aiChatArea.scrollHeight;
          if (window.lucide) window.lucide.createIcons();
        }
        historyLoaded = true;
      }
    } catch (e) {
      // offline or unauthenticated
    }
  }

  if (aiSettingsToggle && aiKeyDrawer) {
    aiSettingsToggle.addEventListener('click', () => {
      aiKeyDrawer.style.display = aiKeyDrawer.style.display === 'none' ? 'block' : 'none';
    });
  }

  if (aiKeySaveBtn && aiKeyInput) {
    aiKeySaveBtn.addEventListener('click', async () => {
      const keyVal = aiKeyInput.value.trim();
      if (!keyVal) {
        if (aiKeyMsg) {
          aiKeyMsg.style.display = 'block';
          aiKeyMsg.style.color = '#C45E56';
          aiKeyMsg.textContent = 'Please enter an API key.';
        }
        return;
      }
      aiKeySaveBtn.disabled = true;
      aiKeySaveBtn.textContent = 'Verifying...';

      try {
        let res = await fetch('/ai/key/save/', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCookie('csrftoken')
          },
          body: JSON.stringify({ action: 'save', gemini_key: keyVal })
        });
        let ct = res.headers.get('content-type') || '';
        if (res.redirected || !ct.includes('application/json')) {
          res = await fetch('/ai/settings/', {
            method: 'POST',
            headers: {
              'Content-Type': 'application/json',
              'X-CSRFToken': getCookie('csrftoken')
            },
            body: JSON.stringify({ gemini_key: keyVal })
          });
        }
        const data = await res.json();
        if (aiKeyMsg) {
          aiKeyMsg.style.display = 'block';
          aiKeyMsg.style.color = data.status === 'saved' ? '#43876A' : '#C45E56';
          aiKeyMsg.textContent = data.message || 'Key processed';
        }
        if (data.status === 'saved') {
          if (aiStatusBadge) aiStatusBadge.textContent = '⚡ Free Gemini 2.0 Connected';
          if (aiKeyMasked && data.masked) aiKeyMasked.textContent = data.masked;
          if (aiKeyClearBtn) aiKeyClearBtn.style.display = 'inline-block';
          if (aiKeyTestBtn) aiKeyTestBtn.style.display = 'inline-block';
          aiKeyInput.value = '';
          setTimeout(() => {
            if (aiKeyDrawer) aiKeyDrawer.style.display = 'none';
            if (aiKeyMsg) aiKeyMsg.style.display = 'none';
          }, 1500);
        }
      } catch (err) {
        if (aiKeyMsg) {
          aiKeyMsg.style.display = 'block';
          aiKeyMsg.style.color = '#C45E56';
          aiKeyMsg.textContent = 'Failed to save key. Please try again.';
        }
      } finally {
        aiKeySaveBtn.disabled = false;
        aiKeySaveBtn.textContent = 'Save';
      }
    });
  }

  if (aiKeyTestBtn) {
    aiKeyTestBtn.addEventListener('click', async () => {
      aiKeyTestBtn.disabled = true;
      aiKeyTestBtn.textContent = 'Testing...';
      try {
        const res = await fetch('/ai/key/save/', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCookie('csrftoken')
          },
          body: JSON.stringify({ action: 'validate', gemini_key: 'saved_key' })
        });
        const data = await res.json();
        if (aiKeyMsg) {
          aiKeyMsg.style.display = 'block';
          aiKeyMsg.style.color = data.valid ? '#43876A' : '#C45E56';
          aiKeyMsg.textContent = (data.valid ? '✓ ' : '✗ ') + data.message;
        }
      } catch (e) {
        if (aiKeyMsg) {
          aiKeyMsg.style.display = 'block';
          aiKeyMsg.style.color = '#C45E56';
          aiKeyMsg.textContent = 'Error testing API key.';
        }
      } finally {
        aiKeyTestBtn.disabled = false;
        aiKeyTestBtn.textContent = 'Test';
      }
    });
  }

  if (aiKeyClearBtn) {
    aiKeyClearBtn.addEventListener('click', async () => {
      if (!confirm('Remove your Gemini API key? BorrowBuddy will revert to the built-in smart engine.')) return;
      aiKeyClearBtn.disabled = true;
      try {
        const res = await fetch('/ai/key/save/', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCookie('csrftoken')
          },
          body: JSON.stringify({ action: 'remove' })
        });
        const data = await res.json();
        if (aiKeyInput) aiKeyInput.value = '';
        if (aiKeyMasked) aiKeyMasked.textContent = 'No key saved';
        if (aiStatusBadge) aiStatusBadge.textContent = '🌱 Free Smart Engine Active';
        if (aiKeyMsg) {
          aiKeyMsg.style.display = 'block';
          aiKeyMsg.style.color = '#43876A';
          aiKeyMsg.textContent = 'Switched to Built-in Smart Engine.';
        }
        setTimeout(() => {
          if (aiKeyDrawer) aiKeyDrawer.style.display = 'none';
          if (aiKeyMsg) aiKeyMsg.style.display = 'none';
        }, 1500);
      } catch (err) {
        // ignore
      } finally {
        aiKeyClearBtn.disabled = false;
      }
    });
  }

  // Reset Chat History Popup
  if (aiResetBtn && resetModal) {
    aiResetBtn.addEventListener('click', () => {
      resetModal.style.display = 'flex';
      if (window.lucide) window.lucide.createIcons();
    });
  }

  if (resetCancelBtn && resetModal) {
    resetCancelBtn.addEventListener('click', () => {
      resetModal.style.display = 'none';
    });
  }

  if (resetModal) {
    resetModal.addEventListener('click', (e) => {
      if (e.target === resetModal) {
        resetModal.style.display = 'none';
      }
    });
  }

  if (resetConfirmBtn) {
    resetConfirmBtn.addEventListener('click', async () => {
      resetConfirmBtn.disabled = true;
      resetConfirmBtn.textContent = 'Resetting...';

      try {
        const res = await fetch('/ai/assistant/reset/', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCookie('csrftoken')
          }
        });
        const data = await res.json();
        if (resetModal) resetModal.style.display = 'none';

        const initialHtml = `<div class="bb-msg-bubble bb-msg-incoming" style="font-size:13.5px;">👋 Hi! I'm your local BorrowBuddy AI Assistant. I can search our inventory, recommend gear, suggest fair prices, or explain safe handovers.<br><br>Ask me anything or tap one of the chips above!</div>`;
        if (aiChatArea) aiChatArea.innerHTML = initialHtml;

        const hubChatArea = document.getElementById('hub_chat_area');
        if (hubChatArea) {
          hubChatArea.innerHTML = `<div class="bb-msg-bubble bb-msg-incoming" style="font-size:14px;">👋 Hi! I can help you locate items available around your campus, recommend gear, estimate rental costs, or explain our QR handover process.<br><br>What are you looking to borrow today?</div>`;
        }

        historyLoaded = true;
        alert('Chat history has been permanently deleted.');
      } catch (err) {
        alert('Error resetting chat history.');
      } finally {
        resetConfirmBtn.disabled = false;
        resetConfirmBtn.textContent = 'Yes, Reset Chat';
      }
    });
  }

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
      if (!isVisible) {
        loadChatHistory();
        if (aiInput) aiInput.focus();
      }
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
