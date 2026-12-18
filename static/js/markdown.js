/* TrustOpen Education — markdown + math + code renderer. */
(function (global) {
  'use strict';
  if (window.marked) {
    marked.setOptions({ gfm: true, breaks: true, headerIds: false, mangle: false });
  }
  const PURIFY = {
    ADD_ATTR: ['target','rel','class'],
    ADD_TAGS: ['math','semantics','annotation','mrow','mi','mo','mn','msup','msub',
               'msubsup','mfrac','msqrt','mroot','mtext','mspace','munder','mover',
               'munderover','mtable','mtr','mtd'],
  };
  const KATEX_DELIMS = [
    { left: '$$', right: '$$', display: true },
    { left: '\\[', right: '\\]', display: true },
    { left: '\\(', right: '\\)', display: false },
    { left: '$',  right: '$',  display: false },
  ];
  function render(container, text, opts) {
    if (!container) return;
    opts = opts || {};
    let html;
    try {
      html = window.marked ? marked.parse(text || '')
                           : String(text || '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/\n/g,'<br>');
    } catch (e) { html = '<pre>' + String(text || '') + '</pre>'; }
    const clean = window.DOMPurify ? DOMPurify.sanitize(html, PURIFY) : html;
    container.innerHTML = clean;
    container.querySelectorAll('a[href]').forEach(function (a) {
      const href = a.getAttribute('href') || '';
      if (/^https?:/i.test(href)) {
        a.setAttribute('target', '_blank');
        a.setAttribute('rel', 'noopener noreferrer');
      }
    });
    if (opts.math !== false && window.renderMathInElement) {
      try {
        renderMathInElement(container, {
          delimiters: KATEX_DELIMS, throwOnError: false,
          ignoredTags: ['script','noscript','style','textarea','pre','code'],
        });
      } catch (e) {}
    }
    if (opts.highlight && window.hljs) {
      container.querySelectorAll('pre code').forEach(function (block) {
        if (block.dataset.highlighted) return;
        try { hljs.highlightElement(block); block.dataset.highlighted = '1'; } catch (e) {}
      });
    }
    if (opts.copyButtons) {
      container.querySelectorAll('pre').forEach(function (pre) {
        if (pre.querySelector('.copy-btn')) return;
        const btn = document.createElement('button');
        btn.type = 'button'; btn.className = 'copy-btn'; btn.textContent = 'Copy';
        btn.style.cssText = 'position:absolute;top:.5em;right:.5em;padding:.2em .6em;font-size:.72rem;font-weight:600;color:#c9d1d9;background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.15);border-radius:4px;cursor:pointer;opacity:0;transition:opacity 120ms';
        btn.addEventListener('click', function (ev) {
          ev.preventDefault();
          const code = pre.querySelector('code') || pre;
          navigator.clipboard && navigator.clipboard.writeText(code.innerText).then(function () {
            btn.textContent = 'Copied';
            setTimeout(function () { btn.textContent = 'Copy'; }, 1500);
          });
        });
        pre.appendChild(btn);
        pre.addEventListener('mouseenter', () => btn.style.opacity = '1');
        pre.addEventListener('mouseleave', () => btn.style.opacity = '0');
      });
    }
  }
  global.TOMarkdown = { render: render };
})(window);
