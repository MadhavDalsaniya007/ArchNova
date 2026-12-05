const API_BASE = import.meta.env.VITE_API_URL || "/api";

export function getGuestId() {
  let gid = localStorage.getItem("archnova_guest_id");
  if (!gid) {
    gid = "g_" + Math.random().toString(36).slice(2, 12);
    localStorage.setItem("archnova_guest_id", gid);
  }
  return gid;
}

export function getToken() {
  return localStorage.getItem("archnova_token") || "";
}

export async function apiFetch(path, options = {}) {
  const headers = {
    "X-Guest-Id": getGuestId(),
    ...(options.headers || {}),
  };
  if (!(options.body instanceof FormData) && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      msg = err.detail || err.message || msg;
    } catch {
      // ignore
    }
    throw new Error(msg);
  }
  const ct = res.headers.get("content-type") || "";
  if (ct.includes("application/json")) return res.json();
  return res;
}

export const api = {
  generate: (req, n = 1, confirmRedraw = false) =>
    apiFetch(`/plans/generate?n=${n}&confirm_redraw=${confirmRedraw}`, {
      method: "POST",
      body: JSON.stringify(req),
    }),
  validate: (plan) =>
    apiFetch("/plans/validate", { method: "POST", body: JSON.stringify({ plan }) }),
  cost: (plan, region = "metro", currency = "INR") =>
    apiFetch("/plans/cost", { method: "POST", body: JSON.stringify({ plan, region, currency }) }),
  vastu: (plan) =>
    apiFetch("/plans/vastu", { method: "POST", body: JSON.stringify({ plan }) }),
  copilot: (plan, message) =>
    apiFetch("/plans/copilot", { method: "POST", body: JSON.stringify({ plan, message }) }),
  listPlans: () => apiFetch("/plans"),
  getPlan: (id) => apiFetch(`/plans/${id}`),
  savePlan: (title, requirements_json, plan_json) =>
    apiFetch("/plans", {
      method: "POST",
      body: JSON.stringify({ title, requirements_json, plan_json }),
    }),
  updatePlan: (id, title, requirements_json, plan_json) =>
    apiFetch(`/plans/${id}`, {
      method: "PUT",
      body: JSON.stringify({ title, requirements_json, plan_json }),
    }),
  deletePlan: (id) => apiFetch(`/plans/${id}`, { method: "DELETE" }),
  sharePlan: (id) => apiFetch(`/plans/${id}/share`, { method: "POST" }),
  getShared: (shareId) => apiFetch(`/share/${shareId}`),
  dashboardStats: () => apiFetch("/dashboard/stats"),
  credits: () => apiFetch("/credits"),
  login: (email, password) =>
    apiFetch("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password, guest_id: getGuestId() }),
    }),
  register: (name, email, password) =>
    apiFetch("/auth/register", {
      method: "POST",
      body: JSON.stringify({ name, email, password, guest_id: getGuestId() }),
    }),
  previewUrl: (id) => `${API_BASE}/plans/${id}/preview.png`,
  exportPdfUrl: (id) => `${API_BASE}/plans/${id}/export.pdf`,
};
