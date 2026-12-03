/* ==========================================================================
   AI SMART LOCAL AGENT — Runtime API configuration

   SMART_API_BASE_URL can be baked into this file at deploy time with:
     SMART_API_BASE_URL=https://api.example.com python3 scripts/generate_frontend_config.py

   A <meta name="smart-api-base-url" content="..."> tag is also honoured. When
   neither is set, production uses the same origin (recommended behind a reverse
   proxy), while local development on localhost automatically targets the
   FastAPI dev server on port 8000. No API keys belong in this file.
   ========================================================================== */

(function (global) {
  "use strict";

  var configured = "https://smart-local-agent-api.onrender.com"; // GENERATED from SMART_API_BASE_URL
  var meta = document.querySelector('meta[name="smart-api-base-url"]');
  var fromMeta = meta ? (meta.getAttribute("content") || "").trim() : "";
  var raw = fromMeta || configured;
  var filePreview = Boolean(
    global.location && global.location.protocol && !/^https?:$/.test(global.location.protocol)
  );

  /* A Finder double-click (file://) or isolated file preview has no HTTP origin.
     Point dev API calls at FastAPI, but flag the origin so the client can show a
     clear instruction: browsers/CORS require a localhost HTTP server. */
  if (!raw && filePreview) {
    raw = "http://127.0.0.1:8000";
  }

  if (
    !raw &&
    global.location &&
    /^(localhost|127\.\d+\.\d+\.\d+)$/.test(global.location.hostname) &&
    global.location.port !== "8000"
  ) {
    raw = global.location.protocol + "//" + global.location.hostname + ":8000";
  }

  global.SMART_CONFIG = {
    apiBaseUrl: String(raw || "").replace(/\/+$/, ""),
    filePreview: filePreview
  };

  if (filePreview && typeof document !== "undefined") {
    document.addEventListener("DOMContentLoaded", function () {
      if (document.querySelector(".file-origin-notice")) return;
      var notice = document.createElement("div");
      notice.className = "file-origin-notice";
      notice.setAttribute("role", "alert");
      notice.appendChild(document.createTextNode("Finder/file:// mode is unsupported. Run "));
      var command = document.createElement("code");
      command.textContent = "bash scripts/start_local.sh";
      notice.appendChild(command);
      notice.appendChild(document.createTextNode(
        " and open http://127.0.0.1:8080/index.html. file:// origins are blocked by CORS and map tile referrers."
      ));
      var hindi = document.createElement("div");
      hindi.textContent = "Finder से file:// में खोलना समर्थित नहीं है। कृपया ऊपर दिए गए कमांड से लोकल सर्वर चलाएँ।";
      notice.appendChild(hindi);
      (document.body || document.documentElement).appendChild(notice);
    });
  }
})(window);
