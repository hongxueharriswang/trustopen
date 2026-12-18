/* TrustOpen — top-nav dropdowns (zone switcher, roles manager) */
(function () {
  'use strict';

  function init() {
    const dropdowns = document.querySelectorAll('.to-dropdown');
    if (!dropdowns.length) return;

    function closeAll(except) {
      dropdowns.forEach((d) => {
        if (d === except) return;
        d.classList.remove('is-open');
        const trigger = d.querySelector('.to-dropdown__trigger');
        if (trigger) trigger.setAttribute('aria-expanded', 'false');
      });
    }

    dropdowns.forEach((dropdown) => {
      const trigger = dropdown.querySelector('.to-dropdown__trigger');
      if (!trigger) return;

      trigger.addEventListener('click', (e) => {
        e.stopPropagation();
        const willOpen = !dropdown.classList.contains('is-open');
        closeAll(dropdown);
        dropdown.classList.toggle('is-open', willOpen);
        trigger.setAttribute('aria-expanded', willOpen ? 'true' : 'false');
        // Focus the first interactive element when opening
        if (willOpen) {
          const first = dropdown.querySelector(
            '.to-dropdown__panel a, .to-dropdown__panel button, .to-dropdown__panel summary'
          );
          if (first) first.focus({ preventScroll: true });
        }
      });

      // Escape closes and refocuses trigger
      dropdown.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') {
          dropdown.classList.remove('is-open');
          trigger.setAttribute('aria-expanded', 'false');
          trigger.focus();
        }
      });
    });

    // Click outside closes
    document.addEventListener('click', (e) => {
      if (e.target.closest('.to-dropdown')) return;
      closeAll();
    });

    // Focus leaving the dropdown closes it (Tab-out)
    document.addEventListener('focusin', (e) => {
      if (e.target.closest('.to-dropdown')) return;
      closeAll();
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();