import React from "react";
import { Sparkles, Layers } from "lucide-react";

const STYLES = ["Modern", "Traditional", "Minimalist", "Colonial"];
const FACINGS = ["N", "E", "S", "W"];

export default function RequirementsForm({ req, setReq, onGenerate, loading }) {
  const upd = (k, v) => setReq((prev) => ({ ...prev, [k]: v }));
  const updSb = (k, v) =>
    setReq((prev) => ({
      ...prev,
      setbacks: { ...(prev.setbacks || { f: 5, r: 4, l: 3, rt: 3 }), [k]: Number(v) },
    }));

  const sb = req.setbacks || {
    f: +(Math.max(4, Math.min(10, req.plot_depth * 0.1))).toFixed(1),
    r: +(Math.max(3, Math.min(8, req.plot_depth * 0.08))).toFixed(1),
    l: +(Math.max(2.5, Math.min(6, req.plot_width * 0.08))).toFixed(1),
    rt: +(Math.max(2.5, Math.min(6, req.plot_width * 0.08))).toFixed(1),
  };

  return (
    <div className="flex flex-col gap-3 text-xs">
      <div className="grid grid-cols-3 gap-2">
        <div>
          <label className="block text-slate-500 mb-1">Width</label>
          <input
            type="number"
            min={15}
            max={250}
            value={req.plot_width}
            onChange={(e) => upd("plot_width", Number(e.target.value))}
            className="w-full px-2 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800"
          />
        </div>
        <div>
          <label className="block text-slate-500 mb-1">Depth</label>
          <input
            type="number"
            min={20}
            max={250}
            value={req.plot_depth}
            onChange={(e) => upd("plot_depth", Number(e.target.value))}
            className="w-full px-2 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800"
          />
        </div>
        <div>
          <label className="block text-slate-500 mb-1">Unit</label>
          <select
            value={req.unit}
            onChange={(e) => upd("unit", e.target.value)}
            className="w-full px-2 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800"
          >
            <option value="ft">ft</option>
            <option value="m">m</option>
          </select>
        </div>
      </div>

      <div>
        <label className="block text-slate-500 mb-1">Road Side / Facing</label>
        <div className="grid grid-cols-4 gap-1.5">
          {FACINGS.map((f) => (
            <button
              key={f}
              type="button"
              onClick={() => upd("facing", f)}
              className={`py-1.5 rounded-lg font-semibold border transition ${
                req.facing === f
                  ? "bg-terracotta-500 text-white border-terracotta-500"
                  : "border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
              }`}
            >
              {f}
            </button>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-3 gap-2">
        <div>
          <label className="block text-slate-500 mb-1">Floors</label>
          <select
            value={req.floors}
            onChange={(e) => upd("floors", Number(e.target.value))}
            className="w-full px-2 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800"
          >
            {[1, 2, 3].map((n) => (
              <option key={n} value={n}>{n} {n === 1 ? "Floor" : "Floors"}</option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-slate-500 mb-1">Bedrooms</label>
          <select
            value={req.bedrooms}
            onChange={(e) => upd("bedrooms", Number(e.target.value))}
            className="w-full px-2 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800"
          >
            {[1, 2, 3, 4, 5, 6].map((n) => (
              <option key={n} value={n}>{n} BHK</option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-slate-500 mb-1">Baths</label>
          <select
            value={req.bathrooms}
            onChange={(e) => upd("bathrooms", Number(e.target.value))}
            className="w-full px-2 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800"
          >
            {[1, 2, 3, 4, 5, 6].map((n) => (
              <option key={n} value={n}>{n}</option>
            ))}
          </select>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-2">
        <div>
          <label className="block text-slate-500 mb-1">Kitchen</label>
          <select
            value={req.kitchen_type}
            onChange={(e) => upd("kitchen_type", e.target.value)}
            className="w-full px-2 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800"
          >
            <option value="closed">Closed</option>
            <option value="open">Open</option>
            <option value="island">Island</option>
          </select>
        </div>
        <div>
          <label className="block text-slate-500 mb-1">Living / Dining</label>
          <select
            value={req.living_dining}
            onChange={(e) => upd("living_dining", e.target.value)}
            className="w-full px-2 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800"
          >
            <option value="combined">Combined</option>
            <option value="separate">Separate</option>
          </select>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-2">
        <div>
          <label className="block text-slate-500 mb-1">Parking (cars)</label>
          <select
            value={req.parking}
            onChange={(e) => upd("parking", Number(e.target.value))}
            className="w-full px-2 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800"
          >
            {[0, 1, 2, 3].map((n) => (
              <option key={n} value={n}>{n === 0 ? "None" : `${n} Car${n > 1 ? "s" : ""}`}</option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-slate-500 mb-1">Arch. Style</label>
          <select
            value={req.style}
            onChange={(e) => upd("style", e.target.value)}
            className="w-full px-2 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800"
          >
            {STYLES.map((s) => (
              <option key={s} value={s}>{s}</option>
            ))}
          </select>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-y-1.5 gap-x-2 py-1">
        {[
          ["pooja", "Pooja Room"],
          ["study", "Study / Office"],
          ["balcony", "Balcony"],
          ["garden", "Garden Yard"],
          ["vastu", "Vastu Bias"],
        ].map(([k, label]) => (
          <label key={k} className="inline-flex items-center gap-1.5 cursor-pointer select-none">
            <input
              type="checkbox"
              checked={Boolean(req[k])}
              onChange={(e) => upd(k, e.target.checked)}
              className="rounded text-terracotta-500 focus:ring-terracotta-500"
            />
            <span>{label}</span>
          </label>
        ))}
      </div>

      <div>
        <div className="flex justify-between items-center mb-1">
          <span className="text-slate-500">Setbacks (F / R / L / Rt ft)</span>
        </div>
        <div className="grid grid-cols-4 gap-1.5">
          {["f", "r", "l", "rt"].map((k) => (
            <input
              key={k}
              type="number"
              step="0.5"
              min={0}
              max={20}
              value={sb[k]}
              onChange={(e) => updSb(k, e.target.value)}
              className="w-full px-1.5 py-1 rounded border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-center"
              title={`Setback ${k}`}
            />
          ))}
        </div>
      </div>

      <div>
        <label className="block text-slate-500 mb-1">Target Budget (optional ₹)</label>
        <input
          type="number"
          placeholder="e.g. 3500000"
          value={req.budget || ""}
          onChange={(e) => upd("budget", e.target.value ? Number(e.target.value) : null)}
          className="w-full px-2 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800"
        />
      </div>

      <div className="flex flex-col gap-2 pt-1">
        <button
          type="button"
          disabled={loading}
          onClick={() => onGenerate(1)}
          className="w-full py-2.5 rounded-xl bg-terracotta-500 hover:bg-terracotta-600 text-white font-semibold flex items-center justify-center gap-2 shadow-sm disabled:opacity-60"
        >
          <Sparkles className="w-4 h-4" />
          {loading ? "Generating..." : "Generate Plan"}
        </button>
        <button
          type="button"
          disabled={loading}
          onClick={() => onGenerate(3)}
          className="w-full py-2 rounded-xl border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 font-medium flex items-center justify-center gap-1.5 disabled:opacity-60"
        >
          <Layers className="w-3.5 h-3.5 text-terracotta-500" />
          Generate 3 Alternatives
        </button>
      </div>
    </div>
  );
}
