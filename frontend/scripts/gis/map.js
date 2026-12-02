/* ==========================================================================
   AI SMART LOCAL AGENT — Interactive Leaflet & OpenStreetMap GIS Controller
   Clearly labelled synthetic demo markers + live FastAPI GeoJSON complaints
   ========================================================================== */

(function () {
  "use strict";

  const FALLBACK_CITIES = {
    "bhopal, madhya pradesh, india": { lat: 23.2599, lng: 77.4126, label: "Bhopal, Madhya Pradesh" },
    "bhopal": { lat: 23.2599, lng: 77.4126, label: "Bhopal, Madhya Pradesh" },
    "indore, madhya pradesh, india": { lat: 22.7196, lng: 75.8577, label: "Indore, Madhya Pradesh" },
    "indore": { lat: 22.7196, lng: 75.8577, label: "Indore, Madhya Pradesh" },
    "new delhi, india": { lat: 28.6139, lng: 77.209, label: "New Delhi, India" },
    "delhi": { lat: 28.6139, lng: 77.209, label: "New Delhi, India" },
    "mumbai, maharashtra, india": { lat: 19.076, lng: 72.8777, label: "Mumbai, Maharashtra" },
    "mumbai": { lat: 19.076, lng: 72.8777, label: "Mumbai, Maharashtra" }
  };

  function getLang() {
    return window.SmartLocalI18n ? window.SmartLocalI18n.getLanguage() : "en";
  }

  function t(key) {
    return window.SmartLocalI18n ? window.SmartLocalI18n.t(key) : key;
  }

  function escapeHtml(text) {
    return String(text)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  document.addEventListener("DOMContentLoaded", () => {
    const mapContainer = document.getElementById("civic-map");
    if (!mapContainer || typeof L === "undefined" || !window.SmartLocalDemoGIS) return;

    const { BHOPAL_CENTER, CATEGORY_META, STATUS_META, DEMO_COMPLAINTS } = window.SmartLocalDemoGIS;
    const queryParams = new URLSearchParams(window.location.search || "");

    const state = {
      category: "all",
      status: "all",
      selectedLatLng: null,
      /* Raw GeoJSON features from GET /api/gis/complaints (never fabricated). */
      liveFeatures: [],
      liveMarkersById: {},
      highlightId: (queryParams.get("highlight") || "").trim(),
      offlineNoticeShown: false
    };

    /* 1. Initialize Leaflet Map centered on Bhopal, Madhya Pradesh, India */
    const map = L.map("civic-map", {
      center: [BHOPAL_CENTER.lat, BHOPAL_CENTER.lng],
      zoom: BHOPAL_CENTER.zoom,
      zoomControl: false,
      attributionControl: true
    });

    L.control.zoom({ position: "bottomright" }).addTo(map);

    mapContainer.classList.add("is-osm-inverted");

    const osmLayer = L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19,
      crossOrigin: false,
      referrerPolicy: "strict-origin-when-cross-origin",
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a> contributors'
    }).addTo(map);

    let osmErrorCount = 0;
    let fallbackActive = false;

    osmLayer.on("tileerror", () => {
      osmErrorCount += 1;
      if (!fallbackActive && osmErrorCount >= 4) {
        fallbackActive = true;
        map.removeLayer(osmLayer);
        mapContainer.classList.remove("is-osm-inverted");

        L.tileLayer("https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png", {
          maxZoom: 19,
          subdomains: "abcd",
          attribution:
            '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a> contributors &copy; <a href="https://carto.com/attributions" target="_blank" rel="noopener">CARTO</a>'
        }).addTo(map);

        const lang = getLang();
        showToast(
          lang === "hi"
            ? "OpenStreetMap टाइल उपलब्ध नहीं होने के कारण CARTO Dark मैप पर स्विच किया गया।"
            : "OpenStreetMap tiles returned an error (e.g. 403/network). Switched to compliant CARTO Dark (OSM data).",
          false
        );
      }
    });

    const markersLayer = L.layerGroup().addTo(map);
    let selectedMarker = null;
    let userLocationMarker = null;
    let toastTimer = null;

    /* DOM References */
    const panelEl = document.getElementById("map-panel");
    const panelToggleBtn = document.getElementById("map-filters-toggle");
    const panelCloseBtn = document.getElementById("map-panel-close");
    const categoryGroup = document.getElementById("category-filters");
    const statusGroup = document.getElementById("status-filters");
    const resultsCountEl = document.getElementById("map-results-count");
    const resetFiltersBtn = document.getElementById("reset-filters-btn");
    const searchForm = document.getElementById("city-search-form");
    const searchInput = document.getElementById("city-search-input");
    const searchStatusEl = document.getElementById("city-search-status");
    const presetButtons = document.querySelectorAll("[data-city-preset]");
    const centerBhopalBtn = document.getElementById("center-bhopal-btn");
    const locateMeBtn = document.getElementById("locate-me-btn");
    const clickHintEl = document.getElementById("map-click-hint");
    const selectedCardEl = document.getElementById("selected-location-card");
    const selectedCoordsEl = document.getElementById("selected-location-coords");
    const reportSelectedBtn = document.getElementById("report-selected-btn");
    const clearSelectedBtn = document.getElementById("clear-selected-btn");
    const toastEl = document.getElementById("map-toast");

    function showToast(message, isError) {
      if (!toastEl) return;
      toastEl.textContent = message;
      toastEl.classList.toggle("is-error", Boolean(isError));
      toastEl.classList.remove("is-hidden");
      if (toastTimer) clearTimeout(toastTimer);
      toastTimer = setTimeout(() => {
        toastEl.classList.add("is-hidden");
      }, 4200);
    }

    if (window.location.protocol === "file:") {
      const lang = getLang();
      showToast(
        lang === "hi"
          ? "कृपया OpenStreetMap टाइल्स के लिए पेज को http://localhost सर्वर से खोलें।"
          : "Opened via file:// — serve over http://localhost so OpenStreetMap receives a Referer header.",
        true
      );
    }

    function setPanelCollapsed(collapsed) {
      if (!panelEl || !panelToggleBtn) return;
      panelEl.classList.toggle("is-collapsed", collapsed);
      panelToggleBtn.setAttribute("aria-expanded", String(!collapsed));
    }

    /* Collapse panel initially on smaller screens so the map is unobstructed */
    if (window.innerWidth <= 860) {
      setPanelCollapsed(true);
    }

    if (panelToggleBtn) {
      panelToggleBtn.addEventListener("click", () => {
        const isCollapsed = panelEl.classList.contains("is-collapsed");
        setPanelCollapsed(!isCollapsed);
      });
    }

    if (panelCloseBtn) {
      panelCloseBtn.addEventListener("click", () => setPanelCollapsed(true));
    }

    /* 2. Build Marker Icon & Popup Content */
    function createComplaintIcon(category, isLive) {
      const safeCategory = escapeHtml(category || "unknown");
      const liveAttr = isLive ? ' data-live="true"' : "";
      const liveClass = isLive ? " gis-marker--live" : "";
      const liveStyle = isLive ? ' style="outline:2px solid #ffffff;outline-offset:3px;"' : "";

      return L.divIcon({
        className: "gis-marker-wrap",
        html:
          `<div class="gis-marker gis-marker--${safeCategory}${liveClass}"${liveAttr}>` +
            `<span class="gis-marker-pulse"></span>` +
            `<span class="gis-marker-core"${liveStyle}></span>` +
          `</div>`,
        iconSize: [26, 26],
        iconAnchor: [13, 13],
        popupAnchor: [0, -14]
      });
    }

    function categoryLabel(category, lang) {
      const meta = CATEGORY_META[category];
      if (meta && meta[lang]) return meta[lang];
      const key = "map_cat_" + category;
      const translated = t(key);
      return translated !== key ? translated : category;
    }

    function statusLabel(status, lang) {
      const meta = STATUS_META[status];
      if (meta && meta[lang]) return meta[lang];
      const key = "dash_status_" + status;
      const translated = t(key);
      return translated !== key ? translated : status;
    }

    function priorityLabel(priority) {
      const key = "admin_priority_" + priority;
      const translated = t(key);
      return translated !== key ? translated : priority;
    }

    function buildDemoPopupHtml(item, lang) {
      const catLabel = categoryLabel(item.category, lang);
      const statusText = statusLabel(item.status, lang);
      const desc = (item.description && (item.description[lang] || item.description.en)) || "";

      return (
        `<div class="gis-popup">` +
          `<div class="gis-popup-top">` +
            `<span class="gis-popup-category">${escapeHtml(catLabel)}</span>` +
            `<span class="gis-popup-demo">${escapeHtml(t("common_demo_badge"))}</span>` +
          `</div>` +
          `<p class="gis-popup-desc">${escapeHtml(desc)}</p>` +
          `<div class="gis-popup-meta">` +
            `<span class="gis-popup-status gis-popup-status--${escapeHtml(item.status)}">${escapeHtml(statusText)}</span>` +
            `<span class="gis-popup-date">${escapeHtml(item.date || "")}</span>` +
          `</div>` +
        `</div>`
      );
    }

    function buildLivePopupHtml(props, lang) {
      const catLabel = categoryLabel(props.category, lang);
      const statusText = statusLabel(props.status, lang);
      const priorityText = priorityLabel(props.priority);
      const detailHref = "dashboard.html?complaint=" + encodeURIComponent(String(props.id || ""));
      const createdAt = String(props.created_at || "");

      return (
        `<div class="gis-popup gis-popup--live">` +
          `<div class="gis-popup-top">` +
            `<span class="gis-popup-category">${escapeHtml(catLabel)}</span>` +
            `<span class="gis-popup-live" data-live="true">${escapeHtml(t("common_live_badge"))}</span>` +
          `</div>` +
          `<h3 class="gis-popup-title">${escapeHtml(props.title || "")}</h3>` +
          `<p class="gis-popup-desc">${escapeHtml(props.description || "")}</p>` +
          `<div class="gis-popup-details">` +
            `<div><span>${escapeHtml(t("map_details_priority"))}:</span> ${escapeHtml(priorityText)}</div>` +
            `<div><span>${escapeHtml(t("map_details_reporter"))}:</span> ${escapeHtml(props.city || "")}</div>` +
          `</div>` +
          `<div class="gis-popup-meta">` +
            `<span class="gis-popup-status gis-popup-status--${escapeHtml(props.status || "")}">${escapeHtml(statusText)}</span>` +
            `<span class="gis-popup-date">${escapeHtml(t("dash_col_date"))}: ${escapeHtml(createdAt)}</span>` +
          `</div>` +
          `<a class="gis-popup-detail-link" href="${escapeHtml(detailHref)}" data-i18n="common_view_details">` +
            `${escapeHtml(t("common_view_details"))}` +
          `</a>` +
        `</div>`
      );
    }

    /* 3. Render & Filter Complaint Markers (demo + live) */
    function matchesFilters(category, status) {
      const catMatch = state.category === "all" || category === state.category;
      let statusMatch;
      if (state.status === "all") {
        statusMatch = true;
      } else if (state.status === "reported") {
        /* API contract: "reported" covers submitted + under_review + verified. */
        statusMatch =
          status === "reported" ||
          status === "submitted" ||
          status === "under_review" ||
          status === "verified";
      } else {
        statusMatch = status === state.status;
      }
      return catMatch && statusMatch;
    }

    function validCoordinates(feature) {
      const coords = feature && feature.geometry && feature.geometry.coordinates;
      if (!Array.isArray(coords) || coords.length < 2) return null;
      const lng = Number(coords[0]);
      const lat = Number(coords[1]);
      if (!isFinite(lat) || !isFinite(lng)) return null;
      return { lat: lat, lng: lng };
    }

    function renderMarkers() {
      const lang = getLang();
      markersLayer.clearLayers();
      state.liveMarkersById = {};

      let demoCount = 0;
      DEMO_COMPLAINTS.forEach((item) => {
        if (!matchesFilters(item.category, item.status)) return;
        demoCount += 1;
        const marker = L.marker([item.lat, item.lng], {
          icon: createComplaintIcon(item.category, false),
          title: categoryLabel(item.category, lang)
        });
        marker.bindPopup(buildDemoPopupHtml(item, lang), { maxWidth: 280 });
        marker.addTo(markersLayer);
      });

      let liveCount = 0;
      state.liveFeatures.forEach((feature) => {
        const props = feature.properties || {};
        const coords = validCoordinates(feature);
        if (!coords || !matchesFilters(props.category, props.status)) return;

        liveCount += 1;
        const id = String(props.id || "");
        const marker = L.marker([coords.lat, coords.lng], {
          icon: createComplaintIcon(props.category, true),
          title: String(props.title || categoryLabel(props.category, lang))
        });
        marker.bindPopup(buildLivePopupHtml(props, lang), { maxWidth: 300 });
        marker.addTo(markersLayer);
        if (id) {
          state.liveMarkersById[id] = { marker: marker, lat: coords.lat, lng: coords.lng };
        }
      });

      if (resultsCountEl) {
        resultsCountEl.textContent =
          demoCount + " " + t("map_demo_count") + " · " + liveCount + " " + t("map_real_count");
      }
    }

    function updateFilterButtons(groupEl, attrName, activeValue) {
      if (!groupEl) return;
      groupEl.querySelectorAll(`[${attrName}]`).forEach((btn) => {
        const isActive = btn.getAttribute(attrName) === activeValue;
        btn.classList.toggle("is-active", isActive);
        btn.setAttribute("aria-pressed", String(isActive));
      });
    }

    if (categoryGroup) {
      categoryGroup.addEventListener("click", (event) => {
        const btn = event.target.closest("[data-category]");
        if (!btn) return;
        state.category = btn.getAttribute("data-category") || "all";
        updateFilterButtons(categoryGroup, "data-category", state.category);
        renderMarkers();
      });
    }

    if (statusGroup) {
      statusGroup.addEventListener("click", (event) => {
        const btn = event.target.closest("[data-status]");
        if (!btn) return;
        state.status = btn.getAttribute("data-status") || "all";
        updateFilterButtons(statusGroup, "data-status", state.status);
        renderMarkers();
      });
    }

    if (resetFiltersBtn) {
      resetFiltersBtn.addEventListener("click", () => {
        state.category = "all";
        state.status = "all";
        updateFilterButtons(categoryGroup, "data-category", "all");
        updateFilterButtons(statusGroup, "data-status", "all");
        renderMarkers();
      });
    }

    /* 4. Click-to-Select Complaint Location */
    function setSelectedLocation(lat, lng) {
      state.selectedLatLng = { lat, lng };
      const formatted = `${lat.toFixed(5)}, ${lng.toFixed(5)}`;

      if (selectedMarker) {
        selectedMarker.setLatLng([lat, lng]);
      } else {
        selectedMarker = L.marker([lat, lng], {
          icon: L.divIcon({
            className: "gis-marker-wrap",
            html: '<div class="gis-selected-pin"></div>',
            iconSize: [28, 28],
            iconAnchor: [14, 14]
          })
        }).addTo(map);
      }

      if (selectedCoordsEl) selectedCoordsEl.textContent = formatted;
      if (reportSelectedBtn) {
        reportSelectedBtn.href = `report.html?lat=${encodeURIComponent(lat.toFixed(5))}&lng=${encodeURIComponent(lng.toFixed(5))}`;
      }
      if (selectedCardEl) selectedCardEl.classList.remove("is-hidden");
      if (clickHintEl) clickHintEl.classList.add("is-hidden");
    }

    function clearSelectedLocation() {
      state.selectedLatLng = null;
      if (selectedMarker) {
        map.removeLayer(selectedMarker);
        selectedMarker = null;
      }
      if (selectedCardEl) selectedCardEl.classList.add("is-hidden");
      if (clickHintEl) clickHintEl.classList.remove("is-hidden");
    }

    map.on("click", (event) => {
      setSelectedLocation(event.latlng.lat, event.latlng.lng);
    });

    if (clearSelectedBtn) {
      clearSelectedBtn.addEventListener("click", clearSelectedLocation);
    }

    /* 5. City Search via OpenStreetMap Nominatim (with preset fallback) */
    function setSearchStatus(msg, isError) {
      if (!searchStatusEl) return;
      searchStatusEl.textContent = msg;
      searchStatusEl.classList.toggle("is-error", Boolean(isError));
    }

    async function searchCity(query) {
      const cleaned = query.trim();
      const lang = getLang();
      if (!cleaned) {
        setSearchStatus(lang === "hi" ? "कृपया शहर का नाम लिखें।" : "Please enter a city name.", true);
        return;
      }

      setSearchStatus(lang === "hi" ? "शहर खोजा जा रहा है..." : "Searching city...", false);

      try {
        const url = `https://nominatim.openstreetmap.org/search?format=json&limit=1&q=${encodeURIComponent(cleaned)}`;
        const response = await fetch(url, { headers: { Accept: "application/json" } });
        if (!response.ok) throw new Error("Geocoding failed");
        const results = await response.json();

        if (Array.isArray(results) && results.length > 0) {
          const hit = results[0];
          const lat = Number(hit.lat);
          const lng = Number(hit.lon);
          map.flyTo([lat, lng], 12, { duration: 1.1 });
          setSearchStatus(
            lang === "hi" ? `मैप केंद्रित: ${hit.display_name.split(",")[0]}` : `Centered on ${hit.display_name.split(",")[0]}`,
            false
          );
          return;
        }
        setSearchStatus(lang === "hi" ? "यह शहर नहीं मिला। कृपया दूसरा नाम आज़माएँ।" : "City not found. Try another name.", true);
      } catch (_) {
        const fallback = FALLBACK_CITIES[cleaned.toLowerCase()];
        if (fallback) {
          map.flyTo([fallback.lat, fallback.lng], 12, { duration: 1.1 });
          setSearchStatus(
            lang === "hi" ? `मैप केंद्रित: ${fallback.label}` : `Centered on ${fallback.label}`,
            false
          );
        } else {
          setSearchStatus(
            lang === "hi"
              ? "शहर खोज सेवा अभी उपलब्ध नहीं है। त्वरित शहर बटन आज़माएँ।"
              : "City search unavailable offline. Try a quick city button.",
            true
          );
        }
      }
    }

    if (searchForm) {
      searchForm.addEventListener("submit", (event) => {
        event.preventDefault();
        searchCity(searchInput ? searchInput.value : "");
      });
    }

    presetButtons.forEach((btn) => {
      btn.addEventListener("click", () => {
        const cityQuery = btn.getAttribute("data-city-preset") || "Bhopal";
        if (searchInput) searchInput.value = btn.textContent.trim();
        searchCity(cityQuery);
      });
    });

    if (centerBhopalBtn) {
      centerBhopalBtn.addEventListener("click", () => {
        map.flyTo([BHOPAL_CENTER.lat, BHOPAL_CENTER.lng], BHOPAL_CENTER.zoom, { duration: 1.0 });
        setSearchStatus("", false);
      });
    }

    /* 6. Current Location Button (Requests GPS ONLY on user click) */
    if (locateMeBtn) {
      locateMeBtn.addEventListener("click", () => {
        const lang = getLang();

        if (!("geolocation" in navigator)) {
          showToast(
            lang === "hi"
              ? "आपका ब्राउज़र GPS लोकेशन का समर्थन नहीं करता।"
              : "Geolocation is not supported by your browser.",
            true
          );
          return;
        }

        locateMeBtn.classList.add("is-loading");
        locateMeBtn.disabled = true;

        navigator.geolocation.getCurrentPosition(
          (position) => {
            locateMeBtn.classList.remove("is-loading");
            locateMeBtn.disabled = false;

            const { latitude, longitude } = position.coords;
            map.flyTo([latitude, longitude], 15, { duration: 1.1 });

            if (userLocationMarker) {
              userLocationMarker.setLatLng([latitude, longitude]);
            } else {
              userLocationMarker = L.marker([latitude, longitude], {
                icon: L.divIcon({
                  className: "gis-marker-wrap",
                  html: '<div class="gis-user-pin"></div>',
                  iconSize: [20, 20],
                  iconAnchor: [10, 10]
                })
              }).addTo(map);
            }

            const popupText = lang === "hi" ? "आपका वर्तमान GPS स्थान" : "Your current GPS location";
            userLocationMarker.bindPopup(`<div class="gis-popup"><strong>${popupText}</strong></div>`).openPopup();
            showToast(lang === "hi" ? "वर्तमान स्थान पर मैप केंद्रित किया गया।" : "Centered on your current location.", false);
          },
          (error) => {
            locateMeBtn.classList.remove("is-loading");
            locateMeBtn.disabled = false;

            const denied = error && error.code === 1;
            const msg = denied
              ? (lang === "hi" ? "GPS अनुमति अस्वीकार की गई। कृपया ब्राउज़र सेटिंग जांचें।" : "Location permission denied. Please allow GPS access.")
              : (lang === "hi" ? "वर्तमान स्थान प्राप्त नहीं हो सका।" : "Unable to retrieve your current location.");
            showToast(msg, true);
          },
          { enableHighAccuracy: true, timeout: 10000, maximumAge: 60000 }
        );
      });
    }

    /* 7. Live FastAPI GeoJSON complaints (never faked; demo markers stay labelled) */
    function notifyBackendOffline() {
      if (state.offlineNoticeShown) return;
      state.offlineNoticeShown = true;
      showToast(
        getLang() === "hi"
          ? "लाइव शिकायतें अभी उपलब्ध नहीं हैं — केवल लेबल वाले डेमो मार्कर दिख रहे हैं।"
          : "Live complaints are unavailable right now — showing labelled demo markers only.",
        false
      );
    }

    function focusHighlightedComplaint() {
      const wanted = state.highlightId.toLowerCase();
      if (!wanted) return;

      let target = null;
      state.liveFeatures.forEach((feature) => {
        const id = String((feature.properties || {}).id || "");
        if (id.toLowerCase() === wanted && state.liveMarkersById[id]) {
          target = state.liveMarkersById[id];
        }
      });

      if (!target) return;
      map.flyTo([target.lat, target.lng], 16, { duration: 1.1 });
      target.marker.openPopup();
    }

    async function loadLiveComplaints() {
      if (!window.SmartAPI || typeof window.SmartAPI.get !== "function") {
        notifyBackendOffline();
        return;
      }

      try {
        const payload = await window.SmartAPI.get("/api/gis/complaints", { auth: false });
        const features = payload && Array.isArray(payload.features) ? payload.features : [];

        state.liveFeatures = features.filter((feature) => {
          if (!feature || feature.type !== "Feature") return false;
          const props = feature.properties || {};
          /* Demo records already have their own clearly labelled synthetic markers. */
          if (props.is_demo === true) return false;
          return Boolean(validCoordinates(feature));
        });
      } catch (_) {
        state.liveFeatures = [];
        notifyBackendOffline();
      } finally {
        renderMarkers();
        focusHighlightedComplaint();
      }
    }

    /* ?city= and ?highlight= deep links from the homepage / dashboard. */
    const cityParam = queryParams.get("city");
    if (cityParam) {
      if (searchInput) searchInput.value = cityParam;
      searchCity(cityParam);
    }

    /* Re-render markers & popups when language toggles */
    window.addEventListener("languageChanged", () => {
      renderMarkers();
    });

    renderMarkers();
    loadLiveComplaints();
  });
})();
