import { useState } from "react";

const STATUS = { urgent: "Яаралтай", order: "Захиалах", ok: "Хангалттай" };
const HINT = {
  urgent: "Шинэ бараа ирэхээс өмнө үлдэгдэл дуусна",
  order: "Захиалга өгөх цаг болсон",
  ok: "Одоогоор захиалах шаардлагагүй",
};

export default function Overview({ data, onOpen }) {
  const [filter, setFilter] = useState("all");
  const [q, setQ] = useState("");
  if (!data) return <div className="panel">Ачаалж байна…</div>;
  const rows = data.rows.filter((r) => (filter === "all" || r.status === filter) &&
    (r.name + r.item_id).toLowerCase().includes(q.toLowerCase()));
  return (
    <>
      <section className="summary-cards">
        {["urgent", "order", "ok"].map((s) => (
          <button key={s} className={"sum " + s + (filter === s ? " on" : "")} onClick={() => setFilter(filter === s ? "all" : s)}>
            <b>{data.counts[s]}</b><span>{STATUS[s]}</span><small>{HINT[s]}</small>
          </button>
        ))}
      </section>
      <section className="panel">
        <div className="table-head">
          <h2>Бүх бараа ({rows.length})</h2>
          <input placeholder="Бараа хайх…" value={q} onChange={(e) => setQ(e.target.value)} />
        </div>
        <div className="table-wrap">
          <table>
            <thead><tr><th>Бараа</th><th>Үлдэгдэл</th><th>Хүргэлт</th><th>Хүрэх хоног</th><th>Захиалах</th><th>Төлөв</th></tr></thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.item_id} onClick={() => onOpen(r)}>
                  <td><b>{r.name}</b><small>{r.item_id}</small></td>
                  <td>{r.stock}</td>
                  <td>{r.lead_time} хоног</td>
                  <td>{r.days_of_cover}</td>
                  <td>{r.order_quantity > 0 ? <b>{r.order_quantity}</b> : "—"}</td>
                  <td><span className={"chip " + r.status}>{STATUS[r.status]}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="events">Мөр дээр дарж тухайн барааны дэлгэрэнгүйг харна. Үлдэгдэл нь демо өгөгдөл.</p>
      </section>
    </>
  );
}
