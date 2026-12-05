import React from "react";
import { Link, useLocation } from "react-router-dom";
import { Compass, Coins, LayoutDashboard, LogIn, LogOut, Moon, Sun, Sparkles } from "lucide-react";
import { useApp } from "../context/AppContext";

export function ArchNovaLogo() {
  return (
    <div className="flex items-center gap-2 font-bold tracking-tight">
      <svg width="28" height="28" viewBox="0 0 32 32" fill="none" className="shrink-0">
        <rect width="32" height="32" rx="8" fill="#e8734a" />
        <path d="M8 22V13L16 7L24 13V22H19V16H13V22H8Z" fill="white" />
        <circle cx="22" cy="10" r="2" fill="#fde68a" />
      </svg>
      <span className="text-lg">
        Arch<span className="text-terracotta-500">Nova</span>
      </span>
    </div>
  );
}

export default function Navbar() {
  const { dark, setDark, user, credits, logout } = useApp();
  const { pathname } = useLocation();

  const linkCls = (p) =>
    `px-3 py-1.5 rounded-lg text-sm font-medium transition ${
      pathname === p
        ? "bg-terracotta-500/15 text-terracotta-500"
        : "text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
    }`;

  return (
    <header className="sticky top-0 z-40 border-b border-slate-200 dark:border-slate-800 bg-white/90 dark:bg-slate-900/90 backdrop-blur">
      <div className="max-w-7xl mx-auto px-4 h-14 flex items-center justify-between gap-3">
        <Link to="/" className="shrink-0">
          <ArchNovaLogo />
        </Link>

        <nav className="hidden md:flex items-center gap-1">
          <Link to="/app" className={linkCls("/app")}>
            <span className="inline-flex items-center gap-1.5">
              <Sparkles className="w-4 h-4" /> Studio
            </span>
          </Link>
          <Link to="/dashboard" className={linkCls("/dashboard")}>
            <span className="inline-flex items-center gap-1.5">
              <LayoutDashboard className="w-4 h-4" /> Dashboard
            </span>
          </Link>
          <Link to="/plots" className={linkCls("/plots")}>
            <span className="inline-flex items-center gap-1.5">
              <Compass className="w-4 h-4" /> Plot Sizes
            </span>
          </Link>
        </nav>

        <div className="flex items-center gap-2">
          <span
            title="AI Copilot & Redraw Credits"
            className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300"
          >
            <Coins className="w-3.5 h-3.5" /> {credits} credits
          </span>

          <button
            onClick={() => setDark(!dark)}
            className="p-2 rounded-lg border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
            title="Toggle Dark/Light Theme"
          >
            {dark ? <Sun className="w-4 h-4 text-amber-400" /> : <Moon className="w-4 h-4 text-slate-600" />}
          </button>

          {user ? (
            <div className="flex items-center gap-2">
              <span className="hidden sm:inline text-xs font-medium text-slate-600 dark:text-slate-300">
                {user.name.split(" ")[0]}
              </span>
              <button
                onClick={logout}
                className="p-2 rounded-lg border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
                title="Sign out"
              >
                <LogOut className="w-4 h-4" />
              </button>
            </div>
          ) : (
            <Link
              to="/login"
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-slate-900 text-white dark:bg-white dark:text-slate-900 hover:opacity-90"
            >
              <LogIn className="w-3.5 h-3.5" /> Sign in
            </Link>
          )}
        </div>
      </div>
    </header>
  );
}
