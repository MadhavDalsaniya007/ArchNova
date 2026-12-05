import React, { useEffect, useRef, useState } from "react";
import { Stage, Layer, Rect, Line, Arc, Text, Group, Circle, Transformer } from "react-konva";
import {
  MousePointer,
  DoorOpen,
  AppWindow,
  Armchair,
  ArrowUpRight,
  Scissors,
  Combine,
  Trash2,
  Type,
  ZoomIn,
  ZoomOut,
  Magnet,
  Move,
} from "lucide-react";
import { getBuildableBox, rebuildWallsForFloor, ROOM_COLORS } from "../lib/planUtils";
import { formatArea, formatDim } from "../lib/units";

const PX_PER_FT = 13;

export default function Editor2D({
  plan,
  floorIdx,
  setFloorIdx,
  onChangePlan,
  readOnly = false,
  stageRefExternal,
}) {
  const containerRef = useRef(null);
  const trRef = useRef(null);
  const shapeRefs = useRef({});
  const internalStageRef = useRef(null);
  const stageRef = stageRefExternal || internalStageRef;

  const [size, setSize] = useState({ w: 720, h: 540 });
  const [scale, setScale] = useState(1);
  const [pos, setPos] = useState({ x: 50, y: 40 });
  const [tool, setTool] = useState("select");
  const [snapOn, setSnapOn] = useState(true);
  const [selectedId, setSelectedId] = useState(null);
  const [furnType, setFurnType] = useState("bed");
  const [stairType, setStairType] = useState("L");
  const [renameVal, setRenameVal] = useState("");

  useEffect(() => {
    if (!containerRef.current) return;
    const ro = new ResizeObserver((entries) => {
      const { width, height } = entries[0].contentRect;
      if (width > 50 && height > 50) {
        setSize({ w: width, h: height });
        const pw = (plan?.plot?.w || 30) * PX_PER_FT;
        const pd = (plan?.plot?.d || 50) * PX_PER_FT;
        const fit = Math.min((width - 80) / pw, (height - 80) / pd, 1.35);
        setScale(Math.max(0.35, +fit.toFixed(2)));
        setPos({
          x: Math.max(20, (width - pw * fit) / 2),
          y: Math.max(20, (height - pd * fit) / 2),
        });
      }
    });
    ro.observe(containerRef.current);
    return () => ro.disconnect();
  }, [plan?.plot?.w, plan?.plot?.d]);

  const floors = plan?.floors || [];
  const safeFloorIdx = Math.min(floorIdx, Math.max(0, floors.length - 1));
  const floor = floors[safeFloorIdx] || { rooms: [], walls: [], doors: [], windows: [], furniture: [] };
  const plot = plan?.plot || { w: 30, d: 50, unit: "ft", facing: "E" };
  const unit = plot.unit || "ft";
  const box = getBuildableBox(plot);

  const selectedRoom = (floor.rooms || []).find((r) => r.id === selectedId) || null;

  useEffect(() => {
    if (selectedRoom) setRenameVal(selectedRoom.name);
  }, [selectedId]);

  useEffect(() => {
    if (!trRef.current) return;
    if (selectedId && tool === "select" && !readOnly && shapeRefs.current[selectedId]) {
      trRef.current.nodes([shapeRefs.current[selectedId]]);
    } else {
      trRef.current.nodes([]);
    }
    trRef.current.getLayer()?.batchDraw();
  }, [selectedId, tool, safeFloorIdx, floor.rooms?.length, readOnly]);

  const snap = (ft) => (snapOn ? Math.round(ft * 2) / 2 : +ft.toFixed(2));

  const commitFloor = (updatedFloor) => {
    const rebuilt = rebuildWallsForFloor(updatedFloor);
    const nextFloors = floors.map((f, i) => (i === safeFloorIdx ? rebuilt : f));
    onChangePlan({ ...plan, floors: nextFloors });
  };

  const handleRoomDragEnd = (room, e) => {
    const nx = snap(e.target.x() / PX_PER_FT);
    const ny = snap(e.target.y() / PX_PER_FT);
    const nextRooms = floor.rooms.map((r) => (r.id === room.id ? { ...r, x: nx, y: ny } : r));
    commitFloor({ ...floor, rooms: nextRooms });
  };

  const handleRoomTransformEnd = (room, e) => {
    const node = e.target;
    const sx = node.scaleX();
    const sy = node.scaleY();
    node.scaleX(1);
    node.scaleY(1);
    const nx = snap(node.x() / PX_PER_FT);
    const ny = snap(node.y() / PX_PER_FT);
    const nw = Math.max(3, snap((room.w * PX_PER_FT * sx) / PX_PER_FT));
    const nh = Math.max(3, snap((room.h * PX_PER_FT * sy) / PX_PER_FT));
    const nextRooms = floor.rooms.map((r) =>
      r.id === room.id ? { ...r, x: nx, y: ny, w: nw, h: nh, area: +(nw * nh).toFixed(1) } : r
    );
    commitFloor({ ...floor, rooms: nextRooms });
  };

  const handleWallDragEnd = (wi, e) => {
    const w = floor.walls[wi];
    const dx = snap(e.target.x() / PX_PER_FT);
    const dy = snap(e.target.y() / PX_PER_FT);
    e.target.position({ x: 0, y: 0 });
    const isHoriz = Math.abs(w.y1 - w.y2) < 0.05;
    // Shift rooms touching this wall line
    const nextRooms = floor.rooms.map((r) => {
      if (isHoriz) {
        if (Math.abs(r.y - w.y1) < 0.1) {
          const nh = Math.max(3, +(r.h - dy).toFixed(2));
          return { ...r, y: +(r.y + dy).toFixed(2), h: nh, area: +(r.w * nh).toFixed(1) };
        }
        if (Math.abs(r.y + r.h - w.y1) < 0.1) {
          const nh = Math.max(3, +(r.h + dy).toFixed(2));
          return { ...r, h: nh, area: +(r.w * nh).toFixed(1) };
        }
      } else {
        if (Math.abs(r.x - w.x1) < 0.1) {
          const nw = Math.max(3, +(r.w - dx).toFixed(2));
          return { ...r, x: +(r.x + dx).toFixed(2), w: nw, area: +(nw * r.h).toFixed(1) };
        }
        if (Math.abs(r.x + r.w - w.x1) < 0.1) {
          const nw = Math.max(3, +(r.w + dx).toFixed(2));
          return { ...r, w: nw, area: +(nw * r.h).toFixed(1) };
        }
      }
      return r;
    });
    commitFloor({ ...floor, rooms: nextRooms });
  };

  const handleWallClick = (wi, e) => {
    if (readOnly) return;
    const w = floor.walls[wi];
    const st = stageRef.current;
    const pointer = st.getPointerPosition();
    const wx = (pointer.x - pos.x) / scale / PX_PER_FT;
    const wy = (pointer.y - pos.y) / scale / PX_PER_FT;
    const len = Math.hypot(w.x2 - w.x1, w.y2 - w.y1) || 1;
    const proj = ((wx - w.x1) * (w.x2 - w.x1) + (wy - w.y1) * (w.y2 - w.y1)) / (len * len);
    const pClamped = Math.max(0.18, Math.min(0.82, +proj.toFixed(2)));

    if (tool === "door") {
      const idx = (floor.doors?.length || 0) + 1;
      const doors = [
        ...(floor.doors || []),
        { id: `d${idx}`, mark: `D${idx}`, wall: wi, pos: pClamped, w: 3.0, h: 7.0, swing: "in-left" },
      ];
      onChangePlan({ ...plan, floors: floors.map((f, i) => (i === safeFloorIdx ? { ...f, doors } : f)) });
    } else if (tool === "window") {
      const idx = (floor.windows?.length || 0) + 1;
      const windows = [
        ...(floor.windows || []),
        { id: `w${idx}`, mark: `W${idx}`, wall: wi, pos: pClamped, w: 4.0, h: 4.5, sill: 3.0 },
      ];
      onChangePlan({ ...plan, floors: floors.map((f, i) => (i === safeFloorIdx ? { ...f, windows } : f)) });
    }
  };

  const handleStageClick = (e) => {
    if (readOnly) return;
    if (e.target === e.target.getStage()) setSelectedId(null);
    if (tool !== "furniture" && tool !== "stairs") return;

    const pointer = stageRef.current.getPointerPosition();
    const fx = snap((pointer.x - pos.x) / scale / PX_PER_FT);
    const fy = snap((pointer.y - pos.y) / scale / PX_PER_FT);

    if (tool === "furniture") {
      const furniture = [...(floor.furniture || []), { type: furnType, x: fx, y: fy, rot: 0 }];
      onChangePlan({
        ...plan,
        floors: floors.map((f, i) => (i === safeFloorIdx ? { ...f, furniture } : f)),
      });
    } else if (tool === "stairs") {
      const hFt = Number(floor.height || 10);
      const risers = Math.max(16, Math.ceil((hFt * 12) / 7.2));
      const sw = stairType === "spiral" ? 5.5 : stairType === "straight" ? 3.5 : 6.5;
      const sh = stairType === "spiral" ? 5.5 : stairType === "straight" ? 11.0 : 9.0;
      const stairs = { type: stairType, x: fx, y: fy, w: sw, h: sh, risers, tread: 10.5 };
      onChangePlan({
        ...plan,
        floors: floors.map((f, i) => (i === safeFloorIdx ? { ...f, stairs } : f)),
      });
    }
  };

  const splitSelected = () => {
    if (!selectedRoom) return;
    const nid = `r_${Date.now().toString().slice(-4)}`;
    const horiz = selectedRoom.w >= selectedRoom.h;
    const updated = floor.rooms.flatMap((r) => {
      if (r.id !== selectedRoom.id) return [r];
      if (horiz) {
        const hw = +(r.w / 2).toFixed(2);
        return [
          { ...r, w: hw, area: +(hw * r.h).toFixed(1) },
          {
            id: nid,
            type: "study",
            name: `${r.name} 2`,
            x: +(r.x + hw).toFixed(2),
            y: r.y,
            w: hw,
            h: r.h,
            area: +(hw * r.h).toFixed(1),
          },
        ];
      }
      const hh = +(r.h / 2).toFixed(2);
      return [
        { ...r, h: hh, area: +(r.w * hh).toFixed(1) },
        {
          id: nid,
          type: "study",
          name: `${r.name} 2`,
          x: r.x,
          y: +(r.y + hh).toFixed(2),
          w: r.w,
          h: hh,
          area: +(r.w * hh).toFixed(1),
        },
      ];
    });
    commitFloor({ ...floor, rooms: updated });
  };

  const mergeSelected = () => {
    if (!selectedRoom || floor.rooms.length < 2) return;
    const cx = selectedRoom.x + selectedRoom.w / 2;
    const cy = selectedRoom.y + selectedRoom.h / 2;
    const other = floor.rooms
      .filter((r) => r.id !== selectedRoom.id)
      .sort(
        (a, b) =>
          Math.hypot(a.x + a.w / 2 - cx, a.y + a.h / 2 - cy) -
          Math.hypot(b.x + b.w / 2 - cx, b.y + b.h / 2 - cy)
      )[0];
    if (!other) return;
    const nx = Math.min(selectedRoom.x, other.x);
    const ny = Math.min(selectedRoom.y, other.y);
    const nw = +(Math.max(selectedRoom.x + selectedRoom.w, other.x + other.w) - nx).toFixed(2);
    const nh = +(Math.max(selectedRoom.y + selectedRoom.h, other.y + other.h) - ny).toFixed(2);
    const nextRooms = floor.rooms
      .filter((r) => r.id !== other.id)
      .map((r) =>
        r.id === selectedRoom.id
          ? { ...r, x: nx, y: ny, w: nw, h: nh, area: +(nw * nh).toFixed(1), name: `${r.name} + ${other.name}` }
          : r
      );
    commitFloor({ ...floor, rooms: nextRooms });
  };

  const deleteSelected = () => {
    if (!selectedRoom || floor.rooms.length <= 1) return;
    commitFloor({ ...floor, rooms: floor.rooms.filter((r) => r.id !== selectedRoom.id) });
    setSelectedId(null);
  };

  const applyRename = () => {
    if (!selectedRoom || !renameVal.trim()) return;
    commitFloor({
      ...floor,
      rooms: floor.rooms.map((r) => (r.id === selectedRoom.id ? { ...r, name: renameVal.trim() } : r)),
    });
  };

  const gridLines = [];
  const step = 5;
  for (let gx = 0; gx <= plot.w; gx += step) {
    gridLines.push([gx * PX_PER_FT, 0, gx * PX_PER_FT, plot.d * PX_PER_FT]);
  }
  for (let gy = 0; gy <= plot.d; gy += step) {
    gridLines.push([0, gy * PX_PER_FT, plot.w * PX_PER_FT, gy * PX_PER_FT]);
  }

  return (
    <div className="flex flex-col h-full bg-slate-100 dark:bg-slate-950 select-none">
      {/* Toolbar */}
      <div className="flex flex-wrap items-center gap-1.5 px-3 py-2 border-b border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-xs">
        <div className="flex items-center gap-1 bg-slate-100 dark:bg-slate-800 p-0.5 rounded-lg">
          {floors.map((fl, i) => (
            <button
              key={fl.level}
              onClick={() => setFloorIdx(i)}
              className={`px-2.5 py-1 rounded-md font-medium ${
                safeFloorIdx === i
                  ? "bg-white dark:bg-slate-700 shadow-sm text-terracotta-500"
                  : "text-slate-500"
              }`}
            >
              {i === 0 ? "Ground" : i === 1 ? "First" : `Floor ${i}`}
            </button>
          ))}
        </div>

        {!readOnly && (
          <div className="flex flex-wrap items-center gap-1 ml-1">
            {[
              ["select", MousePointer, "Select / Move / Resize"],
              ["wall", Move, "Drag Walls"],
              ["door", DoorOpen, "Add Door"],
              ["window", AppWindow, "Add Window"],
              ["furniture", Armchair, "Add Furniture"],
              ["stairs", ArrowUpRight, "Place Stairs"],
            ].map(([id, Icon, label]) => (
              <button
                key={id}
                onClick={() => setTool(id)}
                title={label}
                className={`px-2 py-1 rounded-lg flex items-center gap-1 border transition ${
                  tool === id
                    ? "bg-terracotta-500 text-white border-terracotta-500"
                    : "border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
                }`}
              >
                <Icon className="w-3.5 h-3.5" />
                <span className="hidden sm:inline capitalize">{id}</span>
              </button>
            ))}

            {tool === "furniture" && (
              <select
                value={furnType}
                onChange={(e) => setFurnType(e.target.value)}
                className="px-2 py-1 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800"
              >
                <option value="bed">Bed</option>
                <option value="sofa">Sofa</option>
                <option value="dining_table">Dining Table</option>
                <option value="desk">Study Desk</option>
                <option value="wc">WC</option>
                <option value="car">Car</option>
              </select>
            )}

            {tool === "stairs" && (
              <select
                value={stairType}
                onChange={(e) => setStairType(e.target.value)}
                className="px-2 py-1 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800"
              >
                <option value="straight">Straight</option>
                <option value="L">L-Shaped</option>
                <option value="U">U-Shaped</option>
                <option value="spiral">Spiral</option>
              </select>
            )}
          </div>
        )}

        <div className="ml-auto flex items-center gap-1">
          <button
            onClick={() => setSnapOn(!snapOn)}
            title="Grid Snap (0.5 ft)"
            className={`p-1.5 rounded-lg border ${
              snapOn ? "border-terracotta-500 text-terracotta-500" : "border-slate-200 dark:border-slate-700"
            }`}
          >
            <Magnet className="w-3.5 h-3.5" />
          </button>
          <button
            onClick={() => setScale((s) => Math.min(2.5, +(s + 0.15).toFixed(2)))}
            className="p-1.5 rounded-lg border border-slate-200 dark:border-slate-700"
            title="Zoom In"
          >
            <ZoomIn className="w-3.5 h-3.5" />
          </button>
          <button
            onClick={() => setScale((s) => Math.max(0.3, +(s - 0.15).toFixed(2)))}
            className="p-1.5 rounded-lg border border-slate-200 dark:border-slate-700"
            title="Zoom Out"
          >
            <ZoomOut className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      {/* Selected Room Action Bar */}
      {!readOnly && selectedRoom && (
        <div className="flex flex-wrap items-center gap-2 px-3 py-1.5 bg-terracotta-50 dark:bg-terracotta-500/10 border-b border-terracotta-200 dark:border-terracotta-500/30 text-xs">
          <span className="font-semibold text-terracotta-600 dark:text-terracotta-400">
            {selectedRoom.name} ({formatDim(selectedRoom.w, unit)} × {formatDim(selectedRoom.h, unit)} · {formatArea(selectedRoom.area, unit)})
          </span>
          <div className="flex items-center gap-1">
            <input
              value={renameVal}
              onChange={(e) => setRenameVal(e.target.value)}
              className="px-2 py-0.5 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 w-32"
            />
            <button onClick={applyRename} className="px-2 py-0.5 rounded bg-slate-800 text-white flex items-center gap-1">
              <Type className="w-3 h-3" /> Rename
            </button>
          </div>
          <button onClick={splitSelected} className="px-2 py-0.5 rounded border border-slate-300 dark:border-slate-700 flex items-center gap-1 hover:bg-white dark:hover:bg-slate-800">
            <Scissors className="w-3 h-3" /> Split
          </button>
          <button onClick={mergeSelected} className="px-2 py-0.5 rounded border border-slate-300 dark:border-slate-700 flex items-center gap-1 hover:bg-white dark:hover:bg-slate-800">
            <Combine className="w-3 h-3" /> Merge Nearest
          </button>
          <button onClick={deleteSelected} className="px-2 py-0.5 rounded bg-rose-600 text-white flex items-center gap-1 ml-auto">
            <Trash2 className="w-3 h-3" /> Delete
          </button>
        </div>
      )}

      {/* Konva Canvas */}
      <div ref={containerRef} className="flex-1 relative overflow-hidden">
        <Stage
          ref={stageRef}
          width={size.w}
          height={size.h}
          scaleX={scale}
          scaleY={scale}
          x={pos.x}
          y={pos.y}
          draggable={tool === "select"}
          onDragEnd={(e) => {
            if (e.target === e.target.getStage()) setPos({ x: e.target.x(), y: e.target.y() });
          }}
          onWheel={(e) => {
            e.evt.preventDefault();
            const dir = e.evt.deltaY > 0 ? -0.08 : 0.08;
            setScale((s) => Math.max(0.3, Math.min(2.8, +(s + dir).toFixed(2))));
          }}
          onClick={handleStageClick}
        >
          <Layer>
            {/* Plot boundary */}
            <Rect
              x={0}
              y={0}
              width={plot.w * PX_PER_FT}
              height={plot.d * PX_PER_FT}
              fill="#ffffff"
              stroke="#334155"
              strokeWidth={2}
            />

            {/* Grid */}
            {gridLines.map((pts, i) => (
              <Line key={i} points={pts} stroke="#e2e8f0" strokeWidth={0.6} listening={false} />
            ))}

            {/* Setback dashed box */}
            <Rect
              x={box.x0 * PX_PER_FT}
              y={box.y0 * PX_PER_FT}
              width={(box.x1 - box.x0) * PX_PER_FT}
              height={(box.y1 - box.y0) * PX_PER_FT}
              stroke="#94a3b8"
              strokeWidth={1.2}
              dash={[6, 4]}
              listening={false}
            />

            {/* Rooms */}
            {(floor.rooms || []).map((r) => {
              const isSel = r.id === selectedId;
              return (
                <Group
                  key={r.id}
                  ref={(node) => {
                    if (node) shapeRefs.current[r.id] = node;
                  }}
                  x={r.x * PX_PER_FT}
                  y={r.y * PX_PER_FT}
                  width={r.w * PX_PER_FT}
                  height={r.h * PX_PER_FT}
                  draggable={!readOnly && tool === "select"}
                  onClick={(e) => {
                    e.cancelBubble = true;
                    setSelectedId(r.id);
                  }}
                  onDragEnd={(e) => handleRoomDragEnd(r, e)}
                  onTransformEnd={(e) => handleRoomTransformEnd(r, e)}
                >
                  <Rect
                    width={r.w * PX_PER_FT}
                    height={r.h * PX_PER_FT}
                    fill={ROOM_COLORS[r.type] || "#f1f5f9"}
                    stroke={isSel ? "#e8734a" : "#cbd5e1"}
                    strokeWidth={isSel ? 2 : 0.5}
                    opacity={0.92}
                  />
                  {r.type !== "staircase" && (
                    <Text
                      x={4}
                      y={(r.h * PX_PER_FT) / 2 - (r.type === "corridor" ? 6 : 16)}
                      width={Math.max(20, r.w * PX_PER_FT - 8)}
                      text={
                        r.type === "corridor"
                          ? r.name
                          : `${r.name}\n${formatDim(r.w, unit)} × ${formatDim(r.h, unit)}\n${formatArea(r.area, unit)}`
                      }
                      fontSize={r.type === "corridor" ? 8.5 : 9.5}
                      fontFamily="Inter, sans-serif"
                      fontStyle="bold"
                      fill={r.type === "corridor" ? "#64748b" : "#0f172a"}
                      align="center"
                      listening={false}
                    />
                  )}
                </Group>
              );
            })}

            {/* Furniture (subtle architectural outlines behind labels) */}
            {(floor.furniture || []).map((f, i) => (
              <Group key={i} x={f.x * PX_PER_FT} y={f.y * PX_PER_FT} rotation={f.rot || 0} opacity={0.42} listening={false}>
                <Rect
                  x={-(f.type === "car" ? 28 : f.type === "bed" ? 21 : 15)}
                  y={-(f.type === "car" ? 15 : f.type === "bed" ? 17 : 10)}
                  width={f.type === "car" ? 56 : f.type === "bed" ? 42 : 30}
                  height={f.type === "car" ? 30 : f.type === "bed" ? 34 : 20}
                  fill="rgba(15,23,42,0.08)"
                  stroke="#475569"
                  strokeWidth={0.8}
                  cornerRadius={3}
                />
              </Group>
            ))}

            {/* Stairs (architectural CAD tread symbol) */}
            {floor.stairs && (() => {
              const swPx = floor.stairs.w * PX_PER_FT;
              const shPx = floor.stairs.h * PX_PER_FT;
              const stype = floor.stairs.type || "L";
              const horiz = swPx > shPx;
              const treadLines = [];
              if (stype === "U") {
                const flights = 7;
                if (horiz) {
                  const landX = swPx * 0.72;
                  treadLines.push([0, shPx / 2, landX, shPx / 2]);
                  treadLines.push([landX, 0, landX, shPx]);
                  for (let k = 1; k < flights; k++) {
                    const lx = (landX / flights) * k;
                    treadLines.push([lx, 0, lx, shPx / 2]);
                    treadLines.push([lx, shPx / 2, lx, shPx]);
                  }
                } else {
                  const landY = shPx * 0.72;
                  treadLines.push([swPx / 2, 0, swPx / 2, landY]);
                  treadLines.push([0, landY, swPx, landY]);
                  for (let k = 1; k < flights; k++) {
                    const ly = (landY / flights) * k;
                    treadLines.push([0, ly, swPx / 2, ly]);
                    treadLines.push([swPx / 2, ly, swPx, ly]);
                  }
                }
              } else {
                const steps = 8;
                for (let k = 1; k < steps; k++) {
                  treadLines.push(
                    horiz
                      ? [(swPx / steps) * k, 0, (swPx / steps) * k, shPx]
                      : [0, (shPx / steps) * k, swPx, (shPx / steps) * k]
                  );
                }
              }
              return (
                <Group x={floor.stairs.x * PX_PER_FT} y={floor.stairs.y * PX_PER_FT} listening={false}>
                  <Rect width={swPx} height={shPx} fill="#e2e8f0" stroke="#334155" strokeWidth={1.2} />
                  {treadLines.map((pts, k) => (
                    <Line key={k} points={pts} stroke="#64748b" strokeWidth={0.8} />
                  ))}
                  <Rect x={3} y={3} width={Math.min(swPx - 6, 86)} height={22} fill="rgba(255,255,255,0.82)" cornerRadius={3} />
                  <Text
                    x={5}
                    y={5}
                    text={`STAIRS (${stype}) ↑ UP\n${floor.stairs.risers}R / ${floor.stairs.tread}"T`}
                    fontSize={7.5}
                    fill="#0f172a"
                    fontStyle="bold"
                  />
                </Group>
              );
            })()}

            {/* Wall Poché */}
            {(floor.walls || []).map((w, wi) => (
              <Line
                key={wi}
                points={[w.x1 * PX_PER_FT, w.y1 * PX_PER_FT, w.x2 * PX_PER_FT, w.y2 * PX_PER_FT]}
                stroke={tool === "wall" ? "#e8734a" : "#0f172a"}
                strokeWidth={(w.thick || 0.5) * PX_PER_FT * 0.9}
                lineCap="square"
                draggable={!readOnly && tool === "wall"}
                onDragEnd={(e) => handleWallDragEnd(wi, e)}
                onClick={(e) => {
                  e.cancelBubble = true;
                  handleWallClick(wi, e);
                }}
              />
            ))}

            {/* Doors + Swings */}
            {(floor.doors || []).map((d) => {
              const w = floor.walls?.[d.wall];
              if (!w) return null;
              const px = (w.x1 + (w.x2 - w.x1) * d.pos) * PX_PER_FT;
              const py = (w.y1 + (w.y2 - w.y1) * d.pos) * PX_PER_FT;
              const rad = (d.w || 3) * PX_PER_FT;
              const horiz = Math.abs(w.y1 - w.y2) < 0.05;
              return (
                <Group key={d.id} x={px} y={py} listening={false}>
                  <Arc innerRadius={0} outerRadius={rad} angle={90} rotation={horiz ? 0 : 90} fill="rgba(232,115,74,0.18)" stroke="#e8734a" strokeWidth={1.2} />
                  <Text x={4} y={4} text={d.mark} fontSize={8.5} fill="#c2410c" fontStyle="bold" />
                </Group>
              );
            })}

            {/* Windows */}
            {(floor.windows || []).map((win) => {
              const w = floor.walls?.[win.wall];
              if (!w) return null;
              const px = (w.x1 + (w.x2 - w.x1) * win.pos) * PX_PER_FT;
              const py = (w.y1 + (w.y2 - w.y1) * win.pos) * PX_PER_FT;
              const horiz = Math.abs(w.y1 - w.y2) < 0.05;
              const len = (win.w || 4) * PX_PER_FT;
              return (
                <Group key={win.id} x={px} y={py} listening={false}>
                  <Rect
                    x={horiz ? -len / 2 : -4}
                    y={horiz ? -4 : -len / 2}
                    width={horiz ? len : 8}
                    height={horiz ? 8 : len}
                    fill="#bae6fd"
                    stroke="#0284c7"
                    strokeWidth={1.2}
                  />
                  <Text x={5} y={-10} text={win.mark} fontSize={8} fill="#0369a1" fontStyle="bold" />
                </Group>
              );
            })}

            {/* Live Plot Dimensions & North Compass */}
            <Text
              x={(plot.w * PX_PER_FT) / 2 - 40}
              y={-18}
              text={`${formatDim(plot.w, unit)} (NORTH)`}
              fontSize={11}
              fontStyle="bold"
              fill="#334155"
              listening={false}
            />
            <Text
              x={-22}
              y={(plot.d * PX_PER_FT) / 2}
              rotation={-90}
              text={formatDim(plot.d, unit)}
              fontSize={11}
              fontStyle="bold"
              fill="#334155"
              listening={false}
            />
            <Group x={plot.w * PX_PER_FT + 26} y={24} listening={false}>
              <Circle radius={16} fill="#ffffff" stroke="#e8734a" strokeWidth={1.5} />
              <Text x={-5} y={-12} text="N" fontSize={11} fontStyle="bold" fill="#e8734a" />
              <Text x={-16} y={22} text={`Road: ${plot.facing}`} fontSize={9} fill="#475569" />
            </Group>

            <Transformer
              ref={trRef}
              rotateEnabled={false}
              borderStroke="#e8734a"
              anchorStroke="#e8734a"
              anchorSize={7}
              boundBoxFunc={(oldBox, newBox) => (newBox.width < 36 || newBox.height < 36 ? oldBox : newBox)}
            />
          </Layer>
        </Stage>
      </div>
    </div>
  );
}
