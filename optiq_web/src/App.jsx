import { useEffect, useMemo, useRef, useState } from "react";
import { ComposedChart, Area, Line, XAxis, YAxis, Tooltip, Legend, CartesianGrid, ReferenceArea, ResponsiveContainer } from "recharts";
import { getItems, getForecast, getModelInfo, postOrder, getOverview, putStock, receiveOrder, nextDay, resetDemo } from "./api.js";
import Overview from "./Overview.jsx";

const fmt = (n, d = 0) => Number(n).toLocaleString("mn-MN", { maximumFractionDigits: d });
const short = (d) => d.slice(5);
const MODEL_NAMES = { SeasonalNaive: "Энгийн (өнгөрсөн 7 хоногийг давтах)", XGBoost: "OptiQ (XGBoost)", RandomForest: "Random Forest" };

function Step({ n, title, text }) {
  return <div className="step"><b>{n}</b><div><strong>{title}</strong><span>{text}</span></div></div>;
}

function Part({ label, value, hint, op, accent }) {
  return (
    <>
      {op && <span className="op">{op}</span>}
      <div className={"part" + (accent ? " accent" : "")} title={hint}>
        <small>{label}</small><b>{value}</b><em>{hint}</em>
      </div>
    </>
  );
}

export default function App() {
  const [items, setItems] = useState([]);
  const [itemId, setItemId] = useState("");
  const [stock, setStock] = useState(20);
  const [lead, setLead] = useState(3);
  const [level, setLevel] = useState(0.95);
  const [fc, setFc] = useState(null);
  const [o, setO] = useState(null);
  const [ai, setAi] = useState(null);
  const [models, setModels] = useState([]);
  const [aiLoading, setAiLoading] = useState(false);
  const [error, setError] = useState("");
  const [copied, setCopied] = useState(false);
  const [tab, setTab] = useState("all");
  const [ov, setOv] = useState(null);
  const [busy, setBusy] = useState(false);
  const timer = useRef();
  const itemRef = useRef("");
  itemRef.current = itemId;

  useEffect(() => {
    getItems().then((d) => { setItems(d); setItemId(d[0]?.item_id || ""); })
      .catch((e) => setError("Backend-тэй холбогдож чадсангүй (http://localhost:8000 асаалттай эсэхийг шалга): " + e.message));
    getModelInfo().then((d) => setModels(d.models)).catch(() => {});
    refresh();
  }, []);

  useEffect(() => { if (itemId) getForecast(itemId).then(setFc).catch((e) => setError(e.message)); }, [itemId]);

  // Бараа эсвэл өдөр солигдоход нөөцийн бүртгэлийн утгыг шургуулна
  useEffect(() => {
    const r = ov?.rows.find((x) => x.item_id === itemId);
    if (r) { setStock(r.stock); setLead(r.lead_time); }
  }, [ov?.meta.today, itemId]);

  // Утга өөрчлөх бүрт Gemini-гүйгээр шууд дахин тооцно (хурдан, үнэгүй)
  useEffect(() => {
    if (!itemId) return;
    setAi(null);
    clearTimeout(timer.current);
    timer.current = setTimeout(() => {
      postOrder({ item_id: itemId, current_stock: Number(stock) || 0, lead_time: Number(lead), service_level: level, explain: false })
        .then((r) => { setO(r.order); setError(""); }).catch((e) => setError(e.message));
    }, 350);
    return () => clearTimeout(timer.current);
  }, [itemId, stock, lead, level]);

  async function refresh(id) {
    const d = await getOverview().catch((e) => { setError(e.message); return null; });
    if (!d) return;
    setOv(d);
    const r = d.rows.find((x) => x.item_id === (id || itemRef.current));
    if (r) { setStock(r.stock); setLead(r.lead_time); }
  }
  function openItem(r) { setItemId(r.item_id); setStock(r.stock); setLead(r.lead_time); setTab("one"); window.scrollTo(0, 0); }
  async function act(fn, after) {
    setBusy(true); setError("");
    try { await fn(); await refresh(); after && after(); } catch (e) { setError(e.message); } finally { setBusy(false); }
  }

  async function askAI() {
    setAiLoading(true);
    try {
      setAi(await postOrder({ item_id: itemId, current_stock: Number(stock) || 0, lead_time: Number(lead), service_level: level, explain: true }));
    } catch (e) { setError(e.message); } finally { setAiLoading(false); }
  }

  const item = items.find((i) => i.item_id === itemId);
  const simDay0 = ov?.meta.sim_day || 0;
  const chartData = useMemo(() => fc ? [...fc.history.map((h) => ({ date: h.date, sales: h.sales })), ...fc.forecast.slice(simDay0).map((f) => ({ date: f.date, pred: f.pred }))] : [], [fc, simDay0]);
  const simDay = ov?.meta.sim_day || 0;
  const leadRange = fc && fc.forecast.length >= simDay + lead ? [fc.forecast[simDay].date, fc.forecast[simDay + lead - 1].date] : null;
  const maxWape = Math.max(...models.map((m) => m["WAPE_%"]), 1);

  function copy() {
    navigator.clipboard.writeText(`OptiQ: ${item?.name} (${itemId}) — ${o.order_quantity} ширхэг захиалах (үлдэгдэл ${stock}, нийлүүлэлт ${lead} хоног)`);
    setCopied(true); setTimeout(() => setCopied(false), 1500);
  }

  const ex = ai?.explanation;
  return (
    <div className="app">

      {ov && (
        <div className="demobar">
          <span>Өнөөдөр: <b>{ov.meta.today}</b> <em>(демо)</em></span>
          <span className="store">Нөөцийн бүртгэл: {ov.meta.storage === "supabase" ? "Supabase" : "Локал файл"}</span>
          <div>
            <button className="ghost" disabled={busy || ov.meta.sim_day >= ov.meta.max_sim_day} onClick={() => act(nextDay)}>Дараагийн өдөр ▶</button>
            <button className="ghost" disabled={busy} onClick={() => act(resetDemo)}>Дахин эхлүүлэх</button>
          </div>
        </div>
      )}
      <nav className="tabs">
        <button className={tab === "all" ? "on" : ""} onClick={() => setTab("all")}>Бүх бараа</button>
        <button className={tab === "one" ? "on" : ""} onClick={() => setTab("one")}>Нэг барааны дэлгэрэнгүй</button>
      </nav>

      {tab === "all" && <Overview data={ov} onOpen={openItem} />}

      <div className="steps" hidden={tab !== "one"}>
        <Step n="1" title="Бараагаа сонго" text="Зүүн талаас бараа, үлдэгдэл, хүргэлтийн хугацаагаа оруул" />
        <Step n="2" title="Үр дүнг хар" text="Захиалах хэмжээ шууд тооцогдоно" />
        <Step n="3" title="Тайлбар авах" text="Gemini зөвлөмжийг Монголоор тайлбарлана" />
      </div>

      {error && <div className="alert">{error}</div>}

      <div className="layout" hidden={tab !== "one"}>
        <aside className="panel controls">
          <h2>Мэдээлэл оруулах</h2>
          <label>Бараа
            <select value={itemId} onChange={(e) => { setItemId(e.target.value); const r = ov?.rows.find((x) => x.item_id === e.target.value); if (r) { setStock(r.stock); setLead(r.lead_time); } }}>
              {items.map((i) => <option key={i.item_id} value={i.item_id}>{i.name} ({i.item_id})</option>)}
            </select>
            {item && <small>Өдөрт дунджаар <b>{item.avg_daily_last_28d}</b> ширхэг зарагддаг · үнэ <b>${item.current_price}</b></small>}
          </label>
          <label>Одоогийн үлдэгдэл (ширхэг)
            <input type="number" min="0" value={stock} onChange={(e) => setStock(e.target.value)} />
            <small>Агуулахад яг одоо байгаа тоо</small>
          </label>
          <label>Нийлүүлэлтийн хугацаа: <b>{lead} хоног</b>
            <input type="range" min="1" max={ov?.meta.max_lead_time || 28} value={lead} onChange={(e) => setLead(Number(e.target.value))} />
            <small>Захиалга өгснөөс бараа ирэх хүртэл хэдэн хоног</small>
          </label>
          <label>Бараа дуусахгүй байх магадлал
            <select value={level} onChange={(e) => setLevel(Number(e.target.value))}>
              <option value={0.9}>90% (бага нөөц)</option>
              <option value={0.95}>95% (зөвлөж буй)</option>
              <option value={0.99}>99% (их нөөц)</option>
            </select>
            <small>Өндөр байх тусам нөөц их, хаягдлын эрсдэл өснө</small>
          </label>
          <button className="ghost solid" disabled={busy} onClick={() => act(() => putStock(itemId, Number(stock) || 0, Number(lead)))}>Үлдэгдэл хадгалах</button>
        </aside>

        <main>
          {o && (
            <section className={"verdict " + (o.needs_order ? "order" : "ok")}>
              <div>
                <small>{o.needs_order ? "Захиалах хэрэгтэй" : "Захиалах шаардлагагүй"}</small>
                <h2>{o.needs_order ? `${fmt(o.order_quantity)} ширхэг` : "Үлдэгдэл хангалттай"}</h2>
                <p>
                  {o.stock_runs_out_on
                    ? `Одоогийн үлдэгдэл ${o.stock_runs_out_on} хүртэл (≈${o.days_of_cover} хоног) хүрнэ.`
                    : "Одоогийн үлдэгдэл ирэх 28 хоногт багтан дуусахгүй."}
                </p>
              </div>
              {o.needs_order && (
                <div className="vbtns">
                  <button className="ghost" disabled={busy} onClick={() => act(() => receiveOrder(itemId, o.order_quantity))}>Захиалга баталгаажуулж, ирснийг бүртгэх</button>
                  <button className="ghost" onClick={copy}>{copied ? "Хуулсан ✓" : "Хуулах"}</button>
                </div>
              )}
            </section>
          )}

          {o && (
            <section className="panel">
              <h2>Яаж тооцсон бэ?</h2>
              <div className="formula">
                <Part label="Хугацааны эрэлт" value={fmt(o.lead_time_demand, 1)} hint={`Бараа ирэх ${lead} хоногт зарагдана гэж таамагласан тоо`} />
                <Part op="+" label="Аюулгүйн нөөц" value={fmt(o.safety_stock, 1)} hint="Таамаглал алдагдах эрсдэлд зориулсан нэмэлт" />
                <Part op="−" label="Одоогийн үлдэгдэл" value={fmt(o.current_stock)} hint="Таны оруулсан тоо" />
                <Part op="=" accent label="Захиалах" value={fmt(o.order_quantity)} hint="Сөрөг бол 0" />
              </div>
            </section>
          )}

          <section className="panel">
            <h2>Борлуулалт ба ирэх 28 хоногийн таамаглал</h2>
            <div className="chart">
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={chartData} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
                  <defs>
                    <linearGradient id="gp" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" style={{ stopColor: "var(--c-pred)", stopOpacity: 0.28 }} />
                      <stop offset="100%" style={{ stopColor: "var(--c-pred)", stopOpacity: 0 }} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid vertical={false} stroke="var(--grid)" />
                  <XAxis dataKey="date" tickFormatter={short} minTickGap={32} tickLine={false} axisLine={false} tickMargin={8} stroke="var(--muted)" fontSize={12} />
                  <YAxis tickLine={false} axisLine={false} stroke="var(--muted)" fontSize={12} />
                  <Tooltip contentStyle={{ background: "var(--card)", border: "1px solid var(--line)", borderRadius: 10, fontSize: 13, boxShadow: "var(--shadow)" }} labelStyle={{ color: "var(--muted)" }} />
                  <Legend iconType="circle" iconSize={8} wrapperStyle={{ fontSize: 12, color: "var(--muted)" }} />
                  {leadRange && <ReferenceArea x1={leadRange[0]} x2={leadRange[1]} fill="var(--c-pred)" fillOpacity={0.1} label={{ value: "Хүлээх хугацаа", fontSize: 11, fill: "var(--muted)" }} />}
                  <Area type="monotone" dataKey="pred" name="Таамаглал" stroke="var(--c-pred)" strokeWidth={2} fill="url(#gp)" dot={false} connectNulls />
                  <Line type="monotone" dataKey="sales" name="Бодит борлуулалт" stroke="var(--c-sales)" strokeWidth={2} dot={false} connectNulls />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
            {fc?.calendar_events?.length > 0 && <p className="events">Ирэх баяр: {fc.calendar_events.map((e) => `${short(e.date)} ${e.name}`).join(" · ")}</p>}
          </section>

          <section className="panel ai">
            <h2>
              AI зөвлөмж
              {ai && <span className={"badge " + ai.explanation_source}>{ai.explanation_source === "gemini" ? "Gemini" : "Бэлэн загвар"}</span>}
            </h2>
            {!ex && <button onClick={askAI} disabled={aiLoading || !o}>{aiLoading ? "Бичиж байна…" : "Монголоор тайлбарлуулах"}</button>}
            {ex && (
              <>
                <p className="summary">{ex.summary}</p>
                <ul>{ex.reasons.map((r, i) => <li key={i}>{r}</li>)}</ul>
                <p><b>Эрсдэл:</b> {ex.risk}</p>
                <p><b>Хийх зүйл:</b> {ex.action}</p>
                <small className={ai.verification?.numbers_ok ? "ok" : "warn"}>
                  {ai.verification?.numbers_ok ? "✓ Тайлбар дахь тоонууд тооцоотой таарсан" : "⚠ Тоо таараагүй: " + ai.verification?.unverified_numbers?.join(", ")}
                </small>
                {ai.explanation_source === "fallback" && ai.explanation_error && <small className="err">Gemini алдаа: {ai.explanation_error}</small>}
              </>
            )}
          </section>

          {models.length > 0 && (
            <section className="panel">
              <h2>Таамаглал хэр найдвартай вэ?</h2>
              <p className="events">Сүүлийн 28 өдрийн бодит борлуулалттай харьцуулсан алдаа (бага байх тусам сайн)</p>
              {models.map((m) => (
                <div className="bar-row" key={m.model}>
                  <span>{MODEL_NAMES[m.model] || m.model}</span>
                  <div className="bar"><i className={m.model === "XGBoost" ? "best" : ""} style={{ width: (m["WAPE_%"] / maxWape) * 100 + "%" }} /></div>
                  <b>{m["WAPE_%"]}%</b>
                </div>
              ))}
              <details>
                <summary>Нэр томьёо</summary>
                <p><b>Аюулгүйн нөөц:</b> таамаглал алдагдах үед бараа дуусахгүй байлгах нэмэлт нөөц. Барааны эрэлт савлагаатай байх тусам их болно.</p>
                <p><b>WAPE:</b> таамаглал бодит борлуулалтаас дунджаар хэдэн хувиар зөрсөн бэ.</p>
              </details>
            </section>
          )}
        </main>
      </div>
    </div>
  );
}
