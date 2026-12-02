/* ==========================================================================
   AI SMART LOCAL AGENT — Glass Navbar & Mobile Navigation Controller
   ========================================================================== */

(function () {
  "use strict";

  document.addEventListener("DOMContentLoaded", () => {
    const navbar = document.getElementById("site-navbar");
    const menuBtn = document.getElementById("mobile-menu-btn");
    const drawer = document.getElementById("mobile-drawer");

    function updateNavbarScroll() {
      if (!navbar) return;
      navbar.classList.toggle("navbar--scrolled", window.scrollY > 18);
    }

    updateNavbarScroll();
    window.addEventListener("scroll", updateNavbarScroll, { passive: true });

    if (!menuBtn || !drawer) return;

    function setDrawerOpen(isOpen) {
      drawer.classList.toggle("is-open", isOpen);
      menuBtn.setAttribute("aria-expanded", String(isOpen));
      drawer.setAttribute("aria-hidden", String(!isOpen));
    }

    menuBtn.addEventListener("click", () => {
      const nextState = !drawer.classList.contains("is-open");
      setDrawerOpen(nextState);
    });

    drawer.querySelectorAll("a").forEach((link) => {
      link.addEventListener("click", () => setDrawerOpen(false));
    });

    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && drawer.classList.contains("is-open")) {
        setDrawerOpen(false);
        menuBtn.focus();
      }
    });

    document.addEventListener("click", (event) => {
      if (
        drawer.classList.contains("is-open") &&
        !drawer.contains(event.target) &&
        !menuBtn.contains(event.target)
      ) {
        setDrawerOpen(false);
      }
    });
  });
})();
