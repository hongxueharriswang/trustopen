/* TrustOpen Chat — Markdown renderer with math, code highlighting, copy buttons. */
(function (global) {
    'use strict';

    if (window.marked) {
        marked.setOptions({ gfm: true, breaks: true, headerIds: false, mangle: false });
    }

    const PURIFY_CONFIG = {
        ADD_ATTR: ['target', 'rel', 'class'],
        ADD_TAGS: ['math', 'semantics', 'annotation', 'mrow', 'mi', 'mo', 'mn',
            'msup', 'msub', 'msubsup', 'mfrac', 'msqrt', 'mroot', 'mtext',
            'mspace', 'munder', 'mover', 'munderover', 'mtable', 'mtr', 'mtd'],
    };

    const KATEX_DELIMS = [
        { left: '$$', right: '$$', display: true },
        { left: '\\[', right: '\\]', display: true },
        { left: '\\(', right: '\\)', display: false },
        { left: '$', right: '$', display: false },
    ];

    function escapeHtml(s) {
        return String(s == null ? '' : s)
            .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
    }

    function render(container, text, opts) {
        if (!container) return;
        opts = opts || {};
        const doMath = opts.math !== false;
        const doHighlight = !!opts.highlight;
        const doCopyButtons = !!opts.copyButtons;

        /* 1. Markdown → HTML */
        let html;
        try {
            html = window.marked
                ? marked.parse(text || '')
                : escapeHtml(text || '').replace(/\n/g, '<br>');
        } catch (e) {
            html = '<pre>' + escapeHtml(text || '') + '</pre>';
        }

        /* 2. Sanitize */
        const clean = window.DOMPurify
            ? DOMPurify.sanitize(html, PURIFY_CONFIG)
            : html;

        /* 3. Write */
        container.innerHTML = clean;

        /* 4. Harden external links */
        container.querySelectorAll('a[href]').forEach(function (a) {
            const href = a.getAttribute('href') || '';
            if (/^https?:/i.test(href)) {
                a.setAttribute('target', '_blank');
                a.setAttribute('rel', 'noopener noreferrer');
            }
        });

        /* 5. Math (safe to run before highlight) */
        if (doMath && window.renderMathInElement) {
            try {
                renderMathInElement(container, {
                    delimiters: KATEX_DELIMS,
                    throwOnError: false,
                    ignoredTags: ['script', 'noscript', 'style', 'textarea', 'pre', 'code'],
                });
            } catch (e) { /* incomplete LaTeX mid-stream — ignore */ }
        }

        /* 6. Syntax highlighting */
        if (doHighlight && window.hljs) {
            container.querySelectorAll('pre code').forEach(function (block) {
                if (block.dataset.highlighted) return;
                try {
                    hljs.highlightElement(block);
                    block.dataset.highlighted = '1';
                } catch (e) { /* unknown language — ignore */ }
            });
        }

        /* 7. Copy buttons on <pre> */
        if (doCopyButtons) {
            container.querySelectorAll('pre').forEach(function (pre) {
                if (pre.querySelector('.copy-btn')) return;
                const btn = document.createElement('button');
                btn.type = 'button';
                btn.className = 'copy-btn';
                btn.textContent = 'Copy';
                btn.addEventListener('click', function (ev) {
                    ev.preventDefault();
                    const codeEl = pre.querySelector('code') || pre;
                    const txt = codeEl.innerText;
                    if (navigator.clipboard) {
                        navigator.clipboard.writeText(txt).then(function () {
                            btn.textContent = 'Copied';
                            setTimeout(function () { btn.textContent = 'Copy'; }, 1500);
                        });
                    }
                });
                pre.classList.add('has-copy');
                pre.appendChild(btn);
            });
        }
    }

    function createStreamRenderer(container) {
        let buffer = '';
        let rafPending = false;

        function flush() {
            rafPending = false;
            render(container, buffer, { highlight: false, copyButtons: false });
            const scroller = container.closest('.messages');
            if (scroller) scroller.scrollTop = scroller.scrollHeight;
        }

        return {
            append: function (delta) {
                buffer += delta || '';
                if (!rafPending) {
                    rafPending = true;
                    requestAnimationFrame(flush);
                }
            },
            finalize: function () {
                render(container, buffer, { highlight: true, copyButtons: true });
                const bubble = container.closest('.bubble');
                if (bubble) bubble.classList.remove('bubble--streaming');
                const scroller = container.closest('.messages');
                if (scroller) scroller.scrollTop = scroller.scrollHeight;
            },
            get text() { return buffer; },
        };
    }

    function hydrate(root) {
        const scope = root || document;
        scope.querySelectorAll('[data-markdown]').forEach(function (el) {
            const raw = el.getAttribute('data-markdown') || '';
            if (el.dataset.mdRendered) return;
            render(el, raw, { highlight: true, copyButtons: true });
            el.dataset.mdRendered = '1';
        });
    }

    global.TOChatMarkdown = { render: render, createStreamRenderer: createStreamRenderer, hydrate: hydrate };
})(window);