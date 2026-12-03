/* ==========================================================================
   AI SMART LOCAL AGENT — Citizen Dashboard Controller
   Signed-in citizens see only their own backend complaints (/mine).
   Guests see only clearly labelled DEMO_COMPLAINTS. The two are never mixed.
   ========================================================================== */

(function () {
  "use strict";

  const PROFILE_STORAGE_KEY = "ai_smart_local_agent_demo_profile";
  const SETTINGS_STORAGE_KEY = "ai_smart_local_agent_demo_settings";

  const DEFAULT_PROFILE = {
    name: "Aarav Sharma",
    email: "aarav.sharma.demo@example.com",
    phone: "+91 98765 43210",
    ward: "Bhopal · Demo Ward 04 (MP Nagar)"
  };

  const CATEGORY_INFO = {
    potholes: { color: "#f59e0b", en: "Potholes", hi: "गड्ढे (Potholes)" },
    garbage: { color: "#10b981", en: "Garbage", hi: "कचरा (Garbage)" },
    water_leakage: { color: "#22d3ee", en: "Water leakage", hi: "पानी रिसाव" },
    drainage: { color: "#a78bfa", en: "Drainage", hi: "जल निकासी" },
    broken_streetlights: { color: "#60a5fa", en: "Broken streetlights", hi: "खराब स्ट्रीटलाइट" },
    other_civic: { color: "#94a3b8", en: "Other civic issues", hi: "अन्य नागरिक समस्याएँ" }
  };

  const STATUS_INFO = {
    submitted: { step: 1, progress: 25, en: "Submitted", hi: "दर्ज" },
    under_review: { step: 2, progress: 40, en: "Under review", hi: "समीक्षाधीन" },
    verified: { step: 3, progress: 60, en: "Verified", hi: "सत्यापित" },
    in_progress: { step: 4, progress: 80, en: "In Progress", hi: "प्रगति में" },
    resolved: { step: 5, progress: 100, en: "Resolved", hi: "समाधान पूर्ण" },
    rejected: { step: 2, progress: 100, en: "Rejected", hi: "खारिज" }
  };

  /* Guest-only, explicitly labelled demonstration records. */
  const DEMO_COMPLAINTS = [
    {
      id: "DEMO-BPL-201",
      category: "potholes",
      date: "2026-11-26",
      status: "in_progress",
      location: { en: "MP Nagar Zone-I Crossing, Bhopal (Demo)", hi: "एमपी नगर ज़ोन-1 चौराहा, भोपाल (डेमो)" },
      description: {
        en: "Sample: Deep pothole cluster slowing evening traffic near Zone-I.",
        hi: "डेमो: ज़ोन-1 के पास शाम के ट्रैफ़िक को धीमा करने वाले गहरे गड्ढे।"
      },
      updates: [
        { date: "2026-11-26 09:15", en: "Report submitted with GPS pin.", hi: "GPS पिन के साथ शिकायत दर्ज।" },
        { date: "2026-11-26 14:30", en: "Verified by AI & assigned to Road Maintenance.", hi: "AI द्वारा सत्यापित एवं सड़क विभाग को सौंपा गया।" },
        { date: "2026-11-27 11:00", en: "Repair crew scheduled for resurfacing.", hi: "मरम्मत टीम को कार्य आवंटित।" }
      ]
    },
    {
      id: "DEMO-BPL-202",
      category: "broken_streetlights",
      date: "2026-11-24",
      status: "resolved",
      location: { en: "VIP Road Lakeside, Bhopal (Demo)", hi: "वीआईपी रोड झील किनारा, भोपाल (डेमो)" },
      description: {
        en: "Sample: Three LED streetlights restored along lakeside stretch.",
        hi: "डेमो: झील किनारे की 3 LED स्ट्रीटलाइट्स की मरम्मत पूर्ण।"
      },
      updates: [
        { date: "2026-11-24 19:20", en: "Report submitted by citizen.", hi: "नागरिक द्वारा शिकायत दर्ज।" },
        { date: "2026-11-25 10:10", en: "Electrical team inspected pole relay.", hi: "विद्युत टीम द्वारा निरीक्षण।" },
        { date: "2026-11-25 17:45", en: "In progress: faulty fuse replaced.", hi: "प्रगति में: खराब फ़्यूज़ बदला गया।" },
        { date: "2026-11-26 18:10", en: "Resolved: All 3 streetlights operational.", hi: "समाधान पूर्ण: सभी 3 लाइटें चालू।" }
      ]
    },
    {
      id: "DEMO-BPL-203",
      category: "water_leakage",
      date: "2026-11-27",
      status: "verified",
      location: { en: "Arera Colony E-4, Bhopal (Demo)", hi: "अरेरा कॉलोनी E-4, भोपाल (डेमो)" },
      description: {
        en: "Sample: Clean water pipeline valve seepage near E-4 park corner.",
        hi: "डेमो: E-4 पार्क कोने के पास पानी पाइपलाइन वॉल्व से रिसाव।"
      },
      updates: [
        { date: "2026-11-27 08:05", en: "Submitted with photo preview.", hi: "फ़ोटो सहित शिकायत दर्ज।" },
        { date: "2026-11-27 12:40", en: "Verified and routed to Water Supply Wing.", hi: "सत्यापित एवं जल प्रदाय विभाग को भेजा गया।" }
      ]
    },
    {
      id: "DEMO-BPL-204",
      category: "garbage",
      date: "2026-11-22",
      status: "resolved",
      location: { en: "New Market Gate 2, Bhopal (Demo)", hi: "न्यू मार्केट गेट 2, भोपाल (डेमो)" },
      description: {
        en: "Sample: Overflowing smart waste bin cleared and sanitized.",
        hi: "डेमो: भरा हुआ कचरा डिब्बा साफ़ कर दिया गया।"
      },
      updates: [
        { date: "2026-11-22 07:45", en: "Submitted via LocalAI.", hi: "LocalAI के माध्यम से दर्ज।" },
        { date: "2026-11-22 09:30", en: "Verified by Sanitation Supervisor.", hi: "स्वच्छता पर्यवेक्षक द्वारा सत्यापित।" },
        { date: "2026-11-22 13:15", en: "Collection truck dispatched.", hi: "सफ़ाई वाहन भेजा गया।" },
        { date: "2026-11-22 15:00", en: "Resolved: Area cleaned.", hi: "समाधान पूर्ण: क्षेत्र स्वच्छ।" }
      ]
    },
    {
      id: "DEMO-BPL-205",
      category: "drainage",
      date: "2026-11-28",
      status: "submitted",
      location: { en: "Hamidia Road Crossing, Bhopal (Demo)", hi: "हमीदिया रोड चौराहा, भोपाल (डेमो)" },
      description: {
        en: "Sample: Stormwater drain silt buildup causing mild waterlogging.",
        hi: "डेमो: नाली में गाद जमा होने से हल्का जलभराव।"
      },
      updates: [
        { date: "2026-11-28 16:20", en: "Submitted and queued for verification.", hi: "दर्ज किया गया, सत्यापन प्रतीक्षारत।" }
      ]
    },
    {
      id: "DEMO-BPL-206",
      category: "potholes",
      date: "2026-11-25",
      status: "in_progress",
      location: { en: "Kolar Road Sector B, Bhopal (Demo)", hi: "कोलार रोड सेक्टर B, भोपाल (डेमो)" },
      description: {
        en: "Sample: Damaged road edge near bus stop.",
        hi: "डेमो: बस स्टॉप के पास उखड़ी सड़क का किनारा।"
      },
      updates: [
        { date: "2026-11-25 10:00", en: "Report submitted.", hi: "शिकायत दर्ज।" },
        { date: "2026-11-25 15:20", en: "Verified by municipal GIS desk.", hi: "GIS डेस्क द्वारा सत्यापित।" },
        { date: "2026-11-26 11:45", en: "Patching work in progress.", hi: "पैचवर्क कार्य प्रगति पर है।" }
      ]
    }
  ];

  function getLang() {
    return window.SmartLocalI18n ? window.SmartLocalI18n.getLanguage() : "en";
  }

  function t(key) {
    return window.SmartLocalI18n ? window.SmartLocalI18n.t(key, getLang()) : key;
  }

  function applyTranslations() {
    if (window.SmartLocalI18n) window.SmartLocalI18n.applyTranslations(getLang());
  }

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function setI18n(node, key) {
    if (!node) return;
    node.setAttribute("data-i18n", key);
    node.textContent = t(key);
  }

  function categoryLabel(category) {
    return CATEGORY_INFO[category] ? t("map_cat_" + category) : (category || "—");
  }

  function statusLabel(status) {
    return STATUS_INFO[status] ? t("dash_status_" + status) : (status || "—");
  }

  function formatDate(value) {
    if (!value) return "—";
    const raw = String(value);
    const parsed = new Date(raw);
    if (!isNaN(parsed.getTime())) return parsed.toISOString().slice(0, 10);
    return raw.slice(0, 10);
  }

  function formatDateTime(value) {
    if (!value) return "—";
    const raw = String(value);
    const parsed = new Date(raw);
    if (!isNaN(parsed.getTime())) {
      return parsed.toLocaleString(getLang() === "hi" ? "hi-IN" : "en-IN", {
        dateStyle: "short",
        timeStyle: "short"
      });
    }
    return raw;
  }

  /* Backend complaint -> shape used by the existing rendering functions. */
  function normalizeComplaint(raw) {
    const item = raw && typeof raw === "object" ? raw : {};
    const status = STATUS_INFO[item.status] ? item.status : "submitted";
    const timeline = Array.isArray(item.timeline) ? item.timeline : [];
    const locationText = [item.address, item.city].filter(Boolean).join(", ") || "—";
    const descriptionText = item.description === undefined || item.description === null
      ? ""
      : String(item.description);

    return {
      id: String(item.id || ""),
      title: String(item.title || item.id || ""),
      category: CATEGORY_INFO[item.category] ? item.category : "",
      status: status,
      priority: String(item.priority || "medium"),
      date: formatDate(item.created_at),
      location: { en: locationText, hi: locationText },
      description: { en: descriptionText, hi: descriptionText },
      updates: timeline.map((entry) => {
        const note = String((entry && entry.note) || t("dash_status_" + (
          entry && STATUS_INFO[entry.status] ? entry.status : "submitted"
        )));
        return {
          date: formatDateTime(entry && (entry.at || entry.date)),
          en: note,
          hi: note
        };
      }),
      images: Array.isArray(item.images) ? item.images : [],
      lat: item.lat,
      lng: item.lng,
      is_demo: Boolean(item.is_demo),
      raw: item
    };
  }

  document.addEventListener("DOMContentLoaded", () => {
    /* Elements */
    const tabButtons = document.querySelectorAll("[data-dash-tab]");
    const panels = {
      overview: document.getElementById("panel-overview"),
      complaints: document.getElementById("panel-complaints"),
      tracking: document.getElementById("panel-tracking"),
      profile: document.getElementById("panel-profile")
    };

    const greetingNameEl = document.getElementById("citizen-greeting-name");
    const backendPill = document.getElementById("backend-status-pill");
    const backendText = document.getElementById("backend-status-text");
    const dataBanner = document.getElementById("dash-data-banner");
    const dataBadge = document.getElementById("dash-data-badge");
    const dataNotice = document.getElementById("dash-data-notice");
    const chartCatBadge = document.getElementById("chart-cat-badge");
    const chartRateBadge = document.getElementById("chart-rate-badge");

    /* Overview */
    const statTotal = document.getElementById("stat-total");
    const statPending = document.getElementById("stat-pending");
    const statProgress = document.getElementById("stat-progress");
    const statResolved = document.getElementById("stat-resolved");
    const barChartEl = document.getElementById("category-bar-chart");
    const donutRingEl = document.getElementById("donut-ring");
    const donutPercentEl = document.getElementById("donut-percent");
    const donutLegendEl = document.getElementById("donut-legend");

    /* Complaints */
    const searchInput = document.getElementById("complaint-search");
    const catFilter = document.getElementById("complaint-cat-filter");
    const statusFilter = document.getElementById("complaint-status-filter");
    const tbodyEl = document.getElementById("complaints-tbody");
    const emptyEl = document.getElementById("complaints-empty");

    /* Tracking */
    const trackingSelect = document.getElementById("tracking-select");
    const trackingSummary = document.getElementById("tracking-summary");
    const timelineFill = document.getElementById("timeline-bar-fill");
    const timelineSteps = document.getElementById("timeline-steps");
    const updatesList = document.getElementById("tracking-updates-list");

    /* Profile */
    const profileForm = document.getElementById("profile-form");
    const editProfileBtn = document.getElementById("edit-profile-btn");
    const cancelProfileBtn = document.getElementById("cancel-profile-btn");
    const profileActions = document.getElementById("profile-form-actions");
    const profileToast = document.getElementById("profile-toast");
    const nameInput = document.getElementById("profile-name");
    const emailInput = document.getElementById("profile-email");
    const phoneInput = document.getElementById("profile-phone");
    const wardInput = document.getElementById("profile-ward");
    const settingEmail = document.getElementById("setting-email");
    const settingSms = document.getElementById("setting-sms");
    const settingAi = document.getElementById("setting-ai");

    /* Modal */
    const modalEl = document.getElementById("complaint-modal");
    const modalTitleEl = document.getElementById("modal-title");
    const modalBadgeEl = document.getElementById("modal-data-badge");
    const modalBodyEl = document.getElementById("modal-body");
    const modalCloseBtn = document.getElementById("modal-close-btn");
    const modalDismissBtn = document.getElementById("modal-dismiss-btn");
    const modalTrackBtn = document.getElementById("modal-track-btn");

    /* Track by ID */
    const trackForm = document.getElementById("track-id-form");
    const trackInput = document.getElementById("track-id-input");
    const trackResult = document.getElementById("track-id-result");

    let activeComplaints = DEMO_COMPLAINTS.slice();
    let dataMode = "demo";
    let selectedTrackingId = DEMO_COMPLAINTS[0].id;
    let modalComplaintId = null;
    let currentUser = null;
    let currentProfile = { ...DEFAULT_PROFILE };
    let lastTrack = null;
    let toastTimer = null;

    /* -------------------------------------------------------------------
       1. Backend health (informational only; never used as complaint data)
       ------------------------------------------------------------------- */
    async function checkBackendHealth() {
      if (!backendPill || !backendText) return;
      const lang = getLang();
      try {
        if (!window.SmartAPI) throw new Error("API unavailable");
        const data = await window.SmartAPI.get("/api/health", { auth: false });
        backendPill.classList.add("is-online");
        backendPill.classList.remove("is-offline");
        backendText.textContent = data.gemini_configured
          ? (lang === "hi" ? "FastAPI ऑनलाइन · Gemini सक्रिय" : "FastAPI Online · Gemini Active")
          : (lang === "hi" ? "FastAPI ऑनलाइन · लोकल NLP फ़ॉलबैक" : "FastAPI Online · Local NLP Fallback");
      } catch (_) {
        backendPill.classList.add("is-offline");
        backendPill.classList.remove("is-online");
        backendText.textContent = lang === "hi" ? "FastAPI ऑफ़लाइन · डेमो मोड" : "FastAPI Offline · Demo Mode";
      }
    }

    /* -------------------------------------------------------------------
       2. Data mode / status banner
       ------------------------------------------------------------------- */
    function setDataMode(mode) {
      dataMode = mode;
      const live = mode === "live";
      const badgeKey = live ? "dash_live_badge" : "dash_demo_badge";
      const noticeKey = mode === "live" ? "dash_live_notice"
        : mode === "error" ? "dash_error"
        : mode === "loading" ? "common_loading"
        : "dash_guest_notice";

      [dataBadge, chartCatBadge, chartRateBadge].forEach((badge) => {
        if (!badge) return;
        badge.hidden = mode === "error" || mode === "loading";
        setI18n(badge, badgeKey);
      });
      setI18n(dataNotice, noticeKey);
      if (dataBanner) dataBanner.setAttribute("data-state", mode);
    }

    function updateGreeting() {
      if (!greetingNameEl) return;
      if (currentUser) {
        const full = String(currentUser.full_name || currentUser.email || "").trim();
        greetingNameEl.textContent = full.split(/\s+/)[0] || DEFAULT_PROFILE.name;
      } else {
        greetingNameEl.textContent = currentProfile.name || DEFAULT_PROFILE.name;
      }
    }

    function loadComplaints() {
      currentUser = window.SmartSession && window.SmartSession.isAuthenticated()
        ? window.SmartSession.getUser()
        : null;

      syncProfileAndSettings();
      updateGreeting();

      if (!currentUser) {
        activeComplaints = DEMO_COMPLAINTS.slice();
        selectedTrackingId = activeComplaints.length ? activeComplaints[0].id : null;
        setDataMode("demo");
        renderAll();
        return;
      }

      activeComplaints = [];
      selectedTrackingId = null;
      setDataMode("loading");
      renderAll();

      if (!window.SmartAPI) {
        setDataMode("error");
        renderAll();
        return;
      }

      window.SmartAPI.get("/api/complaints/mine").then((payload) => {
        const items = payload && Array.isArray(payload.items) ? payload.items : [];
        activeComplaints = items.map(normalizeComplaint);
        selectedTrackingId = activeComplaints.length ? activeComplaints[0].id : null;
        setDataMode("live");
        renderAll();
      }).catch(() => {
        /* On failure show an error, never silently swap in demo records. */
        activeComplaints = [];
        selectedTrackingId = null;
        setDataMode("error");
        renderAll();
      });
    }

    function renderAll() {
      renderOverview();
      renderComplaintsTable();
      populateTrackingSelect();
      renderTracking();
      renderTrackResult();
    }

    /* -------------------------------------------------------------------
       3. Tab switching
       ------------------------------------------------------------------- */
    function switchTab(tabName) {
      tabButtons.forEach((btn) => {
        const active = btn.getAttribute("data-dash-tab") === tabName;
        btn.classList.toggle("is-active", active);
        btn.setAttribute("aria-selected", String(active));
      });

      Object.entries(panels).forEach(([key, panel]) => {
        if (!panel) return;
        const active = key === tabName;
        panel.classList.toggle("is-active", active);
        panel.hidden = !active;
      });
    }

    tabButtons.forEach((btn) => {
      btn.addEventListener("click", () => switchTab(btn.getAttribute("data-dash-tab")));
    });

    /* -------------------------------------------------------------------
       4. Overview stats & charts
       ------------------------------------------------------------------- */
    function renderOverview() {
      const lang = getLang();
      const total = activeComplaints.length;
      const pending = activeComplaints.filter((c) =>
        c.status === "submitted" || c.status === "under_review" || c.status === "verified"
      ).length;
      const progress = activeComplaints.filter((c) => c.status === "in_progress").length;
      const resolved = activeComplaints.filter((c) => c.status === "resolved").length;

      if (statTotal) statTotal.textContent = String(total);
      if (statPending) statPending.textContent = String(pending);
      if (statProgress) statProgress.textContent = String(progress);
      if (statResolved) statResolved.textContent = String(resolved);

      if (barChartEl) {
        barChartEl.innerHTML = "";
        Object.entries(CATEGORY_INFO).forEach(([catKey, meta]) => {
          const count = activeComplaints.filter((c) => c.category === catKey).length;
          const pct = total > 0 ? Math.round((count / total) * 100) : 0;
          const row = el("div", "bar-row");
          const metaRow = el("div", "bar-row-meta");
          metaRow.appendChild(el("span", "", t("map_cat_" + catKey) || meta[lang] || meta.en));
          metaRow.appendChild(el("strong", "", count + " (" + pct + "%)"));
          row.appendChild(metaRow);
          const track = el("div", "bar-track");
          const fill = el("div", "bar-fill");
          fill.style.width = pct + "%";
          fill.style.background = meta.color;
          track.appendChild(fill);
          row.appendChild(track);
          barChartEl.appendChild(row);
        });
      }

      const resolvedPct = total > 0 ? Math.round((resolved / total) * 100) : 0;
      const circumference = 2 * Math.PI * 54;
      if (donutRingEl) donutRingEl.style.strokeDashoffset = String(circumference * (1 - resolvedPct / 100));
      if (donutPercentEl) donutPercentEl.textContent = `${resolvedPct}%`;
      if (donutLegendEl) {
        donutLegendEl.innerHTML =
          `<span class="legend-item"><span class="legend-dot" style="background:#10b981"></span>${t("dash_chart_resolved_label")}: ${resolved}</span>` +
          `<span class="legend-item"><span class="legend-dot" style="background:#22d3ee"></span>${t("dash_status_in_progress")}: ${progress}</span>` +
          `<span class="legend-item"><span class="legend-dot" style="background:#f59e0b"></span>${t("dash_stat_pending")}: ${pending}</span>`;
      }
    }

    /* -------------------------------------------------------------------
       5. My complaints table + filters
       ------------------------------------------------------------------- */
    function renderComplaintsTable() {
      if (!tbodyEl || !emptyEl) return;
      const q = (searchInput ? searchInput.value : "").trim().toLowerCase();
      const cat = catFilter ? catFilter.value : "all";
      const st = statusFilter ? statusFilter.value : "all";

      const filtered = activeComplaints.filter((item) => {
        const catOk = cat === "all" || item.category === cat;
        const stOk = st === "all" || item.status === st;
        const textBlob = `${item.id} ${item.title} ${item.location.en} ${item.location.hi} ${item.description.en} ${item.description.hi}`.toLowerCase();
        return catOk && stOk && (!q || textBlob.includes(q));
      });

      tbodyEl.innerHTML = "";

      if (filtered.length === 0) {
        const key = dataMode === "error" ? "dash_error"
          : dataMode === "loading" ? "common_loading"
          : dataMode === "live" && activeComplaints.length === 0 ? "dash_no_data"
          : "dash_no_results";
        setI18n(emptyEl, key);
        emptyEl.classList.remove("is-hidden");
      } else {
        emptyEl.classList.add("is-hidden");
      }

      filtered.forEach((item) => {
        const tr = el("tr");
        const idCell = el("td", "id-mono", item.id);
        if (item.is_demo) idCell.appendChild(el("span", "dash-demo-badge", t("dash_demo_badge")));
        tr.appendChild(idCell);

        const catLabel = categoryLabel(item.category);
        const stLabel = statusLabel(item.status);

        tr.appendChild(el("td", "", catLabel));
        tr.appendChild(el("td", "", item.date));
        tr.appendChild(el("td", "", item.location[getLang()] || item.location.en));

        const statusCell = el("td");
        statusCell.appendChild(el("span", "status-pill status-pill--" + item.status, stLabel));
        tr.appendChild(statusCell);

        const actionCell = el("td");
        const trackBtn = el("button", "btn btn-secondary btn-sm", t("dash_view_btn"));
        trackBtn.type = "button";
        trackBtn.setAttribute("data-track-id", item.id);
        actionCell.appendChild(trackBtn);
        tr.appendChild(actionCell);

        tr.addEventListener("click", (e) => {
          const button = e.target && e.target.closest ? e.target.closest("[data-track-id]") : null;
          if (button) {
            e.stopPropagation();
            selectedTrackingId = item.id;
            renderTracking();
            switchTab("tracking");
            return;
          }
          openDetailModal(item);
        });

        tbodyEl.appendChild(tr);
      });
    }

    if (searchInput) searchInput.addEventListener("input", renderComplaintsTable);
    if (catFilter) catFilter.addEventListener("change", renderComplaintsTable);
    if (statusFilter) statusFilter.addEventListener("change", renderComplaintsTable);

    /* -------------------------------------------------------------------
       6. Detailed complaint modal
       ------------------------------------------------------------------- */
    function openDetailModal(item) {
      if (!modalEl || !modalTitleEl || !modalBodyEl) return;
      modalComplaintId = item.id;
      modalTitleEl.textContent = item.id;
      setI18n(modalBadgeEl, item.is_demo ? "dash_demo_badge" : "dash_live_badge");

      modalBodyEl.innerHTML = "";
      const rows = [
        ["dash_col_id", item.id],
        ["dash_col_category", categoryLabel(item.category)],
        ["dash_col_date", item.date],
        ["dash_col_location", item.location[getLang()] || item.location.en],
        ["dash_col_status", statusLabel(item.status)]
      ];
      rows.forEach(([key, value]) => {
        const line = el("div");
        line.appendChild(el("strong", "", t(key) + ": "));
        line.appendChild(document.createTextNode(value || "—"));
        modalBodyEl.appendChild(line);
      });

      const desc = el("div");
      desc.appendChild(el("strong", "", t("report_field_desc") + ": "));
      desc.appendChild(document.createTextNode(item.description[getLang()] || item.description.en || "—"));
      modalBodyEl.appendChild(desc);

      if (item.images && item.images.length) {
        const images = el("div", "admin-detail-images");
        item.images.forEach((url) => {
          if (!url) return;
          const img = el("img");
          img.setAttribute("src", String(url));
          img.setAttribute("alt", String(item.title || item.id));
          img.addEventListener("error", () => { img.style.display = "none"; });
          images.appendChild(img);
        });
        modalBodyEl.appendChild(images);
      }

      modalEl.classList.remove("is-hidden");
    }

    function closeDetailModal() {
      if (modalEl) modalEl.classList.add("is-hidden");
    }

    if (modalCloseBtn) modalCloseBtn.addEventListener("click", closeDetailModal);
    if (modalDismissBtn) modalDismissBtn.addEventListener("click", closeDetailModal);
    if (modalEl) {
      modalEl.addEventListener("click", (e) => {
        if (e.target === modalEl) closeDetailModal();
      });
    }
    if (modalTrackBtn) {
      modalTrackBtn.addEventListener("click", () => {
        if (modalComplaintId) {
          selectedTrackingId = modalComplaintId;
          renderTracking();
        }
        closeDetailModal();
        switchTab("tracking");
      });
    }

    /* -------------------------------------------------------------------
       7. Complaint tracking timeline
       ------------------------------------------------------------------- */
    function populateTrackingSelect() {
      if (!trackingSelect) return;
      trackingSelect.innerHTML = "";
      activeComplaints.forEach((item) => {
        const option = el("option", "", `${item.id} · ${categoryLabel(item.category)}`);
        option.value = item.id;
        trackingSelect.appendChild(option);
      });
      if (selectedTrackingId) trackingSelect.value = selectedTrackingId;
    }

    function renderTracking() {
      const item = activeComplaints.find((c) => c.id === selectedTrackingId);
      if (!item) {
        if (trackingSummary) setI18n(trackingSummary, dataMode === "error" ? "dash_error" : "dash_no_data");
        if (timelineFill) timelineFill.style.width = "0%";
        if (timelineSteps) timelineSteps.innerHTML = "";
        if (updatesList) updatesList.innerHTML = "";
        return;
      }

      if (trackingSelect) trackingSelect.value = item.id;
      const statusMeta = STATUS_INFO[item.status] || STATUS_INFO.submitted;
      const locLabel = item.location[getLang()] || item.location.en;
      if (trackingSummary) trackingSummary.textContent = `${item.id} · ${locLabel} · ${item.date}`;
      if (timelineFill) timelineFill.style.width = `${statusMeta.progress}%`;

      if (timelineSteps) {
        const stages = ["submitted", "verified", "in_progress", "resolved"];
        timelineSteps.innerHTML = "";
        stages.forEach((key, idx) => {
          const done = idx + 1 <= statusMeta.step;
          const div = el("div", "timeline-step" + (done ? " is-done" : ""));
          const doneLabel = getLang() === "hi" ? "पूर्ण / सक्रिय" : "Completed / Active";
          const pendingLabel = getLang() === "hi" ? "प्रतीक्षारत" : "Pending";
          div.appendChild(el("div", "timeline-step-title", `${idx + 1}. ${t("dash_status_" + key)}`));
          div.appendChild(el("div", "timeline-step-date", done ? doneLabel : pendingLabel));
          timelineSteps.appendChild(div);
        });
      }

      if (updatesList) {
        updatesList.innerHTML = "";
        item.updates.slice().reverse().forEach((update) => {
          const li = el("li", "update-item");
          li.appendChild(el("div", "update-item-time", update.date));
          li.appendChild(document.createTextNode(update[getLang()] || update.en));
          updatesList.appendChild(li);
        });
        if (!item.updates.length) {
          const li = el("li", "update-item", t("dash_no_data"));
          updatesList.appendChild(li);
        }
      }
    }

    if (trackingSelect) {
      trackingSelect.addEventListener("change", () => {
        selectedTrackingId = trackingSelect.value;
        renderTracking();
      });
    }

    /* -------------------------------------------------------------------
       8. Track by ID
       ------------------------------------------------------------------- */
    function renderTrackResult() {
      if (!trackResult) return;
      trackResult.innerHTML = "";
      if (!lastTrack) {
        trackResult.classList.add("is-hidden");
        return;
      }
      trackResult.classList.remove("is-hidden");

      if (lastTrack.kind === "error") {
        trackResult.textContent = t(lastTrack.key);
        return;
      }

      const item = lastTrack.item;
      trackResult.appendChild(el("div", "track-result-title", item.title || item.id));
      const rows = [
        ["dash_col_id", item.id],
        ["dash_col_category", categoryLabel(item.category)],
        ["dash_col_date", item.date]
      ];
      rows.forEach(([key, value]) => {
        const row = el("div", "track-result-row");
        row.appendChild(el("strong", "", t(key) + ": "));
        row.appendChild(document.createTextNode(value || "—"));
        trackResult.appendChild(row);
      });

      const statusRow = el("div", "track-result-row");
      statusRow.appendChild(el("strong", "", t("dash_col_status") + ": "));
      statusRow.appendChild(el("span", "status-pill status-pill--" + item.status, statusLabel(item.status)));
      trackResult.appendChild(statusRow);

      if (item.id) {
        const link = el("a", "track-result-link", t("dash_qa_map"));
        link.href = "map.html?highlight=" + encodeURIComponent(item.id);
        trackResult.appendChild(link);
      }
    }

    async function trackById() {
      const id = trackInput ? trackInput.value.trim() : "";
      if (!id || !window.SmartAPI) {
        lastTrack = { kind: "error", key: id ? "dash_error" : "dash_no_data" };
        renderTrackResult();
        return;
      }

      if (trackResult) {
        trackResult.classList.remove("is-hidden");
        trackResult.textContent = t("common_loading");
      }

      try {
        const data = await window.SmartAPI.get(
          "/api/complaints/" + encodeURIComponent(id),
          { auth: false }
        );
        if (!data || typeof data !== "object" || !data.id) {
          lastTrack = { kind: "error", key: "dash_no_data" };
        } else {
          lastTrack = { kind: "result", item: normalizeComplaint(data) };
        }
      } catch (error) {
        lastTrack = {
          kind: "error",
          key: error && error.status === 404 ? "dash_no_data" : "dash_error"
        };
      }
      renderTrackResult();
    }

    if (trackForm) {
      trackForm.addEventListener("submit", (event) => {
        event.preventDefault();
        trackById();
      });
    }
    /* -------------------------------------------------------------------
       9. Citizen profile & settings
       ------------------------------------------------------------------- */
    function profileFromUser(user) {
      const full = String(user.full_name || user.email || DEFAULT_PROFILE.name);
      return {
        name: full,
        email: String(user.email || ""),
        phone: String(user.phone || ""),
        ward: [user.city, user.ward].filter(Boolean).join(" · ")
      };
    }

    function loadProfile() {
      try {
        const raw = localStorage.getItem(PROFILE_STORAGE_KEY);
        return raw ? { ...DEFAULT_PROFILE, ...JSON.parse(raw) } : { ...DEFAULT_PROFILE };
      } catch (_) {
        return { ...DEFAULT_PROFILE };
      }
    }

    function applyProfileToUI(profile) {
      if (greetingNameEl) {
        greetingNameEl.textContent = currentUser
          ? (String(profile.name).split(/\s+/)[0] || DEFAULT_PROFILE.name)
          : profile.name;
      }
      if (nameInput) nameInput.value = profile.name || "";
      if (emailInput) emailInput.value = profile.email || "";
      if (phoneInput) phoneInput.value = profile.phone || "";
      if (wardInput) wardInput.value = profile.ward || "";
    }

    function setProfileEditing(editing) {
      [nameInput, emailInput, phoneInput, wardInput].forEach((input) => {
        if (!input) return;
        input.disabled = !editing || (currentUser && input === emailInput);
      });
      if (profileActions) profileActions.classList.toggle("is-hidden", !editing);
      if (editProfileBtn) editProfileBtn.classList.toggle("is-hidden", editing);
    }

    function showProfileToast(message) {
      if (!profileToast) return;
      profileToast.textContent = message;
      profileToast.classList.remove("is-hidden");
      if (toastTimer) window.clearTimeout(toastTimer);
      toastTimer = window.setTimeout(() => profileToast.classList.add("is-hidden"), 3200);
    }

    function loadSettings() {
      const prefs = currentUser && currentUser.prefs && typeof currentUser.prefs === "object"
        ? currentUser.prefs
        : null;
      let values = { email: true, sms: true, ai: true };
      if (prefs) {
        values = {
          email: prefs.notify_email !== false,
          sms: prefs.notify_sms !== false,
          ai: prefs.ai_assist !== false
        };
      } else {
        try {
          const raw = localStorage.getItem(SETTINGS_STORAGE_KEY);
          if (raw) values = { ...values, ...JSON.parse(raw) };
        } catch (_) {}
      }
      if (settingEmail) settingEmail.checked = Boolean(values.email);
      if (settingSms) settingSms.checked = Boolean(values.sms);
      if (settingAi) settingAi.checked = Boolean(values.ai);
    }

    function saveSettingsLocally() {
      try {
        localStorage.setItem(SETTINGS_STORAGE_KEY, JSON.stringify({
          email: settingEmail ? settingEmail.checked : true,
          sms: settingSms ? settingSms.checked : true,
          ai: settingAi ? settingAi.checked : true
        }));
      } catch (_) {}
    }

    function syncProfileAndSettings() {
      currentProfile = currentUser ? profileFromUser(currentUser) : loadProfile();
      applyProfileToUI(currentProfile);
      setProfileEditing(false);
      loadSettings();
    }

    if (editProfileBtn) editProfileBtn.addEventListener("click", () => setProfileEditing(true));

    if (cancelProfileBtn) {
      cancelProfileBtn.addEventListener("click", () => {
        applyProfileToUI(currentProfile);
        setProfileEditing(false);
      });
    }

    if (profileForm) {
      profileForm.addEventListener("submit", (event) => {
        event.preventDefault();
        const nextProfile = {
          name: (nameInput && nameInput.value.trim()) || currentProfile.name,
          email: currentUser ? currentProfile.email : (emailInput && emailInput.value.trim()) || currentProfile.email,
          phone: (phoneInput && phoneInput.value.trim()) || "",
          ward: (wardInput && wardInput.value.trim()) || ""
        };

        if (currentUser && window.SmartAPI) {
          const payload = {
            full_name: nextProfile.name,
            phone: nextProfile.phone,
            ward: nextProfile.ward,
            notify_email: Boolean(settingEmail && settingEmail.checked),
            notify_sms: Boolean(settingSms && settingSms.checked),
            ai_assist: Boolean(settingAi && settingAi.checked)
          };

          if (editProfileBtn) editProfileBtn.disabled = true;
          window.SmartAPI.patch("/api/auth/me", payload).then(() => {
            const localPatch = {
              full_name: payload.full_name,
              phone: payload.phone,
              ward: payload.ward,
              prefs: {
                notify_email: payload.notify_email,
                notify_sms: payload.notify_sms,
                ai_assist: payload.ai_assist
              }
            };
            currentUser = window.SmartSession.updateUser(localPatch) || { ...currentUser, ...localPatch };
            currentProfile = profileFromUser(currentUser);
            saveSettingsLocally();
            applyProfileToUI(currentProfile);
            setProfileEditing(false);
            if (editProfileBtn) editProfileBtn.disabled = false;
            showProfileToast(getLang() === "hi" ? "प्रोफ़ाइल सहेजी गई।" : "Profile saved.");
          }).catch(() => {
            if (editProfileBtn) editProfileBtn.disabled = false;
            showProfileToast(t("dash_error"));
          });
          return;
        }

        /* Guest: keep the clearly-labelled localStorage fallback. */
        currentProfile = nextProfile;
        try {
          localStorage.setItem(PROFILE_STORAGE_KEY, JSON.stringify(currentProfile));
        } catch (_) {}
        applyProfileToUI(currentProfile);
        setProfileEditing(false);
        showProfileToast(getLang() === "hi"
          ? "डेमो प्रोफ़ाइल स्थानीय रूप से सहेजी गई।"
          : "Demo profile saved locally in your browser.");
      });
    }

    [settingEmail, settingSms, settingAi].forEach((checkbox) => {
      if (checkbox) checkbox.addEventListener("change", saveSettingsLocally);
    });

    /* -------------------------------------------------------------------
       10. Language + auth changes
       ------------------------------------------------------------------- */
    window.addEventListener("languageChanged", () => {
      checkBackendHealth();
      setDataMode(dataMode);
      renderOverview();
      renderComplaintsTable();
      populateTrackingSelect();
      renderTracking();
      renderTrackResult();
      if (modalComplaintId && modalEl && !modalEl.classList.contains("is-hidden")) {
        const item = activeComplaints.find((c) => c.id === modalComplaintId);
        if (item) openDetailModal(item);
      }
    });

    if (window.SmartSession && window.SmartSession.onAuthChange) {
      window.SmartSession.onAuthChange(() => loadComplaints());
    }

    /* Initial render. A cached token is revalidated so an expired/revoked
       session cannot keep showing live data; guests keep the labelled demo. */
    (async function bootstrap() {
      if (window.SmartSession && window.SmartSession.isAuthenticated()) {
        await window.SmartSession.validateSession();
      }
      checkBackendHealth();
      loadComplaints();
    })();
  });
})();
