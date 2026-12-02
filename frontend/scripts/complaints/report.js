/* ==========================================================================
   AI SMART LOCAL AGENT — Complaint Report Form
   ========================================================================== */

(function (global) {
  "use strict";

  var DRAFT_KEY = "ai_smart_local_agent_report_draft";
  var MAX_IMAGES = 4;
  var MAX_IMAGE_BYTES = 5 * 1024 * 1024;
  var ALLOWED_TYPES = { "image/jpeg": true, "image/png": true, "image/webp": true };
  var DEFAULT_LAT = 23.2599;
  var DEFAULT_LNG = 77.4126;

  var state = {
    images: [], // {file, url, id}
    pickerMap: null,
    pickerMarker: null,
    pickerLat: DEFAULT_LAT,
    pickerLng: DEFAULT_LNG,
    submitting: false
  };

  function t(key) {
    return global.SmartLocalI18n ? global.SmartLocalI18n.t(key) : key;
  }
  function qs(sel, root) { return (root || document).querySelector(sel); }
  function qsa(sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); }

  function showAlert(msg, type) {
    var el = qs("#report-alert");
    if (!el) return;
    el.textContent = msg || "";
    el.className = "form-alert " + (type === "info" ? "form-alert--info" : type === "success" ? "form-alert--success" : "form-alert--error");
    el.hidden = !msg;
    if (msg) {
      try { el.scrollIntoView({ behavior: "smooth", block: "nearest" }); } catch (_) { el.scrollIntoView(); }
    }
  }
  function clearAlert() { showAlert("", "error"); }

  function setBusy(btn, busy, busyKey, idleKey) {
    if (!btn) return;
    btn.disabled = !!busy;
    btn.setAttribute("aria-busy", busy ? "true" : "false");
    var label = btn.querySelector("[data-btn-label]");
    if (label) {
      label.textContent = t(busy ? busyKey : idleKey);
      label.setAttribute("data-i18n", busy ? busyKey : idleKey);
    }
  }

  function parseCoord(v, fallback) {
    var n = parseFloat(v);
    return isFinite(n) ? n : fallback;
  }

  function getLatLng() {
    return {
      lat: parseCoord(qs("#report-lat").value, DEFAULT_LAT),
      lng: parseCoord(qs("#report-lng").value, DEFAULT_LNG)
    };
  }

  function setLatLng(lat, lng) {
    var latInput = qs("#report-lat");
    var lngInput = qs("#report-lng");
    if (latInput) latInput.value = Number(lat).toFixed(6);
    if (lngInput) lngInput.value = Number(lng).toFixed(6);
  }

  function applyQueryParams() {
    var params = new URLSearchParams(global.location.search);
    var lat = parseFloat(params.get("lat"));
    var lng = parseFloat(params.get("lng"));
    if (isFinite(lat) && isFinite(lng)) {
      setLatLng(lat, lng);
    }
  }

  function updateCharCounter() {
    var desc = qs("#report-desc-input");
    var countEl = qs("#desc-count");
    var counter = qs("#desc-counter");
    if (!desc || !countEl) return;
    var len = String(desc.value || "").length;
    countEl.textContent = String(len);
    if (counter) counter.classList.toggle("is-limit", len > 0 && len < 15);
  }

  function updateGuestNotice() {
    var notice = qs("#guest-notice");
    var authed = global.SmartSession && global.SmartSession.isAuthenticated();
    if (notice) notice.hidden = !!authed;
  }

  /* ---------------------------------------------------------------------- */
  /* Draft save/restore for login redirect                                    */
  /* ---------------------------------------------------------------------- */
  function saveDraft() {
    try {
      var draft = {
        title: qs("#report-title-input").value || "",
        description: qs("#report-desc-input").value || "",
        category: qs("#report-category").value || "potholes",
        address: qs("#report-address").value || "",
        city: qs("#report-city").value || "Bhopal",
        lat: qs("#report-lat").value || String(DEFAULT_LAT),
        lng: qs("#report-lng").value || String(DEFAULT_LNG)
      };
      global.sessionStorage.setItem(DRAFT_KEY, JSON.stringify(draft));
    } catch (_) {}
  }

  function restoreDraft() {
    try {
      var raw = global.sessionStorage.getItem(DRAFT_KEY);
      if (!raw) return;
      var draft = JSON.parse(raw);
      if (!draft || typeof draft !== "object") return;
      if (draft.title) qs("#report-title-input").value = draft.title;
      if (draft.description) qs("#report-desc-input").value = draft.description;
      if (draft.category) qs("#report-category").value = draft.category;
      if (draft.address) qs("#report-address").value = draft.address;
      if (draft.city) qs("#report-city").value = draft.city;
      if (draft.lat) qs("#report-lat").value = draft.lat;
      if (draft.lng) qs("#report-lng").value = draft.lng;
      global.sessionStorage.removeItem(DRAFT_KEY);
      updateCharCounter();
    } catch (_) {}
  }

  /* ---------------------------------------------------------------------- */
  /* GPS                                                                      */
  /* ---------------------------------------------------------------------- */
  function setGpsStatus(msg, cls) {
    var el = qs("#gps-status");
    if (!el) return;
    el.textContent = msg || "";
    el.className = "gps-status" + (cls ? " " + cls : "");
  }

  function initGps() {
    var btn = qs("#gps-btn");
    if (!btn) return;
    btn.addEventListener("click", function () {
      clearAlert();
      if (!navigator.geolocation) {
        setGpsStatus("Geolocation is not supported by this browser.", "is-error");
        return;
      }
      btn.disabled = true;
      setGpsStatus("Requesting location permission...", "");
      navigator.geolocation.getCurrentPosition(
        function (pos) {
          btn.disabled = false;
          var lat = pos.coords.latitude;
          var lng = pos.coords.longitude;
          setLatLng(lat, lng);
          setGpsStatus("Location updated from GPS.", "is-ok");
          if (state.pickerMarker && state.pickerMap) {
            state.pickerLat = lat;
            state.pickerLng = lng;
            state.pickerMarker.setLatLng([lat, lng]);
            state.pickerMap.panTo([lat, lng]);
            updatePickerCoords();
          }
        },
        function (err) {
          btn.disabled = false;
          var msg = "Unable to get your location.";
          if (err && err.code === 1) msg = "Location permission denied. Please allow GPS access or enter coordinates manually.";
          else if (err && err.code === 2) msg = "Location unavailable. Please enter coordinates manually.";
          else if (err && err.code === 3) msg = "Location request timed out. Please try again.";
          setGpsStatus(msg, "is-error");
        },
        { enableHighAccuracy: true, timeout: 10000, maximumAge: 60000 }
      );
    });
  }

  /* ---------------------------------------------------------------------- */
  /* Map picker modal                                                         */
  /* ---------------------------------------------------------------------- */
  function updatePickerCoords() {
    var el = qs("#picker-coords");
    if (el) el.textContent = Number(state.pickerLat).toFixed(6) + ", " + Number(state.pickerLng).toFixed(6);
  }

  function ensurePickerMap() {
    if (state.pickerMap || !global.L) return;
    var coords = getLatLng();
    state.pickerLat = coords.lat;
    state.pickerLng = coords.lng;
    var map = global.L.map("picker-map", { zoomControl: true }).setView([state.pickerLat, state.pickerLng], 13);
    global.L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
    }).addTo(map);
    var marker = global.L.marker([state.pickerLat, state.pickerLng], { draggable: true }).addTo(map);
    marker.on("dragend", function () {
      var ll = marker.getLatLng();
      state.pickerLat = ll.lat;
      state.pickerLng = ll.lng;
      updatePickerCoords();
    });
    map.on("click", function (e) {
      state.pickerLat = e.latlng.lat;
      state.pickerLng = e.latlng.lng;
      marker.setLatLng(e.latlng);
      updatePickerCoords();
    });
    state.pickerMap = map;
    state.pickerMarker = marker;
    updatePickerCoords();
  }

  function openPicker() {
    var modal = qs("#map-modal");
    if (!modal) return;
    modal.classList.add("is-open");
    modal.setAttribute("aria-hidden", "false");
    document.body.style.overflow = "hidden";
    ensurePickerMap();
    var coords = getLatLng();
    state.pickerLat = coords.lat;
    state.pickerLng = coords.lng;
    if (state.pickerMarker) state.pickerMarker.setLatLng([coords.lat, coords.lng]);
    if (state.pickerMap) {
      state.pickerMap.setView([coords.lat, coords.lng], state.pickerMap.getZoom() || 13);
      setTimeout(function () { state.pickerMap.invalidateSize(); }, 60);
    }
    updatePickerCoords();
    var closeBtn = qs("#map-modal-close");
    if (closeBtn) closeBtn.focus();
  }

  function closePicker() {
    var modal = qs("#map-modal");
    if (!modal) return;
    modal.classList.remove("is-open");
    modal.setAttribute("aria-hidden", "true");
    document.body.style.overflow = "";
    var btn = qs("#pick-map-btn");
    if (btn) btn.focus();
  }

  function initPicker() {
    var openBtn = qs("#pick-map-btn");
    var closeBtn = qs("#map-modal-close");
    var cancelBtn = qs("#map-modal-cancel");
    var useBtn = qs("#map-modal-use");
    var modal = qs("#map-modal");
    if (openBtn) openBtn.addEventListener("click", openPicker);
    if (closeBtn) closeBtn.addEventListener("click", closePicker);
    if (cancelBtn) cancelBtn.addEventListener("click", closePicker);
    if (useBtn) useBtn.addEventListener("click", function () {
      setLatLng(state.pickerLat, state.pickerLng);
      setGpsStatus("Location selected from map.", "is-ok");
      closePicker();
    });
    if (modal) modal.addEventListener("click", function (e) {
      if (e.target === modal) closePicker();
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && modal && modal.classList.contains("is-open")) closePicker();
    });
  }

  /* ---------------------------------------------------------------------- */
  /* Image uploads                                                            */
  /* ---------------------------------------------------------------------- */
  function revokeImageUrls() {
    state.images.forEach(function (img) {
      try { if (img.url) global.URL.revokeObjectURL(img.url); } catch (_) {}
    });
  }

  function renderPreviews() {
    var wrap = qs("#photo-previews");
    var count = qs("#photo-count");
    if (count) count.textContent = String(state.images.length);
    if (!wrap) return;
    wrap.innerHTML = "";
    state.images.forEach(function (item, idx) {
      var card = document.createElement("div");
      card.className = "photo-card";

      var img = document.createElement("img");
      img.src = item.url;
      img.alt = item.file.name;
      img.loading = "lazy";
      card.appendChild(img);

      var foot = document.createElement("div");
      foot.className = "photo-card-foot";

      var name = document.createElement("span");
      name.className = "photo-card-name";
      name.textContent = item.file.name;
      name.title = item.file.name;
      foot.appendChild(name);

      var remove = document.createElement("button");
      remove.type = "button";
      remove.className = "photo-remove";
      remove.setAttribute("aria-label", t("report_remove_photo") + ": " + item.file.name);
      remove.title = t("report_remove_photo");
      remove.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>';
      remove.addEventListener("click", function () {
        removeImage(idx);
      });
      foot.appendChild(remove);

      card.appendChild(foot);
      wrap.appendChild(card);
    });
  }

  function removeImage(idx) {
    var item = state.images[idx];
    if (item && item.url) {
      try { global.URL.revokeObjectURL(item.url); } catch (_) {}
    }
    state.images.splice(idx, 1);
    renderPreviews();
  }

  function addFiles(fileList) {
    clearAlert();
    var files = Array.prototype.slice.call(fileList || []);
    var errors = [];
    files.forEach(function (file) {
      if (state.images.length >= MAX_IMAGES) {
        errors.push("Maximum " + MAX_IMAGES + " images allowed.");
        return;
      }
      if (!ALLOWED_TYPES[file.type]) {
        errors.push(file.name + ": only JPG, PNG, WEBP allowed.");
        return;
      }
      if (file.size > MAX_IMAGE_BYTES) {
        errors.push(file.name + ": max 5 MB per image.");
        return;
      }
      var exists = state.images.some(function (it) { return it.file.name === file.name && it.file.size === file.size; });
      if (exists) return;
      state.images.push({ file: file, url: global.URL.createObjectURL(file), id: String(Date.now()) + Math.random() });
    });
    if (errors.length) showAlert(errors[0], "error");
    renderPreviews();
  }

  function initUploads() {
    var input = qs("#report-images");
    if (!input) return;
    input.addEventListener("change", function () {
      addFiles(input.files);
      input.value = "";
    });
  }

  /* ---------------------------------------------------------------------- */
  /* AI classify                                                              */
  /* ---------------------------------------------------------------------- */
  function initAiClassify() {
    var btn = qs("#ai-classify-btn");
    var result = qs("#ai-result");
    if (!btn) return;
    btn.addEventListener("click", async function () {
      clearAlert();
      var title = String(qs("#report-title-input").value || "").trim();
      var desc = String(qs("#report-desc-input").value || "").trim();
      var text = (title + " " + desc).trim();
      if (text.length < 8) {
        showAlert("Please enter a title or description before classifying.", "error");
        return;
      }
      btn.disabled = true;
      btn.setAttribute("aria-busy", "true");
      if (result) { result.hidden = true; result.textContent = ""; }
      try {
        var data = await global.SmartAPI.post("/api/ai/classify", { text: text }, { auth: false });
        var category = data && data.category ? data.category : null;
        var confidence = data && typeof data.confidence === "number" ? data.confidence : null;
        if (category) {
          var sel = qs("#report-category");
          if (sel) sel.value = category;
          if (result) {
            var pct = confidence !== null ? " (" + Math.round(confidence * 100) + "%)" : "";
            result.innerHTML = "<strong>" + t("report_ai_result") + ":</strong> " + escapeHtml(categoryLabel(category)) + escapeHtml(pct);
            result.hidden = false;
          }
        } else {
          if (result) { result.textContent = "No suggestion available."; result.hidden = false; }
        }
      } catch (err) {
        var msg = (err && err.detail) ? err.detail : "AI classification unavailable. You can still select a category manually.";
        if (result) { result.textContent = msg; result.hidden = false; }
      } finally {
        btn.disabled = false;
        btn.setAttribute("aria-busy", "false");
      }
    });
  }

  function categoryLabel(cat) {
    var map = {
      potholes: t("map_cat_potholes"),
      garbage: t("map_cat_garbage"),
      water_leakage: t("map_cat_water_leakage"),
      drainage: t("map_cat_drainage"),
      broken_streetlights: t("map_cat_broken_streetlights"),
      other_civic: t("map_cat_other_civic")
    };
    return map[cat] || cat;
  }

  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  /* ---------------------------------------------------------------------- */
  /* Submit                                                                   */
  /* ---------------------------------------------------------------------- */
  function validateForm() {
    var title = String(qs("#report-title-input").value || "").trim();
    var desc = String(qs("#report-desc-input").value || "").trim();
    var lat = parseFloat(qs("#report-lat").value);
    var lng = parseFloat(qs("#report-lng").value);
    var city = String(qs("#report-city").value || "").trim();

    if (title.length < 8) return { ok: false, msg: "Title must be at least 8 characters.", focus: "#report-title-input" };
    if (desc.length < 15) return { ok: false, msg: "Description must be at least 15 characters.", focus: "#report-desc-input" };
    if (!isFinite(lat) || lat < -90 || lat > 90) return { ok: false, msg: "Please provide a valid latitude.", focus: "#report-lat" };
    if (!isFinite(lng) || lng < -180 || lng > 180) return { ok: false, msg: "Please provide a valid longitude.", focus: "#report-lng" };
    if (!city) return { ok: false, msg: "City is required.", focus: "#report-city" };
    return { ok: true };
  }

  function showSuccess(complaint) {
    var formWrap = qs("#report-form-wrap");
    var success = qs("#report-success");
    var hero = qs(".report-hero-card");
    if (formWrap) formWrap.hidden = true;
    if (hero) hero.hidden = true;
    if (success) success.hidden = false;

    var id = complaint && (complaint.id || complaint.tracking_id || complaint.complaint_id) ? (complaint.id || complaint.tracking_id || complaint.complaint_id) : "—";
    var idEl = qs("#success-tracking-id");
    if (idEl) idEl.textContent = String(id);

    var mapLink = qs("#success-map-link");
    if (mapLink) mapLink.href = "map.html?highlight=" + encodeURIComponent(String(id));

    try { global.sessionStorage.removeItem(DRAFT_KEY); } catch (_) {}
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  async function submitReport(e) {
    e.preventDefault();
    clearAlert();

    var validation = validateForm();
    if (!validation.ok) {
      showAlert(validation.msg, "error");
      if (validation.focus) { var f = qs(validation.focus); if (f) f.focus(); }
      return;
    }

    if (!global.SmartSession || !global.SmartSession.isAuthenticated()) {
      saveDraft();
      global.location.href = "login.html?next=" + encodeURIComponent("report.html" + global.location.search);
      return;
    }

    var btn = qs("#report-submit-btn");
    setBusy(btn, true, "report_submitting", "report_btn_submit");
    state.submitting = true;

    try {
      var fd = new FormData();
      fd.append("title", String(qs("#report-title-input").value || "").trim());
      fd.append("description", String(qs("#report-desc-input").value || "").trim());
      fd.append("category", String(qs("#report-category").value || "potholes"));
      fd.append("lat", String(parseFloat(qs("#report-lat").value)));
      fd.append("lng", String(parseFloat(qs("#report-lng").value)));
      fd.append("address", String(qs("#report-address").value || "").trim());
      fd.append("city", String(qs("#report-city").value || "Bhopal").trim());
      state.images.forEach(function (item) {
        fd.append("images", item.file, item.file.name);
      });

      var data = await global.SmartAPI.upload("/api/complaints/upload", fd);
      showSuccess(data || {});
    } catch (err) {
      var msg = (err && err.detail) ? err.detail : (err && err.message ? err.message : t("report_error"));
      if (err && err.status === 401) {
        saveDraft();
        global.location.href = "login.html?next=" + encodeURIComponent("report.html" + global.location.search);
        return;
      }
      showAlert(msg, "error");
    } finally {
      state.submitting = false;
      setBusy(btn, false, "report_submitting", "report_btn_submit");
    }
  }

  function resetForm() {
    var form = qs("#report-form");
    if (form) form.reset();
    qs("#report-city").value = "Bhopal";
    setLatLng(DEFAULT_LAT, DEFAULT_LNG);
    revokeImageUrls();
    state.images = [];
    renderPreviews();
    clearAlert();
    setGpsStatus("", "");
    var aiResult = qs("#ai-result");
    if (aiResult) { aiResult.hidden = true; aiResult.textContent = ""; }
    updateCharCounter();
    try { global.sessionStorage.removeItem(DRAFT_KEY); } catch (_) {}
  }

  function initForm() {
    var form = qs("#report-form");
    var clearBtn = qs("#report-clear-btn");
    var anotherBtn = qs("#report-another-btn");
    var copyBtn = qs("#copy-tracking-btn");

    if (form) form.addEventListener("submit", submitReport);
    if (clearBtn) clearBtn.addEventListener("click", function () {
      if (global.confirm ? global.confirm("Clear the form?") : true) resetForm();
    });
    if (anotherBtn) anotherBtn.addEventListener("click", function () {
      qs("#report-success").hidden = true;
      var hero = qs(".report-hero-card");
      var formWrap = qs("#report-form-wrap");
      if (hero) hero.hidden = false;
      if (formWrap) formWrap.hidden = false;
      resetForm();
      window.scrollTo({ top: 0, behavior: "smooth" });
    });
    if (copyBtn) copyBtn.addEventListener("click", async function () {
      var id = qs("#success-tracking-id");
      var text = id ? id.textContent : "";
      if (!text || text === "—") return;
      try {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          await navigator.clipboard.writeText(text);
        } else {
          var ta = document.createElement("textarea");
          ta.value = text;
          ta.style.position = "fixed";
          ta.style.opacity = "0";
          document.body.appendChild(ta);
          ta.select();
          document.execCommand("copy");
          document.body.removeChild(ta);
        }
        copyBtn.setAttribute("title", "Copied!");
        setTimeout(function () { copyBtn.setAttribute("title", "Copy tracking ID"); }, 1400);
      } catch (_) {}
    });

    var desc = qs("#report-desc-input");
    if (desc) desc.addEventListener("input", updateCharCounter);
  }

  document.addEventListener("DOMContentLoaded", function () {
    updateGuestNotice();
    applyQueryParams();
    restoreDraft();
    updateCharCounter();
    initGps();
    initPicker();
    initUploads();
    initAiClassify();
    initForm();

    global.addEventListener("authChanged", updateGuestNotice);
    global.addEventListener("languageChanged", function () {
      renderPreviews(); // refresh aria labels
      updateCharCounter();
    });
  });
})(window);
