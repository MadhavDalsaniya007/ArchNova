import React from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowRight, Compass } from "lucide-react";
import Navbar from "../components/Navbar";

const PLOT_CATALOG = [
  { slug: "20x40", w: 20, d: 40, beds: 2, floors: 1, desc: "Compact 800 sq ft urban row-house layout with smart ventilation." },
  { slug: "30x40", w: 30, d: 40, beds: 2, floors: 1, desc: "1,200 sq ft classic family layout with courtyard setbacks & car bay." },
  { slug: "30x50", w: 30, d: 50, beds: 3, floors: 2, desc: "1,500 sq ft popular residential plot ideal for 2–3 BHK duplexes." },
  { slug: "40x60", w: 40, d: 60, beds: 3, floors: 2, desc: "2,400 sq ft spacious villa plot supporting island kitchen, study & lawn." },
  { slug: "50x80", w: 50, d: 80, beds: 4, floors: 2, desc: "4,000 sq ft estate layout with 2-car garage, grand foyer & terrace." },
  { slug: "60x100", w: 60, d: 100, beds: 5, floors: 3, desc: "6,000 sq ft luxury multi-generational residence with full Vastu compliance." },
];

export default function Plots() {
  const { size } = useParams();
  const active = size ? PLOT_CATALOG.find((p) => p.slug === size) : null;

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-950">
      <Navbar />
      <div className="max-w-6xl mx-auto px-4 py-10">
        {active ? (
          <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-8 mb-8">
            <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-terracotta-500">
              <Compass className="w-4 h-4" /> Plot Architecture Guide
            </span>
            <h1 className="text-3xl font-extrabold mt-2">
              {active.w} × {active.d} ft House Plans ({active.w * active.d} sq ft)
            </h1>
            <p className="text-slate-600 dark:text-slate-400 mt-2 max-w-2xl">{active.desc}</p>
            <div className="mt-6 flex flex-wrap gap-3">
              {["E", "N", "W", "S"].map((f) => (
                <Link
                  key={f}
                  to={`/app?w=${active.w}&d=${active.d}&bedrooms=${active.beds}&floors=${active.floors}&facing=${f}&autogen=1`}
                  className="px-4 py-2.5 rounded-xl bg-terracotta-500 hover:bg-terracotta-600 text-white text-sm font-semibold inline-flex items-center gap-2"
                >
                  Open {active.w}×{active.d} ({f}-Facing) <ArrowRight className="w-4 h-4" />
                </Link>
              ))}
            </div>
          </div>
        ) : (
          <div className="mb-8">
            <h1 className="text-3xl font-extrabold">House Plans by Plot Size</h1>
            <p className="text-slate-500 mt-1">Select a standard plot dimension to open the ArchNova studio prefilled.</p>
          </div>
        )}

        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-5">
          {PLOT_CATALOG.map((p) => (
            <div key={p.slug} className="p-5 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 flex flex-col">
              <div className="text-xl font-extrabold">{p.w} × {p.d} ft</div>
              <div className="text-xs text-terracotta-500 font-semibold mt-0.5">{p.w * p.d} sq ft · {p.beds} BHK · {p.floors} Floor(s)</div>
              <p className="text-sm text-slate-500 mt-2 flex-1">{p.desc}</p>
              <div className="mt-4 flex gap-2">
                <Link
                  to={`/app?w=${p.w}&d=${p.d}&bedrooms=${p.beds}&floors=${p.floors}&autogen=1`}
                  className="flex-1 py-2 rounded-xl bg-slate-900 text-white dark:bg-white dark:text-slate-900 text-xs font-semibold text-center"
                >
                  Launch in Studio
                </Link>
                <Link
                  to={`/plots/${p.slug}`}
                  className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 text-xs font-semibold"
                >
                  Details
                </Link>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
