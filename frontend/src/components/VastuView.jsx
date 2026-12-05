import React from "react";
import { Compass } from "lucide-react";
import { ROOM_COLORS } from "../lib/planUtils";

export default function VastuView({ plan, vastu }) {
  if (!plan?.plot) return null;
  const pw = plan.plot.w || 30;
  const pd = plan.plot.d || 50;
  const fl = plan.floors?.[0] || { rooms: [] };
  const zones = [
    ["NW", "N", "NE"],
    ["W", "C", "E"],
    ["SW", "S", "SE"],
  ];

  const statusColor = {
    ideal: "bg-emerald-100 text-emerald-700 dark:bg-emerald-900/40 dark:text-emerald-300",
    acceptable: "bg-amber-100 text-amber-700 dark:bg-amber-900/40 dark:text-amber-300",
    violation: "bg-rose-100 text-rose-700 dark:bg-rose-900/40 dark:text-rose-300",
  };

  return (
    <div className="h-full overflow-y-auto p-4 grid lg:grid-cols-2 gap-4">
      <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-4 flex flex-col items-center">
        <div className="w-full flex items-center justify-between mb-3">
          <div className="flex items-center gap-2 font-bold">
            <Compass className="w-5 h-5 text-terracotta-500" />
            Vastu Purusha Mandala Overlay
          </div>
          <span className="px-2.5 py-1 rounded-full text-xs font-bold bg-terracotta-500/15 text-terracotta-500">
            Score: {vastu?.score ?? 0}/100
          </span>
        </div>

        <svg viewBox={`-3 -3 ${pw + 6} ${pd + 6}`} className="w-full max-h-[430px] border rounded-xl bg-slate-50">
          <rect x={0} y={0} width={pw} height={pd} fill="#ffffff" stroke="#334155" strokeWidth="0.4" />
          {(fl.rooms || []).map((r) => (
            <rect
              key={r.id}
              x={r.x}
              y={r.y}
              width={r.w}
              height={r.h}
              fill={ROOM_COLORS[r.type] || "#e2e8f0"}
              stroke="#475569"
              strokeWidth="0.25"
              opacity={0.85}
            />
          ))}

          {/* 3x3 Vastu Chakra grid */}
          {[1, 2].map((i) => (
            <React.Fragment key={i}>
              <line x1={(pw * i) / 3} y1={0} x2={(pw * i) / 3} y2={pd} stroke="#e8734a" strokeWidth="0.3" strokeDasharray="0.8 0.6" />
              <line x1={0} y1={(pd * i) / 3} x2={pw} y2={(pd * i) / 3} stroke="#e8734a" strokeWidth="0.3" strokeDasharray="0.8 0.6" />
            </React.Fragment>
          ))}
          <circle cx={pw / 2} cy={pd / 2} r={Math.min(pw, pd) * 0.42} fill="none" stroke="#e8734a" strokeWidth="0.25" opacity={0.5} />

          {zones.map((row, ri) =>
            row.map((z, ci) => (
              <text
                key={z}
                x={(pw * (ci + 0.5)) / 3}
                y={(pd * (ri + 0.16)) / 3}
                fontSize={Math.max(1.4, pw / 18)}
                fill="#e8734a"
                fontWeight="700"
                textAnchor="middle"
              >
                {z}
              </text>
            ))
          )}

          {(vastu?.rooms || [])
            .filter((r) => r.floor === 0)
            .map((r) => (
              <g key={r.room_id}>
                <circle
                  cx={r.cx}
                  cy={r.cy}
                  r={1.1}
                  fill={r.status === "ideal" ? "#10b981" : r.status === "violation" ? "#f43f5e" : "#f59e0b"}
                />
                <text x={r.cx} y={r.cy + 2.2} fontSize="1.4" textAnchor="middle" fill="#0f172a" fontWeight="600">
                  {r.name.slice(0, 12)} ({r.zone})
                </text>
              </g>
            ))}
        </svg>
      </div>

      <div className="flex flex-col gap-3">
        <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-4">
          <h3 className="font-bold text-sm mb-2">Directional Recommendations</h3>
          <ul className="space-y-1.5 text-xs text-slate-600 dark:text-slate-300">
            {(vastu?.suggestions || []).map((s, i) => (
              <li key={i} className="flex items-start gap-2">
                <span className="w-1.5 h-1.5 rounded-full bg-terracotta-500 mt-1.5 shrink-0" />
                <span>{s}</span>
              </li>
            ))}
          </ul>
        </div>

        <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-4 flex-1">
          <h3 className="font-bold text-sm mb-2">Room Zone Matrix</h3>
          <div className="space-y-1.5 max-h-72 overflow-y-auto scrollbar-thin text-xs">
            {(vastu?.rooms || []).map((r, i) => (
              <div key={i} className="flex items-center justify-between py-1.5 border-b border-slate-100 dark:border-slate-800">
                <div>
                  <span className="font-medium">F{r.floor} {r.name}</span>
                  <span className="text-slate-400 ml-2">Ideal: {r.ideal_zones.join(", ")}</span>
                </div>
                <span className={`px-2 py-0.5 rounded-full text-[11px] font-semibold ${statusColor[r.status] || ""}`}>
                  {r.zone} · {r.status}
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
