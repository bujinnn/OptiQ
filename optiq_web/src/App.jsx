import { useEffect, useMemo, useState } from "react";
import { LineChart, Line, XAxis, YAxis, Tooltip, Legend, CartesianGrid, ReferenceArea, ResponsiveContainer } from "recharts";
import { getItems, getForecast, postOrder } from "./api.js";

const fmt = (n, d = 0) => Number(n).toLocaleString("mn-MN", { maximumFractionDigits: d });
const short = (d) => d.slice(5); // MM-DD

function Kpi({ label, value, unit = "ширхэг", accent }) {
  return (
    <div className={"kpi" + (accent ? " accent" : "")}>
      <div className="kpi-label">{label}</div>
      <div className="kpi-value">{value}</div>
      <div className="kpi-unit">{unit}</div>
    </div>
  );
}

export default function App() {
  const [items, setItems] = useState([]);
  const [itemId, setItemId] = useState("");
  const [stock, setStock] = useState(20);
  const [lead, setLead] = useState(3);
  const [level, setLevel] = useState(0.95);
  const [useAI, setUseAI] = useState(true);
  const [fc, setFc] = useState(null);
  const [res, setRes] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    getItems()
      .then((d) => { setItems(d); setItemId(d[0]?.item_id || ""); })
      .catch((e) => setError("Backend-тэй холбогдож чадсангүй (http://localhost:8000 асаалттай эсэхийг шалга): " + e.message));
  }, []);

  useEffect(() => {
    if (!itemId) return;
    setRes(null);
    getForecast(itemId).then(setFc).catch((e) => setError(e.message));
  }, [itemId]);

  const item = items.find((i) => i.item_id === itemId);

  const chartData = useMemo(() => {
    if (!fc) return [];
    return [
      ...fc.history.map((h) => ({ date: h.date, sales: h.sales })),
      ...fc.forecast.map((f) => ({ date: f.date, pred: f.pred })),
    ];
  }, [fc]);

  const leadRange = fc && fc.forecast.length >= lead ? [fc.forecast[0].date, fc.forecast[lead - 1].date] : null;

  async function calculate(e) {
    e.preventDefault();
    setError(""); setLoading(true);
    try {
      setRes(await postOrder({ item_id: itemId, current_stock: Number(stock), lead_time: Number(lead), service_level: level, explain: useAI }));
    } catch (err) { setError(err.message); }
    finally { setLoading(false); }
  }

  const o = res?.order, ex = res?.explanation;

  return (
    <div className="app">
      <header>
        <h1>Opti<span>Q</span></h1>
        <p>Борлуулалтын түүхээс эрэлтийг таамаглаж, хэдэн ширхэг захиалахыг санал болгоно</p>
      </header>

      {error && <div className="alert">{error}</div>}

      <div className="layout">
        <form className="panel controls" onSubmit={calculate}>
          <h2>Захиалгын тохиргоо</h2>
          <label>Бараа
            <select value={itemId} onChange={(e) => setItemId(e.target.value)}>
              {items.map((i) => <option key={i.item_id} value={i.item_id}>{i.item_id} ({i.dept_id})</option>)}
            </select>
          </label>
          {item && (
            <div className="item-meta">
              <span>Өдрийн дундаж: <b>{item.avg_daily_last_28d}</b></span>
              <span>Үнэ: <b>${item.current_price}</b></span>
            </div>
          )}
          <label>Одоогийн үлдэгдэл (ширхэг)
            <input type="number" min="0" value={stock} onChange={(e) => setStock(e.target.value)} />
          </label>
          <label>Нийлүүлэлтийн хугацаа: <b>{lead} хоног</b>
            <input type="range" min="1" max="28" value={lead} onChange={(e) => setLead(Number(e.target.value))} />
          </label>
          <label>Үйлчилгээний түвшин
            <select value={level} onChange={(e) => setLevel(Number(e.target.value))}>
              <option value={0.9}>90%</option>
              <option value={0.95}>95%</option>
              <option value={0.99}>99%</option>
            </select>
          </label>
          <label className="check">
            <input type="checkbox" checked={useAI} onChange={(e) => setUseAI(e.target.checked)} /> Gemini тайлбар
          </label>
          <button disabled={loading || !itemId}>{loading ? "Тооцоолж байна…" : "Захиалга тооцоолох"}</button>
        </form>

        <main>
          <section className="panel">
            <h2>Борлуулалт ба ирэх 28 хоногийн таамаглал</h2>
            <div className="chart">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={chartData} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--line)" />
                  <XAxis dataKey="date" tickFormatter={short} minTickGap={24} stroke="var(--muted)" fontSize={12} />
                  <YAxis stroke="var(--muted)" fontSize={12} />
                  <Tooltip />
                  <Legend />
                  {leadRange && <ReferenceArea x1={leadRange[0]} x2={leadRange[1]} fill="var(--accent)" fillOpacity={0.15} label={{ value: "Нийлүүлэлтийн хугацаа", fontSize: 11, fill: "var(--muted)" }} />}
                  <Line type="monotone" dataKey="sales" name="Бодит борлуулалт" stroke="var(--ink)" dot={false} strokeWidth={2} connectNulls />
                  <Line type="monotone" dataKey="pred" name="Таамаглал" stroke="var(--accent)" strokeDasharray="5 4" dot={false} strokeWidth={2} connectNulls />
                </LineChart>
              </ResponsiveContainer>
            </div>
            {fc?.calendar_events?.length > 0 && (
              <p className="events">Баяр: {fc.calendar_events.map((e) => `${short(e.date)} ${e.name}`).join(" · ")}</p>
            )}
          </section>

          {o && (
            <>
              <section className="kpis">
                <Kpi accent label={o.needs_order ? "Захиалах хэмжээ" : "Захиалах шаардлагагүй"} value={fmt(o.order_quantity)} />
                <Kpi label="Хугацааны эрэлт" value={fmt(o.lead_time_demand, 1)} />
                <Kpi label="Аюулгүйн нөөц" value={fmt(o.safety_stock, 1)} />
                <Kpi label="Дахин захиалгын түвшин" value={fmt(o.reorder_point, 1)} />
              </section>

              {ex && (
                <section className="panel ai">
                  <h2>
                    Зөвлөмж
                    <span className={"badge " + res.explanation_source}>
                      {res.explanation_source === "gemini" ? "Gemini" : "Бэлэн загвар"}
                    </span>
                  </h2>
                  <p className="summary">{ex.summary}</p>
                  <ul>{ex.reasons.map((r, i) => <li key={i}>{r}</li>)}</ul>
                  <p><b>Эрсдэл:</b> {ex.risk}</p>
                  <p><b>Хийх зүйл:</b> {ex.action}</p>
                  <small className={res.verification?.numbers_ok ? "ok" : "warn"}>
                    {res.verification?.numbers_ok ? "✓ Тайлбар дахь тоонууд тооцоотой таарсан" : "⚠ Тоо таараагүй: " + res.verification?.unverified_numbers?.join(", ")}
                  </small>
                  {res.explanation_source === "fallback" && res.explanation_error && <small className="err">Gemini алдаа: {res.explanation_error}</small>}
                </section>
              )}
            </>
          )}
        </main>
      </div>
    </div>
  );
}
