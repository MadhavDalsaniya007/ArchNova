import React from "react";
import { AlertTriangle, CheckCircle2, XCircle } from "lucide-react";
import { formatArea, formatDim } from "../lib/units";

export default function CompliancePanel({ plan, compliance }) {
  const unit = plan?.plot?.unit || "ft";
  const checks = compliance?.checks || [];
  const metrics = compliance?.metrics || {};
  const rooms = (plan?.floors || []).flatMap((f) =>
    (f.rooms || []).map((r) => ({ ...r, floor: f.level }))
  );

  return (
    <div className="flex flex-col gap-4 text-xs">
      <div className="flex items-center justify-between p-2.5 rounded-xl bg-slate-100 dark:bg-slate-800/80">
        <div>
          <div className="text-slate-500">Compliance Score</div>
          <div className="text-lg font-bold">{compliance?.score ?? 0}/100</div>
        </div>
        <div className="text-right text-[11px] text-slate-500">
          <div>Coverage: <strong className="text-slate-800 dark:text-slate-200">{metrics.ground_coverage_pct ?? 0}%</strong></div>
          <div>FAR: <strong className="text-slate-800 dark:text-slate-200">{metrics.far ?? 0}</strong></div>
        </div>
      </div>

      <div className="flex flex-col gap-1.5 max-h-60 overflow-y-auto scrollbar-thin pr-1">
        {checks.map((c) => (
          <div
            key={c.code}
            className="p-2 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/60"
          >
            <div className="flex items-start gap-1.5">
              {c.status === "pass" && <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500 shrink-0 mt-0.5" />}
              {c.status === "warn" && <AlertTriangle className="w-3.5 h-3.5 text-amber-500 shrink-0 mt-0.5" />}
              {c.status === "fail" && <XCircle className="w-3.5 h-3.5 text-rose-500 shrink-0 mt-0.5" />}
              <div className="min-w-0">
                <div className="font-semibold text-slate-800 dark:text-slate-200">{c.title}</div>
                <div className="text-slate-500">{c.detail}</div>
                {c.fix && <div className="text-terracotta-500 mt-0.5">Fix: {c.fix}</div>}
              </div>
            </div>
          </div>
        ))}
      </div>

      <div>
        <div className="flex items-center justify-between font-semibold mb-1.5 text-slate-700 dark:text-slate-300">
          <span>Areas Summary</span>
          <span>{formatArea(metrics.total_built_up || 0, unit)}</span>
        </div>
        <div className="max-h-44 overflow-y-auto scrollbar-thin border border-slate-200 dark:border-slate-800 rounded-lg">
          <table className="w-full text-[11px]">
            <thead className="bg-slate-50 dark:bg-slate-800 text-slate-500 sticky top-0">
              <tr>
                <th className="text-left px-2 py-1">Room</th>
                <th className="text-right px-2 py-1">Size</th>
                <th className="text-right px-2 py-1">Area</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {rooms.map((r, i) => (
                <tr key={`${r.floor}-${r.id}-${i}`}>
                  <td className="px-2 py-1 truncate max-w-[110px]">
                    <span className="text-slate-400 mr-1">F{r.floor}</span>
                    {r.name}
                  </td>
                  <td className="px-2 py-1 text-right text-slate-500">
                    {formatDim(r.w, unit)}×{formatDim(r.h, unit)}
                  </td>
                  <td className="px-2 py-1 text-right font-medium">{formatArea(r.area, unit)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
