import React, { useCallback, useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import {
  Coins,
  Download,
  LayoutDashboard,
  Moon,
  Redo2,
  Save,
  Share2,
  Sliders,
  Sun,
  Undo2,
  ChevronLeft,
  ChevronRight,
  CheckSquare,
} from "lucide-react";
import { ArchNovaLogo } from "../components/Navbar";
import RequirementsForm from "../components/RequirementsForm";
import Editor2D from "../components/Editor2D";
import Viewer3D from "../components/Viewer3D";
import VastuView from "../components/VastuView";
import CostView from "../components/CostView";
import CompliancePanel from "../components/CompliancePanel";
import CopilotChat from "../components/CopilotChat";
import { useApp } from "../context/AppContext";
import { api } from "../lib/api";
import { exportPlanJsPDF } from "../lib/pdfExport";

const DEFAULT_REQ = {
  plot_width: 30,
  plot_depth: 50,
  unit: "ft",
  facing: "E",
  floors: 1,
  bedrooms: 2,
  bathrooms: 2,
  kitchen_type: "closed",
  living_dining: "combined",
  pooja: true,
  study: false,
  balcony: true,
  parking: 1,
  garden: true,
  style: "Modern",
  vastu: true,
  budget: null,
};

export default function Planner() {
  const [searchParams] = useSearchParams();
  const { dark, setDark, credits, refreshCredits, notify } = useApp();

  const [req, setReq] = useState(() => ({
    ...DEFAULT_REQ,
    plot_width: Number(searchParams.get("w")) || 30,
    plot_depth: Number(searchParams.get("d")) || 50,
    unit: searchParams.get("unit") || "ft",
    bedrooms: Number(searchParams.get("bedrooms")) || 2,
    bathrooms: Number(searchParams.get("bathrooms")) || 2,
    floors: Number(searchParams.get("floors")) || 1,
    facing: searchParams.get("facing") || "E",
  }));

  const [title, setTitle] = useState("My ArchNova Residence");
  const [savedId, setSavedId] = useState(null);
  const [alternatives, setAlternatives] = useState([]);
  const [altIdx, setAltIdx] = useState(0);

  const [plan, setPlan] = useState(null);
  const [compliance, setCompliance] = useState(null);
  const [vastu, setVastu] = useState(null);
  const [cost, setCost] = useState(null);

  const [history, setHistory] = useState([]);
  const [future, setFuture] = useState([]);

  const [centerTab, setCenterTab] = useState("2D");
  const [floorIdx, setFloorIdx] = useState(0);
  const [loading, setLoading] = useState(false);
  const [mobilePane, setMobilePane] = useState("center"); // left | center | right
  const [exportOpen, setExportOpen] = useState(false);

  const stageRef = useRef(null);
  const debounceRef = useRef(null);

  const applyBundle = useCallback((bundle, resetHistory = true) => {
    setPlan(bundle.plan);
    setCompliance(bundle.compliance);
    setVastu(bundle.vastu);
    setCost(bundle.cost);
    setFloorIdx(0);
    if (resetHistory) {
      setHistory([]);
      setFuture([]);
    }
  }, []);

  const runGenerate = useCallback(
    async (n = 1, confirmRedraw = false) => {
      setLoading(true);
      try {
        const res = await api.generate(req, n, confirmRedraw);
        const list = res.alternatives || [res];
        setAlternatives(list);
        setAltIdx(0);
        applyBundle(list[0], true);
        if (confirmRedraw) refreshCredits();
        notify(n > 1 ? `Generated ${list.length} diverse layouts` : "Plan generated", "success");
      } catch (err) {
        notify(err.message, "error");
      } finally {
        setLoading(false);
      }
    },
    [req, applyBundle, notify, refreshCredits]
  );

  // Initial load: load planId if present, else auto-generate
  useEffect(() => {
    const pid = searchParams.get("planId");
    if (pid) {
      setLoading(true);
      api
        .getPlan(pid)
        .then(async (p) => {
          setTitle(p.title);
          setSavedId(p.id);
          if (p.requirements_json) setReq((prev) => ({ ...prev, ...p.requirements_json }));
          const bundle = await api.validate(p.plan_json);
          applyBundle(bundle, true);
        })
        .catch((e) => notify(e.message, "error"))
        .finally(() => setLoading(false));
    } else {
      runGenerate(1);
    }
  }, []);

  // Debounced validation on 2D edits (300ms)
  const handlePlanEdit = useCallback(
    (nextPlan) => {
      setHistory((h) => [...h.slice(-24), plan]);
      setFuture([]);
      setPlan(nextPlan);
      if (debounceRef.current) clearTimeout(debounceRef.current);
      debounceRef.current = setTimeout(async () => {
        try {
          const bundle = await api.validate(nextPlan);
          setCompliance(bundle.compliance);
          setVastu(bundle.vastu);
          setCost(bundle.cost);
        } catch {
          // ignore transient validation errors
        }
      }, 300);
    },
    [plan]
  );

  const undo = useCallback(() => {
    if (!history.length) return;
    const prev = history[history.length - 1];
    setHistory((h) => h.slice(0, -1));
    setFuture((f) => [plan, ...f]);
    setPlan(prev);
    api.validate(prev).then((b) => {
      setCompliance(b.compliance);
      setVastu(b.vastu);
      setCost(b.cost);
    });
  }, [history, plan]);

  const redo = useCallback(() => {
    if (!future.length) return;
    const next = future[0];
    setFuture((f) => f.slice(1));
    setHistory((h) => [...h, plan]);
    setPlan(next);
    api.validate(next).then((b) => {
      setCompliance(b.compliance);
      setVastu(b.vastu);
      setCost(b.cost);
    });
  }, [future, plan]);

  // Keyboard shortcuts Ctrl+Z / Ctrl+Y
  useEffect(() => {
    const onKey = (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z") {
        e.preventDefault();
        undo();
      } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "y") {
        e.preventDefault();
        redo();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [undo, redo]);

  const saveCurrentPlan = async () => {
    if (!plan) return null;
    try {
      const saved = savedId
        ? await api.updatePlan(savedId, title, req, plan)
        : await api.savePlan(title, req, plan);
      setSavedId(saved.id);
      notify("Plan saved to database", "success");
      return saved;
    } catch {
      const created = await api.savePlan(title, req, plan);
      setSavedId(created.id);
      notify("Saved as new plan copy", "success");
      return created;
    }
  };

  const shareCurrentPlan = async () => {
    try {
      const saved = savedId ? { id: savedId } : await saveCurrentPlan();
      if (!saved?.id) return;
      const res = await api.sharePlan(saved.id);
      const url = `${window.location.origin}${res.share_url}`;
      await navigator.clipboard?.writeText(url).catch(() => {});
      notify(`Share link copied: ${res.share_url}`, "success");
    } catch (err) {
      notify(err.message, "error");
    }
  };

  const exportPNG = () => {
    if (stageRef.current) {
      const url = stageRef.current.toDataURL({ pixelRatio: 2 });
      const a = document.createElement("a");
      a.href = url;
      a.download = `${title.toLowerCase().replace(/\s+/g, "-")}.png`;
      a.click();
    }
    setExportOpen(false);
  };

  const exportJSON = () => {
    const blob = new Blob([JSON.stringify(plan, null, 2)], { type: "application/json" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `${title.toLowerCase().replace(/\s+/g, "-")}.json`;
    a.click();
    setExportOpen(false);
  };

  const exportServerPDF = async () => {
    const saved = savedId ? { id: savedId } : await saveCurrentPlan();
    if (saved?.id) window.open(api.exportPdfUrl(saved.id), "_blank");
    setExportOpen(false);
  };

  return (
    <div className="h-screen flex flex-col overflow-hidden bg-slate-50 dark:bg-slate-950">
      {/* Top Bar */}
      <header className="h-13 shrink-0 border-b border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 px-3 py-1.5 flex items-center gap-2">
        <Link to="/" className="shrink-0 mr-1">
          <ArchNovaLogo />
        </Link>

        <input
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          className="hidden sm:block text-xs font-semibold px-2.5 py-1 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 w-44"
        />

        <div className="flex items-center gap-1">
          <button
            onClick={undo}
            disabled={!history.length}
            title="Undo (Ctrl+Z)"
            className="p-1.5 rounded-lg border border-slate-200 dark:border-slate-700 disabled:opacity-40"
          >
            <Undo2 className="w-3.5 h-3.5" />
          </button>
          <button
            onClick={redo}
            disabled={!future.length}
            title="Redo (Ctrl+Y)"
            className="p-1.5 rounded-lg border border-slate-200 dark:border-slate-700 disabled:opacity-40"
          >
            <Redo2 className="w-3.5 h-3.5" />
          </button>
        </div>

        {alternatives.length > 1 && (
          <div className="flex items-center gap-1 bg-slate-100 dark:bg-slate-800 px-2 py-1 rounded-lg text-xs">
            <button
              onClick={() => {
                const ni = (altIdx - 1 + alternatives.length) % alternatives.length;
                setAltIdx(ni);
                applyBundle(alternatives[ni], true);
              }}
            >
              <ChevronLeft className="w-3.5 h-3.5" />
            </button>
            <span className="font-semibold">
              Alt {altIdx + 1}/{alternatives.length}
            </span>
            <button
              onClick={() => {
                const ni = (altIdx + 1) % alternatives.length;
                setAltIdx(ni);
                applyBundle(alternatives[ni], true);
              }}
            >
              <ChevronRight className="w-3.5 h-3.5" />
            </button>
          </div>
        )}

        <div className="ml-auto flex items-center gap-1.5 text-xs">
          <button
            onClick={saveCurrentPlan}
            className="px-2.5 py-1.5 rounded-lg bg-slate-900 text-white dark:bg-white dark:text-slate-900 font-semibold flex items-center gap-1"
          >
            <Save className="w-3.5 h-3.5" /> <span className="hidden md:inline">Save</span>
          </button>
          <button
            onClick={shareCurrentPlan}
            className="px-2.5 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 flex items-center gap-1"
          >
            <Share2 className="w-3.5 h-3.5" /> <span className="hidden md:inline">Share</span>
          </button>

          <div className="relative">
            <button
              onClick={() => setExportOpen(!exportOpen)}
              className="px-2.5 py-1.5 rounded-lg bg-terracotta-500 text-white font-semibold flex items-center gap-1"
            >
              <Download className="w-3.5 h-3.5" /> <span className="hidden sm:inline">Export</span>
            </button>
            {exportOpen && (
              <div className="absolute right-0 mt-1 w-44 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-xl py-1 z-50">
                <button
                  onClick={() => {
                    exportPlanJsPDF(plan, title, compliance, vastu, cost);
                    setExportOpen(false);
                  }}
                  className="w-full text-left px-3 py-1.5 hover:bg-slate-100 dark:hover:bg-slate-800"
                >
                  PDF Sheet Set (Instant)
                </button>
                <button
                  onClick={exportServerPDF}
                  className="w-full text-left px-3 py-1.5 hover:bg-slate-100 dark:hover:bg-slate-800"
                >
                  Server A3 PDF (Joinery+Vastu)
                </button>
                <button
                  onClick={exportPNG}
                  className="w-full text-left px-3 py-1.5 hover:bg-slate-100 dark:hover:bg-slate-800"
                >
                  PNG Image
                </button>
                <button
                  onClick={exportJSON}
                  className="w-full text-left px-3 py-1.5 hover:bg-slate-100 dark:hover:bg-slate-800"
                >
                  Plan JSON
                </button>
              </div>
            )}
          </div>

          <span className="hidden lg:inline-flex items-center gap-1 px-2 py-1 rounded-full bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300 font-semibold">
            <Coins className="w-3.5 h-3.5" /> {credits}
          </span>

          <Link
            to="/dashboard"
            className="p-1.5 rounded-lg border border-slate-200 dark:border-slate-700"
            title="Dashboard"
          >
            <LayoutDashboard className="w-3.5 h-3.5" />
          </Link>

          <button
            onClick={() => setDark(!dark)}
            className="p-1.5 rounded-lg border border-slate-200 dark:border-slate-700"
          >
            {dark ? <Sun className="w-3.5 h-3.5 text-amber-400" /> : <Moon className="w-3.5 h-3.5" />}
          </button>
        </div>
      </header>

      {/* Main 3-Pane Workspace */}
      <div className="flex-1 min-h-0 grid lg:grid-cols-[270px_1fr_310px]">
        {/* Left Requirements Panel */}
        <aside
          className={`${
            mobilePane === "left" ? "block fixed inset-x-0 bottom-12 top-14 z-30" : "hidden lg:block"
          } border-r border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-3 overflow-y-auto scrollbar-thin`}
        >
          <div className="font-bold text-xs uppercase tracking-wider text-slate-400 mb-2">
            Requirements
          </div>
          <RequirementsForm req={req} setReq={setReq} onGenerate={runGenerate} loading={loading} />
        </aside>

        {/* Center Canvas Tabs */}
        <main className="flex flex-col min-h-0 min-w-0">
          <div className="flex items-center gap-1 px-3 py-1.5 border-b border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-xs">
            {["2D", "3D", "Vastu", "Cost"].map((t) => (
              <button
                key={t}
                onClick={() => setCenterTab(t)}
                className={`px-3.5 py-1.5 rounded-lg font-semibold transition ${
                  centerTab === t
                    ? "bg-terracotta-500 text-white"
                    : "text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
                }`}
              >
                {t}
              </button>
            ))}
            {plan?.meta && (
              <div className="ml-auto hidden sm:flex items-center gap-3 text-[11px] text-slate-500">
                <span>AI Score: <strong className="text-slate-900 dark:text-white">{plan.meta.score}/100</strong></span>
                <span>Vastu: <strong className="text-emerald-600">{plan.meta.vastu_score}/100</strong></span>
              </div>
            )}
          </div>

          <div className="flex-1 min-h-0 relative">
            {loading || !plan ? (
              <div className="h-full flex flex-col items-center justify-center gap-3 bg-slate-100 dark:bg-slate-950">
                <div className="w-10 h-10 rounded-full border-4 border-terracotta-500 border-t-transparent animate-spin" />
                <div className="text-sm text-slate-500">Generating & scoring 200+ layout candidates...</div>
              </div>
            ) : (
              <>
                {centerTab === "2D" && (
                  <Editor2D
                    plan={plan}
                    floorIdx={floorIdx}
                    setFloorIdx={setFloorIdx}
                    onChangePlan={handlePlanEdit}
                    stageRefExternal={stageRef}
                  />
                )}
                {centerTab === "3D" && <Viewer3D plan={plan} />}
                {centerTab === "Vastu" && <VastuView plan={plan} vastu={vastu} />}
                {centerTab === "Cost" && <CostView plan={plan} initialCost={cost} />}
              </>
            )}
          </div>
        </main>

        {/* Right Compliance + Copilot Panel */}
        <aside
          className={`${
            mobilePane === "right" ? "flex fixed inset-x-0 bottom-12 top-14 z-30" : "hidden lg:flex"
          } flex-col border-l border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-3 overflow-y-auto scrollbar-thin gap-4`}
        >
          <CompliancePanel plan={plan} compliance={compliance} />
          <div className="border-t border-slate-200 dark:border-slate-800 pt-3 flex-1 min-h-[260px]">
            <CopilotChat
              plan={plan}
              onApplyPlan={(nextPlan, res) => {
                setHistory((h) => [...h.slice(-24), plan]);
                setPlan(nextPlan);
                if (res.compliance) setCompliance(res.compliance);
                if (res.vastu) setVastu(res.vastu);
                if (res.cost) setCost(res.cost);
              }}
              onRedraw={() => runGenerate(1, true)}
            />
          </div>
        </aside>
      </div>

      {/* Mobile Bottom Switcher */}
      <div className="lg:hidden h-12 border-t border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 grid grid-cols-3 text-xs font-semibold">
        <button
          onClick={() => setMobilePane(mobilePane === "left" ? "center" : "left")}
          className={`flex items-center justify-center gap-1 ${mobilePane === "left" ? "text-terracotta-500" : ""}`}
        >
          <Sliders className="w-4 h-4" /> Form
        </button>
        <button
          onClick={() => setMobilePane("center")}
          className={`flex items-center justify-center gap-1 ${mobilePane === "center" ? "text-terracotta-500" : ""}`}
        >
          Canvas ({centerTab})
        </button>
        <button
          onClick={() => setMobilePane(mobilePane === "right" ? "center" : "right")}
          className={`flex items-center justify-center gap-1 ${mobilePane === "right" ? "text-terracotta-500" : ""}`}
        >
          <CheckSquare className="w-4 h-4" /> Audit & AI
        </button>
      </div>
    </div>
  );
}
