import { useState } from "react";
import { Brand } from "./Logo.jsx";

const NAMES = ["Талх", "Сүү", "Өндөг", "Цагаан будаа", "Төмс", "Лууван", "Алим", "Гадил", "Бяслаг", "Тараг", "Улаан лооль", "Өргөст хэмх", "Байцаа", "Сонгино", "Загас", "Мах"];

export default function Landing({ go }) {
  const [mail, setMail] = useState("");
  const [tilt, setTilt] = useState({ x: 0, y: 0 });
  const move = (e) => { const r = e.currentTarget.getBoundingClientRect(); setTilt({ x: ((e.clientX - r.left) / r.width - 0.5) * 14, y: ((e.clientY - r.top) / r.height - 0.5) * -14 }); };

  return (
    <div className="landing gate">
      <nav className="l-nav">
        <Brand size={32} />
        <div className="l-actions"><button className="l-ghost" onClick={() => go("login")}>Нэвтрэх</button><button className="l-btn" onClick={() => go("register")}>Эхлэх</button></div>
      </nav>

      <header className="l-hero">
        <div className="blob b1" /><div className="blob b2" />
        <div className="hero-text">
          <span className="eyebrow">Хүнсний хаягдлыг бууруулах ухаалаг захиалга</span>
          <h1>Шинэхэн бараа, <em>зөв хэмжээгээр</em> захиал.</h1>
          <p>OptiQ нь дэлгүүрийн борлуулалтын түүхээс ирээдүйн эрэлтийг таамаглаж, юуг хэдэн ширхэг захиалахыг тооцоолж өгнө. Хэт их захиалахгүй, дуусахгүй.</p>
          <form className="hero-form" onSubmit={(e) => { e.preventDefault(); go("register", mail); }}>
            <input type="email" placeholder="И-мэйл хаягаа бич" value={mail} onChange={(e) => setMail(e.target.value)} />
            <button className="l-btn">Үнэгүй бүртгүүлэх</button>
          </form>
          <p className="gate-note">Бүртгүүлсний дараа OptiQ-ийн танилцуулга, захиалгын самбарыг үзнэ.</p>
          <div className="trust"><span>XGBoost + Gemini</span><span>28 хоногийн таамаглал</span><span>Монгол хэл</span></div>
        </div>
        <div className="hero-photo" onMouseMove={move} onMouseLeave={() => setTilt({ x: 0, y: 0 })}>
          <div className="photo-card" style={{ transform: `perspective(900px) rotateY(${tilt.x}deg) rotateX(${tilt.y}deg)` }}>
            <img src="/hero.jpg" alt="Шинэхэн хүнсний ногооны лангуу" />
            <div className="chip-float c1"><small>Захиалах</small><b>64 ширхэг</b></div>
            <div className="chip-float c2"><small>Таамаглал</small><b>↗ +8%</b></div>
            <div className="chip-float c3"><small>Төлөв</small><b className="ok">● Хангалттай</b></div>
          </div>
        </div>
      </header>

      <div className="marquee"><div>{[...NAMES, ...NAMES].map((n, i) => <span key={i}>{n}</span>)}</div></div>

      <footer className="l-foot"><Brand size={24} /><span>© 2026 OptiQ · Хүнсний хаягдлыг бууруулах ухаалаг захиалга</span></footer>
    </div>
  );
}
