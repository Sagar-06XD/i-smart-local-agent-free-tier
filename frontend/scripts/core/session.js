/* ==========================================================================
   AI SMART LOCAL AGENT — JWT Session & Role Helpers
   ========================================================================== */

(function (global) {
  "use strict";

  var TOKEN_KEY = "ai_smart_local_agent_token";
  var USER_KEY = "ai_smart_local_agent_user";

  function getToken() {
    try {
      return global.localStorage.getItem(TOKEN_KEY) || null;
    } catch (_) {
      return null;
    }
  }

  function getUser() {
    try {
      var raw = global.localStorage.getItem(USER_KEY);
      return raw ? JSON.parse(raw) : null;
    } catch (_) {
      return null;
    }
  }

  function isAuthenticated() {
    return Boolean(getToken() && getUser());
  }

  function isAdmin() {
    var user = getUser();
    return Boolean(user && user.role === "admin");
  }

  function isTokenExpired() {
    var token = getToken();
    if (!token) return false;
    var parts = token.split(".");
    if (parts.length < 2) return false;
    try {
      var encoded = parts[1].replace(/-/g, "+").replace(/_/g, "/");
      var payload = JSON.parse(global.atob(encoded));
      return typeof payload.exp === "number" && Date.now() >= payload.exp * 1000;
    } catch (_) {
      return false;
    }
  }

  function emit() {
    global.dispatchEvent(
      new CustomEvent("authChanged", {
        detail: { authenticated: isAuthenticated(), user: getUser() }
      })
    );
  }

  function setSession(data) {
    try {
      if (data && data.access_token) global.localStorage.setItem(TOKEN_KEY, data.access_token);
      if (data && data.user) global.localStorage.setItem(USER_KEY, JSON.stringify(data.user));
    } catch (_) {
      /* Storage may be disabled; session remains in-memory for this tab. */
    }
    emit();
  }

  function updateUser(patch) {
    var user = getUser();
    if (!user || !patch) return null;
    var next = Object.assign({}, user, patch);
    try {
      global.localStorage.setItem(USER_KEY, JSON.stringify(next));
    } catch (_) {}
    emit();
    return next;
  }

  function clearSession() {
    try {
      global.localStorage.removeItem(TOKEN_KEY);
      global.localStorage.removeItem(USER_KEY);
    } catch (_) {}
    emit();
  }

  async function logout() {
    /* Revoke the JWT server-side first. Local state is cleared either way so a
       backend outage can never keep a stale token on this device. */
    if (getToken() && global.SmartAPI && typeof global.SmartAPI.post === "function") {
      try {
        await global.SmartAPI.post("/api/auth/logout", undefined, { keepalive: true });
      } catch (_) {
        /* Offline logout still clears the local session below. */
      }
    }
    clearSession();
    var loginPage = resolvePrefix() + "login.html";
    if (global.location && global.location.pathname.indexOf("login.html") === -1) {
      global.location.href = loginPage;
    }
  }

  async function validateSession() {
    if (!getToken() || !isAuthenticated()) {
      clearSession();
      return false;
    }
    /* Expired tokens are discarded locally without a pointless 401 request.
       The server still validates every token on all protected endpoints. */
    if (isTokenExpired()) {
      clearSession();
      return false;
    }
    if (!global.SmartAPI || typeof global.SmartAPI.get !== "function") {
      return true;
    }

    try {
      var profile = await global.SmartAPI.get("/api/auth/me");
      if (profile && typeof profile === "object") {
        var current = getUser();
        if (!current || JSON.stringify(current) !== JSON.stringify(profile)) {
          updateUser(profile);
        }
      }
      return true;
    } catch (error) {
      /* A 401 (expired/revoked token) has already cleared the session. Keep a
         cached session on network or server errors so offline pages still work,
         but never trust it for protected live data if the API rejects it. */
      return error && error.status === 401 ? false : isAuthenticated();
    }
  }

  async function requireValidSession(redirectTo) {
    if (!isAuthenticated()) return requireAuth(redirectTo);
    var valid = await validateSession();
    if (valid) return true;
    return requireAuth(redirectTo);
  }

  function resolvePrefix() {
    var path = (global.location && global.location.pathname) || "";
    return path.indexOf("/pages/") !== -1 ? "" : "pages/";
  }

  function requireAuth(redirectTo) {
    if (isAuthenticated()) return true;
    var target = redirectTo || (resolvePrefix() + "login.html");
    var current = global.location ? global.location.pathname.split("/").pop() : "";
    global.location.href = target + "?next=" + encodeURIComponent(current + global.location.search);
    return false;
  }

  global.SmartSession = {
    TOKEN_KEY: TOKEN_KEY,
    USER_KEY: USER_KEY,
    getToken: getToken,
    getUser: getUser,
    setSession: setSession,
    updateUser: updateUser,
    clearSession: clearSession,
    isAuthenticated: isAuthenticated,
    isAdmin: isAdmin,
    isCitizen: function () {
      return isAuthenticated() && !isAdmin();
    },
    requireAuth: requireAuth,
    validateSession: validateSession,
    requireValidSession: requireValidSession,
    logout: logout,
    onAuthChange: function (cb) {
      if (typeof cb === "function") global.addEventListener("authChanged", cb);
    }
  };
})(window);
