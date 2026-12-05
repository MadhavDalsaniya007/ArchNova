import React from "react";
import { ROOM_COLORS } from "../lib/planUtils";

export default function PlanPreviewSVG({ plan, className = "w-full h-48" }) {
  if (!plan?.plot || !plan?.floors?.length) return null;
  const pw = plan.plot.w || 30;
  const pd = plan.plot.d || 50;
  const fl = plan.floors[0];

  return (
    <svg viewBox={`-2 -2 ${pw + 4} ${pd + 4}`} className={className}>
      <rect x={0} y={0} width={pw} height={pd} fill="#f8fafc" stroke="#94a3b8" strokeWidth="0.4" />
      {(fl.rooms || []).map((r) => (
        <g key={r.id}>
          <rect
            x={r.x}
            y={r.y}
            width={r.w}
            height={r.h}
            fill={ROOM_COLORS[r.type] || "#e2e8f0"}
            stroke="#334155"
            strokeWidth="0.25"
          />
          <text
            x={r.x + r.w / 2}
            y={r.y + r.h / 2}
            fontSize={Math.max(1.2, Math.min(2.2, r.w / 7))}
            textAnchor="middle"
            dominantBaseline="middle"
            fill="#0f172a"
            fontWeight="600"
          >
            {r.name.slice(0, 12)}
          </text>
        </g>
      ))}
      {(fl.walls || []).map((w, i) => (
        <line
          key={i}
          x1={w.x1}
          y1={w.y1}
          x2={w.x2}
          y2={w.y2}
          stroke="#0f172a"
          strokeWidth={w.external ? 0.55 : 0.3}
        />
      ))}
    </svg>
  );
}
