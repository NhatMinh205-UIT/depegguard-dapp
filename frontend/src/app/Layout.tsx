import { useEffect, useState } from "react";
import { NavLink, Outlet } from "react-router-dom";

import { useAuth } from "../features/auth/AuthProvider";
import { useConfigQuery } from "./useConfig";
import { WalletMenu } from "./WalletMenu";

type Theme = "light" | "dark" | "auto";

function readTheme(): Theme {
  try {
    return (localStorage.getItem("dg-theme") as Theme) || "auto";
  } catch {
    return "auto";
  }
}

function ThemeToggle() {
  const [theme, setTheme] = useState<Theme>(readTheme);
  useEffect(() => {
    if (theme === "auto") document.documentElement.removeAttribute("data-theme");
    else document.documentElement.setAttribute("data-theme", theme);
    try { localStorage.setItem("dg-theme", theme); } catch { /* chế độ riêng tư: bỏ qua */ }
  }, [theme]);
  const next: Record<Theme, Theme> = { auto: "light", light: "dark", dark: "auto" };
  const icon = { auto: "◐", light: "☀", dark: "☾" }[theme];
  return (
    <button className="icon-btn" onClick={() => setTheme(next[theme])} title={`Giao diện: ${theme}`} aria-label="Đổi giao diện sáng/tối">
      {icon}
    </button>
  );
}

export function Layout() {
  const cfg = useConfigQuery();
  const auth = useAuth();
  return (
    <>
      <header className="topbar">
        <div className="topbar-in">
          <NavLink to="/" className="brand">
            <span className="brand-mark">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#fff" strokeWidth="3" strokeLinecap="round"
                strokeLinejoin="round" aria-hidden><path d="M5 13l4 4 10-11" /></svg>
            </span>
            DepegGuard
          </NavLink>
          <nav className="nav">
            <NavLink to="/" end>Tổng quan</NavLink>
            <NavLink to="/alerts">Cảnh báo</NavLink>
            <NavLink to="/nft">NFT</NavLink>
            <NavLink to="/roles">Vai trò</NavLink>
            {auth.me && <NavLink to="/me" data-testid="nav-me">Giao dịch của tôi</NavLink>}
          </nav>
          <div className="spacer" />
          <span className="net" data-testid="network" title={cfg.data?.registry ?? undefined}>
            <span className={`dot ${cfg.isError ? "off" : ""}`} />
            <span className="net-label">{cfg.isError ? "Mất kết nối backend" : cfg.data ? cfg.data.network : "…"}</span>
          </span>
          <ThemeToggle />
          <WalletMenu />
        </div>
      </header>
      <main className="page">
        <Outlet />
      </main>
      <footer className="foot">
        Sổ cảnh báo depeg có kiểm chứng · Bài tập 10, Công nghệ Blockchain (UIT). Chuỗi là nguồn sự thật; trang này chỉ đọc
        và hiển thị.
      </footer>
    </>
  );
}
