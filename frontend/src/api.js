const API_BASE = (import.meta.env.VITE_API_URL || "").replace(/\/$/, "");
const TOKEN_KEY = "codebase_assistant_token";

export function getStoredToken() {
  return localStorage.getItem(TOKEN_KEY);
}

export function storeToken(token) {
  if (token) localStorage.setItem(TOKEN_KEY, token);
  else localStorage.removeItem(TOKEN_KEY);
}

async function apiRequest(path, options = {}) {
  const token = getStoredToken();
  const headers = { ...(options.headers || {}) };
  if (options.body && !(options.body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
  }
  if (token) headers.Authorization = `Bearer ${token}`;

  let response;
  try {
    response = await fetch(`${API_BASE}${path}`, { ...options, headers });
  } catch {
    throw new Error(
      "Could not reach the backend. It may be waking up from idle (about a minute). Please try again.",
    );
  }

  if (response.status === 401 && !path.startsWith("/auth/login") && !path.startsWith("/auth/register")) {
    storeToken(null);
    window.dispatchEvent(new Event("auth:expired"));
  }

  if (response.status === 204) return null;

  let data = null;
  try {
    data = await response.json();
  } catch {
    data = null;
  }

  if (!response.ok) {
    const detail = data?.detail;
    let message;
    if (typeof detail === "string") {
      message = detail;
    } else if (Array.isArray(detail)) {
      message = detail.map((item) => item.msg || JSON.stringify(item)).join("; ");
    } else {
      message = `Request failed with status ${response.status}`;
    }
    const error = new Error(message);
    error.status = response.status;
    throw error;
  }

  return data;
}

// Auth
export function registerUser(payload) {
  return apiRequest("/auth/register", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function loginUser(payload) {
  return apiRequest("/auth/login", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function logoutUser() {
  return apiRequest("/auth/logout", { method: "POST" });
}

export function getCurrentUser() {
  return apiRequest("/auth/me");
}

export function updateProfile(payload) {
  return apiRequest("/auth/me", {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

// Repositories
export function listRepositories() {
  return apiRequest("/repositories");
}

export function createRepository(payload) {
  return apiRequest("/repositories", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function deleteRepository(repositoryId) {
  return apiRequest(`/repositories/${repositoryId}`, { method: "DELETE" });
}

export function getRepositorySource(repositoryId, { path, startLine, endLine }) {
  const params = new URLSearchParams({
    path,
    start_line: String(startLine),
    end_line: String(endLine),
  });
  return apiRequest(`/repositories/${repositoryId}/source?${params.toString()}`);
}

// Conversations and chat
export function listConversations(repositoryId) {
  return apiRequest(`/repositories/${repositoryId}/conversations`);
}

export function getConversation(conversationId) {
  return apiRequest(`/conversations/${conversationId}`);
}

export function deleteConversation(conversationId) {
  return apiRequest(`/conversations/${conversationId}`, { method: "DELETE" });
}

export function askQuestion(payload) {
  return apiRequest("/chat", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}
