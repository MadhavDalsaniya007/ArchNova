import React, { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import Navbar from "../components/Navbar";
import Editor2D from "../components/Editor2D";
import Viewer3D from "../components/Viewer3D";
import { api } from "../lib/api";

export default function ShareView() {
  const { id } = useParams();
  const [record, setRecord] = useState(null);
  const [err, setErr] = useState("");
  const [tab, setTab] = useState("2D");
  const [floorIdx, setFloorIdx] = useState(0);

  useEffect(() => {
    api
      .getShared(id)
      .then(setRecord)
      .catch((e) => setErr(e.message));
  }, [id]);

  return (
    <div className="h-screen flex flex-col bg-slate-50 dark:bg-slate-950">
      <Navbar />
      {err ? (
        <div className="m-auto p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-rose-500">
          {err}
        </div>
      ) : !record ? (
        <div className="m-auto text-sm text-slate-500">Loading shared architectural plan...</div>
      ) : (
        <>
          <div className="px-4 py-2 bg-white dark:bg-slate-900 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between text-xs">
            <div>
              <span className="font-bold text-sm">{record.title}</span>
              <span className="ml-3 text-slate-500">
                Score {record.score}/100 · Vastu {record.vastu_score}/100 (Read-Only Share)
              </span>
            </div>
            <div className="flex gap-1">
              {["2D", "3D"].map((t) => (
                <button
                  key={t}
                  onClick={() => setTab(t)}
                  className={`px-3 py-1 rounded-lg font-semibold ${
                    tab === t ? "bg-terracotta-500 text-white" : "bg-slate-100 dark:bg-slate-800"
                  }`}
                >
                  {t}
                </button>
              ))}
            </div>
          </div>
          <div className="flex-1 min-h-0">
            {tab === "2D" ? (
              <Editor2D
                plan={record.plan_json}
                floorIdx={floorIdx}
                setFloorIdx={setFloorIdx}
                onChangePlan={() => {}}
                readOnly
              />
            ) : (
              <Viewer3D plan={record.plan_json} />
            )}
          </div>
        </>
      )}
    </div>
  );
}
