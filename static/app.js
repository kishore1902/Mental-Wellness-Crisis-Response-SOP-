const api = {
  async health() {
    const response = await fetch("/health");
    if (!response.ok) return null;
    return response.json();
  },
  async signup(email, password, fullName) {
    const response = await fetch("/api/v1/auth/signup", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({email, password, full_name: fullName})
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(extractErrorMessage(data, "Could not create account."));
    return data;
  },
  async userDemoInfo() {
    const response = await fetch("/api/v1/auth/demo-info");
    if (!response.ok) return null;
    return response.json();
  },
  async userLogin(email, password) {
    const response = await fetch("/api/v1/auth/login", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({email, password})
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(extractErrorMessage(data, "Invalid email or password."));
    return data;
  },
  async logout(token) {
    if (!token) return;
    await fetch("/api/v1/auth/logout", {
      method: "POST",
      headers: {"Authorization": `Bearer ${token}`}
    }).catch(() => {});
  },
  async me(token) {
    const response = await fetch("/api/v1/auth/me", {
      headers: {"Authorization": `Bearer ${token}`}
    });
    if (!response.ok) throw new Error("Session expired.");
    return response.json();
  },
  async analyze(message, token) {
    const response = await fetch("/api/v1/analyze", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "Authorization": `Bearer ${token}`
      },
      body: JSON.stringify({message})
    });
    const data = await response.json().catch(() => ({}));
    if (response.status === 401) {
      const err = new Error(extractErrorMessage(data, "Please sign in to continue."));
      err.status = 401;
      throw err;
    }
    if (!response.ok) throw new Error(extractErrorMessage(data, "The support service is unavailable."));
    return data;
  },
  async getChecks(token) {
    const response = await fetch("/api/v1/checks", {
      headers: {"Authorization": `Bearer ${token}`}
    });
    if (!response.ok) throw new Error("Could not load check-in history.");
    return response.json();
  },
  async requestResponder(message, reason, token) {
    const response = await fetch("/api/v1/support/request-responder", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "Authorization": `Bearer ${token}`
      },
      body: JSON.stringify({message, reason})
    });
    const data = await response.json().catch(() => ({}));
    if (response.status === 401) {
      const err = new Error(extractErrorMessage(data, "Please sign in to continue."));
      err.status = 401;
      throw err;
    }
    if (!response.ok) throw new Error(extractErrorMessage(data, "Could not send request to responder."));
    return data;
  },
  async getUserRequests(token) {
    const response = await fetch("/api/v1/support/requests", {
      headers: {"Authorization": `Bearer ${token}`}
    });
    if (!response.ok) throw new Error("Could not load responder requests.");
    return response.json();
  },
  async responderDemoInfo() {
    const response = await fetch("/api/v1/responder/demo-info");
    if (!response.ok) return null;
    return response.json();
  },
  async responderLogin(password, email) {
    const payload = email ? {password, email} : {password};
    const response = await fetch("/api/v1/responder/login", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify(payload)
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(extractErrorMessage(data, "Invalid responder credentials."));
    return data;
  },
  async getCases(auth) {
    const response = await fetch("/api/v1/cases", {headers: responderHeaders(auth)});
    if (!response.ok) {
      const err = new Error("Could not load cases.");
      err.status = response.status;
      throw err;
    }
    return response.json();
  },
  async updateCase(auth, id, status) {
    const response = await fetch(`/api/v1/cases/${id}/status`, {
      method: "PATCH",
      headers: {"Content-Type": "application/json", ...responderHeaders(auth)},
      body: JSON.stringify({status})
    });
    if (!response.ok) throw new Error("Could not update the case.");
    return response.json();
  },
  async replyToCase(auth, id, reply, status = "in_progress") {
    const response = await fetch(`/api/v1/cases/${id}/reply`, {
      method: "POST",
      headers: {"Content-Type": "application/json", ...responderHeaders(auth)},
      body: JSON.stringify({reply, status})
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(extractErrorMessage(data, "Could not send reply."));
    return data;
  },
  async getResources() {
    const response = await fetch("/api/v1/resources");
    return response.json();
  }
};

function extractErrorMessage(data, fallback) {
  if (!data) return fallback;
  if (typeof data.detail === "string") return data.detail;
  if (Array.isArray(data.detail) && data.detail.length > 0 && data.detail[0].msg) {
    return data.detail[0].msg;
  }
  return fallback;
}

function responderHeaders(auth) {
  if (!auth) return {};
  if (auth.type === "bearer") return {"Authorization": `Bearer ${auth.token}`};
  return {"X-Demo-Token": auth.token};
}

let userToken = sessionStorage.getItem("userToken");
let currentUser = null;
let responderAuth = loadStoredResponderAuth();

function loadStoredResponderAuth() {
  const raw = sessionStorage.getItem("responderAuth");
  if (!raw) return null;
  try {
    return JSON.parse(raw);
  } catch {
    return null;
  }
}

function saveResponderAuth(auth) {
  responderAuth = auth;
  if (auth) {
    sessionStorage.setItem("responderAuth", JSON.stringify(auth));
  } else {
    sessionStorage.removeItem("responderAuth");
  }
}

function setUserSession(token, user) {
  userToken = token;
  currentUser = user;
  if (token && user) {
    sessionStorage.setItem("userToken", token);
    document.getElementById("user-auth-gate").hidden = true;
    document.getElementById("support-check-card").hidden = false;
    document.getElementById("user-session-bar").hidden = false;
    document.getElementById("user-badge").textContent = user.full_name || user.email;
    loadCheckHistory();
    loadUserRequests();
  } else {
    sessionStorage.removeItem("userToken");
    document.getElementById("user-auth-gate").hidden = false;
    document.getElementById("support-check-card").hidden = true;
    document.getElementById("user-session-bar").hidden = true;
    document.getElementById("user-badge").textContent = "";
    document.getElementById("analysis-result").hidden = true;
    document.getElementById("history-section").hidden = true;
    document.getElementById("check-history-list").innerHTML = "";
    document.getElementById("requests-section").hidden = true;
    document.getElementById("user-requests-list").innerHTML = "";
  }
}

function switchAuthTab(mode) {
  const isLogin = mode === "login";
  document.getElementById("tab-login").classList.toggle("active", isLogin);
  document.getElementById("tab-login").setAttribute("aria-selected", String(isLogin));
  document.getElementById("tab-signup").classList.toggle("active", !isLogin);
  document.getElementById("tab-signup").setAttribute("aria-selected", String(!isLogin));
  document.getElementById("user-login-form").hidden = !isLogin;
  document.getElementById("user-signup-form").hidden = isLogin;
  document.getElementById("user-auth-error").hidden = true;
}

document.getElementById("tab-login").addEventListener("click", () => {
  document.getElementById("user-auth-message").hidden = true;
  switchAuthTab("login");
});
document.getElementById("tab-signup").addEventListener("click", () => {
  document.getElementById("user-auth-message").hidden = true;
  switchAuthTab("signup");
});

document.getElementById("user-login-form").addEventListener("submit", async event => {
  event.preventDefault();
  const email = document.getElementById("user-login-email").value.trim();
  const password = document.getElementById("user-login-password").value;
  const errorEl = document.getElementById("user-auth-error");
  const msgEl = document.getElementById("user-auth-message");
  const submitBtn = document.getElementById("user-login-submit");
  errorEl.hidden = true;
  msgEl.hidden = true;
  submitBtn.disabled = true;
  submitBtn.textContent = "Signing in...";
  try {
    const data = await api.userLogin(email, password);
    setUserSession(data.access_token, data.user);
    document.getElementById("user-login-password").value = "";
  } catch (err) {
    errorEl.textContent = err.message;
    errorEl.hidden = false;
  } finally {
    submitBtn.disabled = false;
    submitBtn.textContent = "Sign in to continue";
  }
});

document.getElementById("user-signup-form").addEventListener("submit", async event => {
  event.preventDefault();
  const fullName = document.getElementById("user-signup-name").value.trim();
  const email = document.getElementById("user-signup-email").value.trim();
  const password = document.getElementById("user-signup-password").value;
  const errorEl = document.getElementById("user-auth-error");
  const msgEl = document.getElementById("user-auth-message");
  const submitBtn = document.getElementById("user-signup-submit");
  errorEl.hidden = true;
  msgEl.hidden = true;
  submitBtn.disabled = true;
  submitBtn.textContent = "Creating account...";
  try {
    const data = await api.signup(email, password, fullName);
    document.getElementById("user-signup-password").value = "";
    if (data.email_confirmation_required || !data.access_token) {
      switchAuthTab("login");
      document.getElementById("user-login-email").value = email;
      msgEl.textContent = "Account created. Please verify your email address, then sign in to check your mental health status.";
      msgEl.hidden = false;
    } else {
      setUserSession(data.access_token, data.user);
    }
  } catch (err) {
    errorEl.textContent = err.message;
    errorEl.hidden = false;
  } finally {
    submitBtn.disabled = false;
    submitBtn.textContent = "Create account & continue";
  }
});

document.getElementById("user-logout-button").addEventListener("click", async () => {
  const tokenToRevoke = userToken;
  setUserSession(null, null);
  await api.logout(tokenToRevoke);
});

async function loadCheckHistory() {
  if (!userToken) return;
  const section = document.getElementById("history-section");
  const list = document.getElementById("check-history-list");
  try {
    const data = await api.getChecks(userToken);
    const checks = data.checks || [];
    if (!checks.length) {
      section.hidden = true;
      return;
    }
    list.innerHTML = checks.map(item => `
      <li class="history-item">
        <div class="history-meta">
          <span class="history-pill ${item.human_review_required ? "urgent" : ""}">
            ${escapeHtml(formatCategory(item.support_category))}${item.human_review_required ? " · Urgent review flagged" : ""}
          </span>
          <span>${escapeHtml(new Date(item.created_at).toLocaleString())}</span>
        </div>
        <p>${escapeHtml(item.assistant_response)}</p>
      </li>
    `).join("");
    section.hidden = false;
  } catch {
    section.hidden = true;
  }
}

function formatCategory(value) {
  return String(value || "general_emotional_distress").replaceAll("_", " ");
}

function showView(name) {
  document.querySelectorAll(".view").forEach(view => view.hidden = true);
  document.getElementById(`${name}-view`).hidden = false;
  document.querySelectorAll(".nav-link").forEach(link => link.classList.toggle("active", link.dataset.view === name));
  if (name === "resources") loadResources();
  if (name === "responder") {
    if (!responderAuth && currentUser && currentUser.is_responder && userToken) {
      saveResponderAuth({type: "bearer", token: userToken});
    }
    if (responderAuth) showDashboard();
  }
}

document.querySelectorAll(".nav-link").forEach(link => {
  link.addEventListener("click", () => showView(link.dataset.view));
});

const messageInput = document.getElementById("message");
const charCount = document.getElementById("char-count");
messageInput.addEventListener("input", () => charCount.textContent = `${messageInput.value.length} / 3000`);

document.getElementById("refresh-requests-button").addEventListener("click", () => {
  loadUserRequests();
});

async function loadUserRequests() {
  if (!userToken) return;
  const section = document.getElementById("requests-section");
  const list = document.getElementById("user-requests-list");
  try {
    const data = await api.getUserRequests(userToken);
    const requests = data.requests || [];
    if (!requests.length) {
      section.hidden = true;
      return;
    }
    list.innerHTML = requests.map(item => `
      <li class="history-item">
        <div class="history-meta">
          <span class="history-pill">${escapeHtml(formatCategory(item.support_category))} · Status: ${escapeHtml(formatCategory(item.status))}</span>
          <span>${escapeHtml(new Date(item.created_at).toLocaleString())}</span>
        </div>
        ${item.message_redacted ? `<p><strong>Your message:</strong> ${escapeHtml(item.message_redacted)}</p>` : ""}
        ${item.responder_reply
          ? `<div class="reply-box"><strong>Responder reply:</strong> ${escapeHtml(item.responder_reply)}</div>`
          : `<p><small>Waiting for a responder reply. Click Refresh replies to check updates.</small></p>`}
      </li>
    `).join("");
    section.hidden = false;
  } catch {
    section.hidden = true;
  }
}

async function sendToResponder(reasonText) {
  if (!userToken) {
    setUserSession(null, null);
    return;
  }
  const text = messageInput.value.trim();
  const result = document.getElementById("analysis-result");
  if (!text) {
    result.innerHTML = `<div class="result-alert">Please write what is on your mind first before sending to a responder.</div>`;
    result.hidden = false;
    return;
  }
  const escalateBtn = document.getElementById("escalate-button");
  escalateBtn.disabled = true;
  escalateBtn.textContent = "Sending...";
  try {
    const data = await api.requestResponder(text, reasonText || "User requested human responder support", userToken);
    result.innerHTML = `
      <div class="info-banner" style="margin-top: 0;">
        <strong>Sent to Responder Team.</strong><br>
        ${escapeHtml(data.message)}
      </div>
    `;
    result.hidden = false;
    loadUserRequests();
  } catch (error) {
    if (error.status === 401) {
      setUserSession(null, null);
      return;
    }
    result.innerHTML = `<div class="result-alert">${escapeHtml(error.message)}</div>`;
    result.hidden = false;
  } finally {
    escalateBtn.disabled = false;
    escalateBtn.textContent = "Send to responder";
  }
}

document.getElementById("escalate-button").addEventListener("click", () => {
  sendToResponder("User requested human responder support");
});

document.getElementById("support-form").addEventListener("submit", async event => {
  event.preventDefault();
  if (!userToken) {
    setUserSession(null, null);
    return;
  }
  const button = document.getElementById("submit-button");
  const result = document.getElementById("analysis-result");
  button.disabled = true;
  button.textContent = "Checking...";
  result.hidden = true;
  try {
    const data = await api.analyze(messageInput.value.trim(), userToken);
    const urgent = data.human_review_required;
    result.innerHTML = `
      <div style="margin-bottom: 16px; padding: 14px 16px; border: 1px solid var(--line); border-radius: var(--radius-md); background: var(--surface-subtle); display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap;">
        <span style="font-size: 12px; text-transform: uppercase; letter-spacing: 0.08em; color: var(--muted); font-weight: 700;">Mental condition</span>
        <span class="history-pill ${urgent ? "urgent" : ""}" style="font-size: 14px; padding: 5px 12px;">${escapeHtml(formatCategory(data.support_category))}</span>
      </div>
      ${urgent ? '<div class="result-alert"><strong>Immediate human review condition detected.</strong><br>No automated alert was dispatched. Use emergency numbers directly or send to the responder queue below.</div>' : ""}
      ${data.used_fallback ? '<div class="info-banner" style="margin-top: 0; margin-bottom: 12px;">The AI model did not answer directly, so SOP fallback guidance is shown. You can send this directly to a human responder below.</div>' : ""}
      <p class="result-message">${escapeHtml(data.message)}</p>
      <div style="margin-top: 14px;">
        <button id="result-escalate-button" class="secondary-button" type="button">Send to responder for human reply</button>
      </div>
      <h3>Based on these approved resources</h3>
      <ul class="source-list">
        ${data.sop_sources.map(source => `<li><strong>${escapeHtml(source.document_id)} · ${escapeHtml(source.title)}</strong><br>${escapeHtml(source.section)} · Version ${escapeHtml(source.version)}</li>`).join("")}
      </ul>
    `;
    result.hidden = false;
    document.getElementById("result-escalate-button").addEventListener("click", () => {
      sendToResponder(data.used_fallback ? "Model fallback used; user requested responder reply" : "User requested responder follow-up");
    });
    loadCheckHistory();
    loadUserRequests();
  } catch (error) {
    if (error.status === 401) {
      setUserSession(null, null);
      const errorEl = document.getElementById("user-auth-error");
      errorEl.textContent = "Your session expired. Please sign in again to check your mental health status.";
      errorEl.hidden = false;
      return;
    }
    result.innerHTML = `
      <div class="result-alert">
        The AI model could not respond right now (${escapeHtml(error.message)}). Send your message directly to a human responder instead:
      </div>
      <button id="fallback-escalate-button" class="primary-button" type="button">Send directly to Responder</button>
    `;
    result.hidden = false;
    document.getElementById("fallback-escalate-button").addEventListener("click", () => {
      sendToResponder("AI service unavailable; routed directly to responder");
    });
  } finally {
    button.disabled = false;
    button.textContent = "Get support";
  }
});

async function loadResources() {
  const grid = document.getElementById("resource-grid");
  try {
    const data = await api.getResources();
    grid.innerHTML = data.resources.map(resource => `
      <article class="resource-card">
        <span class="eyebrow">${escapeHtml(resource.id)}</span>
        <h2>${escapeHtml(resource.name)}</h2>
        ${resource.phone ? `<p><a href="tel:${escapeHtml(resource.phone)}">Call ${escapeHtml(resource.phone)}</a></p>` : ""}
        <p>${escapeHtml(resource.availability)}</p>
        <p><small>Source: ${escapeHtml(resource.source)}<br>Verification: ${escapeHtml(resource.last_verified)}</small></p>
      </article>
    `).join("");
  } catch (error) {
    grid.innerHTML = `<p>Support resources could not be loaded.</p>`;
  }
}

document.getElementById("login-form").addEventListener("submit", async event => {
  event.preventDefault();
  const email = document.getElementById("responder-email").value.trim();
  const password = document.getElementById("password").value;
  const error = document.getElementById("login-error");
  error.hidden = true;
  try {
    const data = await api.responderLogin(password, email || null);
    saveResponderAuth({type: data.auth_type || "demo", token: data.token});
    showDashboard();
  } catch (loginError) {
    error.textContent = loginError.message;
    error.hidden = false;
  }
});

document.getElementById("logout-button").addEventListener("click", () => {
  saveResponderAuth(null);
  document.getElementById("dashboard").hidden = true;
  document.getElementById("login-panel").hidden = false;
});

async function showDashboard() {
  document.getElementById("login-panel").hidden = true;
  document.getElementById("dashboard").hidden = false;
  await loadCases();
}

async function loadCases() {
  const table = document.getElementById("case-table");
  const summary = document.getElementById("case-summary");
  const warningEl = document.getElementById("responder-warning");
  try {
    const data = await api.getCases(responderAuth);
    const cases = data.cases || [];
    if (data.persistence_warning) {
      warningEl.textContent = data.persistence_warning;
      warningEl.hidden = false;
    } else {
      warningEl.hidden = true;
    }
    const counts = {
      "needs_human_review": cases.filter(item => item.status === "needs_human_review").length,
      acknowledged: cases.filter(item => item.status === "acknowledged").length,
      in_progress: cases.filter(item => item.status === "in_progress").length,
      resolved: cases.filter(item => item.status === "resolved").length
    };
    summary.innerHTML = `
      ${summaryCard(counts.needs_human_review, "Awaiting review")}
      ${summaryCard(counts.acknowledged, "Acknowledged")}
      ${summaryCard(counts.in_progress, "In progress")}
      ${summaryCard(counts.resolved, "Resolved")}
    `;
    table.innerHTML = cases.length ? cases.map(item => `
      <tr>
        <td><strong>${escapeHtml(item.id.slice(0, 8))}</strong><br><small>${escapeHtml(new Date(item.created_at).toLocaleString())}</small><br><small>${escapeHtml(formatCategory(item.support_category))}</small></td>
        <td>${item.message_redacted ? escapeHtml(item.message_redacted) : "<em>Automated escalation (no message stored)</em>"}</td>
        <td><strong>${escapeHtml(item.status)}</strong><br><small>${escapeHtml(item.rule_reference || "Not triggered")}</small></td>
        <td>
          ${item.responder_reply ? `<div class="reply-box" style="margin-top:0; margin-bottom:8px;">${escapeHtml(item.responder_reply)}</div>` : ""}
          <form class="responder-reply-form" data-case-id="${escapeHtml(item.id)}">
            <textarea class="responder-reply-input" placeholder="Write a supportive reply to the user..." required></textarea>
            <button class="secondary-button compact-button" type="submit">Send reply</button>
          </form>
        </td>
        <td>
          <select aria-label="Update case ${escapeHtml(item.id)}" data-case-id="${escapeHtml(item.id)}">
            <option value="">Update status</option>
            <option value="acknowledged">Acknowledged</option>
            <option value="in_progress">In progress</option>
            <option value="resolved">Resolved</option>
            <option value="unable_to_contact">Unable to contact</option>
            <option value="referred_to_external_support">Referred externally</option>
          </select>
        </td>
      </tr>
    `).join("") : `<tr><td colspan="5">No cases have been created yet.</td></tr>`;
    table.querySelectorAll("select").forEach(select => {
      select.addEventListener("change", async () => {
        if (!select.value) return;
        try {
          await api.updateCase(responderAuth, select.dataset.caseId, select.value);
          await loadCases();
        } catch (error) {
          alert(error.message);
        }
      });
    });
    table.querySelectorAll(".responder-reply-form").forEach(form => {
      form.addEventListener("submit", async event => {
        event.preventDefault();
        const input = form.querySelector(".responder-reply-input");
        const replyText = input.value.trim();
        if (!replyText) return;
        const btn = form.querySelector("button");
        btn.disabled = true;
        btn.textContent = "Sending...";
        try {
          await api.replyToCase(responderAuth, form.dataset.caseId, replyText, "in_progress");
          await loadCases();
        } catch (error) {
          alert(error.message);
          btn.disabled = false;
          btn.textContent = "Send reply";
        }
      });
    });
  } catch (error) {
    if (error.status === 401 || error.status === 403) {
      saveResponderAuth(null);
      document.getElementById("dashboard").hidden = true;
      document.getElementById("login-panel").hidden = false;
      return;
    }
    warningEl.textContent = error.message || "Could not refresh cases right now.";
    warningEl.hidden = false;
  }
}

function summaryCard(count, label) {
  return `<div class="summary-card"><strong>${count}</strong><span>${label}</span></div>`;
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

async function loadUserDemoInfo() {
  const info = await api.userDemoInfo();
  const box = document.getElementById("user-demo-credentials-box");
  if (!info || !info.demo_password_hint) {
    box.hidden = true;
    return;
  }
  document.getElementById("user-demo-email-text").textContent = info.demo_email;
  document.getElementById("user-demo-password-text").textContent = info.demo_password_hint;
  box.hidden = false;
  document.getElementById("fill-user-demo-button").onclick = () => {
    switchAuthTab("login");
    document.getElementById("user-login-email").value = info.demo_email;
    document.getElementById("user-login-password").value = info.demo_password_hint;
  };
}

async function loadResponderDemoInfo() {
  const info = await api.responderDemoInfo();
  const box = document.getElementById("demo-credentials-box");
  if (!info || !info.demo_password_hint) {
    box.hidden = true;
    return;
  }
  document.getElementById("demo-email-text").textContent = info.demo_email;
  document.getElementById("demo-password-text").textContent = info.demo_password_hint;
  box.hidden = false;
  document.getElementById("fill-demo-button").onclick = () => {
    document.getElementById("responder-email").value = info.demo_email;
    document.getElementById("password").value = info.demo_password_hint;
  };
}

async function initSession() {
  const health = await api.health();
  if (health) {
    const kbLabel = health.knowledge_base_connected
      ? `Knowledge Base (${health.sop_count} SOPs)`
      : "SOP references";
    let storageLabel = "Local preview store";
    if (health.supabase_configured) {
      storageLabel = health.supabase_schema_ready
        ? "Supabase Auth & PostgreSQL connected"
        : "Supabase Auth connected";
    }
    document.getElementById("storage-status").textContent = `${storageLabel} · ${kbLabel}`;
  }
  loadUserDemoInfo();
  loadResponderDemoInfo();
  if (userToken) {
    try {
      const data = await api.me(userToken);
      setUserSession(userToken, data.user);
    } catch {
      setUserSession(null, null);
    }
  } else {
    setUserSession(null, null);
  }
}

initSession();
