/* TrustOpen Education — injected toolbar for static course pages. */
(function () {
  "use strict";

  const manifestEl = document.getElementById("trustopen-manifest");
  if (!manifestEl) return;
  let manifest;
  try { manifest = JSON.parse(manifestEl.textContent); }
  catch (e) { console.error("TrustOpen: invalid manifest"); return; }

  const SERVICES    = manifest.services || {};
  const USER        = manifest.user;
  const ENROLLED    = (manifest.enrollment && manifest.enrollment.enrolled) || false;
  const API_BASE    = manifest.services_api_base || "/api/v1/services/";
  const CSRF        = (document.querySelector('meta[name="csrf-token"]') || {}).content || "";
  const COURSE      = manifest.course || {};
  const COURSE_ID   = COURSE.id || "";
  const COURSE_SLUG = COURSE.slug || COURSE.code || "";

  // Preferred enroll URL from the manifest (added in injection.py).
  // Falls back to the legacy /courses/<slug>/enroll/ pattern — which the
  // urls.py route now accepts.
  const ENROLL_URL  = manifest.enroll_url
      || (COURSE_SLUG ? `/courses/${COURSE_SLUG}/enroll/` : "#");

  const coursePath = (manifest.catalog && manifest.catalog.course_path) || "";
  let relPath = manifest.path || "";
  if (coursePath && relPath.startsWith(coursePath + "/")) {
    relPath = relPath.substring(coursePath.length + 1);
  }
  const TOPIC_PATH = (relPath === "" || relPath === "index.html") ? "" : relPath;

  const enabled = Object.entries(SERVICES)
    .filter(([k, v]) => v && v.enabled)
    .map(([k]) => k);

  // ---- Gate ----
  if (enabled.length === 0) {
    if (!USER)         { renderSignInPill(); return; }
    if (!ENROLLED)     { renderEnrollPill(); return; }
    renderEnrolledPill();   // ← new: enrolled, no services
    return;
  }
  if (!USER) {
    // Services exist but visitor is anonymous → every API call would 401.
    renderSignInPill();
    return;
  }


  const ICONS = {
    ai_tutor:          { label: "AI Tutor",    icon: "🤖" },
    forum:             { label: "Discussion",  icon: "💬" },
    dropbox:           { label: "Dropbox",     icon: "📤" },
    assessment:        { label: "Assessments", icon: "📝" },
    collaboration:     { label: "Peer review", icon: "🤝" },
    virtual_classroom: { label: "Live",        icon: "🎥" },
    video:             { label: "Videos",      icon: "▶️" },
    analytics:         { label: "Progress",    icon: "📊" },
    advising:          { label: "Advising",    icon: "🎓" },
  };

  // ---------------------------------------------------------------- DOM
  const dock = document.createElement("div");
  dock.id = "trustopen-toolbar";
  dock.setAttribute("role", "complementary");
  dock.setAttribute("aria-label", "TrustOpen Education services");

  const pill = document.createElement("div");
  pill.className = "to-dock";
  dock.appendChild(pill);

  const brand = document.createElement("span");
  brand.className = "to-brand";
  brand.title = "TrustOpen Education";
  brand.textContent = "TO";
  pill.appendChild(brand);

  enabled.forEach((svc) => {
    const meta = ICONS[svc] || { label: svc, icon: "•" };
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "to-svc-btn";
    btn.title = meta.label;
    btn.setAttribute("aria-label", meta.label);
    btn.innerHTML = `<span class="to-ico">${meta.icon}</span><span class="to-lbl">${meta.label}</span>`;
    btn.addEventListener("click", () => dispatchService(svc));
    pill.appendChild(btn);
  });

  const panel = document.createElement("div");
  panel.className = "to-panel";
  panel.setAttribute("aria-hidden", "true");
  panel.innerHTML = `
    <header class="to-panel__head">
      <h2 class="to-panel__title">—</h2>
      <button class="to-panel__close" type="button" aria-label="Close">✕</button>
    </header>
    <div class="to-panel__body"></div>
  `;
  dock.appendChild(panel);
  document.body.appendChild(dock);

  panel.querySelector(".to-panel__close").addEventListener("click", closePanel);

  // --------------------------------------------------------- utilities
  function closePanel() {
    panel.classList.remove("is-open");
    panel.setAttribute("aria-hidden", "true");
  }

  function openPanel(title, bodyHtml) {
    panel.querySelector(".to-panel__title").textContent = title;
    panel.querySelector(".to-panel__body").innerHTML = bodyHtml;
    panel.classList.add("is-open");
    panel.setAttribute("aria-hidden", "false");
  }

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, c => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
    }[c]));
  }

  function fmtDate(iso) {
    if (!iso) return "—";
    try { return new Date(iso).toLocaleString(); }
    catch { return iso; }
  }

  function fmtRel(iso) {
    if (!iso) return "—";
    const ms = new Date(iso) - new Date();
    const min = Math.round(ms / 60000);
    if (Math.abs(min) < 60) return `${Math.abs(min)} min ${min > 0 ? "from now" : "ago"}`;
    const hr = Math.round(min / 60);
    if (Math.abs(hr) < 24) return `${Math.abs(hr)} h ${hr > 0 ? "from now" : "ago"}`;
    return fmtDate(iso);
  }

  function fmtTime(iso) {
    if (!iso) return "—";
    try {
      const d = new Date(iso);
      return d.toLocaleDateString() + " " + d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    } catch { return iso; }
  }

  async function apiGet(path, params) {
    const url = API_BASE + path + (params ? "?" + new URLSearchParams(params) : "");
    const r = await fetch(url, { credentials: "same-origin" });
    if (!r.ok) {
      const body = await r.json().catch(() => ({}));
      throw new Error(body.error || `HTTP ${r.status}`);
    }
    return r.json();
  }

  async function apiPost(path, body) {
    const r = await fetch(API_BASE + path, {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-CSRFToken": CSRF },
      body: JSON.stringify(body || {}),
    });
    const data = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(data.error || `HTTP ${r.status}`);
    return data;
  }

  // ----------------------------------------------------------- dispatcher
  function dispatchService(svc) {
    switch (svc) {
      case "ai_tutor":          openAiTutor(); break;
      case "forum":             openForum(); break;
      case "dropbox":           openDropbox(); break;
      case "assessment":        openAssessments(); break;
      case "analytics":         openAnalytics(); break;
      case "collaboration":     openCollab(); break;
      case "virtual_classroom": openClassroom(); break;
      case "video":             openVideo(); break;      // ← was missing
      case "advising":          openAdvising(); break;
      default:
        openPanel(ICONS[svc]?.label || svc, "<em>Coming soon.</em>");
    }
  }

  // ============================================================
  // AI TUTOR
  // ============================================================
  function openAiTutor() {
    openPanel("AI Tutor", `
      <div class="to-chat-messages" id="to-chat-messages">
        <div class="to-chat-msg to-chat-msg--ai">
          <div class="to-chat-msg__bubble">
            Hi — I'm your AI tutor for <strong>${esc(COURSE.code)}</strong>.
            Ask me to explain a concept, give a hint, or build a study plan.
          </div>
        </div>
      </div>
      <form class="to-chat-composer" id="to-chat-form">
        <textarea id="to-chat-input" placeholder="Ask anything about this course…" rows="2"></textarea>
        <button type="submit" class="to-chat-send">Send</button>
      </form>
    `);

    const messagesEl = panel.querySelector("#to-chat-messages");
    const form       = panel.querySelector("#to-chat-form");
    const input      = panel.querySelector("#to-chat-input");
    let socket       = connectAiSocket();
    let streamEl     = null;
    let streamBuf    = "";

    function connectAiSocket() {
      const proto = location.protocol === "https:" ? "wss" : "ws";
      const ws = new WebSocket(`${proto}://${location.host}/ws/education/`);
      ws.addEventListener("message", (ev) => {
        let m;
        try { m = JSON.parse(ev.data); } catch { return; }
        if (m.type === "start") {
          streamBuf = "";
          streamEl = document.createElement("div");
          streamEl.className = "to-chat-msg to-chat-msg--ai";
          streamEl.innerHTML = `<div class="to-chat-msg__bubble"></div>`;
          messagesEl.appendChild(streamEl);
          messagesEl.scrollTop = messagesEl.scrollHeight;
        } else if (m.type === "chunk" && streamEl) {
          streamBuf += m.delta;
          streamEl.querySelector(".to-chat-msg__bubble").textContent = streamBuf;
          messagesEl.scrollTop = messagesEl.scrollHeight;
        } else if (m.type === "end") {
          streamEl = null;
        } else if (m.type === "error") {
          const el = document.createElement("div");
          el.className = "to-chat-msg to-chat-msg--ai to-chat-msg--error";
          el.innerHTML = `<div class="to-chat-msg__bubble">⚠ ${esc(m.message)}</div>`;
          messagesEl.appendChild(el);
          messagesEl.scrollTop = messagesEl.scrollHeight;
        }
      });
      return ws;
    }

    form.addEventListener("submit", (e) => {
      e.preventDefault();
      const text = input.value.trim();
      if (!text) return;
      const u = document.createElement("div");
      u.className = "to-chat-msg to-chat-msg--user";
      u.innerHTML = `<div class="to-chat-msg__bubble">${esc(text)}</div>`;
      messagesEl.appendChild(u);
      messagesEl.scrollTop = messagesEl.scrollHeight;
      input.value = "";

      const send = () => {
        if (socket.readyState === WebSocket.OPEN) {
          socket.send(JSON.stringify({
            action: "ai_assist", assist: "explain", model: "llama3",
            course_id: COURSE.id, extra: text,
          }));
        }
      };
      if (!socket || socket.readyState === WebSocket.CLOSED
                    || socket.readyState === WebSocket.CLOSING) {
        socket = connectAiSocket();
        socket.addEventListener("open", send, { once: true });
      } else if (socket.readyState === WebSocket.CONNECTING) {
        socket.addEventListener("open", send, { once: true });
      } else {
        send();
      }
    });
    input.addEventListener("keydown", (e) => {
      if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); form.requestSubmit(); }
    });
    input.focus();
  }

  // ============================================================
  // FORUM
  // ============================================================
  async function openForum() {
    openPanel("Discussion", "<em>Loading…</em>");
    let data;
    try {
      data = await apiGet("forum/threads/", { course_id: COURSE_ID, topic_path: TOPIC_PATH });
    } catch (e) {
      openPanel("Discussion", `<div class="to-err">${esc(e.message)}</div>`);
      return;
    }
    const newForm = `
      <details class="to-forum-new">
        <summary>+ New thread</summary>
        <div class="to-forum-new__body">
          <input type="text" id="to-forum-title" placeholder="Thread title" maxlength="300">
          <textarea id="to-forum-body" placeholder="What would you like to discuss?" rows="3"></textarea>
          <button id="to-forum-create">Post thread</button>
        </div>
      </details>
    `;
    const list = data.threads.length ? data.threads.map(t => `
      <article class="to-thread" data-thread-id="${esc(t.id)}">
        <h3 class="to-thread__title">${esc(t.title)}</h3>
        <p class="to-thread__meta">
          ${esc(t.author)} · ${fmtDate(t.created_at)} · ${t.reply_count} repl${t.reply_count === 1 ? "y" : "ies"}
          ${t.is_pinned ? ' · <strong>Pinned</strong>' : ''}
        </p>
        <p class="to-thread__preview">${esc(t.body_preview)}</p>
        <button class="to-thread__open">Open thread →</button>
      </article>
    `).join("") : `<p class="to-empty">No threads yet.</p>`;

    openPanel("Discussion", `${newForm}<div class="to-thread-list">${list}</div>`);

    panel.querySelector("#to-forum-create").addEventListener("click", async () => {
      const title = panel.querySelector("#to-forum-title").value.trim();
      const body  = panel.querySelector("#to-forum-body").value.trim();
      if (!title || !body) return;
      try {
        await apiPost("forum/threads/create/", {
          course_id: COURSE_ID, topic_path: TOPIC_PATH, title, body,
        });
        openForum();
      } catch (e) { alert(e.message); }
    });
    panel.querySelectorAll(".to-thread__open").forEach(btn => {
      btn.addEventListener("click", () => openThread(btn.closest(".to-thread").dataset.threadId));
    });
  }

  async function openThread(threadId) {
    openPanel("Thread", "<em>Loading…</em>");
    let data;
    try {
      data = await apiGet(`forum/threads/${threadId}/`);
    } catch (e) {
      openPanel("Thread", `<div class="to-err">${esc(e.message)}</div>`);
      return;
    }
    const postsHtml = data.posts.length ? data.posts.map(p => `
      <article class="to-post">
        <p class="to-post__meta"><strong>${esc(p.author)}</strong> · ${fmtDate(p.created_at)}</p>
        <p class="to-post__body">${esc(p.body)}</p>
      </article>
    `).join("") : `<p class="to-empty">No replies yet.</p>`;

    openPanel(esc(data.title), `
      <div class="to-thread-head">
        <p class="to-post__meta"><strong>${esc(data.author)}</strong> · ${fmtDate(data.created_at)}</p>
        <p class="to-post__body">${esc(data.body)}</p>
      </div>
      <div class="to-posts">${postsHtml}</div>
      ${data.is_locked ? `<p class="to-empty">This thread is locked.</p>` : `
        <div class="to-reply">
          <textarea id="to-reply-body" rows="3" placeholder="Write a reply…"></textarea>
          <button id="to-reply-send">Reply</button>
        </div>`}
    `);
    const replyBtn = panel.querySelector("#to-reply-send");
    if (replyBtn) replyBtn.addEventListener("click", async () => {
      const body = panel.querySelector("#to-reply-body").value.trim();
      if (!body) return;
      try {
        await apiPost(`forum/threads/${threadId}/reply/`, { body });
        openThread(threadId);
      } catch (e) { alert(e.message); }
    });
  }

  // ============================================================
  // DROPBOX
  // ============================================================
  async function openDropbox() {
    openPanel("Dropbox", "<em>Loading…</em>");
    let data;
    try {
      data = await apiGet("dropbox/list/", { course_id: COURSE_ID, topic_path: TOPIC_PATH });
    } catch (e) {
      openPanel("Dropbox", `<div class="to-err">${esc(e.message)}</div>`);
      return;
    }
    const subsHtml = data.submissions.length ? data.submissions.map(s => `
      <article class="to-submission">
        <h4>${esc(s.assessment_code)} — ${esc(s.assessment_title)}</h4>
        <p class="to-submission__meta">
          Submitted ${fmtDate(s.submitted_at)}
          ${s.grade !== null ? ` · <strong>Grade: ${s.grade.toFixed(1)}%</strong>` : ' · <em>Not yet graded</em>'}
        </p>
        ${s.feedback ? `<p class="to-submission__feedback"><strong>Feedback:</strong> ${esc(s.feedback)}</p>` : ''}
      </article>
    `).join("") : `<p class="to-empty">No submissions yet.</p>`;

    const availHtml = data.available.length ? data.available.map(a => `
      <article class="to-avail">
        <h4>${esc(a.code)} — ${esc(a.title)}</h4>
        <p class="to-submission__meta">
          ${esc(a.kind)} · Weight ${a.weight}%
          ${a.due_at ? ` · Due ${fmtDate(a.due_at)}` : ''}
        </p>
        ${a.is_quiz ? `<p class="to-empty" style="padding:.5rem;font-size:.85rem">This is a quiz — open the Assessments panel.</p>` : `
          <details class="to-submit-form">
            <summary>Submit work</summary>
            <div>
              <textarea id="to-sub-${esc(a.id)}" rows="3" placeholder="Paste your submission or a URL…"></textarea>
              <button data-assessment="${esc(a.id)}" class="to-submit-btn">Submit</button>
            </div>
          </details>`}
      </article>
    `).join("") : "";

    openPanel("Dropbox", `
      <h3 class="to-section-head">My submissions</h3>
      ${subsHtml}
      ${availHtml ? `<h3 class="to-section-head">Available assessments</h3>${availHtml}` : ""}
    `);
    panel.querySelectorAll(".to-submit-btn").forEach(btn => {
      btn.addEventListener("click", async () => {
        const aid  = btn.dataset.assessment;
        const body = panel.querySelector(`#to-sub-${aid}`).value.trim();
        if (!body) return;
        try {
          await apiPost("dropbox/submit/", { assessment_id: aid, body });
          openDropbox();
        } catch (e) { alert(e.message); }
      });
    });
  }

  // ============================================================
  // ASSESSMENT
  // ============================================================
  async function openAssessments() {
    openPanel("Assessments", "<em>Loading…</em>");
    let data;
    try {
      data = await apiGet("assessment/list/", { course_id: COURSE_ID, topic_path: TOPIC_PATH });
    } catch (e) {
      openPanel("Assessments", `<div class="to-err">${esc(e.message)}</div>`);
      return;
    }
    if (!data.assessments.length) {
      openPanel("Assessments", `<p class="to-empty">No assessments for this page.</p>`);
      return;
    }
    const listHtml = data.assessments.map(a => `
      <article class="to-assessment">
        <h4>${esc(a.code)} — ${esc(a.title)}</h4>
        <p class="to-submission__meta">
          ${esc(a.kind)} · Weight ${a.weight}%
          ${a.due_at ? ` · Due ${fmtDate(a.due_at)}` : ''}
          ${a.is_quiz ? ` · ${a.question_count} question${a.question_count === 1 ? '' : 's'}` : ''}
        </p>
        ${a.description ? `<p class="to-assessment__desc">${esc(a.description)}</p>` : ''}
        ${a.submitted ? `<p class="to-badge-done">✓ Submitted</p>` :
        (a.is_quiz
          ? `<button data-start="${esc(a.id)}" class="to-start-quiz">Start quiz</button>`
          : `<p class="to-empty" style="font-size:.85rem;padding:.5rem">Submit through the Dropbox panel.</p>`)}
      </article>
    `).join("");
    openPanel("Assessments", listHtml);
    panel.querySelectorAll(".to-start-quiz").forEach(btn => {
      btn.addEventListener("click", () => startQuiz(btn.dataset.start));
    });
  }

  async function startQuiz(assessmentId) {
    openPanel("Loading quiz…", "<em>Preparing…</em>");
    let data;
    try {
      data = await apiGet(`assessment/${assessmentId}/start/`);
    } catch (e) {
      openPanel("Quiz", `<div class="to-err">${esc(e.message)}</div>`);
      return;
    }
    const questionsHtml = data.questions.map((q, i) => `
      <article class="to-quiz-q" data-q-id="${esc(q.id)}" data-q-kind="${esc(q.kind)}">
        <p class="to-quiz-q__num">Question ${i + 1} of ${data.questions.length}</p>
        <p class="to-quiz-q__prompt">${esc(q.prompt)}</p>
        ${q.kind === "multiple_choice" && q.options.length
        ? `<ul class="to-quiz-options">${q.options.map((opt, idx) => `
              <li><label><input type="radio" name="q_${esc(q.id)}" value="${idx}"><span>${esc(opt)}</span></label></li>
            `).join("")}</ul>`
        : `<textarea class="to-quiz-text" rows="3" placeholder="Your answer…"></textarea>`}
      </article>
    `).join("");
    openPanel(esc(data.title), `
      ${data.body ? `<p class="to-quiz-instructions">${esc(data.body)}</p>` : ''}
      <form id="to-quiz-form">
        ${questionsHtml}
        <button type="submit" class="to-quiz-submit">Submit quiz</button>
      </form>
    `);
    panel.querySelector("#to-quiz-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const answers = {};
      panel.querySelectorAll(".to-quiz-q").forEach(qEl => {
        const qid = qEl.dataset.qId;
        if (qEl.dataset.qKind === "multiple_choice") {
          const checked = qEl.querySelector("input[type=radio]:checked");
          if (checked) answers[qid] = checked.value;
        } else {
          const ta = qEl.querySelector("textarea");
          if (ta) answers[qid] = ta.value.trim();
        }
      });
      try {
        const res = await apiPost(`assessment/${assessmentId}/submit/`, { answers });
        showQuizResults(data, res);
      } catch (err) { alert(err.message); }
    });
  }

  function showQuizResults(quiz, res) {
    const resultsHtml = res.results.map(r => {
      const q = quiz.questions.find(q => String(q.id) === r.question_id);
      if (!q) return "";
      if (r.status === "pending_manual") return `
        <div class="to-result to-result--pending">
          <p><strong>Q${q.order + 1}:</strong> ${esc(q.prompt)}</p>
          <p>Pending manual grading.</p>
        </div>`;
      const cls = r.status === "correct" ? "to-result--correct" : "to-result--incorrect";
      return `
        <div class="to-result ${cls}">
          <p><strong>Q${q.order + 1}:</strong> ${esc(q.prompt)}</p>
          <p>Your answer: <code>${esc(r.user_answer)}</code></p>
          ${r.status === "incorrect" ? `<p>Correct: <code>${esc(r.correct_answer)}</code></p>` : ""}
        </div>`;
    }).join("");
    openPanel(`${res.passed ? "✓ Passed" : "Complete"} — ${res.score_pct}%`, `
      <div class="to-quiz-score ${res.passed ? 'to-quiz-score--pass' : 'to-quiz-score--fail'}">
        <p><strong>${res.score_pct}%</strong> (${res.earned} / ${res.max} points)</p>
        <p>${res.passed ? "Well done!" : "Not passed this time."}</p>
      </div>
      <div class="to-results">${resultsHtml}</div>
      <button class="to-quiz-back" onclick="document.querySelector('#trustopen-toolbar .to-panel__close').click()">Close</button>
    `);
  }

  // ============================================================
  // ANALYTICS
  // ============================================================
  async function openAnalytics() {
    openPanel("Progress", "<em>Loading…</em>");
    let data;
    try {
      data = await apiGet("analytics/summary/", { course_id: COURSE_ID });
    } catch (e) {
      openPanel("Progress", `<div class="to-err">${esc(e.message)}</div>`);
      return;
    }
    const gradeText = data.assessments.avg_grade !== null ? `${data.assessments.avg_grade}%` : "—";
    openPanel("My progress", `
      <div class="to-analytics-grid">
        <div class="to-metric"><span class="to-metric__value">${data.assessments.submitted}/${data.assessments.total}</span><span class="to-metric__label">Assessments</span></div>
        <div class="to-metric"><span class="to-metric__value">${gradeText}</span><span class="to-metric__label">Avg grade</span></div>
        <div class="to-metric"><span class="to-metric__value">${data.forum.threads}</span><span class="to-metric__label">Threads</span></div>
        <div class="to-metric"><span class="to-metric__value">${data.forum.posts}</span><span class="to-metric__label">Posts</span></div>
        <div class="to-metric"><span class="to-metric__value">${data.ai_tutor.conversations}</span><span class="to-metric__label">AI chats</span></div>
      </div>
      <h3 class="to-section-head">Enrollment</h3>
      <p><strong>Status:</strong> ${esc(data.enrollment.status)}</p>
      ${data.enrollment.enrolled_at ? `<p><strong>Enrolled:</strong> ${fmtDate(data.enrollment.enrolled_at)}</p>` : ''}
      ${data.recent_views.length ? `
        <h3 class="to-section-head">Recent activity</h3>
        <ul class="to-recent-views">
          ${data.recent_views.slice(0, 10).map(v => `
            <li><code>${esc(v.topic_path)}</code> — ${fmtDate(v.viewed_at)}</li>
          `).join("")}
        </ul>` : ''}
    `);
  }

  // ============================================================
  // COLLABORATION (Peer review)
  // ============================================================
  async function openCollab() {
    openPanel("Peer review", "<em>Loading…</em>");
    let data;
    try {
      data = await apiGet("collab/list/", { course_id: COURSE_ID });
    } catch (e) {
      openPanel("Peer review", `<div class="to-err">${esc(e.message)}</div>`);
      return;
    }
    const toReviewHtml = data.to_review.length ? data.to_review.map(r => `
      <article class="to-peer-task">
        <h4>${esc(r.assessment_code)} — ${esc(r.assessment_title)}</h4>
        <p class="to-submission__meta">${r.due_at ? `Due ${fmtRel(r.due_at)}` : 'No due date'}</p>
        <button class="to-start-peer" data-review="${esc(r.id)}">Start review →</button>
      </article>
    `).join("") : `<p class="to-empty">No reviews to complete.</p>`;

    const mineHtml = data.my_submissions.length ? data.my_submissions.map(s => `
      <article class="to-peer-mine">
        <h4>${esc(s.assessment_code)} — ${esc(s.assessment_title)}</h4>
        <p class="to-submission__meta">
          ${s.received_count} of ${s.reviews.length} reviews received
          ${s.average_score !== null ? ` · <strong>Avg: ${s.average_score}</strong>` : ''}
        </p>
      </article>
    `).join("") : `<p class="to-empty">No submissions under review.</p>`;

    openPanel("Peer review", `
      <h3 class="to-section-head">To review</h3>
      ${toReviewHtml}
      <h3 class="to-section-head">My submissions</h3>
      ${mineHtml}
    `);

    panel.querySelectorAll(".to-start-peer").forEach(btn => {
      btn.addEventListener("click", () => startPeerReview(btn.dataset.review));
    });
  }

  async function startPeerReview(reviewId) {
    openPanel("Peer review", "<em>Loading…</em>");
    let data;
    try {
      data = await apiGet(`collab/review/${reviewId}/`);
    } catch (e) {
      openPanel("Peer review", `<div class="to-err">${esc(e.message)}</div>`);
      return;
    }
    const rubric = data.assessment.rubric.length ? data.assessment.rubric : [
      { name: "Overall quality", description: "Rate the overall quality", max_points: 5 },
    ];
    const rubricHtml = rubric.map(c => `
      <div class="to-rubric-row">
        <label>
          <strong>${esc(c.name)}</strong>
          ${c.description ? `<small>${esc(c.description)}</small>` : ''}
        </label>
        <input type="number" name="score_${esc(c.name)}"
               min="1" max="${c.max_points || 5}" value="3"
               data-criterion="${esc(c.name)}" class="to-rubric-score">
        <span class="to-rubric-max">/ ${c.max_points || 5}</span>
      </div>
    `).join("");

    openPanel(`Review ${esc(data.assessment.code)}`, `
      ${data.assessment.instructions ? `<p class="to-quiz-instructions">${esc(data.assessment.instructions)}</p>` : ''}
      <div class="to-submission-to-review">
        <p class="to-submission__meta">
          ${data.submission.author ? `By <strong>${esc(data.submission.author)}</strong>` : '<em>Anonymous submission</em>'}
        </p>
        <pre class="to-submission-body">${esc(data.submission.body)}</pre>
        ${data.submission.attachment_url ? `<p><a href="${esc(data.submission.attachment_url)}" target="_blank" rel="noopener">Attachment ↗</a></p>` : ''}
      </div>
      <form id="to-peer-form">
        <h3 class="to-section-head">Rubric</h3>
        ${rubricHtml}
        <h3 class="to-section-head">Comments</h3>
        <textarea id="to-peer-comments" rows="4" placeholder="Provide feedback for the author…"></textarea>
        <button type="submit" class="to-quiz-submit" style="margin-top:8px">Submit review</button>
      </form>
    `);

    panel.querySelector("#to-peer-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const scores = {};
      panel.querySelectorAll(".to-rubric-score").forEach(inp => {
        scores[inp.dataset.criterion] = parseFloat(inp.value) || 0;
      });
      const comments = panel.querySelector("#to-peer-comments").value.trim();
      try {
        await apiPost(`collab/review/${reviewId}/submit/`, { scores, comments });
        openCollab();
      } catch (err) { alert(err.message); }
    });
  }

  // ============================================================
  // VIRTUAL CLASSROOM
  // ============================================================
  async function openClassroom() {
    openPanel("Live sessions", "<em>Loading…</em>");
    let data;
    try {
      data = await apiGet("classroom/list/", { course_id: COURSE_ID });
    } catch (e) {
      openPanel("Live sessions", `<div class="to-err">${esc(e.message)}</div>`);
      return;
    }
    const renderSession = (s, showJoin) => `
      <article class="to-classroom-session ${s.is_live ? 'to-classroom-session--live' : ''}">
        <p class="to-session__kind">${esc(s.kind)}</p>
        <h4 class="to-session__title">${esc(s.title)}</h4>
        <p class="to-submission__meta">
          ${esc(s.host)} · ${fmtRel(s.starts_at)} · ${s.duration} min
          ${s.attendees ? ` · ${s.attendees} attending` : ''}
        </p>
        ${s.description ? `<p class="to-session__desc">${esc(s.description)}</p>` : ''}
        ${showJoin ? `<button class="to-join-session" data-session="${esc(s.id)}">Join session →</button>` : ''}
        ${s.recording_url ? `<p><a href="${esc(s.recording_url)}" target="_blank" rel="noopener">Recording ↗</a></p>` : ''}
      </article>
    `;
    const liveHtml = data.live.length ? data.live.map(s => renderSession(s, true)).join("")
      : `<p class="to-empty">No session live right now.</p>`;
    const upcomingHtml = data.upcoming.length ? data.upcoming.map(s => renderSession(s, false)).join("")
      : `<p class="to-empty">No upcoming sessions.</p>`;
    const pastHtml = data.past.length ? data.past.map(s => renderSession(s, false)).join("")
      : `<p class="to-empty">No past sessions.</p>`;

    openPanel("Live sessions", `
      <h3 class="to-section-head">● Live now</h3>
      ${liveHtml}
      <h3 class="to-section-head">Upcoming</h3>
      ${upcomingHtml}
      <h3 class="to-section-head">Past</h3>
      ${pastHtml}
    `);

    panel.querySelectorAll(".to-join-session").forEach(btn => {
      btn.addEventListener("click", () => joinSession(btn.dataset.session));
    });
  }

  async function joinSession(sessionId) {
    try {
      const res = await apiPost(`classroom/${sessionId}/join/`, {});
      window.open(res.join_url, "_blank", "noopener,noreferrer");
      const openPanelBody = panel.querySelector(".to-panel__body");
      const existing = panel.querySelector(".to-join-cta");
      if (existing) existing.remove();
      const cta = document.createElement("div");
      cta.className = "to-join-cta";
      cta.innerHTML = `
        <p>✓ Attendance recorded.</p>
        <p>If the tab didn't open: <a href="${esc(res.join_url)}" target="_blank" rel="noopener">click here →</a></p>
      `;
      openPanelBody.insertBefore(cta, openPanelBody.firstChild);
    } catch (e) { alert(e.message); }
  }

  // ============================================================
  // ADVISING
  // ============================================================
  async function openAdvising() {
    openPanel("Advising", "<em>Loading…</em>");
    let data;
    try {
      data = await apiGet("advising/list/", { course_id: COURSE_ID });
    } catch (e) {
      openPanel("Advising", `<div class="to-err">${esc(e.message)}</div>`);
      return;
    }
    const hasAsAdvisee = data.as_advisee.length > 0;
    const hasAsAdvisor  = data.as_advisor.length > 0;
    if (!hasAsAdvisee && !hasAsAdvisor) {
      openPanel("Advising", `
        <p class="to-empty">
          No advising relationship for this course yet.
          Ask your instructor or administrator to set one up.
        </p>
      `);
      return;
    }
    let html = "";
    if (hasAsAdvisee) {
      data.as_advisee.forEach(a => {
        html += `
          <div class="to-advising-section">
            <p class="to-session__kind">Your advisor</p>
            <h4>${esc(a.advisor_name)}</h4>
            ${a.next_session ? `
              <div class="to-advising-meeting">
                <p class="to-session__kind">Next meeting</p>
                <p><strong>${esc(a.next_session.title)}</strong></p>
                <p class="to-submission__meta">${fmtRel(a.next_session.scheduled_for)}</p>
              </div>` : `<p class="to-empty">No scheduled meetings.</p>`}
            ${a.recent_messages.length ? `
              <h3 class="to-section-head">Recent messages</h3>
              <div class="to-messages">
                ${a.recent_messages.map(m => `
                  <div class="to-msg ${m.author_uuid === (USER?.id || '') ? 'to-msg--mine' : ''}">
                    <p class="to-msg__meta"><strong>${esc(m.author)}</strong> · ${fmtTime(m.created_at)}</p>
                    <p class="to-msg__body">${esc(m.body)}</p>
                  </div>`).join("")}
              </div>` : ''}
            <details class="to-advising-new">
              <summary>Send a message</summary>
              <div>
                <textarea id="to-adv-msg-${esc(a.relationship_id)}" rows="3" placeholder="Write a message…"></textarea>
                <button class="to-adv-send" data-rel="${esc(a.relationship_id)}">Send</button>
              </div>
            </details>
          </div>
        `;
      });
    }
    if (hasAsAdvisor) {
      html += `<h3 class="to-section-head">Your advisees</h3>`;
      data.as_advisor.forEach(adv => {
        html += `
          <div class="to-advisee">
            <div class="to-advisee__head">
              <strong>${esc(adv.advisee_name)}</strong>
              ${adv.enrolled ? `<span class="to-badge-done">Enrolled</span>` : `<span class="to-badge-warn">Not enrolled</span>`}
            </div>
            <p class="to-submission__meta">
              ${adv.submissions} submission${adv.submissions === 1 ? '' : 's'}
              ${adv.avg_grade !== null ? ` · Avg ${adv.avg_grade}%` : ''}
              ${adv.next_session ? ` · Next meeting: ${fmtRel(adv.next_session.scheduled_for)}` : ''}
            </p>
            <details class="to-advising-new">
              <summary>Message advisee</summary>
              <div>
                <textarea id="to-adv-msg-${esc(adv.relationship_id)}" rows="3" placeholder="Write a message…"></textarea>
                <button class="to-adv-send" data-rel="${esc(adv.relationship_id)}">Send</button>
              </div>
            </details>
          </div>
        `;
      });
    }
    openPanel("Advising", html);
    panel.querySelectorAll(".to-adv-send").forEach(btn => {
      btn.addEventListener("click", async () => {
        const rel = btn.dataset.rel;
        const ta = panel.querySelector(`#to-adv-msg-${rel}`);
        const body = ta.value.trim();
        if (!body) return;
        try {
          await apiPost("advising/message/", { relationship_id: rel, body });
          openAdvising();
        } catch (e) { alert(e.message); }
      });
    });
  }

  // ============================================================
  // VIDEO ROOMS (ad-hoc WebRTC)
  // ============================================================
  async function openVideo() {
    openPanel("Video rooms", "<em>Loading…</em>");
    let data;
    try {
      data = await apiGet("video/list/", { course_id: COURSE_ID });
    } catch (e) {
      openPanel("Video rooms", `<div class="to-err">${esc(e.message)}</div>`);
      return;
    }
    const renderRoom = (r) => `
      <article class="to-video-room ${r.is_active ? 'to-video-room--active' : ''}">
        <div class="to-video-room__head">
          <h4>${esc(r.name)}</h4>
          ${r.is_active
        ? `<span class="to-badge-live">● ${r.participants} live</span>`
        : `<span class="to-badge-idle">Idle</span>`}
        </div>
        ${r.description ? `<p class="to-video-room__desc">${esc(r.description)}</p>` : ''}
        <p class="to-video-room__meta">
          Started by ${esc(r.created_by)} · ${fmtRel(r.last_activity)}
        </p>
        <a class="to-join-video" href="${esc(r.join_path)}" target="_blank" rel="noopener">
          Join room →
        </a>
      </article>
    `;
    const activeHtml = data.active.length ? data.active.map(renderRoom).join("")
      : `<p class="to-empty">No rooms active right now.</p>`;
    const mineHtml   = data.mine.length   ? data.mine.map(renderRoom).join("") : "";
    const recentHtml = data.recent.length ? data.recent.map(renderRoom).join("") : "";

    openPanel("Video rooms", `
      <div class="to-video-create">
        <h3 class="to-section-head" style="margin-top:0">Start a room</h3>
        <input type="text" id="to-room-name" placeholder="room-name (letters, digits, hyphens)"
               maxlength="60" pattern="[a-z0-9-]+">
        <input type="text" id="to-room-desc" placeholder="Description (optional)" maxlength="300">
        <button id="to-room-create">Create & join →</button>
      </div>
      <h3 class="to-section-head">Active now</h3>
      ${activeHtml}
      ${mineHtml   ? `<h3 class="to-section-head">Your recent rooms</h3>${mineHtml}` : ''}
      ${recentHtml ? `<h3 class="to-section-head">Other recent rooms</h3>${recentHtml}` : ''}
    `);

    panel.querySelector("#to-room-create").addEventListener("click", async () => {
      const name = panel.querySelector("#to-room-name").value.trim();
      const desc = panel.querySelector("#to-room-desc").value.trim();
      if (!name) return;
      try {
        const res = await apiPost("video/create/", {
          course_id: COURSE_ID, name, description: desc,
        });
        window.location.href = res.join_path;
      } catch (e) { alert(e.message); }
    });
  }

  // --------------------------------------------------------- sign-in CTAs
  function renderSignInPill() {
    const el = document.createElement("div");
    el.id = "trustopen-toolbar";
    el.innerHTML = `
      <div class="to-dock to-dock--cta">
        <span class="to-brand">TO</span>
        <a class="to-cta"
           href="/accounts/login/?next=${encodeURIComponent(location.pathname + location.search)}">
          Sign in for AI tutor
        </a>
      </div>`;
    document.body.appendChild(el);
  }

  function renderEnrollPill() {
    const el = document.createElement("div");
    el.id = "trustopen-toolbar";
    el.innerHTML = `
      <div class="to-dock to-dock--cta">
        <span class="to-brand">TO</span>
        <a class="to-cta" href="${esc(ENROLL_URL)}">
          Enroll to unlock services
        </a>
      </div>`;
    document.body.appendChild(el);
  }
})();


  function renderEnrolledPill() {
    const el = document.createElement("div");
    el.id = "trustopen-toolbar";
    el.innerHTML = `
      <div class="to-dock to-dock--cta">
        <span class="to-brand">TO</span>
        <span class="to-cta" style="cursor:default;pointer-events:none;
              background:#065F46;color:#fff;">
          ✓ Enrolled
        </span>
      </div>`;
    document.body.appendChild(el);
  }
  