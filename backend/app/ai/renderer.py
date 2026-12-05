import io
import math
from typing import Any
import matplotlib

matplotlib.use("Agg")
import matplotlib.patches as patches
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages

from app.ai.compliance import buildable_box

ROOM_FILLS = {
    "living": "#fff5ef",
    "dining": "#fef3c7",
    "kitchen": "#fde68a",
    "master_bedroom": "#e0f2fe",
    "bedroom": "#ede9fe",
    "bathroom": "#cffafe",
    "pooja": "#ffedd5",
    "study": "#dcfce7",
    "parking": "#e2e8f0",
    "balcony": "#d1fae5",
    "staircase": "#e2e8f0",
    "corridor": "#f8fafc",
}


def _draw_floor_axes(ax: plt.Axes, plan: dict[str, Any], floor_idx: int = 0, show_vastu: bool = False) -> None:
    plot = plan.get("plot", {})
    pw = float(plot.get("w", 30))
    pd = float(plot.get("d", 50))
    facing = str(plot.get("facing", "E"))
    floors = plan.get("floors", [])
    fl = floors[min(floor_idx, len(floors) - 1)] if floors else {"rooms": [], "walls": [], "doors": [], "windows": []}

    ax.set_facecolor("#f8fafc")
    # Plot boundary
    ax.add_patch(patches.Rectangle((0, 0), pw, pd, fill=True, facecolor="#ffffff", edgecolor="#334155", linewidth=1.8))

    # Buildable setback box
    bx0, by0, bx1, by1 = buildable_box(plot)
    ax.add_patch(
        patches.Rectangle(
            (bx0, by0),
            bx1 - bx0,
            by1 - by0,
            fill=False,
            edgecolor="#94a3b8",
            linestyle="--",
            linewidth=1.0,
        )
    )

    # Rooms
    for r in fl.get("rooms", []):
        fc = ROOM_FILLS.get(r.get("type", ""), "#f1f5f9")
        ax.add_patch(patches.Rectangle((r["x"], r["y"]), r["w"], r["h"], facecolor=fc, edgecolor="none", alpha=0.85))
        ax.text(
            r["x"] + r["w"] / 2.0,
            r["y"] + r["h"] / 2.0,
            f"{r['name']}\n{r['w']:.1f}'×{r['h']:.1f}' ({r['area']:.0f} sf)",
            ha="center",
            va="center",
            fontsize=6.5,
            color="#1e293b",
            fontweight="bold",
        )

    # Walls
    walls = fl.get("walls", [])
    for w in walls:
        lw = 3.2 if w.get("external") else 1.8
        ax.plot([w["x1"], w["x2"]], [w["y1"], w["y2"]], color="#0f172a", linewidth=lw, solid_capstyle="butt")

    # Doors
    for d in fl.get("doors", []):
        wi = int(d.get("wall", 0))
        if 0 <= wi < len(walls):
            w = walls[wi]
            px = w["x1"] + (w["x2"] - w["x1"]) * float(d.get("pos", 0.5))
            py = w["y1"] + (w["y2"] - w["y1"]) * float(d.get("pos", 0.5))
            ax.plot(px, py, marker="s", markersize=5, color="#e8734a")
            ax.text(px + 0.4, py + 0.4, d.get("mark", "D"), fontsize=5.5, color="#c2410c", fontweight="bold")

    # Windows
    for win in fl.get("windows", []):
        wi = int(win.get("wall", 0))
        if 0 <= wi < len(walls):
            w = walls[wi]
            px = w["x1"] + (w["x2"] - w["x1"]) * float(win.get("pos", 0.5))
            py = w["y1"] + (w["y2"] - w["y1"]) * float(win.get("pos", 0.5))
            ax.plot(px, py, marker="o", markersize=4.5, color="#0284c7")
            ax.text(px + 0.4, py - 0.5, win.get("mark", "W"), fontsize=5.5, color="#0369a1", fontweight="bold")

    # Stairs
    st = fl.get("stairs")
    if st:
        ax.add_patch(
            patches.Rectangle((st["x"], st["y"]), st["w"], st["h"], fill=True, facecolor="#e2e8f0", edgecolor="#475569", linewidth=1.0)
        )
        for s_i in range(1, 7):
            yy = st["y"] + (st["h"] / 7.0) * s_i
            ax.plot([st["x"], st["x"] + st["w"]], [yy, yy], color="#64748b", linewidth=0.6)
        ax.text(st["x"] + st["w"] / 2, st["y"] + st["h"] / 2, "UP", ha="center", va="center", fontsize=6, color="#0f172a")

    if show_vastu:
        for i in (1, 2):
            ax.plot([pw * i / 3.0, pw * i / 3.0], [0, pd], color="#e8734a", linestyle=":", linewidth=1.0, alpha=0.8)
            ax.plot([0, pw], [pd * i / 3.0, pd * i / 3.0], color="#e8734a", linestyle=":", linewidth=1.0, alpha=0.8)
        zones = [["NW", "N", "NE"], ["W", "C", "E"], ["SW", "S", "SE"]]
        for r_i in range(3):
            for c_i in range(3):
                ax.text(
                    pw * (c_i + 0.5) / 3.0,
                    pd * (r_i + 0.14) / 3.0,
                    zones[r_i][c_i],
                    ha="center",
                    va="center",
                    fontsize=8,
                    color="#e8734a",
                    alpha=0.85,
                    fontweight="bold",
                )

    # Dimensions & North arrow
    ax.set_xlim(-3, pw + 4)
    ax.set_ylim(pd + 3, -3)  # Top-down Y=0 at North
    ax.set_aspect("equal")
    ax.text(pw / 2, -1.3, f"{pw:.1f} ft (NORTH)", ha="center", fontsize=7.5, color="#334155", fontweight="bold")
    ax.text(-1.5, pd / 2, f"{pd:.1f} ft", va="center", rotation=90, fontsize=7.5, color="#334155", fontweight="bold")
    ax.text(pw + 1.5, 2.0, f"N ↑\nRoad: {facing}", fontsize=7, color="#e8734a", fontweight="bold")
    ax.axis("off")


def render_preview_png(plan: dict[str, Any], title: str = "ArchNova Floor Plan") -> bytes:
    fig, ax = plt.subplots(figsize=(7.5, 6.0), dpi=140)
    _draw_floor_axes(ax, plan, floor_idx=0, show_vastu=False)
    meta = plan.get("meta", {})
    ax.set_title(
        f"{title}  •  Score {meta.get('score', 0)}/100  •  Vastu {meta.get('vastu_score', 0)}/100",
        fontsize=10,
        fontweight="bold",
        color="#0f172a",
        pad=10,
    )
    buf = io.BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight", facecolor="#ffffff")
    plt.close(fig)
    buf.seek(0)
    return buf.read()


def render_export_pdf(
    plan: dict[str, Any],
    title: str,
    compliance: dict[str, Any],
    vastu: dict[str, Any],
    cost: dict[str, Any],
) -> bytes:
    buf = io.BytesIO()
    floors = plan.get("floors", [])
    plot = plan.get("plot", {})

    with PdfPages(buf) as pdf:
        # Sheet 1: A3 Architectural Plan + Room Schedule + Title Block
        fig = plt.figure(figsize=(16.54, 11.69))  # A3 Landscape
        fig.patch.set_facecolor("#ffffff")
        ax_plan = fig.add_axes([0.04, 0.12, 0.56, 0.80])
        _draw_floor_axes(ax_plan, plan, floor_idx=0, show_vastu=False)
        ax_plan.set_title(f"{title} — Ground Floor Plan (All Units in Feet)", fontsize=13, fontweight="bold")

        ax_info = fig.add_axes([0.63, 0.12, 0.34, 0.80])
        ax_info.axis("off")
        lines = [
            "ARCHNOVA ARCHITECTURAL SHEET A-101",
            f"Project: {title}",
            f"Plot: {plot.get('w')} × {plot.get('d')} ft  |  Facing: {plot.get('facing')}  |  Style: {plan.get('style')}",
            f"Floors: {len(floors)}  |  Built-Up: {compliance['metrics']['total_built_up']} sq ft",
            f"Ground Coverage: {compliance['metrics']['ground_coverage_pct']}%  |  FAR: {compliance['metrics']['far']}",
            f"AI Score: {plan.get('meta', {}).get('score', 0)}/100  |  Compliance: {compliance['score']}/100",
            f"Est. Cost: ₹{cost.get('total_inr', 0):,.0f}",
            "",
            "ROOM SCHEDULE:",
        ]
        for fl in floors:
            lines.append(f"  Floor {fl['level']} (Ht {fl['height']} ft):")
            for r in fl.get("rooms", []):
                lines.append(f"    • {r['name']:<20} {r['w']:.1f}' × {r['h']:.1f}' = {r['area']:.0f} sq ft")
        ax_info.text(0.0, 0.98, "\n".join(lines[:40]), va="top", family="monospace", fontsize=8.5, color="#0f172a")
        pdf.savefig(fig)
        plt.close(fig)

        # Sheet 2: Joinery Schedule (Doors & Windows drawn to scale)
        fig2 = plt.figure(figsize=(16.54, 11.69))
        fig2.patch.set_facecolor("#ffffff")
        ax2 = fig2.add_axes([0.05, 0.08, 0.90, 0.84])
        ax2.set_xlim(0, 100)
        ax2.set_ylim(0, 70)
        ax2.axis("off")
        ax2.text(0, 67, f"{title} — JOINERY SCHEDULE (DOORS & WINDOWS TO SCALE) — SHEET A-201", fontsize=13, fontweight="bold", color="#0f172a")

        items = []
        for fl in floors:
            for d in fl.get("doors", []):
                items.append(("Door", d.get("mark", "D"), float(d.get("w", 3.0)), float(d.get("h", 7.0)), f"Floor {fl['level']} ({d.get('swing', '')})"))
            for w in fl.get("windows", []):
                items.append(("Window", w.get("mark", "W"), float(w.get("w", 4.0)), float(w.get("h", 4.5)), f"Floor {fl['level']} Sill {w.get('sill', 3.0)}'"))

        col, row = 0, 0
        for kind, mark, iw, ih, note in items[:18]:
            ox = 3 + col * 16
            oy = 50 - row * 18
            scale = 2.0
            if kind == "Door":
                ax2.add_patch(patches.Rectangle((ox, oy), iw * scale, ih * scale, facecolor="#fed7aa", edgecolor="#9a3412", linewidth=1.4))
            else:
                ax2.add_patch(patches.Rectangle((ox, oy + 3), iw * scale, ih * scale, facecolor="#bae6fd", edgecolor="#0369a1", linewidth=1.4))
                ax2.plot([ox + (iw * scale) / 2, ox + (iw * scale) / 2], [oy + 3, oy + 3 + ih * scale], color="#0369a1", linewidth=0.8)
            ax2.text(ox, oy - 2.2, f"{mark}: {iw:.1f}'×{ih:.1f}'\n{note}", fontsize=7.5, color="#1e293b")
            col += 1
            if col >= 6:
                col = 0
                row += 1
        pdf.savefig(fig2)
        plt.close(fig2)

        # Sheet 3: Vastu Direction Sheet
        fig3 = plt.figure(figsize=(16.54, 11.69))
        fig3.patch.set_facecolor("#ffffff")
        ax_v = fig3.add_axes([0.04, 0.10, 0.56, 0.82])
        _draw_floor_axes(ax_v, plan, floor_idx=0, show_vastu=True)
        ax_v.set_title(f"{title} — Vastu Direction Analysis (Score: {vastu['score']}/100)", fontsize=13, fontweight="bold")

        ax_vt = fig3.add_axes([0.63, 0.10, 0.34, 0.82])
        ax_vt.axis("off")
        vlines = [
            "ARCHNOVA VASTU CHAKRA SHEET V-101",
            f"Overall Vastu Score: {vastu['score']}/100  |  Plot Facing: {vastu['facing']}",
            "",
            "ROOM ZONE MAPPING:",
        ]
        for rc in vastu.get("rooms", [])[:22]:
            vlines.append(f"  [{rc['status'].upper():<10}] F{rc['floor']} {rc['name']:<16} -> {rc['zone']} (Ideal: {','.join(rc['ideal_zones'][:2])})")
        vlines.append("")
        vlines.append("RECOMMENDATIONS:")
        for sug in vastu.get("suggestions", []):
            vlines.append(f"  • {sug}")
        ax_vt.text(0.0, 0.98, "\n".join(vlines), va="top", family="monospace", fontsize=8.5, color="#0f172a")
        pdf.savefig(fig3)
        plt.close(fig3)

    buf.seek(0)
    return buf.read()
