const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000";
const AUTH_STORAGE_KEY = "competeiq.auth";

async function request(path, options = {}) {
  const token = getAuthToken();
  const headers = {
    ...(options.headers ?? {}),
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
  };
  const response = await fetch(`${API_BASE_URL}${path}`, { ...options, headers });
  if (!response.ok) {
    const message = await response.text();
    throw new Error(message || `Request failed with ${response.status}`);
  }
  return response.json();
}

export function readAuthSession() {
  try {
    const value = window.localStorage.getItem(AUTH_STORAGE_KEY);
    return value ? JSON.parse(value) : null;
  } catch {
    return null;
  }
}

export function saveAuthSession(session) {
  window.localStorage.setItem(AUTH_STORAGE_KEY, JSON.stringify(session));
}

export function clearAuthSession() {
  window.localStorage.removeItem(AUTH_STORAGE_KEY);
}

export function getAuthToken() {
  return readAuthSession()?.access_token ?? "";
}

export function registerUser(payload) {
  return request("/api/auth/register", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function loginUser(payload) {
  return request("/api/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function fetchMe() {
  return request("/api/auth/me");
}

export function fetchCurrentProject() {
  return request("/api/projects/current");
}

export function fetchCompetitors() {
  return request("/api/competitors");
}

export function fetchWorkflowNodes() {
  return request("/api/workflow/nodes");
}

export function fetchDataSources() {
  return request("/api/data-sources");
}

export function searchKnowledge(query, limit = 5) {
  const params = new URLSearchParams({ query, limit: String(limit) });
  return request(`/api/knowledge/search?${params.toString()}`);
}

export function evaluateRag(payload) {
  return request("/api/evaluations/rag", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function evaluateRagAnswer(payload) {
  return request("/api/evaluations/rag/answer", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function runAnalysis(query, useLiveGraph = false) {
  return request("/api/analyze", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query, use_live_graph: useLiveGraph }),
  });
}

export function uploadFiles(files) {
  const formData = new FormData();
  Array.from(files).forEach((file) => formData.append("files", file));
  return request("/api/uploads", {
    method: "POST",
    body: formData,
  });
}

export function uploadFilesAsync(files) {
  const formData = new FormData();
  Array.from(files).forEach((file) => formData.append("files", file));
  return request("/api/uploads/async", {
    method: "POST",
    body: formData,
  });
}

export function fetchIngestionJob(jobId) {
  return request(`/api/ingestion-jobs/${jobId}`);
}

export function fetchIngestionJobs(limit = 20) {
  const params = new URLSearchParams({ limit: String(limit) });
  return request(`/api/ingestion-jobs?${params.toString()}`);
}

export function fetchIngestionJobEvents(jobId, limit = 50) {
  const params = new URLSearchParams({ limit: String(limit) });
  return request(`/api/ingestion-jobs/${jobId}/events?${params.toString()}`);
}

export function retryFailedIngestionJob(jobId) {
  return request(`/api/ingestion-jobs/${jobId}/retry-failed`, {
    method: "POST",
  });
}
