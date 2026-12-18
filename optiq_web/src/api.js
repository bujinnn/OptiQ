const BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";

async function req(path, opts) {
  const r = await fetch(BASE + path, opts);
  if (!r.ok) {
    let msg = r.statusText;
    try {
      const j = await r.json();
      msg = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail);
    } catch { /* ignore */ }
    throw new Error(msg);
  }
  return r.json();
}

export const getItems = () => req("/items");
export const getForecast = (id) => req(`/forecast/${id}?history_days=56`);
export const postOrder = (body) =>
  req("/order", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
export const getModelInfo = () => req("/model-info");
export const getOverview = () => req("/overview");
const send = (m, path, body) => req(path, { method: m, headers: { "Content-Type": "application/json" }, body: body ? JSON.stringify(body) : undefined });
export const putStock = (id, stock, lead_time) => send("PUT", `/inventory/${id}`, { stock, lead_time });
export const receiveOrder = (id, quantity) => send("POST", `/inventory/${id}/receive`, { quantity });
export const nextDay = () => send("POST", "/inventory/next-day");
export const resetDemo = () => send("POST", "/inventory/reset");
