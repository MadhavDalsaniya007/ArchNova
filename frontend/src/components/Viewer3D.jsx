import React, { useEffect, useMemo, useRef, useState } from "react";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { OrbitControls, Sky } from "@react-three/drei";
import * as THREE from "three";
import {
  Camera,
  Eye,
  EyeOff,
  Footprints,
  Home,
  Layers,
  Moon,
  Orbit,
  Sun,
  ArrowDownToLine,
} from "lucide-react";

const STYLE_PALETTES = {
  Modern: { wall: "#f1f5f9", ext: "#e2e8f0", trim: "#1e293b", roof: "#334155", floor: "#d6c7b2", accent: "#e8734a" },
  Traditional: { wall: "#fef3c7", ext: "#fde68a", trim: "#78350f", roof: "#b45309", floor: "#d4a373", accent: "#9a3412" },
  Minimalist: { wall: "#ffffff", ext: "#f8fafc", trim: "#64748b", roof: "#94a3b8", floor: "#e2e8f0", accent: "#0f172a" },
  Colonial: { wall: "#fffbeb", ext: "#fed7aa", trim: "#7c2d12", roof: "#7f1d1d", floor: "#c89f79", accent: "#991b1b" },
};

function WallWithOpenings({ wall, height, doors, windows, palette, cx, cz }) {
  const dx = wall.x2 - wall.x1;
  const dz = wall.y2 - wall.y1;
  const len = Math.hypot(dx, dz);
  if (len < 0.2) return null;

  const angle = -Math.atan2(dz, dx);
  const mx = (wall.x1 + wall.x2) / 2 - cx;
  const mz = (wall.y1 + wall.y2) / 2 - cz;
  const thick = wall.thick || 0.5;
  const color = wall.external ? palette.ext : palette.wall;

  const openings = [
    ...doors.map((d) => ({
      kind: "door",
      u0: Math.max(0.1, d.pos * len - (d.w || 3) / 2),
      u1: Math.min(len - 0.1, d.pos * len + (d.w || 3) / 2),
      y0: 0,
      y1: Math.min(height - 0.4, d.h || 7),
    })),
    ...windows.map((w) => ({
      kind: "window",
      u0: Math.max(0.1, w.pos * len - (w.w || 4) / 2),
      u1: Math.min(len - 0.1, w.pos * len + (w.w || 4) / 2),
      y0: w.sill || 3,
      y1: Math.min(height - 0.4, (w.sill || 3) + (w.h || 4.5)),
    })),
  ].sort((a, b) => a.u0 - b.u0);

  const pieces = [];
  let cursor = 0;
  for (const op of openings) {
    if (op.u0 > cursor + 0.05) {
      const segLen = op.u0 - cursor;
      pieces.push({ u: cursor + segLen / 2 - len / 2, w: segLen, y: height / 2, h: height, kind: "wall" });
    }
    const opW = Math.max(0.2, op.u1 - op.u0);
    const opU = op.u0 + opW / 2 - len / 2;
    if (op.y0 > 0.05) {
      pieces.push({ u: opU, w: opW, y: op.y0 / 2, h: op.y0, kind: "wall" });
    }
    if (height - op.y1 > 0.05) {
      const topH = height - op.y1;
      pieces.push({ u: opU, w: opW, y: op.y1 + topH / 2, h: topH, kind: "wall" });
    }
    if (op.kind === "window") {
      pieces.push({ u: opU, w: opW, y: (op.y0 + op.y1) / 2, h: op.y1 - op.y0, kind: "glass" });
    } else {
      pieces.push({ u: opU, w: opW, y: (op.y0 + op.y1) / 2, h: op.y1 - op.y0, kind: "door" });
    }
    cursor = Math.max(cursor, op.u1);
  }
  if (len - cursor > 0.05) {
    const segLen = len - cursor;
    pieces.push({ u: cursor + segLen / 2 - len / 2, w: segLen, y: height / 2, h: height, kind: "wall" });
  }

  return (
    <group position={[mx, 0, mz]} rotation={[0, angle, 0]}>
      {pieces.map((p, idx) => {
        if (p.kind === "glass") {
          return (
            <mesh key={idx} position={[p.u, p.y, 0]}>
              <boxGeometry args={[p.w, p.h, 0.12]} />
              <meshPhysicalMaterial color="#7dd3fc" transparent opacity={0.45} roughness={0.1} />
            </mesh>
          );
        }
        if (p.kind === "door") {
          return (
            <mesh key={idx} position={[p.u, p.y, thick * 0.6]} rotation={[0, 0.7, 0]}>
              <boxGeometry args={[p.w * 0.9, p.h, 0.12]} />
              <meshStandardMaterial color="#9a3412" roughness={0.6} />
            </mesh>
          );
        }
        return (
          <mesh key={idx} position={[p.u, p.y, 0]} castShadow receiveShadow>
            <boxGeometry args={[p.w, p.h, thick]} />
            <meshStandardMaterial color={color} roughness={0.75} />
          </mesh>
        );
      })}
    </group>
  );
}

function FurnitureMesh({ item, cx, cz }) {
  const x = item.x - cx;
  const z = item.y - cz;
  const rot = ((item.rot || 0) * Math.PI) / 180;
  const t = item.type;

  if (t === "bed") {
    return (
      <group position={[x, 0, z]} rotation={[0, rot, 0]}>
        <mesh position={[0, 0.9, 0]} castShadow>
          <boxGeometry args={[5.5, 1.4, 6.5]} />
          <meshStandardMaterial color="#cbd5e1" />
        </mesh>
        <mesh position={[0, 1.7, -2.2]} castShadow>
          <boxGeometry args={[4.8, 0.4, 1.4]} />
          <meshStandardMaterial color="#e8734a" />
        </mesh>
      </group>
    );
  }
  if (t === "sofa") {
    return (
      <group position={[x, 0, z]} rotation={[0, rot, 0]}>
        <mesh position={[0, 1.0, 0]} castShadow>
          <boxGeometry args={[6.0, 1.5, 2.6]} />
          <meshStandardMaterial color="#475569" />
        </mesh>
        <mesh position={[0, 2.0, -0.9]} castShadow>
          <boxGeometry args={[6.0, 1.2, 0.7]} />
          <meshStandardMaterial color="#334155" />
        </mesh>
      </group>
    );
  }
  if (t === "car") {
    return (
      <group position={[x, 0, z]} rotation={[0, rot, 0]}>
        <mesh position={[0, 1.4, 0]} castShadow>
          <boxGeometry args={[12.5, 2.2, 5.8]} />
          <meshStandardMaterial color="#e8734a" metalness={0.4} roughness={0.3} />
        </mesh>
        <mesh position={[0.4, 3.0, 0]} castShadow>
          <boxGeometry args={[6.5, 1.6, 5.0]} />
          <meshStandardMaterial color="#1e293b" />
        </mesh>
      </group>
    );
  }
  return (
    <mesh position={[x, 1.2, z]} rotation={[0, rot, 0]} castShadow>
      <boxGeometry args={[t === "dining_table" ? 5.0 : 3.2, 2.4, t === "kitchen_counter" ? 6.0 : 2.4]} />
      <meshStandardMaterial color={t === "wc" ? "#ffffff" : "#92400e"} />
    </mesh>
  );
}

function StaircaseMesh({ stairs, height, palette, cx, cz }) {
  const sw = stairs.w || 6;
  const sd = stairs.h || 9;
  const stype = stairs.type || "L";
  const steps = Math.max(10, Math.min(18, Number(stairs.risers || 14)));
  const stepH = height / steps;
  const runsAlongX = sw > sd;

  if (stype === "spiral") {
    const r = Math.min(sw, sd) * 0.44;
    return (
      <group position={[stairs.x + sw / 2 - cx, 0, stairs.y + sd / 2 - cz]}>
        <mesh position={[0, height / 2, 0]} castShadow>
          <cylinderGeometry args={[0.25, 0.25, height, 12]} />
          <meshStandardMaterial color={palette.accent} />
        </mesh>
        {Array.from({ length: steps }).map((_, si) => {
          const ang = (si / steps) * Math.PI * 2;
          return (
            <mesh
              key={si}
              position={[Math.cos(ang) * (r * 0.52), stepH * (si + 0.5), Math.sin(ang) * (r * 0.52)]}
              rotation={[0, -ang, 0]}
              castShadow
            >
              <boxGeometry args={[r, stepH * 0.65, 0.9]} />
              <meshStandardMaterial color={palette.trim} />
            </mesh>
          );
        })}
      </group>
    );
  }

  if (stype === "U") {
    const half = Math.floor(steps / 2);
    const second = steps - half;
    const landDepth = Math.min(sw, sd) * 0.4;
    const runLen = (runsAlongX ? sw : sd) - landDepth;
    const flightW = ((runsAlongX ? sd : sw) - 0.5) / 2;
    return (
      <group position={[stairs.x - cx, 0, stairs.y - cz]}>
        {Array.from({ length: half }).map((_, si) => {
          const t = (si + 0.5) / half;
          const pos = runsAlongX
            ? [t * runLen, stepH * (si + 0.5), flightW * 0.5 + 0.15]
            : [flightW * 0.5 + 0.15, stepH * (si + 0.5), t * runLen];
          const size = runsAlongX ? [runLen / half, stepH, flightW] : [flightW, stepH, runLen / half];
          return (
            <mesh key={`f1-${si}`} position={pos} castShadow>
              <boxGeometry args={size} />
              <meshStandardMaterial color={palette.trim} />
            </mesh>
          );
        })}
        {/* Mid-landing */}
        <mesh
          position={
            runsAlongX
              ? [runLen + landDepth / 2, stepH * half - stepH * 0.4, sd / 2]
              : [sw / 2, stepH * half - stepH * 0.4, runLen + landDepth / 2]
          }
          castShadow
        >
          <boxGeometry args={runsAlongX ? [landDepth, stepH * 0.8, sd * 0.94] : [sw * 0.94, stepH * 0.8, landDepth]} />
          <meshStandardMaterial color={palette.accent} />
        </mesh>
        {Array.from({ length: second }).map((_, si) => {
          const t = 1 - (si + 0.5) / second;
          const pos = runsAlongX
            ? [t * runLen, stepH * (half + si + 0.5), sd - flightW * 0.5 - 0.15]
            : [sw - flightW * 0.5 - 0.15, stepH * (half + si + 0.5), t * runLen];
          const size = runsAlongX ? [runLen / second, stepH, flightW] : [flightW, stepH, runLen / second];
          return (
            <mesh key={`f2-${si}`} position={pos} castShadow>
              <boxGeometry args={size} />
              <meshStandardMaterial color={palette.trim} />
            </mesh>
          );
        })}
      </group>
    );
  }

  if (stype === "L") {
    const first = Math.ceil(steps * 0.6);
    const second = steps - first;
    const landW = Math.min(sw * 0.48, 3.4);
    const landD = Math.min(sd * 0.4, 3.4);
    const f1W = Math.min(sw * 0.52, 3.4);
    const f1Len = Math.max(2, sd - landD);
    const f2Len = Math.max(2, sw - landW);
    return (
      <group position={[stairs.x - cx, 0, stairs.y - cz]}>
        {Array.from({ length: first }).map((_, si) => (
          <mesh
            key={`l1-${si}`}
            position={[f1W / 2 + 0.15, stepH * (si + 0.5), (f1Len / first) * (si + 0.5)]}
            castShadow
          >
            <boxGeometry args={[f1W, stepH, f1Len / first]} />
            <meshStandardMaterial color={palette.trim} />
          </mesh>
        ))}
        <mesh position={[landW / 2 + 0.1, stepH * first - stepH * 0.4, sd - landD / 2 - 0.1]} castShadow>
          <boxGeometry args={[landW, stepH * 0.8, landD]} />
          <meshStandardMaterial color={palette.accent} />
        </mesh>
        {Array.from({ length: second }).map((_, si) => (
          <mesh
            key={`l2-${si}`}
            position={[landW + (f2Len / second) * (si + 0.5), stepH * (first + si + 0.5), sd - landD / 2 - 0.1]}
            castShadow
          >
            <boxGeometry args={[f2Len / second, stepH, landD * 0.92]} />
            <meshStandardMaterial color={palette.trim} />
          </mesh>
        ))}
      </group>
    );
  }

  // Straight flight oriented along longer axis
  return (
    <group position={[stairs.x - cx, 0, stairs.y - cz]}>
      {Array.from({ length: steps }).map((_, si) => (
        <mesh
          key={si}
          position={
            runsAlongX
              ? [(sw / steps) * (si + 0.5), stepH * (si + 0.5), sd / 2]
              : [sw / 2, stepH * (si + 0.5), (sd / steps) * (si + 0.5)]
          }
          castShadow
        >
          <boxGeometry
            args={runsAlongX ? [sw / steps, stepH, sd * 0.88] : [sw * 0.88, stepH, sd / steps]}
          />
          <meshStandardMaterial color={palette.trim} />
        </mesh>
      ))}
    </group>
  );
}

function CameraController({ mode, plan, controlsRef, activeFloorView, totalHeight }) {
  const { camera, gl } = useThree();
  const keys = useRef({});
  const walkIdx = useRef(0);
  const dragging = useRef(false);
  const yawPitch = useRef({ yaw: 0, pitch: 0 });

  const pw = plan?.plot?.w || 30;
  const pd = plan?.plot?.d || 50;
  const cx = pw / 2;
  const cz = pd / 2;

  const waypoints = useMemo(() => {
    const facing = plan?.plot?.facing || "E";
    const gate =
      facing === "N"
        ? [0, 5.5, -pd / 2 - 10]
        : facing === "S"
        ? [0, 5.5, pd / 2 + 10]
        : facing === "W"
        ? [-pw / 2 - 10, 5.5, 0]
        : [pw / 2 + 10, 5.5, 0];

    const pts = [new THREE.Vector3(...gate)];
    const targetFloorIdx = activeFloorView === "all" ? 0 : activeFloorView;
    const rooms = plan?.floors?.[targetFloorIdx]?.rooms || plan?.floors?.[0]?.rooms || [];
    rooms.forEach((r) => {
      pts.push(new THREE.Vector3(r.x + r.w / 2 - cx, 5.2, r.y + r.h / 2 - cz));
    });
    return pts;
  }, [plan, pw, pd, cx, cz, activeFloorView]);

  useEffect(() => {
    const targetY = activeFloorView === "all" ? Math.min(12, Math.max(2.5, totalHeight * 0.25)) : 2.5;
    if (mode === "top") {
      camera.position.set(0, Math.max(pw, pd) * 1.35 + (activeFloorView === "all" ? totalHeight * 0.4 : 0), 0.01);
      if (controlsRef.current) {
        controlsRef.current.target.set(0, 0, 0);
        controlsRef.current.update();
      } else {
        camera.lookAt(0, 0, 0);
      }
    } else if (mode === "orbit") {
      camera.position.set(pw * 0.9, Math.max(pw, pd) * 0.75 + (activeFloorView === "all" ? totalHeight * 0.35 : 0), pd * 0.95);
      if (controlsRef.current) {
        controlsRef.current.target.set(0, targetY, 0);
        controlsRef.current.update();
      } else {
        camera.lookAt(0, targetY, 0);
      }
    } else if (mode === "walkthrough" && waypoints.length) {
      walkIdx.current = 0;
      camera.position.copy(waypoints[0]);
    } else if (mode === "freeroam") {
      camera.position.copy(waypoints[0] || new THREE.Vector3(0, 5.5, pd / 2 + 8));
      camera.lookAt(0, 5.0, 0);
    }
  }, [mode, camera, pw, pd, waypoints, activeFloorView, totalHeight, controlsRef]);

  useEffect(() => {
    const down = (e) => {
      keys.current[e.code] = true;
    };
    const up = (e) => {
      keys.current[e.code] = false;
    };
    const mDown = () => {
      dragging.current = true;
    };
    const mUp = () => {
      dragging.current = false;
    };
    const mMove = (e) => {
      if (mode !== "freeroam" || !dragging.current) return;
      yawPitch.current.yaw -= e.movementX * 0.004;
      yawPitch.current.pitch = Math.max(-0.8, Math.min(0.8, yawPitch.current.pitch - e.movementY * 0.004));
    };
    window.addEventListener("keydown", down);
    window.addEventListener("keyup", up);
    const dom = gl.domElement;
    dom.addEventListener("mousedown", mDown);
    window.addEventListener("mouseup", mUp);
    window.addEventListener("mousemove", mMove);
    return () => {
      window.removeEventListener("keydown", down);
      window.removeEventListener("keyup", up);
      dom.removeEventListener("mousedown", mDown);
      window.removeEventListener("mouseup", mUp);
      window.removeEventListener("mousemove", mMove);
    };
  }, [mode, gl]);

  useFrame((_, delta) => {
    if (mode === "walkthrough" && waypoints.length > 1) {
      walkIdx.current = (walkIdx.current + delta * 0.25) % waypoints.length;
      const i0 = Math.floor(walkIdx.current);
      const i1 = (i0 + 1) % waypoints.length;
      const t = walkIdx.current - i0;
      const pos = new THREE.Vector3().lerpVectors(waypoints[i0], waypoints[i1], t);
      camera.position.lerp(pos, 0.08);
      camera.lookAt(waypoints[i1]);
    } else if (mode === "freeroam") {
      const speed = 18 * delta;
      const dir = new THREE.Vector3();
      const forward = new THREE.Vector3(Math.sin(yawPitch.current.yaw), 0, -Math.cos(yawPitch.current.yaw));
      const right = new THREE.Vector3(Math.cos(yawPitch.current.yaw), 0, Math.sin(yawPitch.current.yaw));
      if (keys.current.KeyW || keys.current.ArrowUp) dir.add(forward);
      if (keys.current.KeyS || keys.current.ArrowDown) dir.sub(forward);
      if (keys.current.KeyD || keys.current.ArrowRight) dir.add(right);
      if (keys.current.KeyA || keys.current.ArrowLeft) dir.sub(right);
      if (dir.lengthSq() > 0) camera.position.addScaledVector(dir.normalize(), speed);
      const look = camera.position
        .clone()
        .add(
          new THREE.Vector3(
            Math.sin(yawPitch.current.yaw),
            yawPitch.current.pitch,
            -Math.cos(yawPitch.current.yaw)
          )
        );
      camera.lookAt(look);
    } else if (controlsRef.current) {
      controlsRef.current.update();
    }
  });

  return null;
}

export default function Viewer3D({ plan }) {
  const [mode, setMode] = useState("orbit");
  const [explode, setExplode] = useState(0);
  const [night, setNight] = useState(false);
  const [floorView, setFloorView] = useState("all");
  const [showRoof, setShowRoof] = useState(true);
  const controlsRef = useRef(null);
  const canvasWrapRef = useRef(null);

  if (!plan?.plot) return null;
  const pw = plan.plot.w || 30;
  const pd = plan.plot.d || 50;
  const cx = pw / 2;
  const cz = pd / 2;
  const palette = STYLE_PALETTES[plan.style] || STYLE_PALETTES.Modern;
  const floors = plan.floors || [];
  const activeFloorView =
    floorView === "all" || (typeof floorView === "number" && floorView >= 0 && floorView < floors.length)
      ? floorView
      : "all";

  const takeScreenshot = () => {
    const canvas = canvasWrapRef.current?.querySelector("canvas");
    if (!canvas) return;
    const url = canvas.toDataURL("image/png");
    const a = document.createElement("a");
    a.href = url;
    a.download = "archnova-3d-view.png";
    a.click();
  };

  // Cumulative floor elevations
  let yAccum = 0;
  const floorOffsets = floors.map((f, idx) => {
    const y0 = yAccum + idx * explode;
    yAccum += f.height || 10;
    return y0;
  });
  const totalHeight = yAccum + Math.max(0, floors.length - 1) * explode;

  const visibleFloors =
    activeFloorView === "all"
      ? floors.map((fl, fIdx) => ({ fl, fIdx, y0: floorOffsets[fIdx] }))
      : floors[activeFloorView]
      ? [{ fl: floors[activeFloorView], fIdx: activeFloorView, y0: 0 }]
      : [];

  return (
    <div className="flex flex-col h-full bg-slate-950 relative">
      {/* 3D Controls Bar */}
      <div className="flex flex-wrap items-center gap-2 px-3 py-2 bg-white dark:bg-slate-900 border-b border-slate-200 dark:border-slate-800 text-xs z-10">
        {[
          ["orbit", Orbit, "Orbit"],
          ["top", ArrowDownToLine, "Top-Down"],
          ["walkthrough", Footprints, "Guided Walkthrough"],
          ["freeroam", Eye, "Free Roam (WASD)"],
        ].map(([id, Icon, label]) => (
          <button
            key={id}
            onClick={() => setMode(id)}
            className={`px-2.5 py-1 rounded-lg flex items-center gap-1.5 border transition ${
              mode === id
                ? "bg-terracotta-500 text-white border-terracotta-500"
                : "border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
            }`}
          >
            <Icon className="w-3.5 h-3.5" />
            <span>{label}</span>
          </button>
        ))}

        {floors.length > 1 && (
          <div className="flex items-center gap-1 bg-slate-100 dark:bg-slate-800 p-0.5 rounded-lg ml-1">
            <span className="px-1.5 text-[11px] text-slate-500 flex items-center gap-1">
              <Layers className="w-3 h-3" /> Floor
            </span>
            <button
              onClick={() => setFloorView("all")}
              className={`px-2 py-0.5 rounded-md font-medium transition ${
                activeFloorView === "all"
                  ? "bg-white dark:bg-slate-700 shadow-sm text-terracotta-500"
                  : "text-slate-500 hover:text-slate-700 dark:hover:text-slate-300"
              }`}
            >
              All
            </button>
            {floors.map((fl, i) => (
              <button
                key={fl.level}
                onClick={() => setFloorView(i)}
                className={`px-2 py-0.5 rounded-md font-medium transition ${
                  activeFloorView === i
                    ? "bg-white dark:bg-slate-700 shadow-sm text-terracotta-500"
                    : "text-slate-500 hover:text-slate-700 dark:hover:text-slate-300"
                }`}
              >
                {i === 0 ? "Ground" : i === 1 ? "First" : `Floor ${i}`}
              </button>
            ))}
          </div>
        )}

        <button
          onClick={() => setShowRoof((v) => !v)}
          title="Toggle rooftop slab & parapet for interior 3D view"
          className={`px-2.5 py-1 rounded-lg flex items-center gap-1.5 border transition ${
            !showRoof
              ? "bg-amber-500/15 text-amber-600 dark:text-amber-300 border-amber-500/50 font-medium"
              : "border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
          }`}
        >
          {showRoof ? <Home className="w-3.5 h-3.5" /> : <EyeOff className="w-3.5 h-3.5" />}
          <span>{showRoof ? "Roof On" : "Roof Off"}</span>
        </button>

        {floors.length > 1 && activeFloorView === "all" && (
          <label className="flex items-center gap-1.5 ml-1">
            <span className="text-slate-500">Explode</span>
            <input
              type="range"
              min={0}
              max={10}
              step={0.5}
              value={explode}
              onChange={(e) => setExplode(Number(e.target.value))}
              className="w-20 accent-terracotta-500"
            />
          </label>
        )}

        <div className="ml-auto flex items-center gap-1.5">
          <button
            onClick={() => setNight(!night)}
            className="px-2.5 py-1 rounded-lg border border-slate-200 dark:border-slate-700 flex items-center gap-1"
          >
            {night ? <Moon className="w-3.5 h-3.5 text-amber-300" /> : <Sun className="w-3.5 h-3.5 text-amber-500" />}
            <span>{night ? "Night" : "Day"}</span>
          </button>
          <button
            onClick={takeScreenshot}
            className="px-2.5 py-1 rounded-lg bg-slate-900 text-white dark:bg-slate-800 flex items-center gap-1"
          >
            <Camera className="w-3.5 h-3.5" /> Screenshot
          </button>
        </div>
      </div>

      {mode === "freeroam" && (
        <div className="absolute top-14 left-3 z-10 px-3 py-1.5 rounded-lg bg-slate-900/80 text-white text-[11px]">
          Use W/A/S/D or Arrows to walk · Drag mouse to look around
        </div>
      )}

      <div ref={canvasWrapRef} className="flex-1">
        <Canvas shadows gl={{ preserveDrawingBuffer: true }} camera={{ fov: 50, near: 0.2, far: 500 }}>
          <color attach="background" args={[night ? "#090d16" : "#dbeafe"]} />
          {!night && <Sky sunPosition={[80, 60, 40]} />}
          <ambientLight intensity={night ? 0.25 : 0.65} />
          <directionalLight
            position={[40, 65, 35]}
            intensity={night ? 0.35 : 1.1}
            castShadow
            shadow-mapSize-width={1024}
            shadow-mapSize-height={1024}
          />
          {night && <pointLight position={[0, 8, 0]} intensity={1.8} distance={45} color="#fbbf24" />}

          {/* Ground Plane & Plot Lawn */}
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.15, 0]} receiveShadow>
            <planeGeometry args={[260, 260]} />
            <meshStandardMaterial color={night ? "#1e293b" : "#86efac"} />
          </mesh>
          <mesh position={[0, -0.05, 0]} receiveShadow>
            <boxGeometry args={[pw, 0.1, pd]} />
            <meshStandardMaterial color={night ? "#334155" : "#bbf7d0"} />
          </mesh>

          {/* Floors */}
          {visibleFloors.map(({ fl, fIdx, y0 }) => {
            const h = fl.height || 10;
            const walls = fl.walls || [];
            return (
              <group key={fl.level} position={[0, y0, 0]}>
                {/* Room floor slabs */}
                {(fl.rooms || []).map((r) => {
                  const isUpperStairwell = fIdx > 0 && r.type === "staircase";
                  if (isUpperStairwell && activeFloorView === "all") {
                    return null;
                  }
                  return (
                    <mesh
                      key={r.id}
                      position={[r.x + r.w / 2 - cx, isUpperStairwell ? 0.04 : 0.12, r.y + r.h / 2 - cz]}
                      receiveShadow
                    >
                      <boxGeometry args={[r.w, isUpperStairwell ? 0.08 : 0.25, r.h]} />
                      <meshStandardMaterial
                        color={isUpperStairwell ? "#64748b" : r.type === "parking" ? "#94a3b8" : palette.floor}
                      />
                    </mesh>
                  );
                })}

                {/* Walls with Door/Window Cut-outs */}
                {walls.map((w, wi) => (
                  <WallWithOpenings
                    key={wi}
                    wall={w}
                    height={h}
                    doors={(fl.doors || []).filter((d) => d.wall === wi)}
                    windows={(fl.windows || []).filter((win) => win.wall === wi)}
                    palette={palette}
                    cx={cx}
                    cz={cz}
                  />
                ))}

                {/* Furniture */}
                {(fl.furniture || []).map((item, i) => (
                  <FurnitureMesh key={i} item={item} cx={cx} cz={cz} />
                ))}

                {/* Stairs */}
                {fl.stairs && <StaircaseMesh stairs={fl.stairs} height={h} palette={palette} cx={cx} cz={cz} />}

                {/* Lower-floor ceiling / open terrace slab where upper floor is recessed */}
                {activeFloorView === "all" && fIdx < floors.length - 1 && (fl.rooms || []).map((r) => {
                  if (r.type === "staircase") return null;
                  return (
                    <mesh
                      key={`ceil-${r.id}`}
                      position={[r.x + r.w / 2 - cx, h - 0.08, r.y + r.h / 2 - cz]}
                      receiveShadow
                    >
                      <boxGeometry args={[r.w + 0.1, 0.16, r.h + 0.1]} />
                      <meshStandardMaterial color={palette.roof} />
                    </mesh>
                  );
                })}

                {/* Removable Roof / Terrace Slab & Railings on Top Floor */}
                {showRoof && fIdx === floors.length - 1 && (fl.rooms || []).length > 0 && (
                  <group position={[0, h + 0.2, 0]}>
                    {fl.rooms
                      .filter((r) => r.type !== "balcony")
                      .map((r) => (
                        <mesh
                          key={`roof-${r.id}`}
                          position={[r.x + r.w / 2 - cx, 0, r.y + r.h / 2 - cz]}
                          castShadow
                          receiveShadow
                        >
                          <boxGeometry args={[r.w + 0.8, 0.45, r.h + 0.8]} />
                          <meshStandardMaterial color={palette.roof} />
                        </mesh>
                      ))}
                  </group>
                )}
              </group>
            );
          })}

          {(mode === "orbit" || mode === "top") && <OrbitControls ref={controlsRef} enableDamping />}
          <CameraController
            mode={mode}
            plan={plan}
            controlsRef={controlsRef}
            activeFloorView={activeFloorView}
            totalHeight={totalHeight}
          />
        </Canvas>
      </div>
    </div>
  );
}
