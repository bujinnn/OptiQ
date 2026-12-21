import { useEffect, useState } from "react";
import App from "./App.jsx";
import Auth from "./Auth.jsx";
import Landing from "./Landing.jsx";
import Home from "./Home.jsx";
import { Brand } from "./Logo.jsx";
import { getMe, hasToken, onUnauthorized, setToken } from "./api.js";

function ThemeToggle({ theme, setTheme }) {
  const dark = theme === "dark";
  return (
    <button className="icon-btn" onClick={() => setTheme(dark ? "light" : "dark")} title={dark ? "Гэрлийн горим" : "Шөнийн горим"} aria-label="Горим солих">
      {dark ? (
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"><circle cx="12" cy="12" r="4" /><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" /></svg>
      ) : (
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z" /></svg>
      )}
    </button>
  );
}

export default function Root() {
  const [theme, setTheme] = useState(document.documentElement.dataset.theme || "light");
  const [user, setUser] = useState(null);
  const [ready, setReady] = useState(!hasToken());
  const [view, setView] = useState("landing");
  const [pre, setPre] = useState("");
  const [page, setPage] = useState("home");
  const goPage = (p) => { setPage(p); window.scrollTo(0, 0); };
  const go = (v, email = "") => { setView(v); setPre(email); };

  useEffect(() => {
    onUnauthorized(() => { setToken(""); setUser(null); });
    if (hasToken()) getMe().then(setUser).catch(() => setToken("")).finally(() => setReady(true));
  }, []);
  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    localStorage.setItem("optiq_theme", theme);
  }, [theme]);

  const logout = () => { setToken(""); setUser(null); setView("landing"); setPage("home"); };
  if (!ready) return <div className="splash">OptiQ…</div>;
  if (!user) return view === "landing" ? <Landing go={go} /> : <Auth mode={view} setMode={setView} email0={pre} onAuth={setUser} onBack={() => setView("landing")} />;

  return (
    <>
      <div className="topbar">
        <div className="brand"><Brand size={28} /></div>
        <nav className="top-tabs">
          <button className={page === "home" ? "on" : ""} onClick={() => goPage("home")}>Нүүр</button>
          <button className={page === "dash" ? "on" : ""} onClick={() => goPage("dash")}>Самбар</button>
        </nav>
        <div className="spacer" />
        {user && <span className="store-chip">{user.store_name}</span>}
        <ThemeToggle theme={theme} setTheme={setTheme} />
        {user && (
          <div className="user">
            <span className="avatar">{user.name.slice(0, 1).toUpperCase()}</span>
            <span className="uname">{user.name}</span>
            <button className="link" onClick={logout}>Гарах</button>
          </div>
        )}
      </div>
      <div hidden={page !== "home"}><Home user={user} open={() => goPage("dash")} /></div>
      <div hidden={page !== "dash"}><App key={user.id} /></div>
    </>
  );
}
