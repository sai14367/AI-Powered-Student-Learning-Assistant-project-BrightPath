"use strict";

const $ = id => document.getElementById(id);
const els = {
  name: $("student-name"), grade: $("student-grade"), profile: $("profile-form"),
  newChat: $("new-chat"), history: $("history"), count: $("history-count"),
  welcome: $("welcome"), title: $("welcome-title"), copy: $("welcome-copy"),
  setup: $("setup-profile"), messages: $("messages"), typing: $("typing"),
  scroll: $("chat-scroll"), question: $("question"), send: $("send"), chatForm: $("chat-form"),
  hint: $("composer-hint"), error: $("error"), activeStudent: $("active-student"),
  provider: $("provider-status"), providerLabel: $("provider-label"), banner: $("mode-banner"),
  sidebar: $("sidebar"), openSidebar: $("open-sidebar"), closeSidebar: $("close-sidebar"),
  backdrop: $("backdrop")
};
let active = null;
let history = [];
let busy = false;
const storageKey = "brightpath-active-conversation";

function rememberActive(id) {
  try { if (id) localStorage.setItem(storageKey, id); else localStorage.removeItem(storageKey); }
  catch (_) { /* Storage is optional. The database is authoritative. */ }
}
function remembered() {
  try { return localStorage.getItem(storageKey); }
  catch (_) { return null; }
}

async function api(path, {method = "GET", body} = {}) {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 115000);
  try {
    const response = await fetch(path, {
      method, credentials: "same-origin", signal: controller.signal,
      headers: body === undefined ? {} : {"Content-Type": "application/json"},
      body: body === undefined ? undefined : JSON.stringify(body)
    });
    const result = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(result.error || "The server could not complete your request. Please try again.");
    return result;
  } catch (error) {
    if (error.name === "AbortError") throw new Error("The request took too long. Reopen the conversation to check if it finished.");
    if (error instanceof TypeError) throw new Error("Unable to connect to the server. Check your connection and try again.");
    throw error;
  } finally { clearTimeout(timeout); }
}

function showError(message = "") {
  els.error.textContent = message;
  els.error.hidden = !message;
}

function sidebarOpen(open) {
  document.body.classList.toggle("sidebar-open", open);
  els.backdrop.hidden = !open;
  els.openSidebar.setAttribute("aria-expanded", String(open));
  if (open) els.name.focus();
}

function dateLabel(value, withDate = false) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  return withDate ? date.toLocaleDateString(undefined, {month: "short", day: "numeric", year: "numeric"}) :
    date.toLocaleTimeString(undefined, {hour: "numeric", minute: "2-digit"});
}

function make(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function updateControls() {
  els.newChat.disabled = busy;
  els.name.disabled = busy;
  els.grade.disabled = busy;
  els.question.disabled = busy || !active;
  els.send.disabled = busy || !active || !els.question.value.trim();
  els.hint.textContent = busy ? "Please wait while we prepare your explanation…" :
    active ? "Enter to send · Shift + Enter for a new line" : "Start a conversation to ask a question.";
  for (const button of els.history.querySelectorAll("button")) button.disabled = busy;
  for (const button of document.querySelectorAll(".suggestion")) button.disabled = busy;
}
function setBusy(value) {
  busy = value;
  updateControls();
}

function renderHistory() {
  els.history.replaceChildren();
  els.count.textContent = history.length;
  if (!history.length) {
    els.history.append(make("div", "history-empty", "Your previous conversations will appear here."));
  } else {
    for (const conversation of history) {
      const button = make("button", "history-item" + (active?.id === conversation.id ? " active" : ""));
      button.type = "button";
      if (active?.id === conversation.id) button.setAttribute("aria-current", "true");
      const icon = make("span", "history-icon", "▤");
      icon.setAttribute("aria-hidden", "true");
      const info = make("div", "history-text");
      info.append(make("div", "history-title", conversation.title));
      const detail = make("div", "history-detail", conversation.name + " · Grade " + conversation.grade + " · " + dateLabel(conversation.updated_at, true));
      info.append(detail);
      button.append(icon, info);
      button.title = conversation.title + " — " + conversation.name + ", Grade " + conversation.grade + " — " + dateLabel(conversation.updated_at, true);
      button.addEventListener("click", () => openConversation(conversation.id));
      els.history.append(button);
    }
  }
  updateControls();
}

function messageNode(message) {
  const isUser = message.role === "user";
  const row = make("article", "message " + (isUser ? "user" : "assistant"));
  const avatar = make("div", "avatar " + (isUser ? "user-avatar" : "assistant-avatar"),
    isUser ? (active?.name?.trim()?.[0]?.toUpperCase() || "S") : "✦");
  avatar.setAttribute("aria-hidden", "true");
  const body = make("div", "message-body");
  const meta = make("div", "message-meta", isUser ? (active?.name || "Student") : "BrightPath");
  meta.append(make("span", "message-time", message.created_at ? dateLabel(message.created_at) : "Sending…"));
  body.append(meta, make("div", "message-content", message.content));
  row.append(avatar, body);
  return row;
}

function scrollToBottom() { els.scroll.scrollTop = els.scroll.scrollHeight; }

function renderConversation(conversation, keepInput = false) {
  active = conversation;
  els.messages.replaceChildren();
  if (!keepInput) els.question.value = "";
  if (active) {
    els.name.value = active.name;
    els.grade.value = String(active.grade);
    els.activeStudent.textContent = active.name + " · Grade " + active.grade;
    els.title.textContent = "Hi, " + active.name + "! What are we learning today?";
    els.copy.textContent = "Ask any school question or choose one of these ideas. I'll explain it at your grade level.";
    els.setup.hidden = true;
    els.welcome.hidden = Boolean(active.messages.length);
    for (const message of active.messages) els.messages.append(messageNode(message));
    rememberActive(active.id);
  } else {
    els.activeStudent.textContent = "Choose your name and grade";
    els.title.textContent = "What are we learning today?";
    els.copy.textContent = "Choose your name and grade to start a conversation. Get simple explanations, helpful examples, and little challenges.";
    els.setup.hidden = false;
    els.welcome.hidden = false;
    rememberActive(null);
  }
  renderHistory();
  scrollToBottom();
}

async function refreshHistory() {
  const response = await api("/api/conversations");
  history = response.conversations;
  renderHistory();
}

async function openConversation(id) {
  if (busy) return;
  setBusy(true);
  showError();
  try {
    const result = await api("/api/conversations/" + encodeURIComponent(id));
    renderConversation(result.conversation);
    sidebarOpen(false);
  } catch (error) { showError(error.message); }
  finally { setBusy(false); }
}

els.profile.addEventListener("submit", async event => {
  event.preventDefault();
  if (busy) return;
  const name = els.name.value.trim(), grade = Number(els.grade.value);
  if (!name || !Number.isInteger(grade) || grade < 1 || grade > 12) {
    showError("Enter your name and select a grade from 1 to 12.");
    return;
  }
  setBusy(true);
  showError();
  try {
    const result = await api("/api/conversations", {method: "POST", body: {name, grade}});
    history.unshift(result.conversation);
    renderConversation(result.conversation);
    sidebarOpen(false);
    await refreshHistory();
  } catch (error) { showError(error.message); }
  finally { setBusy(false); if (active) els.question.focus(); }
});

els.chatForm.addEventListener("submit", async event => {
  event.preventDefault();
  const question = els.question.value.trim();
  if (!active || busy || !question) return;
  const originalId = active.id;
  showError();
  setBusy(true);
  els.welcome.hidden = true;
  els.messages.append(messageNode({role: "user", content: question}));
  els.question.value = "";
  els.typing.hidden = false;
  scrollToBottom();
  try {
    const result = await api("/api/conversations/" + encodeURIComponent(originalId) + "/messages", {
      method: "POST", body: {question}
    });
    // The API returns the committed messages, not merely optimistic UI content.
    renderConversation(result.conversation);
    try { await refreshHistory(); }
    catch (_) { showError("Answer saved. The history list will refresh when you reopen the page."); }
  } catch (error) {
    renderConversation(active);
    els.question.value = question; // Preserve the unsent question for retry.
    showError(error.message);
  } finally {
    els.typing.hidden = true;
    setBusy(false);
    scrollToBottom();
    els.question.focus();
  }
});

els.question.addEventListener("input", updateControls);
els.question.addEventListener("keydown", event => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    if (!els.send.disabled) els.chatForm.requestSubmit();
  }
});
els.setup.addEventListener("click", () => {
  if (window.matchMedia("(max-width: 800px)").matches) sidebarOpen(true);
  else els.name.focus();
});
for (const button of document.querySelectorAll(".suggestion")) {
  button.addEventListener("click", () => {
    if (!active) { els.setup.click(); return; }
    els.question.value = button.dataset.question;
    updateControls();
    els.question.focus();
  });
}
els.openSidebar.addEventListener("click", () => sidebarOpen(true));
els.closeSidebar.addEventListener("click", () => sidebarOpen(false));
els.backdrop.addEventListener("click", () => sidebarOpen(false));
document.addEventListener("keydown", e => { if (e.key === "Escape") sidebarOpen(false); });

async function init() {
  setBusy(true);
  try {
    const status = await api("/api/health");
    if (status.mode === "demo") {
      els.provider.classList.add("demo");
      els.providerLabel.textContent = "Practice mode";
      els.banner.textContent = "Offline practice mode · Scripted examples only. Enable Gemini on the server for real AI explanations.";
      els.banner.hidden = false;
    } else if (status.ai_configured) {
      els.provider.classList.add("live");
      els.providerLabel.textContent = "Gemini enabled";
    } else {
      els.providerLabel.textContent = "AI not configured";
      els.banner.textContent = "Gemini needs a server-side API key. Ask the administrator to configure it.";
      els.banner.hidden = false;
    }
    await refreshHistory();
    const savedId = remembered();
    const selected = history.find(item => item.id === savedId) || history[0];
    if (selected) {
      const result = await api("/api/conversations/" + encodeURIComponent(selected.id));
      renderConversation(result.conversation);
    } else renderConversation(null);
  } catch (error) {
    els.providerLabel.textContent = "Connection issue";
    showError(error.message);
  } finally { setBusy(false); }
}
init();
