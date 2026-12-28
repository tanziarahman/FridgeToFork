(() => {
  "use strict";

  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));

  const els = {
    authScreen: $("#auth-screen"),
    appShell: $("#app-shell"),
    toastRoot: $("#toast-root"),
    sidebar: $("#sidebar"),
    sidebarScrim: $("#sidebar-scrim"),
    conversationList: $("#conversation-list"),
    chatScroll: $("#chat-scroll"),
    welcome: $("#welcome"),
    messages: $("#messages"),
    composer: $("#composer"),
    messageInput: $("#message-input"),
    sendBtn: $("#send-btn"),
    cuisineWrap: $("#cuisine-wrap"),
    cuisineSelect: $("#cuisine-select"),
    cataloguePill: $("#catalogue-pill"),
    cataloguePillText: $("#catalogue-pill-text"),
    prefsDetails: $("#prefs-details"),
    prefsSummary: $("#prefs-summary"),
    prefDiet: $("#pref-diet"),
    prefCalories: $("#pref-calories"),
    prefGoal: $("#pref-goal"),
    prefsNote: $("#prefs-note"),
    prefsApplyBtn: $("#prefs-apply-btn"),
    prefsResetBtn: $("#prefs-reset-btn"),
    modalRoot: $("#modal-root"),
  };

  const DEFAULT_PREFS = Object.freeze({
    conversation_id: null,
    diet: "any",
    max_calories_per_serving: null,
    nutrition_goal: null,
    revision: 0,
  });

  const state = {
    account: null,
    conversations: [],
    activeId: null,
    conversation: null,
    messages: [],
    prefs: { ...DEFAULT_PREFS },
    loadingConversation: false,
    sending: false,
    pendingUserText: null,
    mode: "free",
    cuisines: null,
    meta: null,
    catalogueReady: false,
    seedState: "running",
    seedTimer: null,
    authEmail: "",
    resultsCache: {},
    resultLoads: new Set(),
    busyProposalId: null,
    prefBusy: false,
    detailContext: null,
    hasEnteredApp: false,
  };

  // ------------------------------------------------------------------ utils
  function escapeHtml(value) {
    return String(value ?? "").replace(/[&<>"']/g, (ch) => {
      switch (ch) {
        case "&": return "&amp;";
        case "<": return "&lt;";
        case ">": return "&gt;";
        case '"': return "&quot;";
        case "'": return "&#39;";
        default: return ch;
      }
    });
  }

  function safeHttpsUrl(value) {
    return typeof value === "string" && /^https:\/\//i.test(value) ? value : null;
  }

  function makeIdempotencyKey() {
    if (window.crypto && typeof window.crypto.randomUUID === "function") {
      return window.crypto.randomUUID();
    }
    return `ui-${Date.now()}-${Math.random().toString(16).slice(2)}-${Math.random().toString(16).slice(2)}`;
  }

  function titleCase(value) {
    const text = String(value || "").replace(/_/g, " ").toLowerCase();
    return text ? text.charAt(0).toUpperCase() + text.slice(1) : "";
  }

  function formatRelativeTime(iso) {
    if (!iso) return "";
    const date = new Date(iso);
    if (Number.isNaN(date.getTime())) return "";
    const now = new Date();
    const diffMs = now.getTime() - date.getTime();
    const diffMin = Math.round(diffMs / 60000);
    if (diffMin < 1) return "Just now";
    if (diffMin < 60) return `${diffMin}m ago`;
    const sameDay = date.toDateString() === now.toDateString();
    if (sameDay) {
      return date.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
    }
    const yesterday = new Date(now);
    yesterday.setDate(now.getDate() - 1);
    if (date.toDateString() === yesterday.toDateString()) return "Yesterday";
    return date.toLocaleDateString([], { month: "short", day: "numeric" });
  }

  function parseErrorDetail(detail) {
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) {
      const first = detail[0];
      if (first && typeof first === "object") {
        return String(first.msg || "The request could not be validated.").replace(/^Value error, /, "");
      }
      return String(first || "The request could not be validated.");
    }
    if (detail && typeof detail === "object") {
      return String(detail.message || detail.msg || JSON.stringify(detail).slice(0, 200));
    }
    return "Something went wrong. Please try again.";
  }

  async function api(path, options = {}) {
    const { method = "GET", body } = options;
    const init = {
      method,
      credentials: "same-origin",
      headers: { Accept: "application/json" },
    };
    if (body !== undefined) {
      init.headers["Content-Type"] = "application/json";
      init.body = JSON.stringify(body);
    }
    let response;
    try {
      response = await fetch(path, init);
    } catch (_err) {
      const networkError = new Error("Cannot reach the server. Check that FridgeToFork is running.");
      networkError.status = 0;
      throw networkError;
    }
    let payload = null;
    const raw = await response.text();
    if (raw) {
      try {
        payload = JSON.parse(raw);
      } catch (_err) {
        payload = raw;
      }
    }
    if (!response.ok) {
      const message = payload && typeof payload === "object"
        ? parseErrorDetail(payload.detail ?? payload.message)
        : `Request failed (${response.status}).`;
      const error = new Error(message);
      error.status = response.status;
      throw error;
    }
    return payload;
  }

  function toast(message, kind = "info", duration = 4400) {
    if (!message) return;
    const node = document.createElement("div");
    node.className = `toast ${kind}`;
    node.innerHTML = `<span class="toast-dot" aria-hidden="true"></span><span>${escapeHtml(message)}</span>`;
    els.toastRoot.appendChild(node);
    window.setTimeout(() => {
      node.style.transition = "opacity .2s ease, transform .2s ease";
      node.style.opacity = "0";
      node.style.transform = "translateY(-6px)";
      window.setTimeout(() => node.remove(), 220);
    }, duration);
  }

  function clearFormError(form) {
    $$(".form-error", form).forEach((node) => node.remove());
    $$(".input-error", form).forEach((node) => node.classList.remove("input-error"));
  }

  function showFormError(form, message) {
    clearFormError(form);
    const node = document.createElement("div");
    node.className = "form-error";
    node.setAttribute("role", "alert");
    node.textContent = message;
    form.appendChild(node);
  }

  function setButtonBusy(button, busy, idleLabel, busyLabel) {
    if (!button) return;
    button.disabled = Boolean(busy);
    if (idleLabel) {
      button.textContent = busy ? busyLabel || idleLabel : idleLabel;
    }
  }

  // ------------------------------------------------------------------ auth views
  const AUTH_VIEW_IDS = {
    signin: "auth-view-signin",
    signup: "auth-view-signup",
    otp: "auth-view-otp",
    forgot: "auth-view-forgot",
    reset: "auth-view-reset",
  };

  function showAuthView(name) {
    for (const [key, id] of Object.entries(AUTH_VIEW_IDS)) {
      const node = document.getElementById(id);
      if (node) node.hidden = key !== name;
    }
    const firstInput = $(`#${AUTH_VIEW_IDS[name] || ""} input`);
    if (firstInput) window.setTimeout(() => firstInput.focus(), 30);
  }

  function showAuthScreen(view = "signin") {
    els.appShell.hidden = true;
    els.authScreen.hidden = false;
    showAuthView(view);
  }

  function signedOut(message, view = "signin") {
    stopSeedPolling();
    state.account = null;
    state.conversations = [];
    state.activeId = null;
    state.conversation = null;
    state.messages = [];
    state.prefs = { ...DEFAULT_PREFS };
    state.loadingConversation = false;
    state.sending = false;
    state.pendingUserText = null;
    state.resultsCache = {};
    state.resultLoads.clear();
    state.busyProposalId = null;
    state.prefBusy = false;
    state.detailContext = null;
    state.hasEnteredApp = false;
    closeModal();
    closeSidebar();
    els.modalRoot.innerHTML = "";
    showAuthScreen(view);
    if (message) toast(message, "success");
  }

  function bindAuthForms() {
    document.addEventListener("click", (event) => {
      const target = event.target.closest("[data-auth-view]");
      if (!target) return;
      showAuthView(target.dataset.authView);
    });

    const signinForm = $("#signin-form");
    signinForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      clearFormError(signinForm);
      const email = $("#signin-email").value.trim();
      const password = $("#signin-password").value;
      if (!email || !password) {
        showFormError(signinForm, "Enter your email and password.");
        return;
      }
      const button = $('button[type="submit"]', signinForm);
      setButtonBusy(button, true, "", "Signing in…");
      try {
        const data = await api("/api/auth/sign-in", { method: "POST", body: { email, password } });
        $("#signin-password").value = "";
        toast("Welcome back.", "success", 2600);
        await enterApp(data.account);
      } catch (error) {
        showFormError(signinForm, error.message);
      } finally {
        setButtonBusy(button, false, "Sign in", "");
      }
    });

    const signupForm = $("#signup-form");
    signupForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      clearFormError(signupForm);
      const email = $("#signup-email").value.trim();
      const password = $("#signup-password").value;
      const confirm = $("#signup-confirm").value;
      if (!email) {
        showFormError(signupForm, "Enter your email address.");
        return;
      }
      if (password.length < 8) {
        showFormError(signupForm, "Password must be at least 8 characters.");
        return;
      }
      if (password !== confirm) {
        showFormError(signupForm, "Passwords do not match.");
        $("#signup-confirm").classList.add("input-error");
        return;
      }
      const button = $('button[type="submit"]', signupForm);
      setButtonBusy(button, true, "", "Creating account…");
      try {
        const data = await api("/api/auth/register", { method: "POST", body: { email, password } });
        state.authEmail = email;
        $("#otp-email-label").textContent = email;
        $("#otp-code").value = "";
        const hint = $("#otp-dev-hint");
        if (data.dev_otp) {
          $("#otp-code").value = data.dev_otp;
          hint.hidden = false;
          hint.innerHTML = `Local demo inbox · your verification code is <strong>${escapeHtml(data.dev_otp)}</strong> (pre-filled).`;
        } else {
          hint.hidden = true;
          hint.innerHTML = "";
        }
        $("#signup-password").value = "";
        $("#signup-confirm").value = "";
        showAuthView("otp");
        toast(data.message || "Verification code sent.", "info");
      } catch (error) {
        showFormError(signupForm, error.message);
      } finally {
        setButtonBusy(button, false, "Create account", "");
      }
    });

    const otpForm = $("#otp-form");
    otpForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      clearFormError(otpForm);
      const email = state.authEmail || $("#otp-email-label").textContent;
      const code = $("#otp-code").value.trim();
      if (!email || !code) {
        showFormError(otpForm, "Enter the verification code from your email.");
        return;
      }
      const button = $('button[type="submit"]', otpForm);
      setButtonBusy(button, true, "", "Verifying…");
      try {
        const data = await api("/api/auth/verify", { method: "POST", body: { email, code } });
        $("#otp-code").value = "";
        toast("Email verified — welcome to FridgeToFork.", "success", 3000);
        await enterApp(data.account);
      } catch (error) {
        showFormError(otpForm, error.message);
      } finally {
        setButtonBusy(button, false, "Verify & continue", "");
      }
    });

    $("#resend-otp-btn").addEventListener("click", async (event) => {
      const button = event.currentTarget;
      clearFormError(otpForm);
      const email = state.authEmail || $("#otp-email-label").textContent;
      if (!email) return;
      button.disabled = true;
      try {
        const data = await api("/api/auth/resend-otp", { method: "POST", body: { email } });
        const hint = $("#otp-dev-hint");
        if (data.dev_otp) {
          $("#otp-code").value = data.dev_otp;
          hint.hidden = false;
          hint.innerHTML = `Local demo inbox · new verification code is <strong>${escapeHtml(data.dev_otp)}</strong> (pre-filled).`;
        }
        toast(data.message || "If the account is pending, a new code has been sent.", "info");
      } catch (error) {
        showFormError(otpForm, error.message);
      } finally {
        button.disabled = false;
      }
    });

    const forgotForm = $("#forgot-form");
    forgotForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      clearFormError(forgotForm);
      const email = $("#forgot-email").value.trim();
      if (!email) {
        showFormError(forgotForm, "Enter your email address.");
        return;
      }
      const button = $('button[type="submit"]', forgotForm);
      setButtonBusy(button, true, "", "Sending…");
      try {
        const data = await api("/api/auth/password-reset/request", { method: "POST", body: { email } });
        state.authEmail = email;
        const devHint = $("#reset-dev-hint");
        const tokenInput = $("#reset-token");
        const resetSub = $("#reset-sub");
        if (data.dev_reset_token) {
          tokenInput.value = data.dev_reset_token;
          devHint.hidden = false;
          devHint.innerHTML = `Local demo inbox · reset token <strong>${escapeHtml(data.dev_reset_token)}</strong> (pre-filled).`;
          resetSub.textContent = "Your demo reset token has been filled in. Choose a new password.";
        } else {
          tokenInput.value = "";
          devHint.hidden = true;
          devHint.innerHTML = "";
          resetSub.textContent = "Paste the reset token from your email and choose a new password.";
        }
        $("#reset-password").value = "";
        $("#reset-confirm").value = "";
        showAuthView("reset");
        toast(data.message || "Password reset requested.", "info");
      } catch (error) {
        showFormError(forgotForm, error.message);
      } finally {
        setButtonBusy(button, false, "Send reset link", "");
      }
    });

    const resetForm = $("#reset-form");
    resetForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      clearFormError(resetForm);
      const token = $("#reset-token").value.trim();
      const password = $("#reset-password").value;
      const confirm = $("#reset-confirm").value;
      if (!token) {
        showFormError(resetForm, "Enter your reset token.");
        return;
      }
      if (password.length < 8) {
        showFormError(resetForm, "Password must be at least 8 characters.");
        return;
      }
      if (password !== confirm) {
        showFormError(resetForm, "Passwords do not match.");
        $("#reset-confirm").classList.add("input-error");
        return;
      }
      const button = $('button[type="submit"]', resetForm);
      setButtonBusy(button, true, "", "Updating…");
      try {
        const data = await api("/api/auth/password-reset/confirm", {
          method: "POST",
          body: { token, new_password: password },
        });
        $("#reset-token").value = "";
        $("#reset-password").value = "";
        $("#reset-confirm").value = "";
        $("#reset-dev-hint").hidden = true;
        if (state.authEmail) $("#signin-email").value = state.authEmail;
        showAuthView("signin");
        toast(data.message || "Password updated. Sign in with your new password.", "success", 5000);
      } catch (error) {
        showFormError(resetForm, error.message);
      } finally {
        setButtonBusy(button, false, "Update password", "");
      }
    });
  }

  // ------------------------------------------------------------------ app entry
  async function enterApp(account) {
    state.account = account;
    state.conversations = [];
    state.activeId = null;
    state.conversation = null;
    state.messages = [];
    state.resultsCache = {};
    state.resultLoads.clear();
    state.hasEnteredApp = true;
    els.authScreen.hidden = true;
    els.appShell.hidden = false;
    $("#account-email").textContent = account.email;
    $("#account-avatar").textContent = (account.email || "U").trim().charAt(0).toUpperCase();
    startDraft({ focus: false });
    await Promise.allSettled([loadMeta(), loadConversations()]);
    if (state.conversations.length > 0) {
      await selectConversation(state.conversations[0].conversation_id);
    } else {
      startDraft();
    }
  }

  async function refreshSession() {
    try {
      const data = await api("/api/auth/me");
      await enterApp(data.account);
    } catch (error) {
      if (error.status && error.status !== 401) {
        toast(error.message, "error");
      }
      showAuthScreen("signin");
    }
  }

  // ------------------------------------------------------------------ meta / seed readiness
  function stopSeedPolling() {
    if (state.seedTimer) {
      window.clearInterval(state.seedTimer);
      state.seedTimer = null;
    }
  }

  function applyMeta(meta) {
    state.meta = meta;
    state.cuisines = meta.cuisines || null;
    renderCuisines();
    applySeed(meta.seed);
  }

  function applySeed(seed) {
    const stateName = (seed && seed.state) || "idle";
    state.seedState = stateName;
    const ready = Boolean(
      seed &&
      stateName === "ready" &&
      seed.available !== false &&
      seed.roles_ready !== false
    );
    state.catalogueReady = ready;
    let displayState = "running";
    let text = "Preparing recipes…";
    if (ready) {
      displayState = "ready";
      const count = Number(seed.recipe_count || 0);
      text = count > 0 ? `Catalogue ready · ${count.toLocaleString()} recipes` : "Catalogue ready";
      if (seed.seeded) text = `Catalogue ready · ${count.toLocaleString()} recipes`;
    } else if (stateName === "error") {
      displayState = "error";
      text = "Catalogue unavailable";
    } else if (stateName === "running") {
      displayState = "running";
      text = "Preparing recipes…";
    } else if (stateName === "idle") {
      displayState = "running";
      text = "Checking catalogue…";
    }
    els.cataloguePill.dataset.state = displayState;
    els.cataloguePillText.textContent = text;
    els.cataloguePill.title = (seed && seed.message) || text;
    updateComposerState();
  }

  async function loadMeta() {
    try {
      const meta = await api("/api/meta");
      applyMeta(meta);
      if (!state.catalogueReady && state.seedState !== "error") {
        startSeedPolling();
      }
    } catch (_error) {
      els.cataloguePill.dataset.state = "error";
      els.cataloguePillText.textContent = "Status unavailable";
      state.catalogueReady = false;
      updateComposerState();
    }
  }

  function startSeedPolling() {
    if (state.seedTimer) return;
    state.seedTimer = window.setInterval(async () => {
      try {
        const meta = await api("/api/meta");
        applyMeta(meta);
        if (state.catalogueReady || state.seedState === "error") {
          stopSeedPolling();
        }
      } catch (_error) {
        // Keep polling quietly while the app is starting up.
      }
    }, 3000);
  }

  function renderCuisines() {
    const select = els.cuisineSelect;
    const previous = select.value;
    const cuisines = (state.cuisines && Array.isArray(state.cuisines.cuisines))
      ? state.cuisines.cuisines
      : [];
    if (!cuisines.length) {
      select.innerHTML = '<option value="">Any cuisine</option>';
      select.disabled = true;
      return;
    }
    select.disabled = false;
    const options = ['<option value="">Any cuisine</option>'].concat(
      cuisines.map((item) => {
        const label = `${item.label} (${item.recipe_count})`;
        return `<option value="${escapeHtml(item.cuisine_id)}">${escapeHtml(label)}</option>`;
      })
    );
    select.innerHTML = options.join("");
    if (cuisines.some((item) => item.cuisine_id === previous)) {
      select.value = previous;
    }
  }

  // ------------------------------------------------------------------ conversations
  async function loadConversations() {
    try {
      const data = await api("/api/conversations");
      state.conversations = Array.isArray(data.conversations) ? data.conversations : [];
      renderSidebar();
    } catch (error) {
      if (error.status === 401) {
        signedOut();
        return;
      }
      toast(error.message, "error");
    }
  }

  function renderSidebar() {
    if (!state.conversations.length) {
      els.conversationList.innerHTML = '<div class="conversation-empty">No conversations yet. Your chats will appear here.</div>';
      return;
    }
    els.conversationList.innerHTML = state.conversations.map((conversation) => {
      const id = conversation.conversation_id;
      const title = conversation.title || "New conversation";
      const active = id === state.activeId ? " active" : "";
      return `
        <div class="conversation-item${active}" data-conversation-id="${escapeHtml(id)}">
          <button type="button" class="conversation-open" data-action="open-conversation" data-conversation-id="${escapeHtml(id)}">
            <span class="conversation-title">${escapeHtml(title)}</span>
            <span class="conversation-time">${escapeHtml(formatRelativeTime(conversation.updated_at || conversation.created_at))}</span>
          </button>
          <button type="button" class="conversation-delete" data-action="delete-conversation" data-conversation-id="${escapeHtml(id)}" aria-label="Delete conversation ${escapeHtml(title)}" title="Delete conversation">
            <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M4 7h16M9 7V4h6v3M7 7l1 13h8l1-13M10 11v5M14 11v5"/></svg>
          </button>
        </div>`;
    }).join("");
  }

  function startDraft(options = {}) {
    if (state.sending) return;
    state.activeId = null;
    state.conversation = null;
    state.messages = [];
    state.prefs = { ...DEFAULT_PREFS };
    state.loadingConversation = false;
    closeSidebar();
    renderSidebar();
    renderHeader();
    renderPrefs();
    renderMessages();
    updateComposerState();
    if (options.focus !== false) els.messageInput.focus();
  }

  async function selectConversation(id) {
    if (!id || state.sending) return;
    state.activeId = id;
    state.loadingConversation = true;
    state.messages = [];
    closeSidebar();
    renderSidebar();
    renderMessages();
    try {
      const data = await api(`/api/conversations/${encodeURIComponent(id)}`);
      if (state.activeId !== id) return;
      state.conversation = data.conversation;
      state.messages = Array.isArray(data.messages) ? data.messages : [];
      state.prefs = data.preferences || { ...DEFAULT_PREFS };
      state.loadingConversation = false;
      const idx = state.conversations.findIndex((item) => item.conversation_id === id);
      if (idx >= 0) state.conversations[idx] = data.conversation;
      renderSidebar();
      renderHeader();
      renderPrefs();
      renderMessages();
      updateComposerState();
      scrollToBottom();
      const queryIds = collectQueryIds(state.messages);
      if (queryIds.length) fetchResultsForQueries(id, queryIds);
    } catch (error) {
      if (state.activeId !== id) return;
      state.loadingConversation = false;
      if (error.status === 404 || error.status === 401) {
        if (error.status === 401) signedOut();
        else {
          toast("That conversation no longer exists.", "error");
          await loadConversations();
          if (state.conversations.length) await selectConversation(state.conversations[0].conversation_id);
          else startDraft();
        }
      } else {
        toast(error.message, "error");
        renderMessages();
      }
    }
  }

  function collectQueryIds(messages) {
    const ids = [];
    const seen = new Set();
    for (const message of messages) {
      if (message.role !== "assistant") continue;
      const metadata = message.metadata || {};
      if (metadata.query_id && !seen.has(metadata.query_id)) {
        seen.add(metadata.query_id);
        ids.push(metadata.query_id);
      }
    }
    return ids;
  }

  async function fetchResultsForQueries(conversationId, queryIds) {
    const missing = queryIds.filter((queryId) => !state.resultsCache[queryId] && !state.resultLoads.has(queryId));
    if (!missing.length) return;
    for (const queryId of missing) state.resultLoads.add(queryId);
    await Promise.allSettled(missing.map(async (queryId) => {
      try {
        const data = await api(`/api/conversations/${encodeURIComponent(conversationId)}/queries/${encodeURIComponent(queryId)}`);
        state.resultsCache[queryId] = {
          conversationId,
          results: data.results,
          proposal: data.relaxation_proposal || null,
          error: null,
          loadingMore: false,
        };
      } catch (error) {
        state.resultsCache[queryId] = {
          conversationId,
          results: null,
          proposal: null,
          error: error.message,
          loadingMore: false,
        };
      } finally {
        state.resultLoads.delete(queryId);
      }
    }));
    if (state.activeId === conversationId) renderMessages();
  }

  async function loadConversation(id, options = {}) {
    if (!id) return;
    if (!options.quiet) {
      state.loadingConversation = true;
      renderMessages();
    }
    try {
      const data = await api(`/api/conversations/${encodeURIComponent(id)}`);
      if (state.activeId !== id) return;
      state.conversation = data.conversation;
      state.messages = Array.isArray(data.messages) ? data.messages : [];
      state.prefs = data.preferences || { ...DEFAULT_PREFS };
      state.loadingConversation = false;
      const idx = state.conversations.findIndex((item) => item.conversation_id === id);
      if (idx >= 0) state.conversations[idx] = data.conversation;
      renderSidebar();
      renderHeader();
      renderPrefs();
      renderMessages();
      updateComposerState();
      const queryIds = collectQueryIds(state.messages);
      if (queryIds.length) fetchResultsForQueries(id, queryIds);
    } catch (error) {
      if (state.activeId !== id) return;
      state.loadingConversation = false;
      if (error.status === 401) {
        signedOut();
        return;
      }
      if (error.status === 404) {
        toast("That conversation no longer exists.", "error");
        await loadConversations();
        if (state.conversations.length) await selectConversation(state.conversations[0].conversation_id);
        else startDraft();
      } else {
        toast(error.message, "error");
        renderMessages();
      }
    }
  }

  function openDeleteConversationModal(conversationId) {
    const conversation = state.conversations.find((item) => item.conversation_id === conversationId);
    const title = (conversation && conversation.title) || "this conversation";
    mountModal(`
      <div class="modal-backdrop" data-modal-backdrop>
        <div class="modal small" role="dialog" aria-modal="true" aria-label="Delete conversation">
          <div class="modal-header">
            <div><h3>Delete conversation?</h3><p>This permanently removes its messages and saved search state.</p></div>
            <button type="button" class="modal-close" data-close-modal aria-label="Close">×</button>
          </div>
          <div class="modal-body">
            <p style="margin:0;color:var(--text-soft);font-size:14px;line-height:1.6;">“${escapeHtml(title)}” will be deleted for your account. This cannot be undone.</p>
          </div>
          <div class="modal-footer">
            <button type="button" class="ghost-btn" data-close-modal>Cancel</button>
            <button type="button" class="primary-btn danger" data-action="confirm-delete-conversation" data-conversation-id="${escapeHtml(conversationId)}">Delete conversation</button>
          </div>
        </div>
      </div>`);
  }

  async function confirmDeleteConversation(button) {
    const conversationId = button.dataset.conversationId;
    button.disabled = true;
    button.textContent = "Deleting…";
    try {
      await api(`/api/conversations/${encodeURIComponent(conversationId)}`, {
        method: "DELETE",
        body: { confirm: true },
      });
      closeModal();
      toast("Conversation deleted.", "success", 3000);
      state.conversations = state.conversations.filter((item) => item.conversation_id !== conversationId);
      for (const [queryId, entry] of Object.entries(state.resultsCache)) {
        if (entry.conversationId === conversationId) delete state.resultsCache[queryId];
      }
      if (state.activeId === conversationId) {
        if (state.conversations.length) await selectConversation(state.conversations[0].conversation_id);
        else startDraft();
      } else {
        renderSidebar();
      }
    } catch (error) {
      button.disabled = false;
      button.textContent = "Delete conversation";
      toast(error.message, "error");
    }
  }

  // ------------------------------------------------------------------ header / prefs / composer
  function renderHeader() {
    const title = state.conversation ? state.conversation.title : "New chat";
    $("#conversation-title").textContent = title || "New chat";
    $("#conversation-subtitle").textContent = state.conversation
      ? "Ingredient-aware recipe conversation"
      : "Ask about ingredients or a dish";
    document.title = state.conversation
      ? `${title || "Conversation"} · FridgeToFork`
      : "FridgeToFork — Cook with what you have";
  }

  function prefSummaryText(prefs) {
    if (!state.activeId) return "Available once you start a chat";
    const parts = [];
    if (prefs.diet && prefs.diet !== "any") parts.push(titleCase(prefs.diet));
    if (prefs.max_calories_per_serving != null) parts.push(`≤ ${prefs.max_calories_per_serving} kcal`);
    if (prefs.nutrition_goal) parts.push(titleCase(prefs.nutrition_goal));
    return parts.length ? parts.join(" · ") : "No filters";
  }

  function renderPrefs() {
    const prefs = state.prefs || DEFAULT_PREFS;
    els.prefDiet.value = prefs.diet || "any";
    els.prefCalories.value = prefs.max_calories_per_serving != null ? String(prefs.max_calories_per_serving) : "";
    els.prefGoal.value = prefs.nutrition_goal || "";
    els.prefsSummary.textContent = prefSummaryText(prefs);
    const locked = !state.activeId || state.sending || state.prefBusy;
    els.prefDiet.disabled = locked;
    els.prefCalories.disabled = locked;
    els.prefGoal.disabled = locked;
    els.prefsApplyBtn.disabled = locked;
    els.prefsResetBtn.disabled = locked;
    els.prefsApplyBtn.textContent = state.prefBusy ? "Applying…" : "Apply filters";
    els.prefsDetails.classList.toggle("disabled", !state.activeId);
    els.prefsNote.textContent = state.activeId
      ? "Applied to this conversation and any active search."
      : "Start a chat to set taste filters.";
  }

  function updateComposerState() {
    const ready = state.catalogueReady;
    els.sendBtn.disabled = state.sending || !ready;
    els.messageInput.disabled = false;
    els.cuisineSelect.disabled = !ready || state.mode !== "ingredients" || !(state.cuisines && state.cuisines.cuisines && state.cuisines.cuisines.length);
    const hint = $("#composer-hint");
    if (!ready) {
      hint.textContent = state.seedState === "error"
        ? "Recipe catalogue is unavailable. Try restarting the app."
        : "Preparing the local recipe catalogue — you can type while it loads.";
    } else {
      hint.textContent = "Enter to send · Shift + Enter for a new line";
    }
    $("#composer-context").textContent = state.activeId
      ? `Conversation filters rev ${state.prefs.revision || 0}`
      : "Filters can be set after your first message.";
    renderPrefsLockStateOnly();
  }

  function renderPrefsLockStateOnly() {
    // Keep Apply/Reset state in sync without overwriting what the user is typing.
    const locked = !state.activeId || state.sending || state.prefBusy;
    els.prefsApplyBtn.disabled = locked;
    els.prefsResetBtn.disabled = locked;
  }

  function setMode(mode) {
    if (!["free", "ingredients", "dish"].includes(mode)) return;
    state.mode = mode;
    $$(".mode-btn").forEach((button) => {
      const active = button.dataset.mode === mode;
      button.classList.toggle("active", active);
      button.setAttribute("aria-pressed", active ? "true" : "false");
    });
    els.cuisineWrap.hidden = mode !== "ingredients";
    const input = els.messageInput;
    if (mode === "ingredients") {
      input.placeholder = "List ingredients, comma separated… e.g. paneer, tomato, onion";
    } else if (mode === "dish") {
      input.placeholder = "Name a dish… e.g. Masala dosa";
    } else {
      input.placeholder = "Ask anything… e.g. What can I make with paneer, tomato and onion?";
    }
    updateComposerState();
  }

  function autoResizeInput() {
    const input = els.messageInput;
    input.style.height = "auto";
    input.style.height = `${Math.min(input.scrollHeight, 170)}px`;
  }

  function buildMessageBody(text) {
    const mode = state.mode;
    const body = { mode, idempotency_key: makeIdempotencyKey() };
    if (mode === "free") {
      body.text = text;
    } else if (mode === "ingredients") {
      body.ingredients_text = text;
      const cuisineId = els.cuisineSelect.value;
      if (cuisineId) {
        body.cuisine_id = cuisineId;
        const snapshotVersion = state.cuisines && state.cuisines.snapshot_version;
        if (snapshotVersion) body.cuisine_snapshot_version = snapshotVersion;
      }
    } else {
      body.recipe_name = text;
    }
    return body;
  }

  function applyInteractionResponse(data) {
    if (!data) return;
    if (data.preferences) state.prefs = data.preferences;
    if (data.conversation) {
      state.conversation = data.conversation;
      const idx = state.conversations.findIndex((item) => item.conversation_id === data.conversation.conversation_id);
      if (idx >= 0) state.conversations[idx] = data.conversation;
      else state.conversations.unshift(data.conversation);
    }
    const reply = data.reply || {};
    if (reply.query_id && data.results) {
      state.resultsCache[reply.query_id] = {
        conversationId: state.activeId,
        results: data.results,
        proposal: data.relaxation_proposal || null,
        error: null,
        loadingMore: false,
      };
    }
  }

  function replyIsError(reply) {
    if (!reply) return false;
    return ["VALIDATION_ERROR", "UNAUTHORIZED", "PROVIDER_FAILURE", "UNAVAILABLE", "STALE"].includes(reply.status);
  }

  async function sendMessageFromComposer() {
    if (state.sending) return;
    if (!state.catalogueReady) {
      toast(
        state.seedState === "error"
          ? "The recipe catalogue is unavailable. Restart the app or check the logs."
          : "The recipe catalogue is still being prepared. Try again in a moment.",
        "info"
      );
      return;
    }
    const text = els.messageInput.value.trim();
    if (!text) return;
    const body = buildMessageBody(text);
    els.messageInput.value = "";
    autoResizeInput();
    state.sending = true;
    state.pendingUserText = text;
    updateComposerState();
    renderMessages();
    scrollToBottom();

    try {
      if (!state.activeId) {
        const title = text.replace(/\s+/g, " ").trim().slice(0, 60) || "New conversation";
        const created = await api("/api/conversations", { method: "POST", body: { title } });
        state.activeId = created.conversation.conversation_id;
        state.conversation = created.conversation;
        state.prefs = created.preferences || { ...DEFAULT_PREFS };
        state.messages = [];
        const existing = state.conversations.findIndex((item) => item.conversation_id === state.activeId);
        if (existing >= 0) state.conversations[existing] = created.conversation;
        else state.conversations.unshift(created.conversation);
        renderSidebar();
        renderHeader();
        renderPrefs();
      }
      body.expected_preference_revision = state.prefs ? state.prefs.revision : 0;
      const data = await api(`/api/conversations/${encodeURIComponent(state.activeId)}/messages`, {
        method: "POST",
        body,
      });
      state.pendingUserText = null;
      applyInteractionResponse(data);
      const reply = data.reply || {};
      if (replyIsError(reply)) {
        toast(reply.message || "The request could not be completed.", "error");
      } else if (reply.status === "NO_MATCH" && reply.message) {
        // The assistant bubble and results block show this; keep the toast quiet.
      }
      await loadConversation(state.activeId, { quiet: true });
      scrollToBottom();
    } catch (error) {
      state.pendingUserText = null;
      if (!els.messageInput.value.trim()) {
        els.messageInput.value = text;
        autoResizeInput();
      }
      if (error.status === 401) {
        signedOut();
      } else {
        toast(error.message || "Unable to send that message.", "error");
        if (state.activeId && error.status === 404) {
          await loadConversations();
          startDraft();
        } else {
          renderMessages();
        }
      }
    } finally {
      state.sending = false;
      state.pendingUserText = null;
      updateComposerState();
      renderMessages();
      els.messageInput.focus();
    }
  }

  async function applyPreferences() {
    if (!state.activeId || state.sending || state.prefBusy) return;
    const current = state.prefs || DEFAULT_PREFS;
    const diet = els.prefDiet.value || "any";
    const caloriesRaw = els.prefCalories.value.trim();
    const goal = els.prefGoal.value || "";
    let calories = null;
    if (caloriesRaw !== "") {
      const parsed = Number(caloriesRaw);
      if (!Number.isInteger(parsed) || parsed < 1 || parsed > 5000) {
        toast("Max calories must be a whole number between 1 and 5000.", "error");
        return;
      }
      calories = parsed;
    }
    const payload = { expected_revision: current.revision, clear_fields: [] };
    let changed = false;
    if (diet !== (current.diet || "any")) {
      if (diet === "any") payload.clear_fields.push("diet");
      else payload.diet = diet;
      changed = true;
    }
    if (calories !== (current.max_calories_per_serving ?? null)) {
      if (calories === null) payload.clear_fields.push("max_calories_per_serving");
      else payload.max_calories_per_serving = calories;
      changed = true;
    }
    if (goal !== (current.nutrition_goal || "")) {
      if (!goal) payload.clear_fields.push("nutrition_goal");
      else payload.nutrition_goal = goal;
      changed = true;
    }
    if (!changed) {
      toast("Those filters are already applied.", "info", 2600);
      els.prefsDetails.open = false;
      return;
    }
    if (!payload.clear_fields.length) delete payload.clear_fields;
    state.prefBusy = true;
    renderPrefs();
    try {
      const data = await api(`/api/conversations/${encodeURIComponent(state.activeId)}/preferences`, {
        method: "PUT",
        body: payload,
      });
      applyInteractionResponse(data);
      const reply = data.reply || {};
      if (reply.status === "VALIDATION_ERROR" && reply.reason === "INVALID_PREFERENCE_UPDATE") {
        toast(reply.message || "Those filters could not be saved.", "error");
      } else if (reply.status === "STALE") {
        toast(reply.message || "Preferences changed — reloading.", "error");
      } else if (reply.query_id) {
        toast(reply.explanation || reply.message || "Filters saved and search refreshed.", "success", 3200);
      } else {
        toast("Filters saved.", "success", 2600);
      }
      state.prefBusy = false;
      await loadConversation(state.activeId, { quiet: true });
      if (!replyIsError(reply)) els.prefsDetails.open = false;
      scrollToBottom();
    } catch (error) {
      state.prefBusy = false;
      if (error.status === 401) {
        signedOut();
        return;
      }
      toast(error.message, "error");
      renderPrefs();
    } finally {
      state.prefBusy = false;
      renderPrefs();
      updateComposerState();
    }
  }

  // ------------------------------------------------------------------ chat rendering
  function loadingBubbleHtml() {
    return `
      <div class="msg assistant">
        <div class="msg-avatar" aria-hidden="true">F</div>
        <div class="msg-assistant-body"><div class="typing-bubble"><span class="typing-dots"><i></i><i></i><i></i></span> Loading conversation…</div></div>
      </div>`;
  }

  function assistantMessageHtml(message) {
    const metadata = message.metadata || {};
    let bubbleClass = "";
    if (metadata.reply_status === "CLARIFICATION") bubbleClass = "status-clarification";
    else if (["VALIDATION_ERROR", "UNAVAILABLE", "PROVIDER_FAILURE", "UNAUTHORIZED", "STALE"].includes(metadata.reply_status)) {
      bubbleClass = "status-error";
    }
    const content = message.content || "";
    let resultSlot = "";
    if (metadata.query_id) {
      resultSlot = `<div class="result-slot" data-query-id="${escapeHtml(metadata.query_id)}">${resultsBlockHtml(metadata.query_id)}</div>`;
    }
    return `
      <div class="msg assistant">
        <div class="msg-avatar" aria-hidden="true">F</div>
        <div class="msg-assistant-body">
          <div class="assistant-bubble ${bubbleClass}">${escapeHtml(content)}</div>
          ${resultSlot}
        </div>
      </div>`;
  }

  function renderMessages() {
    const container = els.messages;
    if (state.loadingConversation && state.messages.length === 0) {
      els.welcome.hidden = true;
      container.innerHTML = loadingBubbleHtml();
      return;
    }
    const hasConversationContent = state.messages.length > 0 || Boolean(state.pendingUserText);
    els.welcome.hidden = hasConversationContent;

    let html = "";
    for (const message of state.messages) {
      if (message.role === "user") {
        html += `<div class="msg user"><div class="user-bubble">${escapeHtml(message.content)}</div></div>`;
      } else if (message.role === "assistant") {
        html += assistantMessageHtml(message);
      }
    }
    if (state.pendingUserText) {
      html += `<div class="msg user"><div class="user-bubble">${escapeHtml(state.pendingUserText)}</div></div>`;
      html += `
        <div class="msg assistant">
          <div class="msg-avatar" aria-hidden="true">F</div>
          <div class="msg-assistant-body">
            <div class="typing-bubble"><span class="typing-dots"><i></i><i></i><i></i></span> Searching recipes for you…</div>
          </div>
        </div>`;
    }
    container.innerHTML = html;
  }

  function scrollToBottom() {
    window.setTimeout(() => {
      els.chatScroll.scrollTop = els.chatScroll.scrollHeight;
    }, 30);
  }

  // ------------------------------------------------------------------ results rendering
  function resultsBlockHtml(queryId) {
    const entry = state.resultsCache[queryId];
    if (!entry) {
      return `
        <div class="results-block">
          <div class="results-status-note"><span class="typing-dots"><i></i><i></i><i></i></span> Loading matching recipes…</div>
        </div>`;
    }
    if (entry.error) {
      return `
        <div class="results-block">
          <div class="results-status-note error">${escapeHtml(entry.error)}</div>
        </div>`;
    }
    const page = entry.results;
    if (!page) {
      return `<div class="results-block"><div class="results-status-note">Results unavailable for this search.</div></div>`;
    }
    const status = page.status || {};
    const reliableCards = [].concat(page.local_cards || [], page.web_cards || []);
    const otherCards = page.other_cards || [];
    let html = '<div class="results-block">';

    const statusCode = status.status || "";
    const nonResultStatus = statusCode && statusCode !== "RESULTS";
    const showStatusNote = nonResultStatus || (!reliableCards.length && !otherCards.length && status.message);
    if (showStatusNote && status.message) {
      let noteClass = "warn";
      if (["UNAVAILABLE", "STALE", "VALIDATION_ERROR", "WEB_PROVIDER_FAILURE", "WEB_INVALID_EXTRACTION", "WEB_FAILURE", "WEB_FALLBACK_UNAVAILABLE"].includes(statusCode)) {
        noteClass = "error";
      } else if (statusCode === "PENDING") {
        noteClass = "";
      }
      html += `<div class="results-status-note ${noteClass}">${escapeHtml(status.message)}</div>`;
    }

    if (reliableCards.length) {
      const shown = page.visible_reliable_count || reliableCards.length;
      const total = page.total_reliable_count || reliableCards.length;
      html += `
        <div>
          <div class="results-section-head">Best matches <span class="count">${escapeHtml(shown)} of ${escapeHtml(total)}</span></div>
          <div class="results-grid">${reliableCards.map((card) => resultCardHtml(card, queryId, false)).join("")}</div>
        </div>`;
    }
    if (otherCards.length) {
      const shown = page.visible_other_count || otherCards.length;
      const total = page.total_other_count || otherCards.length;
      html += `
        <div>
          <div class="results-section-head">Other possibilities <span class="count">${escapeHtml(shown)} of ${escapeHtml(total)}</span></div>
          <div class="results-grid">${otherCards.map((card) => resultCardHtml(card, queryId, true)).join("")}</div>
        </div>`;
    }
    if (!reliableCards.length && !otherCards.length && !showStatusNote) {
      html += '<div class="results-status-note">No recipes to show yet. Try changing your ingredients or filters.</div>';
    }

    const proposal = entry.proposal;
    if (proposal && proposal.status === "open") {
      html += relaxationHtml(proposal, queryId);
    }

    if (page.continuation_cursor) {
      html += `
        <div class="show-more-row">
          <button type="button" class="show-more-btn" data-action="show-more" data-query-id="${escapeHtml(queryId)}" data-cursor="${escapeHtml(page.continuation_cursor)}" ${entry.loadingMore ? "disabled" : ""}>
            ${entry.loadingMore ? "Loading more…" : "Show more recipes"}
          </button>
        </div>`;
    }
    html += "</div>";
    return html;
  }

  function resultCardHtml(card, queryId, isOther) {
    const sourceTag = card.source_tag || (card.source === "web" ? "From the web" : "Local");
    const sourceClass = card.source === "web" ? " web" : "";
    const caloriesLabel = card.calories && card.calories.label ? card.calories.label : "";
    const cookingTime = card.cooking_time_mins != null ? `⏱ ${card.cooking_time_mins} min` : "";
    const matchStatus = card.match_status && card.match_status !== "UNKNOWN" ? titleCase(card.match_status) : "";
    const matchClass = /miss|unverified|no_match|weak/i.test(card.match_status || "") ? " warn" : " match";
    const sourceUrl = safeHttpsUrl(card.source_url);
    let footerNote = "";
    if (card.unverified) {
      footerNote = '<span class="result-note">Unverified web result</span>';
    } else if (sourceUrl) {
      footerNote = `<a class="result-note" href="${escapeHtml(sourceUrl)}" target="_blank" rel="noopener noreferrer">Open source ↗</a>`;
    }
    return `
      <article class="result-card${isOther ? " is-other" : ""}">
        <div class="result-card-top">
          <span class="source-tag${sourceClass}">${escapeHtml(sourceTag)}</span>
          <span class="rank-badge">#${escapeHtml(card.rank)}</span>
        </div>
        <h3 class="result-title">${escapeHtml(card.title)}</h3>
        <div class="result-meta">
          ${caloriesLabel ? `<span class="meta-chip">${escapeHtml(caloriesLabel)}</span>` : ""}
          ${cookingTime ? `<span class="meta-chip">${escapeHtml(cookingTime)}</span>` : ""}
          ${matchStatus ? `<span class="meta-chip${matchClass}">${escapeHtml(matchStatus)}</span>` : ""}
        </div>
        <p class="result-summary">${escapeHtml(card.ingredient_summary || "")}</p>
        <div class="result-card-footer">
          <button type="button" class="open-recipe-btn" data-action="open-recipe" data-query-id="${escapeHtml(queryId)}" data-candidate-id="${escapeHtml(card.candidate_id)}">
            View recipe <span aria-hidden="true">→</span>
          </button>
          ${footerNote}
        </div>
      </article>`;
  }

  function relaxationHtml(proposal, queryId) {
    const busy = state.busyProposalId === proposal.proposal_id;
    const options = (proposal.options || []).map((option) => `
      <div class="relax-option">
        <div class="relax-option-info">
          <strong>${escapeHtml(option.label)}</strong>
          ${option.evidence_note ? `<span>${escapeHtml(option.evidence_note)}</span>` : ""}
        </div>
        <button type="button" class="primary-btn" data-action="confirm-relax" data-query-id="${escapeHtml(queryId)}" data-proposal-id="${escapeHtml(proposal.proposal_id)}" data-kind="${escapeHtml(option.kind)}" ${busy ? "disabled" : ""}>
          ${busy ? "Searching…" : "Try this"}
        </button>
      </div>`).join("");
    return `
      <div class="relax-card">
        <div class="relax-head">
          <div class="relax-icon" aria-hidden="true">✨</div>
          <div>
            <h4>Loosen a filter to unlock local recipes</h4>
            <p>No recipe matches every taste filter right now. Pick one adjustment and FridgeToFork will search again for you.</p>
          </div>
        </div>
        <div class="relax-options">${options}</div>
        <div class="relax-footer">
          <button type="button" class="ghost-btn" data-action="decline-relax" data-query-id="${escapeHtml(queryId)}" data-proposal-id="${escapeHtml(proposal.proposal_id)}" ${busy ? "disabled" : ""}>Keep my filters</button>
        </div>
      </div>`;
  }

  function markProposalResolved(proposalId, status) {
    for (const entry of Object.values(state.resultsCache)) {
      if (entry.proposal && entry.proposal.proposal_id === proposalId) {
        entry.proposal = { ...entry.proposal, status };
      }
    }
  }

  async function loadMoreResults(queryId, cursor) {
    const entry = state.resultsCache[queryId];
    if (!entry || entry.loadingMore) return;
    const conversationId = entry.conversationId || state.activeId;
    entry.loadingMore = true;
    renderMessages();
    try {
      const data = await api(`/api/conversations/${encodeURIComponent(conversationId)}/queries/${encodeURIComponent(queryId)}/next-page`, {
        method: "POST",
        body: { cursor },
      });
      entry.results = data.results;
    } catch (error) {
      if (error.status === 409) {
        toast("Those results changed. Reopen the conversation to refresh them.", "error");
      } else {
        toast(error.message, "error");
      }
    } finally {
      entry.loadingMore = false;
      renderMessages();
    }
  }

  async function confirmRelaxation(queryId, proposalId, optionKind) {
    if (state.sending || state.busyProposalId) return;
    const conversationId = state.activeId;
    state.busyProposalId = proposalId;
    renderMessages();
    try {
      const data = await api(
        `/api/conversations/${encodeURIComponent(conversationId)}/queries/${encodeURIComponent(queryId)}/relaxation/${encodeURIComponent(proposalId)}/confirm`,
        { method: "POST", body: { option_kind: optionKind } }
      );
      markProposalResolved(proposalId, "confirmed");
      applyInteractionResponse(data);
      const reply = data.reply || {};
      if (replyIsError(reply)) {
        toast(reply.message || "The filter could not be updated. Try again.", "error");
      } else {
        toast(reply.explanation || reply.message || "Filter relaxed — searching again.", "success", 3200);
      }
      await loadConversation(conversationId, { quiet: true });
      scrollToBottom();
    } catch (error) {
      if (error.status === 409) {
        toast("That suggestion is no longer valid. Reloading the conversation.", "error");
        await loadConversation(conversationId, { quiet: true });
      } else if (error.status === 401) {
        signedOut();
      } else {
        toast(error.message, "error");
      }
    } finally {
      state.busyProposalId = null;
      renderMessages();
    }
  }

  async function declineRelaxation(queryId, proposalId) {
    if (state.sending || state.busyProposalId) return;
    const conversationId = state.activeId;
    state.busyProposalId = proposalId;
    renderMessages();
    try {
      await api(
        `/api/conversations/${encodeURIComponent(conversationId)}/relaxation/${encodeURIComponent(proposalId)}/decline`,
        { method: "POST" }
      );
      markProposalResolved(proposalId, "declined");
      toast("Okay — keeping your current filters.", "info", 2600);
    } catch (error) {
      if (error.status === 401) {
        signedOut();
        return;
      }
      toast(error.message, "error");
    } finally {
      state.busyProposalId = null;
      renderMessages();
    }
  }

  // ------------------------------------------------------------------ recipe detail
  function mountModal(html) {
    els.modalRoot.innerHTML = html;
  }

  function closeModal() {
    els.modalRoot.innerHTML = "";
    state.detailContext = null;
  }

  function showLoadingModal(title, subtitle) {
    mountModal(`
      <div class="modal-backdrop" data-modal-backdrop>
        <div class="modal small" role="dialog" aria-modal="true" aria-label="Loading recipe">
          <div class="modal-header">
            <div><h3>${escapeHtml(title)}</h3><p>${escapeHtml(subtitle)}</p></div>
            <button type="button" class="modal-close" data-close-modal aria-label="Close">×</button>
          </div>
          <div class="modal-body">
            <div class="typing-bubble"><span class="typing-dots"><i></i><i></i><i></i></span> Loading recipe details…</div>
          </div>
        </div>
      </div>`);
  }

  async function openRecipe(queryId, candidateId) {
    if (!state.activeId) return;
    const entry = state.resultsCache[queryId];
    let title = "Recipe";
    if (entry && entry.results) {
      const cards = [].concat(entry.results.local_cards || [], entry.results.web_cards || [], entry.results.other_cards || []);
      const card = cards.find((item) => item.candidate_id === candidateId);
      if (card) title = card.title || title;
    }
    const conversationId = state.activeId;
    showLoadingModal(title, "Fetching ingredients, steps and nutrition…");
    try {
      const data = await api(`/api/conversations/${encodeURIComponent(conversationId)}/recipes/open`, {
        method: "POST",
        body: { query_id: queryId, candidate_id: candidateId, idempotency_key: makeIdempotencyKey() },
      });
      const reply = data.reply || {};
      if (reply.status === "SUCCESS" && reply.detail) {
        state.detailContext = { detail: reply.detail, queryId, conversationId, subs: {} };
        renderDetailModal();
      } else {
        closeModal();
        toast(reply.message || "Recipe details are not available right now.", "error");
      }
    } catch (error) {
      closeModal();
      if (error.status === 401) signedOut();
      else toast(error.message, "error");
    }
  }

  function ingredientNameHtml(item) {
    const name = item.canonical_name || item.raw_text || "Ingredient";
    let qty = "";
    if (item.quantity != null && item.quantity !== "") {
      const rounded = Math.round(Number(item.quantity) * 100) / 100;
      qty = `${rounded}${item.unit ? ` ${item.unit}` : ""}`;
    }
    return `${escapeHtml(name)}${qty ? ` <small>${escapeHtml(qty)}</small>` : ""}`;
  }

  function compareGroupHtml(title, items, groupClass, options = {}) {
    if (!items || !items.length) return "";
    const list = items.map((item) => {
      const optional = item.optional ? ' <small>optional</small>' : "";
      const role = item.role && !item.optional ? ` <small>${escapeHtml(titleCase(item.role))}</small>` : "";
      let button = "";
      if (options.showSubstitute && item.substitutable) {
        button = `<button type="button" class="sub-btn" data-action="substitute" data-ingredient="${escapeHtml(item.canonical_name)}">Substitute</button>`;
      }
      return `<li class="compare-item" title="${escapeHtml(item.raw_text || item.canonical_name || "")}">${ingredientNameHtml(item)}${optional}${role}${button}</li>`;
    }).join("");
    return `
      <div class="compare-group ${groupClass}">
        <h5>${escapeHtml(title)} <span class="compare-count">${items.length}</span></h5>
        <ul class="compare-list">${list}</ul>
      </div>`;
  }

  function nutrientTile(label, nutrient) {
    if (!nutrient) return "";
    const unit = nutrient.unit || "";
    const hasValue = nutrient.value != null;
    const prefix = nutrient.status === "ESTIMATED" ? "~" : "";
    const valueText = hasValue ? `${prefix}${Math.round(Number(nutrient.value) * 10) / 10}` : "—";
    const unitText = hasValue && unit ? ` ${unit}` : "";
    const statusLabel = nutrient.status ? titleCase(nutrient.status) : "";
    return `
      <div class="nutrition-tile">
        <span>${escapeHtml(label)}</span>
        <strong>${escapeHtml(valueText)}${escapeHtml(unitText)}</strong>
        <em>${escapeHtml(statusLabel)}</em>
      </div>`;
  }

  function substitutionHtml(ingredient) {
    const ctx = state.detailContext;
    if (!ctx || !ctx.subs[ingredient]) return "";
    const entry = ctx.subs[ingredient];
    let body = "";
    if (entry.loading) {
      body = '<div class="typing-bubble"><span class="typing-dots"><i></i><i></i><i></i></span> Looking for substitutes…</div>';
    } else if (entry.error) {
      body = `<div class="results-status-note error">${escapeHtml(entry.error)}</div>`;
    } else if (!entry.items || !entry.items.length) {
      body = '<div class="results-status-note">No curated substitute is available for this ingredient.</div>';
    } else {
      body = entry.items.map((item) => `
        <div class="sub-suggestion">
          <strong>${escapeHtml(item.substitute)}</strong>
          <span>${escapeHtml(item.note || "")}</span>
        </div>`).join("");
    }
    return `
      <div class="sub-results">
        <div class="sub-results-head">
          <span>Substitutes for ${escapeHtml(ingredient)}</span>
          <button type="button" class="link-btn" data-action="hide-subs" data-ingredient="${escapeHtml(ingredient)}">Hide</button>
        </div>
        ${body}
      </div>`;
  }

  function renderDetailModal() {
    const ctx = state.detailContext;
    if (!ctx) return;
    const detail = ctx.detail;
    const previousScroll = $(".modal-body", els.modalRoot);
    const scrollTop = previousScroll ? previousScroll.scrollTop : 0;

    const tags = [];
    tags.push(`<span class="source-tag${detail.source === "web" ? " web" : ""}">${escapeHtml(detail.source_tag || (detail.source === "web" ? "From the web" : "Local"))}</span>`);
    if (detail.unverified_web) tags.push('<span class="meta-chip warn">Unverified web result</span>');
    if (detail.snapshot_version) tags.push(`<span class="meta-chip">Snapshot ${escapeHtml(detail.snapshot_version)}</span>`);

    const metaBoxes = [];
    const addMeta = (label, value) => {
      if (value != null && String(value).trim() !== "") {
        metaBoxes.push(`<div class="detail-meta-box"><span>${escapeHtml(label)}</span><strong>${escapeHtml(value)}</strong></div>`);
      }
    };
    addMeta("Cuisine", detail.cuisine);
    addMeta("Course", detail.course);
    addMeta("Diet label", detail.diet_label);
    if (detail.total_time_mins != null) addMeta("Total time", `${detail.total_time_mins} min`);
    if (detail.prep_time_mins != null) addMeta("Prep time", `${detail.prep_time_mins} min`);
    if (detail.cook_time_mins != null) addMeta("Cook time", `${detail.cook_time_mins} min`);
    if (detail.servings != null) addMeta("Servings", detail.servings);
    addMeta("Source", detail.source === "web" ? "Web recipe" : "Local catalogue");

    const nutrition = detail.nutrition || {};
    const nutritionTiles = [
      nutrientTile("Calories", nutrition.calories),
      nutrientTile("Protein", nutrition.protein_g),
      nutrientTile("Carbs", nutrition.carbs_g),
      nutrientTile("Fat", nutrition.fat_g),
    ].join("");

    const comparison = detail.comparison || {};
    let comparisonHtml = "";
    if (comparison.mode === "have_need") {
      const parts = [];
      if (comparison.have && comparison.have.length) {
        parts.push(compareGroupHtml("You have", comparison.have, "have"));
      }
      if (comparison.need && comparison.need.length) {
        parts.push(compareGroupHtml("Still need", comparison.need, "need", { showSubstitute: true }));
        for (const item of comparison.need) {
          if (ctx.subs[item.canonical_name]) parts.push(substitutionHtml(item.canonical_name));
        }
      }
      if (comparison.optional_missing && comparison.optional_missing.length) {
        parts.push(compareGroupHtml("Optional & missing", comparison.optional_missing, ""));
      }
      if (comparison.uncertain && comparison.uncertain.length) {
        parts.push(compareGroupHtml("Role uncertain", comparison.uncertain, ""));
      }
      if (!parts.length) {
        parts.push('<div class="results-status-note">Ingredient comparison is unavailable for this recipe.</div>');
      }
      comparisonHtml = parts.join("");
    } else {
      if (comparison.all_ingredients && comparison.all_ingredients.length) {
        comparisonHtml = compareGroupHtml("Ingredients", comparison.all_ingredients, "");
      } else {
        comparisonHtml = '<div class="results-status-note">Ingredient list is unavailable for this recipe.</div>';
      }
    }

    const steps = Array.isArray(detail.steps) ? detail.steps : [];
    const stepsHtml = steps.length
      ? `<ol class="steps-list">${steps.map((step, index) => `<li><span class="step-num">${index + 1}</span><span>${escapeHtml(step)}</span></li>`).join("")}</ol>`
      : '<div class="results-status-note">Method steps are not available for this recipe.</div>';

    const related = detail.related_content || {};
    const relatedLinks = []
      .concat((related.articles || []).map((link) => ({ ...link, kind: link.kind || "Article" })))
      .concat((related.videos || []).map((link) => ({ ...link, kind: link.kind || "Video" })));
    const relatedHtml = relatedLinks.length
      ? `<div class="detail-section">
           <h4 class="detail-section-title">Related content</h4>
           <div class="related-row">
             ${relatedLinks.map((link) => {
               const url = safeHttpsUrl(link.url);
               if (!url) return "";
               return `<a class="related-link" href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer"><span>${escapeHtml(link.title || titleCase(link.kind))}</span><small>${escapeHtml(titleCase(link.kind))}</small> ↗</a>`;
             }).join("")}
           </div>
         </div>`
      : "";

    const sourceUrl = safeHttpsUrl(detail.source_url);
    const sourceLink = sourceUrl
      ? `<a class="source-link" href="${escapeHtml(sourceUrl)}" target="_blank" rel="noopener noreferrer">Open original source ↗</a>`
      : "";

    mountModal(`
      <div class="modal-backdrop" data-modal-backdrop>
        <div class="modal detail-modal" role="dialog" aria-modal="true" aria-label="${escapeHtml(detail.name || "Recipe details")}">
          <div class="modal-header">
            <div><h3>Recipe details</h3><p>Ingredient match, nutrition and method</p></div>
            <button type="button" class="modal-close" data-close-modal aria-label="Close recipe details">×</button>
          </div>
          <div class="modal-body">
            <div class="detail-hero">
              <div class="detail-tags">${tags.join("")}</div>
              <h2>${escapeHtml(detail.name || "Recipe")}</h2>
            </div>
            ${detail.unverified_web ? '<div class="detail-unverified">This recipe comes from the web and has not been verified against the local catalogue. Check the original source before relying on it.</div>' : ""}
            ${metaBoxes.length ? `<div class="detail-meta-grid">${metaBoxes.join("")}</div>` : ""}
            <div class="detail-section">
              <h4 class="detail-section-title">Nutrition</h4>
              <div class="nutrition-grid">${nutritionTiles}</div>
            </div>
            <div class="detail-section">
              <h4 class="detail-section-title">Ingredients</h4>
              ${comparisonHtml}
            </div>
            <div class="detail-section">
              <h4 class="detail-section-title">Method</h4>
              ${stepsHtml}
            </div>
            ${relatedHtml}
            ${sourceLink}
          </div>
        </div>
      </div>`);

    const body = $(".modal-body", els.modalRoot);
    if (body && scrollTop) body.scrollTop = scrollTop;
  }

  async function requestSubstitute(ingredient) {
    const ctx = state.detailContext;
    if (!ctx || ctx.subs[ingredient]?.loading) return;
    ctx.subs[ingredient] = { loading: true, items: [], error: null };
    renderDetailModal();
    try {
      const data = await api(
        `/api/conversations/${encodeURIComponent(ctx.conversationId)}/recipes/${encodeURIComponent(ctx.detail.handle_id)}/substitute`,
        { method: "POST", body: { ingredient, idempotency_key: makeIdempotencyKey() } }
      );
      const reply = data.reply || {};
      if (reply.status === "SUCCESS") {
        const items = (reply.facts && Array.isArray(reply.facts.substitutions)) ? reply.facts.substitutions : [];
        ctx.subs[ingredient] = { loading: false, items, error: null };
      } else {
        ctx.subs[ingredient] = { loading: false, items: [], error: reply.message || "Substitute suggestions are unavailable." };
      }
    } catch (error) {
      if (error.status === 401) {
        signedOut();
        return;
      }
      ctx.subs[ingredient] = { loading: false, items: [], error: error.message };
    }
    if (state.detailContext === ctx) renderDetailModal();
  }

  // ------------------------------------------------------------------ settings & account
  function openSettingsModal() {
    if (!state.account) return;
    const email = state.account.email || "";
    mountModal(`
      <div class="modal-backdrop" data-modal-backdrop>
        <div class="modal" role="dialog" aria-modal="true" aria-label="Account settings">
          <div class="modal-header">
            <div><h3>Settings</h3><p>Manage your account, data and password.</p></div>
            <button type="button" class="modal-close" data-close-modal aria-label="Close settings">×</button>
          </div>
          <div class="modal-body">
            <section class="settings-section">
              <h4>Account</h4>
              <p>You are signed in with this verified email.</p>
              <div class="settings-email">
                <span class="account-avatar" style="width:26px;height:26px;border-radius:8px;font-size:12px;">${escapeHtml((email || "U").charAt(0).toUpperCase())}</span>
                <span>${escapeHtml(email)}</span>
              </div>
            </section>

            <section class="settings-section">
              <h4>Change password</h4>
              <p>Choose a new password of at least 8 characters.</p>
              <form id="change-password-form" novalidate>
                <div class="form-grid">
                  <label class="field compact">
                    <span>Current password</span>
                    <input id="cp-current" type="password" autocomplete="current-password" required />
                  </label>
                  <label class="field compact">
                    <span>New password</span>
                    <input id="cp-new" type="password" autocomplete="new-password" minlength="8" required />
                  </label>
                  <label class="field compact">
                    <span>Confirm new password</span>
                    <input id="cp-confirm" type="password" autocomplete="new-password" minlength="8" required />
                  </label>
                </div>
                <label class="checkbox-row">
                  <input type="checkbox" id="cp-revoke" />
                  Sign out my other sessions
                </label>
                <div class="settings-actions">
                  <button type="submit" class="primary-btn small">Update password</button>
                </div>
              </form>
              <div id="settings-ok" class="settings-ok" hidden></div>
            </section>

            <section class="settings-section">
              <h4>Export your data</h4>
              <p>Download your conversations and messages as a JSON file. Exports include only your account’s data.</p>
              <div class="settings-actions">
                <button type="button" class="ghost-btn" data-action="export-data" data-conversation-id="">Export all conversations</button>
                ${state.activeId ? `<button type="button" class="ghost-btn" data-action="export-data" data-conversation-id="${escapeHtml(state.activeId)}">Export this conversation</button>` : ""}
              </div>
            </section>

            <section class="settings-section danger-section">
              <h4>Delete account</h4>
              <p>This permanently removes your conversations, messages, preferences, search results and identity mapping. It cannot be undone.</p>
              <div class="confirm-inline">
                <input id="delete-confirm-input" type="text" placeholder="Type DELETE to confirm" autocomplete="off" aria-label="Type DELETE to confirm account deletion" />
                <button type="button" class="primary-btn danger small" id="delete-account-btn" data-action="delete-account" disabled>Delete account</button>
              </div>
            </section>
          </div>
        </div>
      </div>`);
  }

  async function changePasswordFromForm(form) {
    clearFormError(form);
    const okNode = $("#settings-ok");
    if (okNode) okNode.hidden = true;
    const current = $("#cp-current").value;
    const next = $("#cp-new").value;
    const confirm = $("#cp-confirm").value;
    if (!current || !next) {
      showFormError(form, "Enter your current password and a new password.");
      return;
    }
    if (next.length < 8) {
      showFormError(form, "New password must be at least 8 characters.");
      return;
    }
    if (next !== confirm) {
      showFormError(form, "New passwords do not match.");
      return;
    }
    const button = $('button[type="submit"]', form);
    setButtonBusy(button, true, "", "Updating…");
    try {
      const data = await api("/api/auth/change-password", {
        method: "POST",
        body: {
          current_password: current,
          new_password: next,
          revoke_other_sessions: Boolean($("#cp-revoke").checked),
        },
      });
      form.reset();
      if (okNode) {
        okNode.hidden = false;
        okNode.textContent = data.message || "Password updated.";
      }
      toast(data.message || "Password updated.", "success", 3600);
    } catch (error) {
      if (error.status === 401 && /session/i.test(error.message || "")) {
        signedOut();
        return;
      }
      showFormError(form, error.message);
    } finally {
      setButtonBusy(button, false, "Update password", "");
    }
  }

  async function exportData(conversationId) {
    const query = conversationId ? `?conversation_id=${encodeURIComponent(conversationId)}` : "";
    try {
      const response = await fetch(`/api/export${query}`, {
        method: "GET",
        credentials: "same-origin",
        headers: { Accept: "application/json" },
      });
      if (!response.ok) {
        let message = `Export failed (${response.status}).`;
        try {
          const payload = await response.json();
          message = parseErrorDetail(payload.detail ?? payload.message) || message;
        } catch (_err) { /* keep default */ }
        throw new Error(message);
      }
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = conversationId ? `fridge-to-fork-${conversationId}.json` : "fridge-to-fork-export.json";
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 2000);
      toast("Export downloaded.", "success", 3000);
    } catch (error) {
      if (error.message && /Failed to fetch|Cannot reach/.test(error.message)) {
        toast("Cannot reach the server for export.", "error");
      } else {
        toast(error.message || "Unable to export your data.", "error");
      }
    }
  }

  async function deleteAccount(button) {
    const input = $("#delete-confirm-input");
    if (!input || input.value.trim() !== "DELETE") return;
    button.disabled = true;
    button.textContent = "Deleting…";
    try {
      const data = await api("/api/auth/account/delete", { method: "POST", body: { confirm: true } });
      let result = data.result || {};
      if (result.completed === false && result.account_id) {
        try {
          const retry = await api("/api/auth/account/deletion/retry", {
            method: "POST",
            body: { account_id: result.account_id },
          });
          result = retry.result || result;
        } catch (_retryError) {
          // Local data is already removed; show the pending state from the first response.
        }
      }
      const message = result.completed === false
        ? "Account data removed. Identity cleanup is still pending; contact support if sign-in still works."
        : "Your account and data have been deleted.";
      signedOut(message, "signin");
    } catch (error) {
      button.disabled = false;
      button.textContent = "Delete account";
      toast(error.message, "error");
    }
  }

  async function signOut() {
    try {
      await api("/api/auth/sign-out", { method: "POST" });
    } catch (_error) {
      // Local sign-out still clears the UI state.
    }
    signedOut("Signed out.", "signin");
  }

  // ------------------------------------------------------------------ global events
  function closeSidebar() {
    els.sidebar.classList.remove("open");
    els.sidebarScrim.hidden = true;
  }

  function openSidebar() {
    if (window.matchMedia("(max-width: 860px)").matches) {
      els.sidebar.classList.add("open");
      els.sidebarScrim.hidden = false;
    }
  }

  function bindAppEvents() {
    $("#new-chat-btn").addEventListener("click", () => {
      startDraft();
      closeSidebar();
    });
    $("#settings-btn").addEventListener("click", () => {
      closeSidebar();
      openSettingsModal();
    });
    $("#signout-btn").addEventListener("click", () => {
      closeSidebar();
      signOut();
    });
    $("#menu-btn").addEventListener("click", openSidebar);
    els.sidebarScrim.addEventListener("click", closeSidebar);

    els.conversationList.addEventListener("click", (event) => {
      const deleteButton = event.target.closest('[data-action="delete-conversation"]');
      if (deleteButton) {
        event.stopPropagation();
        openDeleteConversationModal(deleteButton.dataset.conversationId);
        return;
      }
      const openButton = event.target.closest('[data-action="open-conversation"]');
      if (openButton) {
        selectConversation(openButton.dataset.conversationId);
      }
    });

    els.composer.addEventListener("submit", (event) => {
      event.preventDefault();
      sendMessageFromComposer();
    });

    els.messageInput.addEventListener("input", autoResizeInput);
    els.messageInput.addEventListener("keydown", (event) => {
      if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
        event.preventDefault();
        if (!els.sendBtn.disabled) sendMessageFromComposer();
      }
    });

    $$(".mode-btn").forEach((button) => {
      button.addEventListener("click", () => setMode(button.dataset.mode));
    });

    els.welcome.addEventListener("click", (event) => {
      const suggestion = event.target.closest(".suggestion-card");
      if (!suggestion) return;
      if (suggestion.dataset.suggestionMode) setMode(suggestion.dataset.suggestionMode);
      els.messageInput.value = suggestion.dataset.suggestion || "";
      autoResizeInput();
      els.messageInput.focus();
      if (state.catalogueReady && !state.sending) {
        sendMessageFromComposer();
      }
    });

    els.prefsApplyBtn.addEventListener("click", applyPreferences);
    els.prefsResetBtn.addEventListener("click", () => {
      if (!state.activeId || state.sending || state.prefBusy) return;
      els.prefDiet.value = "any";
      els.prefCalories.value = "";
      els.prefGoal.value = "";
      applyPreferences();
    });

    els.messages.addEventListener("click", (event) => {
      const showMore = event.target.closest('[data-action="show-more"]');
      if (showMore) {
        loadMoreResults(showMore.dataset.queryId, showMore.dataset.cursor);
        return;
      }
      const openBtn = event.target.closest('[data-action="open-recipe"]');
      if (openBtn) {
        openRecipe(openBtn.dataset.queryId, openBtn.dataset.candidateId);
        return;
      }
      const confirmBtn = event.target.closest('[data-action="confirm-relax"]');
      if (confirmBtn) {
        confirmRelaxation(confirmBtn.dataset.queryId, confirmBtn.dataset.proposalId, confirmBtn.dataset.kind);
        return;
      }
      const declineBtn = event.target.closest('[data-action="decline-relax"]');
      if (declineBtn) {
        declineRelaxation(declineBtn.dataset.queryId, declineBtn.dataset.proposalId);
      }
    });

    els.modalRoot.addEventListener("click", (event) => {
      if (event.target.matches("[data-modal-backdrop]") || event.target.closest("[data-close-modal]")) {
        closeModal();
        return;
      }
      const substituteBtn = event.target.closest('[data-action="substitute"]');
      if (substituteBtn) {
        requestSubstitute(substituteBtn.dataset.ingredient);
        return;
      }
      const hideSubsBtn = event.target.closest('[data-action="hide-subs"]');
      if (hideSubsBtn && state.detailContext) {
        delete state.detailContext.subs[hideSubsBtn.dataset.ingredient];
        renderDetailModal();
        return;
      }
      const confirmDeleteBtn = event.target.closest('[data-action="confirm-delete-conversation"]');
      if (confirmDeleteBtn) {
        confirmDeleteConversation(confirmDeleteBtn);
        return;
      }
      const exportBtn = event.target.closest('[data-action="export-data"]');
      if (exportBtn) {
        exportData(exportBtn.dataset.conversationId || null);
        return;
      }
      const deleteAccountBtn = event.target.closest('[data-action="delete-account"]');
      if (deleteAccountBtn) {
        deleteAccount(deleteAccountBtn);
      }
    });

    els.modalRoot.addEventListener("submit", (event) => {
      if (event.target.id === "change-password-form") {
        event.preventDefault();
        changePasswordFromForm(event.target);
      }
    });

    els.modalRoot.addEventListener("input", (event) => {
      if (event.target.id === "delete-confirm-input") {
        const button = $("#delete-account-btn");
        if (button) button.disabled = event.target.value.trim() !== "DELETE";
      }
    });

    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && els.modalRoot.innerHTML) {
        closeModal();
      }
    });
  }

  // ------------------------------------------------------------------ boot
  async function boot() {
    bindAuthForms();
    bindAppEvents();
    setMode("free");
    showAuthScreen("signin");
    await refreshSession();
  }

  boot();
})();
