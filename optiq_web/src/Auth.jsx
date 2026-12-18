import { useState } from "react";
import { login, register, setToken } from "./api.js";

export default function Auth({ onAuth }) {
  const [mode, setMode] = useState("login");
  const [f, setF] = useState({ name: "", store_name: "", email: "", password: "" });
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  async function submit(e) {
    e.preventDefault(); setErr(""); setBusy(true);
    try {
      const r = mode === "login" ? await login(f.email, f.password) : await register(f);
      setToken(r.token); onAuth(r.user);
    } catch (x) { setErr(x.message); } finally { setBusy(false); }
  }

  return (
    <div className="auth">
      <section className="auth-hero">
        <h1>Opti<span>Q</span></h1>
        <p className="lead">Хэдэн ширхэг бараа захиалахаа таамгаар биш, тооцоогоор шийд.</p>
        <ul>
          <li><b>Эрэлтийг таамаглана</b><span>Борлуулалтын түүх, баяр, үнийн өөрчлөлтөөс ирэх 28 хоногийг</span></li>
          <li><b>Захиалгыг тооцно</b><span>Үлдэгдэл, хүргэлтийн хугацаанд тохирсон хэмжээг</span></li>
          <li><b>Хаягдлыг бууруулна</b><span>Хэт их, хэт бага захиалгаас сэргийлнэ</span></li>
        </ul>
      </section>
      <form className="auth-card" onSubmit={submit}>
        <div className="seg">
          <button type="button" className={mode === "login" ? "on" : ""} onClick={() => { setMode("login"); setErr(""); }}>Нэвтрэх</button>
          <button type="button" className={mode === "register" ? "on" : ""} onClick={() => { setMode("register"); setErr(""); }}>Бүртгүүлэх</button>
        </div>
        <h2>{mode === "login" ? "Тавтай морил" : "Дэлгүүрээ бүртгүүл"}</h2>
        {mode === "register" && (
          <>
            <label>Таны нэр<input required minLength={2} value={f.name} onChange={set("name")} placeholder="Болд" /></label>
            <label>Дэлгүүрийн нэр<input required minLength={2} value={f.store_name} onChange={set("store_name")} placeholder="Миний дэлгүүр" /></label>
          </>
        )}
        <label>И-мэйл<input required type="email" autoComplete="email" value={f.email} onChange={set("email")} placeholder="bold@mail.com" /></label>
        <label>Нууц үг<input required type="password" minLength={6} autoComplete={mode === "login" ? "current-password" : "new-password"} value={f.password} onChange={set("password")} placeholder="Хамгийн багадаа 6 тэмдэгт" /></label>
        {err && <div className="alert">{err}</div>}
        <button disabled={busy}>{busy ? "Түр хүлээнэ үү…" : mode === "login" ? "Нэвтрэх" : "Бүртгэл үүсгэх"}</button>
      </form>
    </div>
  );
}
