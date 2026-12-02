/* ==========================================================================
   AI SMART LOCAL AGENT — Auth Forms (Login / Register)
   ========================================================================== */

(function (global) {
  "use strict";

  var DRAFT_KEY = "ai_smart_local_agent_report_draft";

  function t(key) {
    return global.SmartLocalI18n ? global.SmartLocalI18n.t(key) : key;
  }

  function qs(sel, root) { return (root || document).querySelector(sel); }
  function qsa(sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); }

  function getNext() {
    var params = new URLSearchParams(global.location.search);
    var next = params.get("next");
    if (!next) return null;
    // Only allow local page navigation
    if (/^https?:/i.test(next) || next.indexOf("//") === 0) return null;
    return next;
  }

  function redirectAfterAuth(user) {
    var next = getNext();
    if (next) {
      global.location.href = next;
      return;
    }
    if (user && user.role === "admin") {
      global.location.href = "admin.html";
      return;
    }
    global.location.href = "dashboard.html";
  }

  function showAlert(el, msg, type) {
    if (!el) return;
    el.textContent = msg || "";
    el.className = "form-alert " + (type === "info" ? "form-alert--info" : type === "success" ? "form-alert--success" : "form-alert--error");
    el.hidden = !msg;
  }

  function clearAlert(el) { showAlert(el, "", "error"); }

  function setBusy(btn, busy, busyKey, idleKey) {
    if (!btn) return;
    btn.disabled = !!busy;
    btn.setAttribute("aria-busy", busy ? "true" : "false");
    var label = btn.querySelector("[data-btn-label]");
    var key = busy ? busyKey : idleKey;
    if (label) {
      label.textContent = t(key);
      label.setAttribute("data-i18n", key);
    } else {
      btn.textContent = t(key);
    }
  }

  function validEmail(email) {
    return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(String(email || "").trim());
  }

  function wirePasswordToggles() {
    qsa("[data-password-toggle]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var id = btn.getAttribute("data-password-toggle");
        var input = id ? document.getElementById(id) : null;
        if (!input) return;
        var show = input.type === "password";
        input.type = show ? "text" : "password";
        btn.textContent = show ? t("auth_hide_password") : t("auth_show_password");
        btn.setAttribute("aria-pressed", show ? "true" : "false");
        btn.setAttribute("aria-label", show ? t("auth_hide_password") : t("auth_show_password"));
      });
    });
  }

  function wireAlreadyAuth() {
    if (!global.SmartSession || !global.SmartSession.isAuthenticated()) return;
    var note = qs("#auth-session-note");
    if (!note) return;
    var user = global.SmartSession.getUser() || {};
    var name = String(user.full_name || user.email || "").replace(/</g, "&lt;");
    var dashHref = user.role === "admin" ? "admin.html" : "dashboard.html";
    var dashKey = user.role === "admin" ? "nav_admin" : "nav_dashboard";
    note.hidden = false;
    note.innerHTML =
      '<div><strong>' + name + '</strong> ' + t("auth_already_signed_in") + ' ' +
      '<a href="' + dashHref + '" data-i18n="' + dashKey + '">' + t(dashKey) + '</a> · ' +
      '<a href="#" id="auth-switch-account">' + t("auth_switch_account") + '</a></div>';
    var switchBtn = qs("#auth-switch-account", note);
    if (switchBtn) {
      switchBtn.addEventListener("click", function (e) {
        e.preventDefault();
        global.SmartSession.clearSession();
        note.hidden = true;
        showAlert(qs("#auth-alert"), "", "info");
      });
    }
  }

  function initLogin() {
    var form = qs("#login-form");
    if (!form) return;
    var alertEl = qs("#auth-alert");
    var btn = qs("#login-submit");

    form.addEventListener("submit", async function (e) {
      e.preventDefault();
      clearAlert(alertEl);

      var email = String(qs("#login-email").value || "").trim().toLowerCase();
      var password = String(qs("#login-password").value || "");

      if (!validEmail(email)) {
        showAlert(alertEl, t("auth_error_email"), "error");
        qs("#login-email").focus();
        return;
      }
      if (!password) {
        showAlert(alertEl, t("auth_error_password_required") || t("auth_password_rule"), "error");
        qs("#login-password").focus();
        return;
      }

      setBusy(btn, true, "auth_logging_in", "auth_btn_login");
      try {
        var data = await global.SmartAPI.post("/api/auth/login", { email: email, password: password }, { auth: false });
        global.SmartSession.setSession(data);
        redirectAfterAuth(data.user);
      } catch (err) {
        var msg = (err && err.detail) ? err.detail : (err && err.message ? err.message : "Login failed");
        showAlert(alertEl, msg, "error");
        setBusy(btn, false, "auth_logging_in", "auth_btn_login");
      }
    });
  }

  function initRegister() {
    var form = qs("#register-form");
    if (!form) return;
    var alertEl = qs("#auth-alert");
    var btn = qs("#register-submit");

    form.addEventListener("submit", async function (e) {
      e.preventDefault();
      clearAlert(alertEl);

      var fullName = String(qs("#reg-full-name").value || "").trim();
      var email = String(qs("#reg-email").value || "").trim().toLowerCase();
      var phone = String(qs("#reg-phone").value || "").trim();
      var city = String(qs("#reg-city").value || "").trim() || "Bhopal";
      var ward = String(qs("#reg-ward").value || "").trim();
      var password = String(qs("#reg-password").value || "");
      var confirm = String(qs("#reg-confirm").value || "");

      if (fullName.length < 2) {
        showAlert(alertEl, t("auth_error_name") || "Please enter your full name.", "error");
        qs("#reg-full-name").focus();
        return;
      }
      if (!validEmail(email)) {
        showAlert(alertEl, t("auth_error_email"), "error");
        qs("#reg-email").focus();
        return;
      }
      if (password.length < 8) {
        showAlert(alertEl, t("auth_password_rule"), "error");
        qs("#reg-password").focus();
        return;
      }
      if (password !== confirm) {
        showAlert(alertEl, t("auth_error_mismatch"), "error");
        qs("#reg-confirm").focus();
        return;
      }

      var payload = {
        full_name: fullName,
        email: email,
        password: password,
        city: city
      };
      if (phone) payload.phone = phone;
      if (ward) payload.ward = ward;

      setBusy(btn, true, "auth_creating", "auth_btn_register");
      try {
        var data = await global.SmartAPI.post("/api/auth/register", payload, { auth: false });
        global.SmartSession.setSession(data);
        redirectAfterAuth(data.user);
      } catch (err) {
        var msg = (err && err.detail) ? err.detail : (err && err.message ? err.message : "Registration failed");
        showAlert(alertEl, msg, "error");
        setBusy(btn, false, "auth_creating", "auth_btn_register");
      }
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    wirePasswordToggles();
    wireAlreadyAuth();
    initLogin();
    initRegister();

    global.addEventListener("languageChanged", function () {
      // Refresh dynamic button labels/toggle labels
      qsa("[data-password-toggle]").forEach(function (btn) {
        var id = btn.getAttribute("data-password-toggle");
        var input = id ? document.getElementById(id) : null;
        var show = input && input.type === "text";
        btn.textContent = show ? t("auth_hide_password") : t("auth_show_password");
      });
      wireAlreadyAuth();
    });
  });
})(window);
