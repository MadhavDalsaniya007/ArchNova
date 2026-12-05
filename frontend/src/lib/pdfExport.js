import { jsPDF } from "jspdf";

export function exportPlanJsPDF(plan, title = "ArchNova Plan", compliance, vastu, cost) {
  const doc = new jsPDF({ orientation: "landscape", unit: "mm", format: "a3" });
  const pw = Number(plan.plot?.w || 30);
  const pd = Number(plan.plot?.d || 50);
  const floors = plan.floors || [];
  const fl = floors[0] || { rooms: [], walls: [], doors: [], windows: [] };

  // Sheet 1: Plan + Room Schedule
  doc.setFillColor(248, 250, 252);
  doc.rect(0, 0, 420, 297, "F");
  doc.setTextColor(15, 23, 42);
  doc.setFontSize(16);
  doc.text(`ARCHNOVA — ${title}`, 16, 18);
  doc.setFontSize(10);
  doc.setTextColor(100, 116, 139);
  doc.text(
    `Plot: ${pw} x ${pd} ft | Facing: ${plan.plot?.facing} | Style: ${plan.style} | Score: ${plan.meta?.score || 0}/100 | Vastu: ${vastu?.score || 0}/100`,
    16,
    25
  );

  // Draw plan box on left (max 220x230 mm)
  const scale = Math.min(210 / pw, 225 / pd);
  const ox = 20;
  const oy = 38;
  doc.setDrawColor(51, 65, 85);
  doc.setLineWidth(0.6);
  doc.rect(ox, oy, pw * scale, pd * scale);

  for (const r of fl.rooms || []) {
    doc.setFillColor(255, 245, 239);
    doc.rect(ox + r.x * scale, oy + r.y * scale, r.w * scale, r.h * scale, "F");
    doc.setTextColor(15, 23, 42);
    doc.setFontSize(7.5);
    doc.text(
      `${r.name}\n${r.w}'x${r.h}'`,
      ox + (r.x + r.w / 2) * scale,
      oy + (r.y + r.h / 2) * scale,
      { align: "center" }
    );
  }
  doc.setDrawColor(15, 23, 42);
  for (const w of fl.walls || []) {
    doc.setLineWidth(w.external ? 1.0 : 0.5);
    doc.line(ox + w.x1 * scale, oy + w.y1 * scale, ox + w.x2 * scale, oy + w.y2 * scale);
  }

  // Schedule on right
  let sy = 42;
  const sx = 255;
  doc.setFontSize(12);
  doc.setTextColor(232, 115, 74);
  doc.text("ROOM SCHEDULE & METRICS", sx, sy);
  sy += 8;
  doc.setFontSize(9.5);
  doc.setTextColor(15, 23, 42);
  if (compliance?.metrics) {
    doc.text(
      `Built-up: ${compliance.metrics.total_built_up} sq ft | Coverage: ${compliance.metrics.ground_coverage_pct}% | FAR: ${compliance.metrics.far}`,
      sx,
      sy
    );
    sy += 7;
  }
  if (cost) {
    doc.text(`Estimated Cost: ${cost.symbol || "INR "} ${Math.round(cost.total_cost || 0).toLocaleString()}`, sx, sy);
    sy += 10;
  }
  for (const fItem of floors) {
    doc.setFontSize(10);
    doc.text(`Floor ${fItem.level} (Height ${fItem.height} ft)`, sx, sy);
    sy += 6;
    doc.setFontSize(8.5);
    for (const r of fItem.rooms || []) {
      doc.text(`• ${r.name}: ${r.w}' × ${r.h}' (${r.area} sq ft)`, sx + 3, sy);
      sy += 5;
      if (sy > 275) break;
    }
    sy += 3;
  }

  // Sheet 2: Joinery Schedule
  doc.addPage("a3", "landscape");
  doc.setFontSize(15);
  doc.setTextColor(15, 23, 42);
  doc.text(`JOINERY SCHEDULE (DOORS & WINDOWS) — ${title}`, 16, 18);
  let jx = 20;
  let jy = 36;
  const items = [];
  for (const fItem of floors) {
    for (const d of fItem.doors || []) items.push({ kind: "Door", ...d, fl: fItem.level });
    for (const w of fItem.windows || []) items.push({ kind: "Window", ...w, fl: fItem.level });
  }
  items.slice(0, 18).forEach((it, idx) => {
    const bw = Math.min(28, (it.w || 3) * 5.5);
    const bh = Math.min(42, (it.h || 7) * 5.5);
    if (it.kind === "Door") doc.setFillColor(254, 215, 170);
    else doc.setFillColor(186, 230, 253);
    doc.rect(jx, jy, bw, bh, "FD");
    doc.setFontSize(8.5);
    doc.text(`${it.mark} (${it.kind})`, jx, jy + bh + 6);
    doc.text(`${it.w}'×${it.h}' | F${it.fl}`, jx, jy + bh + 11);
    jx += 55;
    if ((idx + 1) % 7 === 0) {
      jx = 20;
      jy += 68;
    }
  });

  // Sheet 3: Vastu Sheet
  doc.addPage("a3", "landscape");
  doc.setFontSize(15);
  doc.text(`VASTU SHASTRA DIRECTION SHEET — Score ${vastu?.score || 0}/100`, 16, 18);
  let vy = 34;
  doc.setFontSize(9.5);
  for (const rc of vastu?.rooms || []) {
    doc.text(
      `[${rc.status.toUpperCase()}] Floor ${rc.floor} ${rc.name} -> Zone ${rc.zone} (Ideal: ${(rc.ideal_zones || []).join(", ")})`,
      20,
      vy
    );
    vy += 6.5;
    if (vy > 260) break;
  }
  vy += 6;
  doc.setTextColor(232, 115, 74);
  doc.text("Suggestions:", 20, vy);
  vy += 6;
  doc.setTextColor(15, 23, 42);
  for (const s of vastu?.suggestions || []) {
    doc.text(`• ${s}`, 24, vy);
    vy += 6;
  }

  doc.save(`archnova-${title.toLowerCase().replace(/[^a-z0-9]+/g, "-")}.pdf`);
}
