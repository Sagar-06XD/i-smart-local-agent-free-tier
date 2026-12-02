/* ==========================================================================
   AI SMART LOCAL AGENT — Shared Authenticated Navigation Slots
   Any element with class "auth-nav-slot" is rendered from the JWT session.
   ========================================================================== */

(function (global) {
  "use strict";

  function prefix() {
    var path = (global.location && global.location.pathname) || "";
    return path.indexOf("/pages/") !== -1 ? "" : "pages/";
  }

  function link(href, key, className) {
    return '<a class="' + className + '" href="' + prefix() + href + '" data-i18n="' + key + '"></a>';
  }

  function render() {
    var slots = document.querySelectorAll(".auth-nav-slot");
    if (!slots.length || !global.SmartSession) return;

    var user = global.SmartSession.getUser();
    var authenticated = global.SmartSession.isAuthenticated();
    var html;

    if (authenticated && user) {
      var displayName = (user.full_name || user.email || "").split(" ")[0];
      html =
        link("dashboard.html", "nav_dashboard", "nav-link") +
        (global.SmartSession.isAdmin() ? link("admin.html", "nav_admin", "nav-link") : "") +
        '<span class="nav-user-chip" title="' +
        String(displayName).replace(/"/g, "&quot;") +
        '">' +
        String(displayName).replace(/</g, "&lt;") +
        "</span>" +
        '<button type="button" class="btn btn-secondary btn-sm" id="auth-logout-btn" data-i18n="nav_logout"></button>';
    } else {
      html = link("login.html", "nav_login", "btn btn-secondary btn-sm") +
        link("register.html", "nav_register", "btn btn-primary btn-sm");
    }

    slots.forEach(function (slot) {
      slot.innerHTML = html;
    });

    var logoutButtons = document.querySelectorAll("#auth-logout-btn");
    Array.prototype.forEach.call(logoutButtons, function (logoutBtn) {
      logoutBtn.addEventListener("click", async function () {
        if (logoutBtn.disabled) return;
        logoutBtn.disabled = true;
        logoutBtn.setAttribute("aria-busy", "true");
        try {
          await global.SmartSession.logout();
        } finally {
          logoutBtn.disabled = false;
          logoutBtn.setAttribute("aria-busy", "false");
        }
      });
    });

    if (global.SmartLocalI18n) {
      global.SmartLocalI18n.applyTranslations(global.SmartLocalI18n.getLanguage());
    }
  }

  document.addEventListener("DOMContentLoaded", render);
  global.addEventListener("authChanged", render);
})(window);
