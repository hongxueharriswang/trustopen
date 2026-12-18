(function () {
  'use strict';

  function init() {
    const ribbon = document.querySelector('.health-ribbon');
    if (!ribbon) return;

    const SPEED      = 28;    // px / second
    const EDGE_PAUSE = 600;   // ms at each end before reversing

    let dir       = 1;
    let lastTime  = 0;
    let rafId     = null;
    let pausedUntil = 0;

    const canScroll = () => ribbon.scrollWidth > ribbon.clientWidth + 2;

    // Diagnostic — remove after confirming scroll works
    console.log('[health-ribbon]',
      'scrollWidth:', ribbon.scrollWidth,
      'clientWidth:', ribbon.clientWidth,
      'canScroll:',   canScroll());

    function step(time) {
      if (!lastTime) lastTime = time;
      const dt = Math.min((time - lastTime) / 1000, 0.1);
      lastTime = time;

      if (time > pausedUntil) {
        const max = ribbon.scrollWidth - ribbon.clientWidth;
        ribbon.scrollLeft += dir * SPEED * dt;

        if (ribbon.scrollLeft >= max - 1) {
          ribbon.scrollLeft = max;
          dir = -1;
          pausedUntil = time + EDGE_PAUSE;
        } else if (ribbon.scrollLeft <= 1) {
          ribbon.scrollLeft = 0;
          dir = 1;
          pausedUntil = time + EDGE_PAUSE;
        }
      }

      rafId = requestAnimationFrame(step);
    }

    ribbon.addEventListener('mouseenter', () => {(function () {
  'use strict';

  function init() {
    const ribbon = document.querySelector('.health-ribbon');
    if (!ribbon) return;

    const SPEED = 28;      // px per second — tune to taste (20 = very slow, 40 = brisk)
    const EDGE_PAUSE = 600; // ms to pause at each end before reversing

    let dir = 1;
    let lastTime = 0;
    let rafId = null;
    let pausedUntil = 0;

    const canScroll = () => ribbon.scrollWidth > ribbon.clientWidth + 2;

    function step(time) {
      if (!lastTime) lastTime = time;
      const dt = Math.min((time - lastTime) / 1000, 0.1); // clamp on tab-switch
      lastTime = time;

      if (time > pausedUntil) {
        const max = ribbon.scrollWidth - ribbon.clientWidth;
        ribbon.scrollLeft += dir * SPEED * dt;

        if (ribbon.scrollLeft >= max - 1) {
          ribbon.scrollLeft = max;
          dir = -1;
          pausedUntil = time + EDGE_PAUSE;
        } else if (ribbon.scrollLeft <= 1) {
          ribbon.scrollLeft = 0;
          dir = 1;
          pausedUntil = time + EDGE_PAUSE;
        }
      }

      rafId = requestAnimationFrame(step);
    }

    ribbon.addEventListener('mouseenter', () => {
      if (!canScroll()) return;
      lastTime = 0;
      if (!rafId) rafId = requestAnimationFrame(step);
    });

    ribbon.addEventListener('mouseleave', () => {
      if (rafId) {
        cancelAnimationFrame(rafId);
        rafId = null;
      }
    });

    // If the user scrolls manually (wheel, trackpad, keyboard), sync
    // the timer so the next frame doesn't jump.
    ribbon.addEventListener('scroll', () => {
      lastTime = 0;
    }, { passive: true });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
      if (!canScroll()) return;
      lastTime = 0;
      if (!rafId) rafId = requestAnimationFrame(step);
    });

    ribbon.addEventListener('mouseleave', () => {
      if (rafId) { cancelAnimationFrame(rafId); rafId = null; }
    });

    ribbon.addEventListener('scroll', () => { lastTime = 0; }, { passive: true });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();