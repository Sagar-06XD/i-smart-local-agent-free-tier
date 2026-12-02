/* ==========================================================================
   AI SMART LOCAL AGENT — Homepage Interactive Behaviors
   ========================================================================== */

(function () {
  "use strict";

  const DEMO_MARKERS = {
    road: {
      en: {
        short: "Road",
        label: "GIS DEMO · ROAD INFRASTRUCTURE",
        title: "Deep pothole near Sector 14 Metro Gate",
        sub: "NLP Confidence: 96% · Demo Ward 04",
        status: "In Review"
      },
      hi: {
        short: "सड़क",
        label: "GIS डेमो · सड़क बुनियादी ढांचा",
        title: "सेक्टर 14 मेट्रो गेट के पास गहरा गड्ढा",
        sub: "NLP सटीकता: 96% · डेमो वार्ड 04",
        status: "समीक्षाधीन"
      }
    },
    light: {
      en: {
        short: "Lighting",
        label: "GIS DEMO · STREET LIGHTING",
        title: "3 LED streetlights offline on Ring Road",
        sub: "NLP Confidence: 94% · Demo Ward 09",
        status: "Assigned"
      },
      hi: {
        short: "लाइटिंग",
        label: "GIS डेमो · स्ट्रीट लाइटिंग",
        title: "रिंग रोड पर 3 LED स्ट्रीटलाइट बंद हैं",
        sub: "NLP सटीकता: 94% · डेमो वार्ड 09",
        status: "कार्य सौंप दिया गया"
      }
    },
    water: {
      en: {
        short: "Water",
        label: "GIS DEMO · WATER SUPPLY",
        title: "Main pipeline leak near Central Park",
        sub: "NLP Confidence: 98% · Demo Ward 02",
        status: "Dispatched"
      },
      hi: {
        short: "जल आपूर्ति",
        label: "GIS डेमो · जल आपूर्ति",
        title: "सेंट्रल पार्क के पास मुख्य पाइपलाइन रिसाव",
        sub: "NLP सटीकता: 98% · डेमो वार्ड 02",
        status: "टीम भेजी गई"
      }
    },
    waste: {
      en: {
        short: "Sanitation",
        label: "GIS DEMO · SANITATION",
        title: "Overflowing smart bin cleared at Market Square",
        sub: "NLP Confidence: 95% · Demo Ward 07",
        status: "Resolved"
      },
      hi: {
        short: "स्वच्छता",
        label: "GIS डेमो · स्वच्छता",
        title: "मार्केट स्क्वायर पर कचरा संग्रहण पूर्ण",
        sub: "NLP सटीकता: 95% · डेमो वार्ड 07",
        status: "समाधान पूर्ण"
      }
    }
  };

  const CHAT_SAMPLES = {
    en: {
      user: "Streetlight has been flickering and off near Sector 14 Metro Gate since last night.",
      ai: "I've understood your report! It looks like a Street Lighting issue near Sector 14 Metro Gate. No duplicate report was found within 150m—ready to submit with your GPS pin.",
      tags: ["Category: Street Lighting", "Language: English", "Similarity: Unique Report"]
    },
    hi: {
      user: "सेक्टर 14 के पास मुख्य सड़क पर बड़ा गड्ढा है और बारिश का पानी भर गया है।",
      ai: "मैंने आपकी शिकायत समझ ली है। यह सड़क मरम्मत (गड्ढा) से संबंधित समस्या है। पास में 1 समान रिपोर्ट मिली है—क्या आप इसे उसी समस्या से जोड़ना चाहेंगे?",
      tags: ["श्रेणी: सड़क एवं गड्ढा", "भाषा: हिंदी", "समानता: 1 निकट रिपोर्ट मिली"]
    }
  };

  function getActiveLang() {
    return window.SmartLocalI18n ? window.SmartLocalI18n.getLanguage() : "en";
  }

  /* 1. Reveal Animations */
  function initScrollReveal() {
    const targets = document.querySelectorAll(".reveal");
    if (!targets.length) return;

    if (!("IntersectionObserver" in window)) {
      targets.forEach((el) => el.classList.add("is-visible"));
      return;
    }

    const observer = new IntersectionObserver(
      (entries, obs) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-visible");
            obs.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.14 }
    );

    targets.forEach((el) => observer.observe(el));
  }

  /* 2. City Insights Smooth Counting Animation */
  function initCounters() {
    const counters = document.querySelectorAll("[data-count-target]");
    if (!counters.length) return;

    const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    function animateValue(el) {
      const target = Number(el.getAttribute("data-count-target")) || 0;
      if (prefersReducedMotion) {
        el.textContent = target.toLocaleString();
        return;
      }

      const duration = 1350;
      const startTime = performance.now();

      function tick(now) {
        const progress = Math.min((now - startTime) / duration, 1);
        const eased = 1 - Math.pow(1 - progress, 3);
        const current = Math.round(eased * target);
        el.textContent = current.toLocaleString();
        if (progress < 1) {
          requestAnimationFrame(tick);
        }
      }

      requestAnimationFrame(tick);
    }

    if (!("IntersectionObserver" in window)) {
      counters.forEach(animateValue);
      return;
    }

    const observer = new IntersectionObserver(
      (entries, obs) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            animateValue(entry.target);
            obs.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.35 }
    );

    counters.forEach((el) => observer.observe(el));
  }

  /* 3. Interactive Smart-City Visual Markers */
  function initCityVisual() {
    const markers = document.querySelectorAll("[data-marker-id]");
    const cardEl = document.querySelector(".city-telemetry-card");
    const labelEl = document.getElementById("telemetry-label");
    const titleEl = document.getElementById("telemetry-title");
    const subEl = document.getElementById("telemetry-sub");
    const statusEl = document.getElementById("telemetry-status");

    if (!markers.length || !labelEl || !titleEl || !subEl || !statusEl) return;

    let activeId = "road";
    let updateTimer = null;

    function updateMarkerLabels(lang) {
      markers.forEach((btn) => {
        const id = btn.getAttribute("data-marker-id");
        const info = (DEMO_MARKERS[id] && DEMO_MARKERS[id][lang]) || DEMO_MARKERS.road.en;
        btn.setAttribute("data-marker-label", info.short);
      });
    }

    function applyTelemetryText(markerId, lang) {
      const entry = (DEMO_MARKERS[markerId] && DEMO_MARKERS[markerId][lang]) || DEMO_MARKERS.road.en;
      labelEl.textContent = entry.label;
      titleEl.textContent = entry.title;
      subEl.textContent = entry.sub;
      statusEl.textContent = entry.status;
    }

    function renderTelemetry(markerId, animate) {
      const lang = getActiveLang();
      updateMarkerLabels(lang);

      markers.forEach((btn) => {
        const isCurrent = btn.getAttribute("data-marker-id") === markerId;
        btn.classList.toggle("is-active", isCurrent);
        btn.setAttribute("aria-pressed", String(isCurrent));
      });

      if (animate && cardEl) {
        if (updateTimer) clearTimeout(updateTimer);
        cardEl.classList.add("is-updating");
        updateTimer = setTimeout(() => {
          applyTelemetryText(markerId, lang);
          cardEl.classList.remove("is-updating");
        }, 120);
      } else {
        applyTelemetryText(markerId, lang);
      }
    }

    function selectMarker(btn) {
      const nextId = btn.getAttribute("data-marker-id") || "road";
      if (nextId === activeId) return;
      activeId = nextId;
      renderTelemetry(activeId, true);
    }

    markers.forEach((btn) => {
      btn.addEventListener("click", () => selectMarker(btn));
      btn.addEventListener("mouseenter", () => selectMarker(btn));
      btn.addEventListener("focus", () => selectMarker(btn));
    });

    window.addEventListener("languageChanged", () => renderTelemetry(activeId, false));
    renderTelemetry(activeId, false);
  }

  /* 4. LocalAI Bilingual Preview Switcher */
  function initLocalAIPreview() {
    const tabs = document.querySelectorAll("[data-chat-sample]");
    const chatBodyEl = document.querySelector(".chat-preview-body");
    const userMsgEl = document.getElementById("chat-user-msg");
    const aiMsgEl = document.getElementById("chat-ai-msg");
    const tagsEl = document.getElementById("chat-ai-tags");

    if (!tabs.length || !userMsgEl || !aiMsgEl || !tagsEl) return;

    let currentSample = getActiveLang();
    let switchTimer = null;

    function applySample(sampleKey) {
      const sample = CHAT_SAMPLES[sampleKey] || CHAT_SAMPLES.en;
      userMsgEl.textContent = sample.user;
      aiMsgEl.textContent = sample.ai;

      tagsEl.innerHTML = "";
      sample.tags.forEach((text) => {
        const span = document.createElement("span");
        span.className = "chat-ai-tag";
        span.textContent = text;
        tagsEl.appendChild(span);
      });
    }

    function renderChatSample(sampleKey, animate) {
      currentSample = sampleKey;

      tabs.forEach((tab) => {
        const isCurrent = tab.getAttribute("data-chat-sample") === sampleKey;
        tab.classList.toggle("is-active", isCurrent);
        tab.setAttribute("aria-selected", String(isCurrent));
      });

      if (animate && chatBodyEl) {
        if (switchTimer) clearTimeout(switchTimer);
        chatBodyEl.classList.add("is-switching");
        switchTimer = setTimeout(() => {
          applySample(sampleKey);
          chatBodyEl.classList.remove("is-switching");
        }, 140);
      } else {
        applySample(sampleKey);
      }
    }

    tabs.forEach((tab) => {
      tab.addEventListener("click", () => {
        const key = tab.getAttribute("data-chat-sample") || "en";
        if (key !== currentSample) {
          renderChatSample(key, true);
        }
      });
    });

    window.addEventListener("languageChanged", (event) => {
      const lang = event.detail && event.detail.lang;
      if (lang === "en" || lang === "hi") {
        renderChatSample(lang, false);
      }
    });

    renderChatSample(currentSample, false);
  }

  /* 5. Homepage City Explorer → GIS Map deep link */
  function initCityExplorer() {
    const form = document.getElementById("home-city-explorer");
    const input = document.getElementById("home-city-search");
    if (!form || !input) return;

    form.addEventListener("submit", (event) => {
      event.preventDefault();
      const city = input.value.trim();
      if (!city) {
        input.focus();
        return;
      }

      const prefix = (window.location.pathname || "").indexOf("/pages/") !== -1 ? "" : "pages/";
      window.location.href = prefix + "map.html?city=" + encodeURIComponent(city);
    });
  }

  /* 6. Feature Card Pointer Sheen */
  function initFeatureCardGlow() {
    if (window.matchMedia("(pointer: coarse)").matches) return;
    const cards = document.querySelectorAll(".feature-card");
    cards.forEach((card) => {
      card.addEventListener("pointermove", (event) => {
        const rect = card.getBoundingClientRect();
        const x = ((event.clientX - rect.left) / rect.width) * 100;
        const y = ((event.clientY - rect.top) / rect.height) * 100;
        card.style.setProperty("--mx", x.toFixed(1) + "%");
        card.style.setProperty("--my", y.toFixed(1) + "%");
      });
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    initScrollReveal();
    initCounters();
    initCityVisual();
    initLocalAIPreview();
    initCityExplorer();
    initFeatureCardGlow();
  });
})();
