/* ==========================================================================
   AI SMART LOCAL AGENT — Shared FastAPI Client
   No secrets are stored here. JWT tokens are read from SmartSession.
   ========================================================================== */

(function (global) {
  "use strict";

  function resolveBaseUrl() {
    // config.js is loaded first; it reads SMART_API_BASE_URL / meta tag and
    // falls back to same-origin in production. No key or secret lives here.
    var config = global.SMART_CONFIG || {};
    return typeof config.apiBaseUrl === "string" ? config.apiBaseUrl.replace(/\/+$/, "") : "";
  }

  class ApiError extends Error {
    constructor(message, status, detail, errors, requestId) {
      super(message || "API request failed");
      this.name = "ApiError";
      this.status = status || 0;
      this.detail = detail || message || "";
      this.errors = Array.isArray(errors) ? errors : [];
      this.requestId = requestId || "";
    }
  }

  function errorMessage(error) {
    if (!error) return "Request failed";
    if (Array.isArray(error.errors) && error.errors.length) {
      var first = error.errors[0];
      if (first && first.message) return String(first.message);
    }
    if (error.message) return String(error.message);
    if (typeof error.detail === "string" && error.detail) return error.detail;
    return "Request failed";
  }

  function token() {
    return global.SmartSession ? global.SmartSession.getToken() : null;
  }

  async function request(path, options) {
    var opts = options || {};
    var method = (opts.method || "GET").toUpperCase();
    var headers = Object.assign({ Accept: "application/json" }, opts.headers || {});
    var body = opts.body;
    var init = { method: method, headers: headers };

    if (opts.signal) init.signal = opts.signal;
    if (opts.keepalive) init.keepalive = true;

    if (body !== undefined && body !== null) {
      if (body instanceof FormData || body instanceof Blob || typeof body === "string") {
        init.body = body;
      } else {
        headers["Content-Type"] = "application/json";
        init.body = JSON.stringify(body);
      }
    }

    var useAuth = opts.auth !== false;
    if (useAuth) {
      var jwt = token();
      if (jwt) headers.Authorization = "Bearer " + jwt;
    }

    var config = global.SMART_CONFIG || {};
    if (config.filePreview) {
      /* Do not send a request that browsers will block from an opaque origin.
         Show one actionable message instead of a CORS console error. */
      throw new ApiError(
        "Open the app through http://127.0.0.1:8080/index.html (bash scripts/start_local.sh). A Finder file:// origin cannot call the backend under the browser's CORS rules.",
        0,
        "unsupported_origin"
      );
    }

    var url = resolveBaseUrl() + (path.charAt(0) === "/" ? path : "/" + path);
    var response;
    try {
      response = await fetch(url, init);
    } catch (err) {
      if (err && err.name === "AbortError") throw err;
      throw new ApiError(
        "Cannot connect to the FastAPI backend. Start it with: cd backend && .venv/bin/uvicorn app.main:app --reload",
        0,
        "network_error"
      );
    }

    var payload = null;
    var raw = await response.text();
    if (raw) {
      try {
        payload = JSON.parse(raw);
      } catch (_) {
        payload = raw;
      }
    }

    if (!response.ok) {
      var detail =
        payload && typeof payload === "object" && payload.detail
          ? payload.detail
          : "Request failed (" + response.status + ")";
      if (typeof detail !== "string") {
        try {
          detail = JSON.stringify(detail);
        } catch (_) {
          detail = "Validation error";
        }
      }
      var errors = payload && typeof payload === "object" && Array.isArray(payload.errors)
        ? payload.errors
        : [];
      var requestId = response.headers.get("X-Request-ID") || "";
      if (response.status === 401 && global.SmartSession) {
        global.SmartSession.clearSession();
      }
      throw new ApiError(detail, response.status, detail, errors, requestId);
    }

    return payload;
  }

  function get(path, opts) {
    return request(path, Object.assign({ method: "GET" }, opts || {}));
  }

  function post(path, body, opts) {
    return request(path, Object.assign({ method: "POST", body: body }, opts || {}));
  }

  function patch(path, body, opts) {
    return request(path, Object.assign({ method: "PATCH", body: body }, opts || {}));
  }

  function del(path, opts) {
    return request(path, Object.assign({ method: "DELETE" }, opts || {}));
  }

  function upload(path, formData, opts) {
    return request(path, Object.assign({ method: "POST", body: formData }, opts || {}));
  }

  global.SmartAPI = {
    baseUrl: resolveBaseUrl(),
    request: request,
    get: get,
    post: post,
    patch: patch,
    del: del,
    upload: upload,
    ApiError: ApiError,
    errorMessage: errorMessage
  };
})(window);
