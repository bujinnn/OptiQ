const BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";
let token = localStorage.getItem("optiq_token") || "";
let onUnauth = () => {};

export const hasToken = () => !!token;
export const onUnauthorized = (fn) => { onUnauth = fn; };
export function setToken(t) {
  token = t || "";
  if (t) localStorage.setItem("optiq_token", t); else localStorage.removeItem("optiq_token");
}

async function req(path, opts = {}) {
  const headers = { ...(opts.body ? { "Content-Type": "application/json" } : {}), ...(token ? { Authorization: `Bearer ${token}` } : {}) };
  const r = await fetch(BASE + path, { ...opts, headers });
  if (!r.ok) {
    if (r.status === 401 && token && !path.startsWith("/auth/")) { onUnauth(); throw new Error("Нэвтрэх хугацаа дууссан. Дахин нэвтэрнэ үү."); }
    let msg = r.statusText;
    try {
      const j = await r.json();
      msg = typeof j.detail === "string" ? j.detail : "Оруулсан мэдээлэл буруу байна";
    } catch { /* ignore */ }
    throw new Error(msg);
  }
  return r.json();
}
const send = (m, path, body) => req(path, { method: m, body: body ? JSON.stringify(body) : undefined });

export const login = (email, password) => send("POST", "/auth/login", { email, password });
export const register = (b) => send("POST", "/auth/register", b);
export const getMe = () => req("/auth/me");
export const getItems = () => req("/items");
export const getForecast = (id) => req(`/forecast/${id}?history_days=56`);
export const getModelInfo = () => req("/model-info");
export const getOverview = () => req("/overview");
export const postOrder = (body) => send("POST", "/order", body);
export const putStock = (id, stock, lead_time) => send("PUT", `/inventory/${id}`, { stock, lead_time });
export const receiveOrder = (id, quantity) => send("POST", `/inventory/${id}/receive`, { quantity });
export const nextDay = () => send("POST", "/inventory/next-day");
export const resetDemo = () => send("POST", "/inventory/reset");
