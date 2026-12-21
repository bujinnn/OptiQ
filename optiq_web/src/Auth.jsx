import { useState } from "react";
import { login, register, setToken } from "./api.js";
import { Brand } from "./Logo.jsx";

export default function Auth({ mode, setMode, email0 = "", onAuth, onBack }) {
  const [f, setF] = useState({ name: "", store_name: "", email: email0, password: "" });
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const isLogin = mode === "login";

  async function submit(e) {
    e.preventDefault(); setErr(""); setBusy(true);
    try {
      const r = isLogin ? await login(f.email, f.password) : await register(f);
      setToken(r.token); onAuth(r.user);
    } catch (x) { setErr(x.message); } finally { setBusy(false); }
  }

  return (
    <div className="landing ap">
      <aside className="ap-photo">
        <img src="/hero.jpg" alt="" />
        <div className="ap-shade" />
        <div className="ap-quote"><Brand size={36} /><p>Шинэхэн бараа, зөв хэмжээгээр. Хаягдалгүй.</p></div>
      </aside>
      <main className="ap-side">
        <button className="back" onClick={onBack}>← Нүүр хуудас</button>
        <form className="ap-form" onSubmit={submit}>
          <div className="l-seg">
            <button type="button" className={isLogin ? "on" : ""} onClick={() => { setMode("login"); setErr(""); }}>Нэвтрэх</button>
            <button type="button" className={!isLogin ? "on" : ""} onClick={() => { setMode("register"); setErr(""); }}>Бүртгүүлэх</button>
          </div>
          <h2>{isLogin ? "Тавтай морил" : "Дэлгүүрээ бүртгүүл"}</h2>
          <p className="ap-sub">{isLogin ? "Өөрийн дэлгүүрийн захиалгын самбар руу нэвтэр." : "Бүртгэл үүсгээд эхний захиалгаа тооцоол."}</p>
          {!isLogin && (<>
            <label>Таны нэр<input required minLength={2} value={f.name} onChange={set("name")} placeholder="Болд" /></label>
            <label>Дэлгүүрийн нэр<input required minLength={2} value={f.store_name} onChange={set("store_name")} placeholder="Миний дэлгүүр" /></label>
          </>)}
          <label>И-мэйл<input required type="email" autoComplete="email" value={f.email} onChange={set("email")} placeholder="bold@mail.com" /></label>
          <label>Нууц үг<input required type="password" minLength={6} autoComplete={isLogin ? "current-password" : "new-password"} value={f.password} onChange={set("password")} placeholder="Хамгийн багадаа 6 тэмдэгт" /></label>
          {err && <div className="l-err">{err}</div>}
          <button className="l-btn big" disabled={busy}>{busy ? "Түр хүлээнэ үү…" : isLogin ? "Нэвтрэх" : "Бүртгэл үүсгэх"}</button>
        </form>
      </main>
    </div>
  );
}
