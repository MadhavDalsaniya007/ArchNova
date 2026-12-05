import React, { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  ArrowRight,
  Box,
  Check,
  ChevronDown,
  Compass,
  Cpu,
  FileDown,
  Layers,
  MessageSquare,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import Navbar, { ArchNovaLogo } from "../components/Navbar";
import { api } from "../lib/api";

const QUICK_SIZES = [
  { w: 30, d: 50, label: "30 × 50" },
  { w: 40, d: 60, label: "40 × 60" },
  { w: 50, d: 80, label: "50 × 80" },
  { w: 60, d: 100, label: "60 × 100" },
];

const CHIPS = [
  { label: "2 BHK", patch: { bedrooms: 2, bathrooms: 2, floors: 1 } },
  { label: "3 BHK", patch: { bedrooms: 3, bathrooms: 3, floors: 1 } },
  { label: "Two Storey", patch: { floors: 2, bedrooms: 3, bathrooms: 3 } },
  { label: "East Facing", patch: { facing: "E" } },
  { label: "North Facing", patch: { facing: "N" } },
];

const FEATURES = [
  { icon: Cpu, title: "Generative BSP + ML", desc: "Evaluates 200+ spatial candidates via Gradient Boosting & KMeans for diverse optimal layouts." },
  { icon: Layers, title: "Full 2D CAD Editor", desc: "Konva vector editor with wall poché, door swings, windows, stairs, furniture & snap grid." },
  { icon: Box, title: "Live 3D Walkthrough", desc: "Instant Three.js extrusion with real door/window cutouts, guided tour & WASD free roam." },
  { icon: Compass, title: "Vastu Shastra Engine", desc: "9-zone Purusha Mandala overlay checks room directions, entrance & yields actionable fixes." },
  { icon: ShieldCheck, title: "Building Code Audit", desc: "Checks setbacks, FAR, ground coverage, ventilation glazing, stair risers & egress rules." },
  { icon: FileDown, title: "A3 Sheet Set PDF", desc: "Export scaled architectural plan, joinery schedule (D1/W1) & Vastu sheet in one click." },
];

const FAQS = [
  ["Do I need an account to generate plans?", "No. Guests receive 20 free credits instantly in-browser. Register anytime to sync saved plans across devices."],
  ["Are 2D edits reflected in 3D and cost?", "Yes — 2D, 3D, Vastu, compliance validation, and trade-wise cost all read from one live Plan JSON."],
  ["What languages does the AI Copilot support?", "English, Hindi, and Hinglish commands like 'kitchen ko 2 ft bada karo' or 'swap living and dining'."],
  ["How accurate is the cost estimation?", "Our ML regressor combines built-up area, regional tier multipliers, floor count, openings, and wet-zone counts across 11 construction trades."],
];

const PLOT_SLUGS = ["20x40", "30x40", "30x50", "40x60", "50x80", "60x100"];

export default function Landing() {
  const navigate = useNavigate();
  const [unit, setUnit] = useState("ft");
  const [selectedSize, setSelectedSize] = useState({ w: 30, d: 50 });
  const [customMode, setCustomMode] = useState(false);
  const [chipState, setChipState] = useState({ bedrooms: 2, bathrooms: 2, floors: 1, facing: "E" });
  const [samples, setSamples] = useState([]);
  const [openFaq, setOpenFaq] = useState(0);

  useEffect(() => {
    api
      .listPlans()
      .then((list) => setSamples(list.slice(0, 3)))
      .catch(() => {});
  }, []);

  const launchStudio = (override = {}) => {
    const params = new URLSearchParams({
      w: String(override.w ?? selectedSize.w),
      d: String(override.d ?? selectedSize.d),
      unit,
      bedrooms: String(chipState.bedrooms),
      bathrooms: String(chipState.bathrooms),
      floors: String(chipState.floors),
      facing: chipState.facing,
      autogen: "1",
    });
    navigate(`/app?${params.toString()}`);
  };

  return (
    <div className="min-h-screen flex flex-col">
      <Navbar />

      {/* Hero */}
      <section className="relative overflow-hidden bg-gradient-to-br from-slate-900 via-slate-900 to-slate-800 text-white py-14 lg:py-20">
        <div className="max-w-7xl mx-auto px-4 grid lg:grid-cols-2 gap-10 items-center">
          <div>
            <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-terracotta-500/20 text-terracotta-400 text-xs font-semibold mb-4">
              <Sparkles className="w-3.5 h-3.5" /> Free AI Floor Plan Generator · No Login Needed
            </span>
            <h1 className="text-4xl lg:text-5xl font-extrabold tracking-tight leading-tight">
              Describe your plot. <br />
              <span className="text-terracotta-400">Get a plan in seconds.</span>
            </h1>
            <p className="mt-4 text-slate-300 text-base max-w-xl">
              ArchNova turns your plot dimensions, rooms, facing, and Vastu preferences into editable 2D CAD sheets, live 3D walkthroughs, compliance checks, and trade-wise budgets.
            </p>

            {/* Quick Picks */}
            <div className="mt-6 bg-slate-800/80 border border-slate-700 rounded-2xl p-4">
              <div className="flex items-center justify-between mb-3">
                <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                  Plot Size Quick Pick
                </span>
                <div className="flex items-center gap-1 bg-slate-900 p-0.5 rounded-lg text-xs">
                  {["ft", "m"].map((u) => (
                    <button
                      key={u}
                      onClick={() => setUnit(u)}
                      className={`px-2.5 py-0.5 rounded-md font-semibold ${
                        unit === u ? "bg-terracotta-500 text-white" : "text-slate-400"
                      }`}
                    >
                      {u}
                    </button>
                  ))}
                </div>
              </div>

              <div className="grid grid-cols-3 sm:grid-cols-5 gap-2">
                {QUICK_SIZES.map((s) => {
                  const dw = unit === "m" ? +(s.w / 3.28084).toFixed(1) : s.w;
                  const dd = unit === "m" ? +(s.d / 3.28084).toFixed(1) : s.d;
                  const active = !customMode && selectedSize.w === dw && selectedSize.d === dd;
                  return (
                    <button
                      key={s.label}
                      onClick={() => {
                        setCustomMode(false);
                        setSelectedSize({ w: dw, d: dd });
                      }}
                      className={`py-2 px-2 rounded-xl text-xs font-semibold border transition ${
                        active
                          ? "bg-terracotta-500 border-terracotta-400 text-white"
                          : "border-slate-700 bg-slate-900/60 hover:border-slate-500"
                      }`}
                    >
                      {dw}×{dd} {unit}
                    </button>
                  );
                })}
                <button
                  onClick={() => setCustomMode(true)}
                  className={`py-2 px-2 rounded-xl text-xs font-semibold border transition ${
                    customMode
                      ? "bg-terracotta-500 border-terracotta-400 text-white"
                      : "border-slate-700 bg-slate-900/60 hover:border-slate-500"
                  }`}
                >
                  Another size
                </button>
              </div>

              {customMode && (
                <div className="grid grid-cols-2 gap-2 mt-3">
                  <input
                    type="number"
                    value={selectedSize.w}
                    onChange={(e) => setSelectedSize((p) => ({ ...p, w: Number(e.target.value) }))}
                    className="px-3 py-1.5 rounded-lg bg-slate-900 border border-slate-700 text-sm"
                    placeholder={`Width (${unit})`}
                  />
                  <input
                    type="number"
                    value={selectedSize.d}
                    onChange={(e) => setSelectedSize((p) => ({ ...p, d: Number(e.target.value) }))}
                    className="px-3 py-1.5 rounded-lg bg-slate-900 border border-slate-700 text-sm"
                    placeholder={`Depth (${unit})`}
                  />
                </div>
              )}

              <div className="flex flex-wrap gap-1.5 mt-3">
                {CHIPS.map((c) => (
                  <button
                    key={c.label}
                    onClick={() => setChipState((p) => ({ ...p, ...c.patch }))}
                    className="px-2.5 py-1 rounded-full text-xs bg-slate-900/80 border border-slate-700 hover:border-terracotta-400 transition"
                  >
                    + {c.label}
                  </button>
                ))}
              </div>

              <button
                onClick={() => launchStudio()}
                className="mt-4 w-full py-3 rounded-xl bg-terracotta-500 hover:bg-terracotta-600 text-white font-bold text-sm flex items-center justify-center gap-2 shadow-lg shadow-terracotta-500/20"
              >
                Generate {chipState.bedrooms} BHK Plan ({selectedSize.w}×{selectedSize.d} {unit})
                <ArrowRight className="w-4 h-4" />
              </button>
            </div>
          </div>

          {/* Hero Preview Trio (2D + 3D + Vastu) */}
          <div className="grid grid-cols-2 gap-3">
            <div className="col-span-2 bg-slate-800/90 border border-slate-700 rounded-2xl p-3">
              <div className="flex justify-between text-xs text-slate-400 mb-2">
                <span>2D CAD Floor Plan Sheet (Live Render)</span>
                <span className="text-terracotta-400 font-semibold">Vastu + Dimensions</span>
              </div>
              {samples[0] ? (
                <img
                  src={api.previewUrl(samples[0].id)}
                  alt="2D Plan Preview"
                  className="w-full h-56 object-contain rounded-xl bg-white"
                />
              ) : (
                <div className="h-56 rounded-xl bg-slate-900 flex items-center justify-center text-slate-500 text-sm">
                  2D Floor Plan Preview
                </div>
              )}
            </div>
            <div className="bg-slate-800/90 border border-slate-700 rounded-2xl p-3">
              <div className="text-xs text-slate-400 mb-1 flex items-center gap-1">
                <Box className="w-3.5 h-3.5 text-terracotta-400" /> 3D Walkthrough
              </div>
              <div className="text-sm font-semibold">Real Cut-outs & WASD</div>
              <p className="text-xs text-slate-400 mt-1">Orbit, top-down, floor explode, day/night & guided street tour.</p>
            </div>
            <div className="bg-slate-800/90 border border-slate-700 rounded-2xl p-3">
              <div className="text-xs text-slate-400 mb-1 flex items-center gap-1">
                <Compass className="w-3.5 h-3.5 text-emerald-400" /> Vastu Chakra
              </div>
              <div className="text-sm font-semibold">9-Zone Direction Audit</div>
              <p className="text-xs text-slate-400 mt-1">Checks Kitchen SE, Master SW, Pooja NE & facing alignment.</p>
            </div>
          </div>
        </div>
      </section>

      {/* Features */}
      <section className="max-w-7xl mx-auto px-4 py-14">
        <h2 className="text-2xl font-bold text-center">Everything from Sketch to Permit Sheet</h2>
        <div className="grid md:grid-cols-3 gap-5 mt-8">
          {FEATURES.map((f) => (
            <div key={f.title} className="p-5 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm">
              <f.icon className="w-7 h-7 text-terracotta-500 mb-3" />
              <h3 className="font-bold text-base">{f.title}</h3>
              <p className="text-sm text-slate-500 dark:text-slate-400 mt-1.5">{f.desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* How It Works */}
      <section className="bg-slate-100 dark:bg-slate-900/60 py-14">
        <div className="max-w-6xl mx-auto px-4">
          <h2 className="text-2xl font-bold text-center">How ArchNova Works</h2>
          <div className="grid md:grid-cols-3 gap-6 mt-8">
            {[
              ["1. Describe", "Enter plot dimensions, facing, setbacks, bedrooms, parking & architectural style."],
              ["2. Refine", "Drag walls, add doors/windows in Konva 2D or ask the Hinglish/English Copilot."],
              ["3. Walk it in 3D", "Inspect daylight, floor explode, Vastu score, trade budget & export A3 PDF."],
            ].map(([t, d]) => (
              <div key={t} className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
                <div className="text-terracotta-500 font-extrabold text-lg">{t}</div>
                <p className="text-sm text-slate-600 dark:text-slate-400 mt-2">{d}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Sample Sheets Gallery */}
      <section className="max-w-7xl mx-auto px-4 py-14">
        <div className="flex items-center justify-between mb-6">
          <h2 className="text-2xl font-bold">Sample Architectural Sheets</h2>
          <Link to="/app" className="text-sm font-semibold text-terracotta-500 hover:underline">
            Open Studio →
          </Link>
        </div>
        <div className="grid md:grid-cols-3 gap-6">
          {samples.map((sp) => (
            <div key={sp.id} className="rounded-2xl overflow-hidden border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
              <img src={api.previewUrl(sp.id)} alt={sp.title} className="w-full h-48 object-contain bg-white border-b border-slate-100" />
              <div className="p-4">
                <h3 className="font-bold text-sm">{sp.title}</h3>
                <div className="text-xs text-slate-500 mt-1">
                  AI Score {sp.score}/100 · Vastu {sp.vastu_score}/100
                </div>
                <div className="mt-3 flex gap-2">
                  <Link
                    to={`/app?planId=${sp.id}`}
                    className="flex-1 py-1.5 rounded-lg bg-terracotta-500 text-white text-xs font-semibold text-center"
                  >
                    Edit in Studio
                  </Link>
                  <Link
                    to={`/share/${sp.share_id}`}
                    className="px-3 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 text-xs font-semibold"
                  >
                    View
                  </Link>
                </div>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Popular Plot Sizes */}
      <section className="bg-slate-100 dark:bg-slate-900/60 py-12">
        <div className="max-w-7xl mx-auto px-4">
          <h2 className="text-2xl font-bold mb-6">Popular Plot Sizes</h2>
          <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-6 gap-3">
            {PLOT_SLUGS.map((slug) => (
              <Link
                key={slug}
                to={`/plots/${slug}`}
                className="p-4 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-center hover:border-terracotta-500 transition"
              >
                <div className="font-bold text-base">{slug.replace("x", " × ")} ft</div>
                <div className="text-xs text-slate-500 mt-1">Prefilled plans →</div>
              </Link>
            ))}
          </div>
        </div>
      </section>

      {/* Pricing / Credits */}
      <section className="max-w-5xl mx-auto px-4 py-14">
        <h2 className="text-2xl font-bold text-center mb-8">Simple Credit System</h2>
        <div className="grid md:grid-cols-2 gap-6">
          <div className="p-6 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
            <div className="text-sm font-bold text-terracotta-500">Guest & Starter</div>
            <div className="text-3xl font-extrabold mt-1">20 Free Credits</div>
            <ul className="mt-4 space-y-2 text-sm text-slate-600 dark:text-slate-300">
              <li className="flex items-center gap-2"><Check className="w-4 h-4 text-emerald-500" /> Unlimited manual 2D & 3D edits</li>
              <li className="flex items-center gap-2"><Check className="w-4 h-4 text-emerald-500" /> Free initial plan generation & 3 alternatives</li>
              <li className="flex items-center gap-2"><Check className="w-4 h-4 text-emerald-500" /> 1 credit per Copilot smart edit</li>
            </ul>
          </div>
          <div className="p-6 rounded-2xl border-2 border-terracotta-500 bg-white dark:bg-slate-900">
            <div className="text-sm font-bold text-terracotta-500">Registered Architect</div>
            <div className="text-3xl font-extrabold mt-1">Cloud Sync + A3 PDF</div>
            <ul className="mt-4 space-y-2 text-sm text-slate-600 dark:text-slate-300">
              <li className="flex items-center gap-2"><Check className="w-4 h-4 text-emerald-500" /> Sync guest plans to your account</li>
              <li className="flex items-center gap-2"><Check className="w-4 h-4 text-emerald-500" /> Side-by-side plan comparison dashboard</li>
              <li className="flex items-center gap-2"><Check className="w-4 h-4 text-emerald-500" /> Full A3 architectural + joinery + Vastu PDF</li>
            </ul>
          </div>
        </div>
      </section>

      {/* FAQ */}
      <section className="max-w-3xl mx-auto px-4 pb-16 w-full">
        <h2 className="text-2xl font-bold text-center mb-6">Frequently Asked Questions</h2>
        <div className="space-y-2">
          {FAQS.map(([q, a], idx) => (
            <div key={q} className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
              <button
                onClick={() => setOpenFaq(openFaq === idx ? -1 : idx)}
                className="w-full px-4 py-3 text-left font-semibold text-sm flex items-center justify-between"
              >
                <span>{q}</span>
                <ChevronDown className={`w-4 h-4 transition ${openFaq === idx ? "rotate-180" : ""}`} />
              </button>
              {openFaq === idx && <div className="px-4 pb-3 text-sm text-slate-500 dark:text-slate-400">{a}</div>}
            </div>
          ))}
        </div>
      </section>

      <footer className="mt-auto border-t border-slate-200 dark:border-slate-800 py-6 bg-white dark:bg-slate-900">
        <div className="max-w-7xl mx-auto px-4 flex flex-wrap items-center justify-between gap-3 text-xs text-slate-500">
          <ArchNovaLogo />
          <div>© {new Date().getFullYear()} ArchNova — AI Smart House Structure Builder</div>
        </div>
      </footer>
    </div>
  );
}
