import React, { createContext, useContext, useEffect, useState } from "react";
import { api } from "../lib/api";

const AppContext = createContext(null);

export function AppProvider({ children }) {
  const [dark, setDark] = useState(() => localStorage.getItem("archnova_theme") === "dark");
  const [user, setUser] = useState(() => {
    try {
      return JSON.parse(localStorage.getItem("archnova_user") || "null");
    } catch {
      return null;
    }
  });
  const [credits, setCredits] = useState(20);
  const [toasts, setToasts] = useState([]);

  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
    localStorage.setItem("archnova_theme", dark ? "dark" : "light");
  }, [dark]);

  const notify = (message, type = "info") => {
    const id = Date.now() + Math.random();
    setToasts((prev) => [...prev, { id, message, type }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 3800);
  };

  const refreshCredits = async () => {
    try {
      const res = await api.credits();
      setCredits(res.credits);
      if (res.user) {
        setUser(res.user);
        localStorage.setItem("archnova_user", JSON.stringify(res.user));
      }
    } catch {
      // backend may be starting
    }
  };

  useEffect(() => {
    refreshCredits();
  }, []);

  const setSession = (authData) => {
    localStorage.setItem("archnova_token", authData.access_token);
    localStorage.setItem("archnova_user", JSON.stringify(authData.user));
    setUser(authData.user);
    setCredits(authData.user.credits);
  };

  const logout = () => {
    localStorage.removeItem("archnova_token");
    localStorage.removeItem("archnova_user");
    setUser(null);
    refreshCredits();
    notify("Signed out — continuing in guest mode", "info");
  };

  return (
    <AppContext.Provider
      value={{
        dark,
        setDark,
        user,
        credits,
        setCredits,
        refreshCredits,
        setSession,
        logout,
        toasts,
        notify,
      }}
    >
      {children}
    </AppContext.Provider>
  );
}

export function useApp() {
  return useContext(AppContext);
}
