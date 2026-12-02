/* ==========================================================================
   AI SMART LOCAL AGENT — Municipal integration status indicator
   Reads the safe public status endpoint. Never sends complaint data and never
   claims an official government partnership.
   ========================================================================== */

(function (global) {
  "use strict";

  var STATUS_KEYS = {
    local_only: "municipal_status_local",
    awaiting_municipal_authorization: "municipal_status_awaiting",
    connected: "municipal_status_connected"
  };

  function translate(key, fallback) {
    if (global.SmartLocalI18n && typeof global.SmartLocalI18n.t === "function") {
      return global.SmartLocalI18n.t(key) || fallback;
    }
    return fallback;
  }

  function paint(state) {
    var nodes = document.querySelectorAll("[data-municipal-status]");
    if (!nodes.length) return;

    var key = STATUS_KEYS[state] || "municipal_status_unknown";
    var fallback = {
      local_only: "Municipal link: Local only",
      awaiting_municipal_authorization: "Municipal link: Awaiting authorization",
      connected: "Municipal link: Connected"
    }[state] || "Municipal link: unavailable";
    var text = translate(key, fallback);

    nodes.forEach(function (node) {
      node.setAttribute("data-state", state || "unknown");
      node.textContent = text;
      node.setAttribute("title", translate("municipal_status_label", "Municipal link"));
    });
  }

  async function refresh() {
    if (!global.SmartAPI || typeof global.SmartAPI.get !== "function") {
      paint("unknown");
      return;
    }
    try {
      var data = await global.SmartAPI.get("/api/municipal/status", { auth: false });
      paint(data && data.status);
    } catch (_) {
      paint("unknown");
    }
  }

  function start() {
    refresh();
    global.addEventListener("languageChanged", refresh);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", start);
  } else {
    start();
  }
})(window);
