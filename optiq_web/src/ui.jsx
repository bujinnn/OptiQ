import { useEffect, useRef, useState } from "react";

const reduce = () => window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

/** Тоо хөдөлж шинэ утга руу шилжинэ */
export function CountUp({ value, digits = 0, ms = 650 }) {
  const [v, setV] = useState(Number(value));
  const from = useRef(Number(value));
  useEffect(() => {
    const b = Number(value);
    if (reduce()) { setV(b); from.current = b; return; }
    const a = from.current;
    let raf, t0;
    const step = (t) => {
      t0 ??= t;
      const p = Math.min(1, (t - t0) / ms);
      const cur = a + (b - a) * (1 - Math.pow(1 - p, 3));
      from.current = cur; setV(cur);
      if (p < 1) raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
  }, [value, ms]);
  return <>{v.toLocaleString("mn-MN", { minimumFractionDigits: digits, maximumFractionDigits: digits })}</>;
}

/** Жижиг шугаман график */
export function Sparkline({ data, w = 84, h = 26 }) {
  if (!data?.length) return null;
  const max = Math.max(...data), min = Math.min(...data), rng = max - min || 1;
  const pts = data.map((d, i) => [(i / (data.length - 1)) * w, h - 3 - ((d - min) / rng) * (h - 6)]);
  const line = pts.map((p) => p.join(",")).join(" ");
  return (
    <svg width={w} height={h} className="spark" aria-hidden="true">
      <polygon points={`0,${h} ${line} ${w},${h}`} fill="var(--c-pred)" opacity="0.14" />
      <polyline points={line} fill="none" stroke="var(--c-pred)" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export function Toast({ msg }) {
  return <div className={"toast" + (msg ? " show" : "")} role="status" aria-live="polite">✓ {msg}</div>;
}

/** .reveal элементүүд дэлгэцэнд орохоор зөөлөн гарч ирнэ */
export function useReveal() {
  useEffect(() => {
    const els = document.querySelectorAll(".reveal");
    const io = new IntersectionObserver((es) => es.forEach((e) => { if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); } }), { threshold: 0.15 });
    els.forEach((el) => io.observe(el));
    return () => io.disconnect();
  }, []);
}

/** Дэлгэцэнд орох үед 0-ээс тоолж эхэлнэ */
export function Stat({ to, digits = 0, prefix = "", suffix = "", label, sub }) {
  const ref = useRef();
  const [seen, setSeen] = useState(false);
  useEffect(() => {
    const io = new IntersectionObserver(([e]) => e.isIntersecting && setSeen(true), { threshold: 0.4 });
    io.observe(ref.current);
    return () => io.disconnect();
  }, []);
  return (
    <div className="stat reveal" ref={ref}>
      <b>{prefix}<CountUp value={seen ? to : 0} digits={digits} ms={1400} />{suffix}</b>
      <span>{label}</span>{sub && <small>{sub}</small>}
    </div>
  );
}
