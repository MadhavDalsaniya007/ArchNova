import React from "react";
import { useApp } from "../context/AppContext";

export default function ToastContainer() {
  const { toasts } = useApp();
  if (!toasts.length) return null;
  return (
    <div className="fixed bottom-4 right-4 z-50 flex flex-col gap-2 max-w-xs">
      {toasts.map((t) => (
        <div
          key={t.id}
          className={`px-4 py-2.5 rounded-xl shadow-lg text-sm font-medium border ${
            t.type === "error"
              ? "bg-rose-600 text-white border-rose-500"
              : t.type === "success"
              ? "bg-emerald-600 text-white border-emerald-500"
              : "bg-slate-900 text-white border-slate-700"
          }`}
        >
          {t.message}
        </div>
      ))}
    </div>
  );
}
