const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";

function buildHeaders(auth, isJson = true) {
  const headers = {};
  if (isJson) {
    headers["Content-Type"] = "application/json";
  }
  if (auth && auth.role) {
    headers["X-User-Role"] = auth.role;
  }
  if (auth && auth.token) {
    headers["X-Admin-Token"] = auth.token;
  }
  return headers;
}

async function handleResponse(response) {
  let data = null;
  const contentType = response.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    data = await response.json();
  } else {
    data = await response.text();
  }

  if (!response.ok) {
    const message =
      (data && typeof data === "object" && data.detail) ||
      (typeof data === "string" && data) ||
      `Request failed with status ${response.status}`;
    throw new Error(message);
  }
  return data;
}

export async function loginRole(role, password = "") {
  const res = await fetch(`${API_BASE}/api/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ role, password }),
  });
  return handleResponse(res);
}

export async function askQuestion(question, options = {}) {
  const res = await fetch(`${API_BASE}/api/search/ask`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      question,
      top_k: options.topK || 3,
      category: options.category && options.category !== "All" ? options.category : null,
      history: options.history || [],
    }),
  });
  return handleResponse(res);
}

export async function fetchDocuments() {
  const res = await fetch(`${API_BASE}/api/documents`);
  return handleResponse(res);
}

export async function fetchDocumentDetail(docId) {
  const res = await fetch(`${API_BASE}/api/documents/${encodeURIComponent(docId)}`);
  return handleResponse(res);
}

export async function uploadDocumentFile(file, category, tags, auth) {
  const formData = new FormData();
  formData.append("file", file);
  if (category) {
    formData.append("category", category);
  }
  if (tags) {
    formData.append("tags", tags);
  }

  const res = await fetch(`${API_BASE}/api/documents/upload`, {
    method: "POST",
    headers: buildHeaders(auth, false),
    body: formData,
  });
  return handleResponse(res);
}

export async function createDocument(payload, auth) {
  const res = await fetch(`${API_BASE}/api/documents/create`, {
    method: "POST",
    headers: buildHeaders(auth, true),
    body: JSON.stringify(payload),
  });
  return handleResponse(res);
}

export async function updateDocument(docId, payload, auth) {
  const res = await fetch(`${API_BASE}/api/documents/${encodeURIComponent(docId)}`, {
    method: "PUT",
    headers: buildHeaders(auth, true),
    body: JSON.stringify(payload),
  });
  return handleResponse(res);
}

export async function deleteDocument(docId, auth) {
  const res = await fetch(`${API_BASE}/api/documents/${encodeURIComponent(docId)}`, {
    method: "DELETE",
    headers: buildHeaders(auth, false),
  });
  return handleResponse(res);
}

export async function reindexDocuments(force, auth) {
  const res = await fetch(`${API_BASE}/api/documents/reindex?force=${force ? "true" : "false"}`, {
    method: "POST",
    headers: buildHeaders(auth, false),
  });
  return handleResponse(res);
}

export async function fetchHealth() {
  const res = await fetch(`${API_BASE}/health`);
  return handleResponse(res);
}

export async function fetchMetrics() {
  const res = await fetch(`${API_BASE}/metrics`);
  return handleResponse(res);
}

export function getLogsExportUrl() {
  return `${API_BASE}/api/logs/export`;
}
