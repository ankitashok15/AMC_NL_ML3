/**
 * Minimal chat client — Phase 10 UI (facts-only assistant).
 */

const $ = (sel) => document.querySelector(sel);

let config = null;
let activeThreadId = null;

async function fetchJSON(url, opts = {}) {
  const r = await fetch(url, {
    headers: { Accept: "application/json", ...(opts.headers || {}) },
    ...opts,
  });
  if (!r.ok) {
    const t = await r.text();
    throw new Error(t || r.statusText);
  }
  const ct = r.headers.get("content-type") || "";
  if (ct.includes("application/json")) return r.json();
  return null;
}

function renderMarkdownLite(text) {
  const esc = text.replace(/&/g, "&amp;").replace(/</g, "&lt;");
  return esc.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
}

function setWelcomeVisible(show) {
  $("#welcome-block").hidden = !show;
  $("#messages").hidden = show;
}

async function loadConfig() {
  config = await fetchJSON("/api/config");
  $("#disclaimer-line").textContent = config.disclaimer;
  $("#welcome-text").innerHTML = renderMarkdownLite(config.welcome_markdown);
  const ul = $("#examples");
  ul.innerHTML = "";
  config.example_questions.forEach((q) => {
    const li = document.createElement("li");
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "link";
    btn.textContent = q;
    btn.addEventListener("click", () => {
      $("#input").value = q;
      $("#composer").dispatchEvent(new Event("submit", { cancelable: true, bubbles: true }));
    });
    li.appendChild(btn);
    ul.appendChild(li);
  });
}

async function refreshThreadList() {
  const data = await fetchJSON("/api/threads");
  const list = $("#thread-list");
  list.innerHTML = "";
  data.threads.forEach(({ thread_id }) => {
    const li = document.createElement("li");
    const btn = document.createElement("button");
    btn.type = "button";
    btn.textContent = thread_id.slice(0, 8) + "…";
    btn.title = thread_id;
    if (thread_id === activeThreadId) btn.classList.add("active");
    btn.addEventListener("click", () => selectThread(thread_id));
    li.appendChild(btn);
    list.appendChild(li);
  });
}

async function selectThread(threadId) {
  activeThreadId = threadId;
  await refreshThreadList();
  const hist = await fetchJSON(`/api/threads/${encodeURIComponent(threadId)}/messages`);
  const box = $("#messages");
  box.innerHTML = "";
  if (!hist.messages.length) {
    setWelcomeVisible(true);
    return;
  }
  setWelcomeVisible(false);
  hist.messages.forEach((m) => appendBubble(m.role, m.content));
  box.scrollTop = box.scrollHeight;
}

function appendBubble(role, content) {
  const box = $("#messages");
  const div = document.createElement("div");
  div.className = `msg ${role}`;
  div.textContent = content;
  box.appendChild(div);
}

async function createThread() {
  const data = await fetchJSON("/api/threads", { method: "POST" });
  activeThreadId = data.thread_id;
  await refreshThreadList();
  $("#messages").innerHTML = "";
  setWelcomeVisible(true);
}

$("#new-chat").addEventListener("click", () => createThread().catch(alert));

$("#composer").addEventListener("submit", async (e) => {
  e.preventDefault();
  const input = $("#input");
  const text = input.value.trim();
  if (!text) return;

  if (!activeThreadId) await createThread();

  const btn = $("#send-btn");
  btn.disabled = true;
  setWelcomeVisible(false);
  appendBubble("user", text);
  input.value = "";

  try {
    const res = await fetchJSON(`/api/threads/${encodeURIComponent(activeThreadId)}/messages`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: text }),
    });
    appendBubble("assistant", res.reply_text);

    const meta = [];
    if (res.route) meta.push(`route: ${res.route}`);
    if (res.evidence_status) meta.push(`evidence: ${res.evidence_status}`);
    if (res.guardrail_warnings?.length)
      meta.push(`checks: ${res.guardrail_warnings.length}`);
    if (meta.length) {
      const m = document.createElement("div");
      m.className = "msg meta";
      m.textContent = meta.join(" · ");
      $("#messages").appendChild(m);
    }

    $("#messages").scrollTop = $("#messages").scrollHeight;
  } catch (err) {
    appendBubble("assistant", `Error: ${err.message}`);
  } finally {
    btn.disabled = false;
  }
});

loadConfig()
  .then(() => createThread())
  .catch((err) => alert(`Failed to load app: ${err.message}`));
