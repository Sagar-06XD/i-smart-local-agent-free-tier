/* ==========================================================================
   AI SMART LOCAL AGENT — LocalAI Full-Page Chat UI Controller
   ========================================================================== */

(function () {
  "use strict";

  function getLang() {
    return window.SmartLocalI18n ? window.SmartLocalI18n.getLanguage() : "en";
  }

  function formatTime(date) {
    const d = date || new Date();
    return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  }

  const CHAT_ACTION_LINKS = {
    open_dashboard: {
      href: "dashboard.html",
      label: { en: "Open dashboard", hi: "डैशबोर्ड खोलें" }
    },
    open_report_form: {
      href: "report.html",
      label: { en: "Report an issue", hi: "शिकायत दर्ज करें" }
    },
    open_gis_map: {
      href: "map.html",
      label: { en: "Open GIS map", hi: "GIS नक्शा खोलें" }
    }
  };

  function safeActionHref(value) {
    if (typeof value !== "string") return "";
    const href = value.trim();
    if (!href || href.length > 2000 || href.startsWith("//")) return "";
    const scheme = href.match(/^([a-z][a-z0-9+.-]*):/i);
    if (scheme && !/^https?$/i.test(scheme[1])) return "";
    return href;
  }

  function normalizeChatAction(action) {
    if (typeof action === "string") {
      const mapped = CHAT_ACTION_LINKS[action.trim().toLowerCase()];
      if (!mapped) return null;
      return {
        href: mapped.href,
        label: mapped.label[getLang() === "hi" ? "hi" : "en"]
      };
    }
    if (!action || typeof action !== "object" || Array.isArray(action)) return null;

    const href = safeActionHref(action.href);
    if (!href) return null;
    const label = typeof action.label === "string" ? action.label.trim() : "";
    if (!label || label.length > 80) return null;
    return { href, label };
  }

  document.addEventListener("DOMContentLoaded", () => {
    const feedEl = document.getElementById("chat-messages");
    const formEl = document.getElementById("chat-form");
    const inputEl = document.getElementById("chat-input");
    const sendBtn = document.getElementById("chat-send-btn");
    const clearBtn = document.getElementById("clear-chat-btn");
    const promptButtons = document.querySelectorAll("[data-prompt-key]");

    if (!feedEl || !formEl || !inputEl || !window.LocalAIService) return;

    let history = [];
    let isSending = false;

    function scrollToBottom() {
      feedEl.scrollTop = feedEl.scrollHeight;
    }

    function autoResizeInput() {
      inputEl.style.height = "auto";
      inputEl.style.height = `${Math.min(inputEl.scrollHeight, 120)}px`;
    }

    function createAiAvatar() {
      const avatar = document.createElement("div");
      avatar.className = "msg-avatar";
      avatar.setAttribute("aria-hidden", "true");
      avatar.innerHTML =
        '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">' +
          '<rect x="3" y="8" width="18" height="11" rx="4" />' +
          '<path d="M12 2v6" />' +
          '<circle cx="9" cy="13.5" r="1" fill="currentColor" />' +
          '<circle cx="15" cy="13.5" r="1" fill="currentColor" />' +
        "</svg>";
      return avatar;
    }

    function appendMessage({ role, text, tags = [], actions = [], timestamp }) {
      const row = document.createElement("div");
      row.className = `msg-row msg-row--${role}`;

      if (role === "ai") {
        row.appendChild(createAiAvatar());
      }

      const content = document.createElement("div");
      content.className = "msg-content";

      const bubble = document.createElement("div");
      bubble.className = "msg-bubble";

      const textNode = document.createElement("div");
      textNode.textContent = text;
      bubble.appendChild(textNode);

      if (Array.isArray(tags) && tags.length > 0) {
        const tagsWrap = document.createElement("div");
        tagsWrap.className = "msg-tags";
        tags.forEach((tag) => {
          const pill = document.createElement("span");
          pill.className = "msg-tag";
          pill.textContent = tag;
          tagsWrap.appendChild(pill);
        });
        bubble.appendChild(tagsWrap);
      }

      const normalizedActions = Array.isArray(actions)
        ? actions.map(normalizeChatAction).filter(Boolean)
        : [];

      if (normalizedActions.length > 0) {
        const actionsWrap = document.createElement("div");
        actionsWrap.className = "msg-actions";
        normalizedActions.forEach((action) => {
          const link = document.createElement("a");
          link.className = "msg-action-link";
          link.href = action.href;
          link.textContent = action.label;
          actionsWrap.appendChild(link);
        });
        bubble.appendChild(actionsWrap);
      }

      const timeEl = document.createElement("div");
      timeEl.className = "msg-time";
      timeEl.textContent = formatTime(timestamp);

      content.appendChild(bubble);
      content.appendChild(timeEl);
      row.appendChild(content);

      feedEl.appendChild(row);
      scrollToBottom();
    }

    function showTypingIndicator() {
      const row = document.createElement("div");
      row.className = "msg-row msg-row--ai";
      row.id = "typing-indicator-row";
      row.appendChild(createAiAvatar());

      const content = document.createElement("div");
      content.className = "msg-content";

      const bubble = document.createElement("div");
      bubble.className = "msg-bubble";
      bubble.innerHTML =
        '<div class="typing-dots" aria-label="LocalAI is typing">' +
          '<span class="typing-dot"></span>' +
          '<span class="typing-dot"></span>' +
          '<span class="typing-dot"></span>' +
        "</div>";

      content.appendChild(bubble);
      row.appendChild(content);
      feedEl.appendChild(row);
      scrollToBottom();
      return row;
    }

    function setBusyState(busy) {
      isSending = busy;
      if (sendBtn) sendBtn.disabled = busy;
      promptButtons.forEach((btn) => {
        btn.disabled = busy;
      });
    }

    function renderWelcomeMessage() {
      const lang = getLang();
      const welcomeText =
        lang === "hi"
          ? "नमस्ते! मैं LocalAI हूँ — भोपाल के लिए आपका द्विभाषी नागरिक सहायक।\nआप अंग्रेज़ी या हिंदी में गड्ढे, कचरा, जल निकासी, पानी रिसाव या खराब स्ट्रीटलाइट की समस्या बता सकते हैं। यदि कोई विवरण कम होगा, तो मैं आपसे पूछ लूँगा।"
          : "Hello! I'm LocalAI — your bilingual civic assistant for Bhopal.\nDescribe potholes, garbage, drainage, water leakage, or broken streetlights in English or Hindi. If any details are missing, I'll ask quick follow-up questions.";

      appendMessage({
        role: "ai",
        text: welcomeText,
        tags: lang === "hi" ? ["भोपाल नागरिक सहायक", "EN / हिंदी"] : ["Bhopal Civic Assistant", "EN / हिंदी"]
      });
    }

    async function handleSend(rawText) {
      const text = String(rawText || "").trim();
      if (!text || isSending) return;

      setBusyState(true);

      const priorHistory = history.slice();
      appendMessage({ role: "user", text });
      history.push({ role: "user", text });

      inputEl.value = "";
      autoResizeInput();

      const typingRow = showTypingIndicator();

      try {
        const reply = await window.LocalAIService.sendMessage({
          message: text,
          lang: getLang(),
          history: priorHistory
        });

        if (typingRow && typingRow.parentNode) {
          typingRow.parentNode.removeChild(typingRow);
        }

        appendMessage({
          role: "ai",
          text: reply.text,
          tags: reply.tags || [],
          actions: reply.actions || []
        });
        history.push({ role: "ai", text: reply.text });
      } catch (err) {
        if (typingRow && typingRow.parentNode) {
          typingRow.parentNode.removeChild(typingRow);
        }
        const lang = getLang();
        const fallbackMsg =
          lang === "hi"
            ? "क्षमा करें, अभी प्रतिक्रिया प्राप्त नहीं हो सकी। कृपया पुनः प्रयास करें।"
            : "Sorry, something went wrong while generating a response. Please try again.";
        appendMessage({
          role: "ai",
          text: (err && err.userMessage) || fallbackMsg
        });
      } finally {
        setBusyState(false);
        inputEl.focus();
      }
    }

    function clearChat() {
      history = [];
      feedEl.innerHTML = "";
      renderWelcomeMessage();
      inputEl.focus();
    }

    /* Event Listeners */
    formEl.addEventListener("submit", (event) => {
      event.preventDefault();
      handleSend(inputEl.value);
    });

    inputEl.addEventListener("input", autoResizeInput);

    inputEl.addEventListener("keydown", (event) => {
      if (event.key === "Enter" && !event.shiftKey) {
        event.preventDefault();
        handleSend(inputEl.value);
      }
    });

    promptButtons.forEach((btn) => {
      btn.addEventListener("click", () => {
        const key = btn.getAttribute("data-prompt-key");
        const promptText = window.LocalAIService.getSuggestedPromptText(key, getLang());
        if (promptText) {
          handleSend(promptText);
        }
      });
    });

    if (clearBtn) {
      clearBtn.addEventListener("click", clearChat);
    }

    /* If chat only has the initial welcome message when language changes, refresh welcome */
    window.addEventListener("languageChanged", () => {
      if (history.length === 0) {
        feedEl.innerHTML = "";
        renderWelcomeMessage();
      }
    });

    renderWelcomeMessage();
  });
})();
