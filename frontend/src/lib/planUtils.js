export function getBuildableBox(plot) {
  const pw = Number(plot?.w || 30);
  const pd = Number(plot?.d || 50);
  const sb = plot?.setbacks || { f: 5, r: 4, l: 3, rt: 3 };
  const facing = String(plot?.facing || "E").toUpperCase();
  let top = sb.l, bottom = sb.rt, left = sb.r, right = sb.f;
  if (facing === "N") { top = sb.f; bottom = sb.r; left = sb.l; right = sb.rt; }
  else if (facing === "S") { top = sb.r; bottom = sb.f; left = sb.l; right = sb.rt; }
  else if (facing === "W") { top = sb.l; bottom = sb.rt; left = sb.f; right = sb.r; }
  return {
    x0: left,
    y0: top,
    x1: Math.max(left + 4, pw - right),
    y1: Math.max(top + 4, pd - bottom),
  };
}

export function rebuildWallsForFloor(floor) {
  const rooms = floor.rooms || [];
  if (!rooms.length) return { ...floor, walls: [] };
  const xs = [...new Set(rooms.flatMap((r) => [+r.x.toFixed(2), +(r.x + r.w).toFixed(2)]))].sort((a, b) => a - b);
  const ys = [...new Set(rooms.flatMap((r) => [+r.y.toFixed(2), +(r.y + r.h).toFixed(2)]))].sort((a, b) => a - b);

  const walls = [];
  const touchH = (x0, x1, y) => {
    const mx = (x0 + x1) / 2;
    return rooms.filter(
      (r) => mx >= r.x - 0.05 && mx <= r.x + r.w + 0.05 && (Math.abs(r.y - y) < 0.08 || Math.abs(r.y + r.h - y) < 0.08)
    );
  };
  const touchV = (x, y0, y1) => {
    const my = (y0 + y1) / 2;
    return rooms.filter(
      (r) => my >= r.y - 0.05 && my <= r.y + r.h + 0.05 && (Math.abs(r.x - x) < 0.08 || Math.abs(r.x + r.w - x) < 0.08)
    );
  };

  for (const y of ys) {
    for (let i = 0; i < xs.length - 1; i++) {
      if (xs[i + 1] - xs[i] < 0.4) continue;
      const owners = touchH(xs[i], xs[i + 1], y);
      if (owners.length) {
        const ext = owners.length === 1;
        walls.push({ x1: xs[i], y1: y, x2: xs[i + 1], y2: y, thick: ext ? 0.75 : 0.45, external: ext });
      }
    }
  }
  for (const x of xs) {
    for (let i = 0; i < ys.length - 1; i++) {
      if (ys[i + 1] - ys[i] < 0.4) continue;
      const owners = touchV(x, ys[i], ys[i + 1]);
      if (owners.length) {
        const ext = owners.length === 1;
        walls.push({ x1: x, y1: ys[i], x2: x, y2: ys[i + 1], thick: ext ? 0.75 : 0.45, external: ext });
      }
    }
  }

  const doors = (floor.doors || []).filter((d) => d.wall >= 0 && d.wall < walls.length);
  const windows = (floor.windows || []).filter((w) => w.wall >= 0 && w.wall < walls.length);
  return { ...floor, walls, doors, windows };
}

export const ROOM_COLORS = {
  living: "#fde6d8",
  dining: "#fef3c7",
  kitchen: "#fde68a",
  master_bedroom: "#dbeafe",
  bedroom: "#ede9fe",
  bathroom: "#cffafe",
  pooja: "#ffedd5",
  study: "#dcfce7",
  parking: "#e2e8f0",
  balcony: "#d1fae5",
  staircase: "#e2e8f0",
  corridor: "#f8fafc",
};
