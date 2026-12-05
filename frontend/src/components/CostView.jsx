import React, { useEffect, useState } from "react";
import { IndianRupee } from "lucide-react";
import { api } from "../lib/api";
import { formatMoney } from "../lib/units";

export default function CostView({ plan, initialCost }) {
  const [region, setRegion] = useState("metro");
  const [currency, setCurrency] = useState("INR");
  const [costData, setCostData] = useState(initialCost);

  useEffect(() => {
    setCostData(initialCost);
  }, [initialCost]);

  useEffect(() => {
    if (!plan) return;
    let active = true;
    api
      .cost(plan, region, currency)
      .then((res) => active && setCostData(res))
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [plan, region, currency]);

  if (!costData) return null;

  return (
    <div className="h-full overflow-y-auto p-4 flex flex-col gap-4">
      <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="text-xs text-slate-500 flex items-center gap-1">
            <IndianRupee className="w-3.5 h-3.5 text-terracotta-500" />
            Estimated Construction Cost
          </div>
          <div className="text-2xl font-extrabold text-slate-900 dark:text-white">
            {formatMoney(costData.total_cost, costData.symbol)}
          </div>
          <div className="text-xs text-slate-500">
            {costData.built_up_sqft} sq ft @ {costData.symbol}{Math.round(costData.rate_per_sqft).toLocaleString()}/sq ft
          </div>
        </div>

        <div className="flex flex-wrap gap-2 text-xs">
          <select
            value={region}
            onChange={(e) => setRegion(e.target.value)}
            className="px-3 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800"
          >
            <option value="metro">Metro City (Tier 1)</option>
            <option value="tier2">Tier 2 City</option>
            <option value="town">Town / Suburban</option>
            <option value="rural">Semi-Urban / Rural</option>
          </select>

          <select
            value={currency}
            onChange={(e) => setCurrency(e.target.value)}
            className="px-3 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800"
          >
            <option value="INR">INR (₹)</option>
            <option value="USD">USD ($)</option>
            <option value="EUR">EUR (€)</option>
          </select>
        </div>
      </div>

      <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-4">
        <h3 className="font-bold text-sm mb-3">Trade-Wise Cost Breakdown</h3>
        <div className="space-y-2.5">
          {(costData.breakdown || []).map((b) => (
            <div key={b.key} className="text-xs">
              <div className="flex justify-between mb-1">
                <span className="font-medium">{b.trade}</span>
                <span className="font-semibold">
                  {formatMoney(b.amount, costData.symbol)} ({b.share_pct}%)
                </span>
              </div>
              <div className="h-2 rounded-full bg-slate-100 dark:bg-slate-800 overflow-hidden">
                <div
                  className="h-full rounded-full bg-terracotta-500"
                  style={{ width: `${Math.min(100, b.share_pct * 3.5)}%` }}
                />
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
