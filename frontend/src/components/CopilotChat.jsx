import React, { useState } from "react";
import { Bot, Send, RefreshCw } from "lucide-react";
import { api } from "../lib/api";
import { useApp } from "../context/AppContext";

const QUICK_PROMPTS = [
  "Make kitchen 2 ft wider",
  "How big is master bedroom?",
  "Swap kitchen and dining",
  "Add window in kitchen",
  "Make it 3 BHK",
];

export default function CopilotChat({ plan, onApplyPlan, onRedraw }) {
  const { notify, refreshCredits } = useApp();
  const [messages, setMessages] = useState([
    {
      role: "assistant",
      text: "Ask me to resize, rename, swap, split/merge rooms, add doors/windows, or ask about area & Vastu (English or Hinglish).",
    },
  ]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);

  const send = async (textOverride) => {
    const msg = (textOverride ?? input).trim();
    if (!msg || !plan || busy) return;
    setInput("");
    setMessages((prev) => [...prev, { role: "user", text: msg }]);
    setBusy(true);
    try {
      const res = await api.copilot(plan, msg);
      setMessages((prev) => [
        ...prev,
        { role: "assistant", text: res.reply, needsRedraw: res.needs_redraw },
      ]);
      if (res.updated_plan) {
        onApplyPlan(res.updated_plan, res);
      }
      if (res.credits_used > 0) {
        refreshCredits();
      }
    } catch (err) {
      notify(err.message, "error");
      setMessages((prev) => [...prev, { role: "assistant", text: `Error: ${err.message}` }]);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex flex-col h-full text-xs">
      <div className="flex items-center gap-1.5 font-semibold text-slate-700 dark:text-slate-200 mb-2">
        <Bot className="w-4 h-4 text-terracotta-500" />
        AI Copilot
        <span className="ml-auto text-[10px] font-normal text-slate-400">1 cr / edit</span>
      </div>

      <div className="flex flex-wrap gap-1 mb-2">
        {QUICK_PROMPTS.map((q) => (
          <button
            key={q}
            type="button"
            onClick={() => send(q)}
            className="px-2 py-0.5 rounded-full bg-slate-100 dark:bg-slate-800 hover:bg-terracotta-500/15 hover:text-terracotta-500 text-[10px] transition"
          >
            {q}
          </button>
        ))}
      </div>

      <div className="flex-1 min-h-[160px] max-h-64 overflow-y-auto scrollbar-thin flex flex-col gap-2 p-2 rounded-xl bg-slate-50 dark:bg-slate-900/70 border border-slate-200 dark:border-slate-800">
        {messages.map((m, i) => (
          <div
            key={i}
            className={`px-2.5 py-2 rounded-xl max-w-[92%] ${
              m.role === "user"
                ? "ml-auto bg-terracotta-500 text-white"
                : "mr-auto bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700"
            }`}
          >
            <div>{m.text}</div>
            {m.needsRedraw && (
              <button
                type="button"
                onClick={onRedraw}
                className="mt-2 inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-terracotta-500 text-white font-semibold hover:bg-terracotta-600"
              >
                <RefreshCw className="w-3 h-3" /> Confirm Redraw (10 cr)
              </button>
            )}
          </div>
        ))}
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          send();
        }}
        className="flex gap-1.5 mt-2"
      >
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="e.g. kitchen ko 2 ft bada karo..."
          className="flex-1 px-2.5 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800"
        />
        <button
          type="submit"
          disabled={busy}
          className="px-3 py-1.5 rounded-lg bg-terracotta-500 text-white hover:bg-terracotta-600 disabled:opacity-50"
        >
          <Send className="w-3.5 h-3.5" />
        </button>
      </form>
    </div>
  );
}
