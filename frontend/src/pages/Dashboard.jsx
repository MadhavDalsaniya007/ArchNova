import React, { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  PolarAngleAxis,
  PolarGrid,
  Radar,
  RadarChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Copy, ExternalLink, GitCompare, Trash2 } from "lucide-react";
import Navbar from "../components/Navbar";
import { useApp } from "../context/AppContext";
import { api } from "../lib/api";
import { formatMoney } from "../lib/units";

const COLORS = ["#e8734a", "#0ea5e9", "#10b981", "#f59e0b", "#8b5cf6", "#ec4899", "#14b8a6", "#64748b"];

export default function Dashboard() {
  const navigate = useNavigate();
  const { notify } = useApp();
  const [stats, setStats] = useState(null);
  const [plans, setPlans] = useState([]);
  const [compareIds, setCompareIds] = useState([]);

  const loadAll = async () => {
    try {
      const [st, pl] = await Promise.all([api.dashboardStats(), api.listPlans()]);
      setStats(st);
      setPlans(pl);
    } catch (err) {
      notify(err.message, "error");
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const duplicatePlan = async (p) => {
    try {
      await api.savePlan(`${p.title} (Copy)`, p.requirements_json || {}, p.plan_json);
      notify("Plan duplicated", "success");
      loadAll();
    } catch (err) {
      notify(err.message, "error");
    }
  };

  const removePlan = async (id) => {
    try {
      await api.deletePlan(id);
      notify("Plan deleted", "info");
      setCompareIds((prev) => prev.filter((x) => x !== id));
      loadAll();
    } catch (err) {
      notify(err.message, "error");
    }
  };

  const toggleCompare = (id) => {
    setCompareIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : prev.length >= 2 ? [prev[1], id] : [...prev, id]
    );
  };

  const compared = compareIds.map((id) => plans.find((p) => p.id === id)).filter(Boolean);
  const kpis = stats?.kpis || {};

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-950">
      <Navbar />

      <div className="max-w-7xl mx-auto px-4 py-8 space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-2xl font-extrabold">ArchNova Analytics Dashboard</h1>
            <p className="text-sm text-slate-500">Spatial efficiency, compliance telemetry, Vastu & cost insights</p>
          </div>
          <Link to="/app" className="px-4 py-2 rounded-xl bg-terracotta-500 text-white text-sm font-semibold">
            + New Floor Plan
          </Link>
        </div>

        {/* KPI Cards */}
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          {[
            ["Total Plans", kpis.total_plans ?? 0, "Saved & sample projects"],
            ["Avg AI Score", `${kpis.avg_score ?? 0}/100`, `Vastu avg ${kpis.avg_vastu ?? 0}/100`],
            ["Avg Cost / sq ft", `₹${Math.round(kpis.avg_cost_sqft || 0).toLocaleString()}`, `Coverage ${kpis.avg_coverage_pct ?? 0}% · FAR ${kpis.avg_far ?? 0}`],
            ["Credits Left", kpis.credits ?? 20, "1 cr/edit · 10 cr/redraw"],
          ].map(([label, val, sub]) => (
            <div key={label} className="p-4 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
              <div className="text-xs text-slate-500">{label}</div>
              <div className="text-2xl font-extrabold mt-1">{val}</div>
              <div className="text-xs text-slate-400 mt-1">{sub}</div>
            </div>
          ))}
        </div>

        {/* Coverage & FAR Gauges */}
        <div className="grid md:grid-cols-2 gap-4">
          <div className="p-4 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
            <div className="flex justify-between text-xs font-semibold mb-2">
              <span>Ground Coverage Gauge (Limit 65%)</span>
              <span>{kpis.avg_coverage_pct ?? 0}%</span>
            </div>
            <div className="h-3 rounded-full bg-slate-100 dark:bg-slate-800 overflow-hidden">
              <div className="h-full bg-terracotta-500 rounded-full" style={{ width: `${Math.min(100, kpis.avg_coverage_pct || 0)}%` }} />
            </div>
          </div>
          <div className="p-4 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
            <div className="flex justify-between text-xs font-semibold mb-2">
              <span>Floor Area Ratio (FAR Limit 1.85)</span>
              <span>{kpis.avg_far ?? 0}</span>
            </div>
            <div className="h-3 rounded-full bg-slate-100 dark:bg-slate-800 overflow-hidden">
              <div className="h-full bg-sky-500 rounded-full" style={{ width: `${Math.min(100, ((kpis.avg_far || 0) / 1.85) * 100)}%` }} />
            </div>
          </div>
        </div>

        {/* Charts Grid */}
        {stats && (
          <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-4">
            <div className="p-4 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
              <h3 className="text-sm font-bold mb-2">Area by Room Type (sq ft)</h3>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie data={stats.area_by_room} dataKey="value" nameKey="name" innerRadius={42} outerRadius={78}>
                      {(stats.area_by_room || []).map((_, i) => (
                        <Cell key={i} fill={COLORS[i % COLORS.length]} />
                      ))}
                    </Pie>
                    <Tooltip />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="p-4 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
              <h3 className="text-sm font-bold mb-2">Latest Trade Cost Breakdown (₹)</h3>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={(stats.cost_breakdown || []).slice(0, 6)}>
                    <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                    <XAxis dataKey="key" tick={{ fontSize: 10 }} />
                    <YAxis tick={{ fontSize: 10 }} />
                    <Tooltip />
                    <Bar dataKey="amount" fill="#e8734a" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="p-4 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
              <h3 className="text-sm font-bold mb-2">Compliance Radar</h3>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <RadarChart data={stats.compliance_radar}>
                    <PolarGrid />
                    <PolarAngleAxis dataKey="metric" tick={{ fontSize: 10 }} />
                    <Radar dataKey="score" stroke="#e8734a" fill="#e8734a" fillOpacity={0.45} />
                    <Tooltip />
                  </RadarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="p-4 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
              <h3 className="text-sm font-bold mb-2">Floor-Wise Area (sq ft)</h3>
              <div className="h-52">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={stats.floor_wise_area}>
                    <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                    <XAxis dataKey="floor" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="area" fill="#0ea5e9" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="p-4 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 md:col-span-2">
              <h3 className="text-sm font-bold mb-2">Design Activity</h3>
              <div className="h-52">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={stats.activity_series}>
                    <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                    <XAxis dataKey="day" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Line type="monotone" dataKey="actions" stroke="#10b981" strokeWidth={2.5} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        )}

        {/* Comparison View */}
        {compared.length === 2 && (
          <div className="p-5 rounded-2xl bg-white dark:bg-slate-900 border-2 border-terracotta-500">
            <div className="flex items-center justify-between mb-3">
              <h3 className="font-bold flex items-center gap-2">
                <GitCompare className="w-4 h-4 text-terracotta-500" /> Side-by-Side Comparison
              </h3>
              <button onClick={() => setCompareIds([])} className="text-xs text-slate-500 hover:underline">
                Clear
              </button>
            </div>
            <div className="grid md:grid-cols-2 gap-4 text-sm">
              {compared.map((p, idx) => {
                const other = compared[1 - idx];
                const diffScore = +(p.score - other.score).toFixed(1);
                return (
                  <div key={p.id} className="p-4 rounded-xl bg-slate-50 dark:bg-slate-800/70 space-y-1">
                    <div className="font-bold">{p.title}</div>
                    <div>Plot: {p.plan_json?.plot?.w} × {p.plan_json?.plot?.d} ft · Facing {p.plan_json?.plot?.facing}</div>
                    <div>
                      AI Score: <strong>{p.score}</strong>{" "}
                      <span className={diffScore >= 0 ? "text-emerald-500" : "text-rose-500"}>
                        ({diffScore >= 0 ? `+${diffScore}` : diffScore})
                      </span>
                    </div>
                    <div>Vastu: <strong>{p.vastu_score}/100</strong></div>
                    <div>Est. Cost: <strong>{formatMoney(p.cost)}</strong></div>
                  </div>
                );
              })}
            </div>
          </div>
        )}

        {/* Saved Plans Table */}
        <div className="rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 overflow-hidden">
          <div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
            <h3 className="font-bold text-sm">Saved & Sample Plans (Select 2 to Compare)</h3>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead className="bg-slate-50 dark:bg-slate-800 text-slate-500">
                <tr>
                  <th className="px-3 py-2 text-left">Cmp</th>
                  <th className="px-3 py-2 text-left">Title</th>
                  <th className="px-3 py-2 text-left">Plot</th>
                  <th className="px-3 py-2 text-right">Score</th>
                  <th className="px-3 py-2 text-right">Vastu</th>
                  <th className="px-3 py-2 text-right">Est. Cost</th>
                  <th className="px-3 py-2 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {plans.map((p) => (
                  <tr key={p.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                    <td className="px-3 py-2">
                      <input
                        type="checkbox"
                        checked={compareIds.includes(p.id)}
                        onChange={() => toggleCompare(p.id)}
                      />
                    </td>
                    <td className="px-3 py-2 font-semibold">{p.title}</td>
                    <td className="px-3 py-2 text-slate-500">
                      {p.plan_json?.plot?.w}×{p.plan_json?.plot?.d} ft ({p.plan_json?.plot?.facing})
                    </td>
                    <td className="px-3 py-2 text-right font-semibold">{p.score}</td>
                    <td className="px-3 py-2 text-right text-emerald-600 font-semibold">{p.vastu_score}</td>
                    <td className="px-3 py-2 text-right">{formatMoney(p.cost)}</td>
                    <td className="px-3 py-2 text-right">
                      <div className="inline-flex items-center gap-1.5">
                        <button
                          onClick={() => navigate(`/app?planId=${p.id}`)}
                          title="Open in Studio"
                          className="p-1 rounded hover:bg-slate-200 dark:hover:bg-slate-700"
                        >
                          <ExternalLink className="w-3.5 h-3.5 text-terracotta-500" />
                        </button>
                        <button
                          onClick={() => duplicatePlan(p)}
                          title="Duplicate"
                          className="p-1 rounded hover:bg-slate-200 dark:hover:bg-slate-700"
                        >
                          <Copy className="w-3.5 h-3.5" />
                        </button>
                        <button
                          onClick={() => removePlan(p.id)}
                          title="Delete"
                          className="p-1 rounded hover:bg-rose-100 dark:hover:bg-rose-900/40"
                        >
                          <Trash2 className="w-3.5 h-3.5 text-rose-500" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
}
