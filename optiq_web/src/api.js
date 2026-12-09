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
