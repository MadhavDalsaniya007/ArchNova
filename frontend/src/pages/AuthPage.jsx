import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import Navbar from "../components/Navbar";
import { useApp } from "../context/AppContext";
import { api } from "../lib/api";

export default function AuthPage({ mode = "login" }) {
  const navigate = useNavigate();
  const { setSession, notify } = useApp();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    setLoading(true);
    try {
      const res =
        mode === "register"
          ? await api.register(name, email, password)
          : await api.login(email, password);
      setSession(res);
      notify(`Welcome, ${res.user.name}!`, "success");
      navigate("/dashboard");
    } catch (err) {
      notify(err.message, "error");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-950 flex flex-col">
      <Navbar />
      <div className="flex-1 flex items-center justify-center px-4">
        <form
          onSubmit={submit}
          className="w-full max-w-md p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-4 shadow-sm"
        >
          <div>
            <h1 className="text-xl font-extrabold">
              {mode === "register" ? "Create ArchNova Account" : "Sign in to ArchNova"}
            </h1>
            <p className="text-xs text-slate-500 mt-1">
              Guest plans sync automatically when you sign in or register.
            </p>
          </div>

          {mode === "register" && (
            <div>
              <label className="block text-xs font-medium mb-1">Full Name</label>
              <input
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm"
              />
            </div>
          )}

          <div>
            <label className="block text-xs font-medium mb-1">Email</label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="demo@archnova.com"
              className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm"
            />
          </div>

          <div>
            <label className="block text-xs font-medium mb-1">Password</label>
            <input
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="demo123"
              className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm"
            />
          </div>

          <button
            disabled={loading}
            className="w-full py-2.5 rounded-xl bg-terracotta-500 hover:bg-terracotta-600 text-white font-semibold text-sm disabled:opacity-60"
          >
            {loading ? "Please wait..." : mode === "register" ? "Create Account" : "Sign In"}
          </button>

          <div className="text-xs text-slate-500 flex justify-between pt-1">
            <span>Demo: demo@archnova.com / demo123</span>
            {mode === "login" ? (
              <Link to="/register" className="text-terracotta-500 font-semibold">
                Register →
              </Link>
            ) : (
              <Link to="/login" className="text-terracotta-500 font-semibold">
                Sign in →
              </Link>
            )}
          </div>
        </form>
      </div>
    </div>
  );
}
