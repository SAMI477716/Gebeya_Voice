// Calls to the Mini App API. Every request carries Telegram's signed initData.

let initData = "";
export const setInitData = (value) => { initData = value || ""; };
export const hasInitData = () => initData.length > 0;

export class ApiError extends Error {
  constructor(status, error) {
    super(error && error.message ? error.message.en : "Request failed");
    this.status = status;
    this.code = error ? error.code : "network";
    this.message = error && error.message ? error.message : { am: "ከአገልጋዩ ጋር መገናኘት አልተቻለም።", en: "Could not reach the server." };
    this.problems = (error && error.problems) || {};
  }
}

async function request(method, path, { json, body, query } = {}) {
  const url = query ? `${path}?${new URLSearchParams(Object.entries(query).filter(([, v]) => v))}` : path;
  const headers = { Authorization: `tma ${initData}` };
  let payload = body;
  if (json !== undefined) { headers["Content-Type"] = "application/json"; payload = JSON.stringify(json); }
  let response;
  try {
    response = await fetch(url, { method, headers, body: payload });
  } catch {
    throw new ApiError(0, null);
  }
  let data = null;
  try { data = await response.json(); } catch { /* non-JSON error page */ }
  if (!response.ok) throw new ApiError(response.status, data && data.error);
  return data;
}

export async function health() {
  const response = await fetch("/api/health");
  return response.json();
}

export const api = {
  me: () => request("GET", "/api/me"),
  reference: () => request("GET", "/api/reference"),
  createDraft: (text) => request("POST", "/api/drafts", { json: { text } }),
  createVoiceDraft: (blob) => request("POST", "/api/drafts/voice", { body: blob }),
  transcribe: (blob) => request("POST", "/api/transcribe", { body: blob }),
  getDraft: (id) => request("GET", `/api/drafts/${id}`),
  correct: (id, corrections) => request("PATCH", `/api/drafts/${id}`, { json: { corrections } }),
  confirm: (id) => request("POST", `/api/drafts/${id}/confirm`, { json: {} }),
  cancel: (id) => request("POST", `/api/drafts/${id}/cancel`, { json: {} }),
  listings: (query) => request("GET", "/api/listings", { query }),
  mine: () => request("GET", "/api/listings/mine"),
  withdraw: (id) => request("POST", `/api/listings/${id}/withdraw`, { json: {} }),
  prices: (query) => request("GET", "/api/prices", { query }),
};
