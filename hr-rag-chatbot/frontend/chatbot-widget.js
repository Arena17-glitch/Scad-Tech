/**
 * Standalone SCAD Technologies HR & Attendance Chatbot Widget.
 * Drop chatbot-widget.css + chatbot-widget.js into any page to mount
 * the floating bottom-right launcher connected to POST /chat.
 */
(function () {
  const config = window.SCAD_CHAT_CONFIG || {};
  const API_URL = config.apiUrl || "/chat";
  const AUTH_TOKEN = config.authToken || "dev-hr-token";

  const QUICK_QUESTIONS = [
    "Annual leave policy?",
    "My leave balance?",
    "Morning grace period?",
    "Today's birthdays?",
  ];

  // Create launcher circle button
  const launcher = document.createElement("button");
  launcher.className = "scad-chat-launcher";
  launcher.type = "button";
  launcher.setAttribute("aria-label", "Open SCAD HR Assistant");
  launcher.innerHTML = `
    <span class="scad-chat-status-dot" title="Online"></span>
    <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
      <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"></path>
    </svg>
  `;

  // Create chat panel
  const panel = document.createElement("section");
  panel.className = "scad-chat-panel";
  panel.setAttribute("aria-label", "SCAD HR & Attendance Assistant");
  panel.innerHTML = `
    <div class="scad-chat-header">
      <div>
        <h3 class="scad-chat-header-title">SCAD HR Assistant</h3>
        <p class="scad-chat-header-sub">Leave, Attendance &amp; Policy Helper</p>
      </div>
      <button type="button" class="scad-chat-close" aria-label="Close chat">&times;</button>
    </div>

    <div class="scad-chat-toolbar">
      <span>Signed in as:</span>
      <select class="scad-chat-emp-select" aria-label="Select demo employee ID">
        <option value="EMP001">EMP001 — Aarav Sharma</option>
        <option value="EMP002">EMP002 — Priya Nair</option>
        <option value="EMP003">EMP003 — Rohan Verma</option>
      </select>
    </div>

    <div class="scad-chat-messages">
      <div class="scad-chat-bubble scad-chat-bubble-bot">
        Hi! Ask me about SCAD company leave policies, attendance rules, your leave balance, or today's birthdays.
      </div>
    </div>

    <div class="scad-chat-quick">
      ${QUICK_QUESTIONS.map(
        (q) => `<button type="button" class="scad-chat-chip">${q}</button>`
      ).join("")}
    </div>

    <form class="scad-chat-form">
      <input
        type="text"
        class="scad-chat-input"
        placeholder="Ask an HR or attendance question..."
        autocomplete="off"
        required
      />
      <button type="submit" class="scad-chat-send">Send</button>
    </form>
  `;

  document.body.appendChild(launcher);
  document.body.appendChild(panel);

  const closeBtn = panel.querySelector(".scad-chat-close");
  const empSelect = panel.querySelector(".scad-chat-emp-select");
  const messagesEl = panel.querySelector(".scad-chat-messages");
  const quickChips = panel.querySelectorAll(".scad-chat-chip");
  const form = panel.querySelector(".scad-chat-form");
  const input = panel.querySelector(".scad-chat-input");
  const sendBtn = panel.querySelector(".scad-chat-send");

  let isOpen = false;
  let isLoading = false;

  function togglePanel(forceState) {
    isOpen = typeof forceState === "boolean" ? forceState : !isOpen;
    panel.classList.toggle("scad-chat-open", isOpen);
    if (isOpen) {
      setTimeout(() => input.focus(), 120);
    }
  }

  function appendMessage(text, sender, sources = []) {
    const bubble = document.createElement("div");
    bubble.className = `scad-chat-bubble ${
      sender === "user" ? "scad-chat-bubble-user" : "scad-chat-bubble-bot"
    }`;
    bubble.textContent = text;

    if (sender === "bot" && Array.isArray(sources) && sources.length > 0) {
      const sourcesWrap = document.createElement("div");
      sourcesWrap.className = "scad-chat-sources";
      sources.forEach((src) => {
        const tag = document.createElement("span");
        tag.className = "scad-chat-source-tag";
        tag.textContent = src;
        sourcesWrap.appendChild(tag);
      });
      bubble.appendChild(sourcesWrap);
    }

    messagesEl.appendChild(bubble);
    messagesEl.scrollTop = messagesEl.scrollHeight;
    return bubble;
  }

  async function sendMessage(text) {
    const message = text.trim();
    if (!message || isLoading) return;

    appendMessage(message, "user");
    input.value = "";
    isLoading = true;
    sendBtn.disabled = true;

    const typingBubble = appendMessage("Thinking...", "bot");

    try {
      const response = await fetch(API_URL, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${AUTH_TOKEN}`,
        },
        body: JSON.stringify({
          employee_id: empSelect.value,
          message,
        }),
      });

      const data = await response.json();
      typingBubble.remove();

      if (!response.ok) {
        appendMessage(data.detail || "Unable to reach the HR assistant.", "bot");
      } else {
        appendMessage(data.answer, "bot", data.sources || []);
      }
    } catch (_err) {
      typingBubble.remove();
      appendMessage("Network error: make sure the FastAPI server is running.", "bot");
    } finally {
      isLoading = false;
      sendBtn.disabled = false;
      input.focus();
    }
  }

  launcher.addEventListener("click", () => togglePanel());
  closeBtn.addEventListener("click", () => togglePanel(false));

  quickChips.forEach((chip) => {
    chip.addEventListener("click", () => {
      if (!isOpen) togglePanel(true);
      sendMessage(chip.textContent || "");
    });
  });

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    sendMessage(input.value);
  });
})();
