"""Draw the synthetic placeholder pictures that the seed documents point at.

The seed documents reference step pictures and tool photos by path. Real plants use photographs;
these are simple vector drawings, so the repository ships no photos and every picture can be
regenerated. Run from the ``standard-work`` folder:

    uv run python scripts/make_seed_images.py          # write the pictures
    uv run python scripts/make_seed_images.py --check  # fail if one is missing or out of date

The script reads the documents. A picture a document names but this file cannot draw is an error,
and a picture on disk that no document names is reported.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable
from pathlib import Path

from standard_work.library import DocumentLibrary

ROOT = Path(__file__).resolve().parents[2] / "data" / "seed" / "documents"
W, H = 240, 160
INK, PAPER, STEEL, WARN, GOOD = "#2b2f3a", "#f7f9fc", "#c9d3e3", "#c0392b", "#1e7b4f"
ACCENT = "#d9731a"


def svg(inner: str, footer: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
        f'font-family="Arial, Helvetica, sans-serif">\n'
        f'<rect width="{W}" height="{H}" fill="{PAPER}"/>\n{inner}\n'
        f'<text x="6" y="{H - 6}" font-size="8" fill="#7a8394">{footer}</text>\n</svg>\n'
    )


def ring(cx: float, cy: float, r: float = 34, hole: float = 14, fill: str = STEEL) -> str:
    return (
        f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{fill}" stroke="{INK}" stroke-width="2"/>'
        f'<circle cx="{cx}" cy="{cy}" r="{hole}" fill="{PAPER}" stroke="{INK}" stroke-width="2"/>'
    )


def rect(x: float, y: float, w: float, h: float, fill: str = STEEL, stroke: str = INK) -> str:
    return (
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}" stroke="{stroke}" '
        f'stroke-width="2"/>'
    )


def line(x1: float, y1: float, x2: float, y2: float, color: str = INK, dash: str = "") -> str:
    extra = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="2.5"{extra}/>'


def text(
    x: float, y: float, s: str, color: str = INK, size: int = 11, anchor: str = "middle"
) -> str:
    return (
        f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" text-anchor="{anchor}">{s}</text>'
    )


def circle(
    cx: float, cy: float, r: float, fill: str = "none", stroke: str = INK, w: float = 2
) -> str:
    return (
        f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{w}"/>'
    )


def finger(x: float, y: float) -> str:
    return (
        f'<rect x="{x}" y="{y}" width="14" height="42" rx="7" fill="#f3c9a5" '
        f'stroke="#8a5a3c" stroke-width="2"/>'
    )


# --- scenes: each returns the drawing inside the 240 x 160 frame -------------------------------


def s_rings4() -> str:
    positions = [(90, 62), (150, 62), (90, 112), (150, 112)]
    return rect(55, 24, 130, 112, "#e3e8f1") + "".join(ring(x, y, 22, 8) for x, y in positions)


def s_fingers() -> str:
    return (
        rect(40, 96, 160, 36, STEEL)
        + finger(96, 50)
        + finger(120, 42)
        + line(60, 90, 180, 90, WARN, "6 4")
        + text(120, 30, "keep clear", WARN)
    )


def s_traveler() -> str:
    rows = "".join(line(48, 52 + 14 * i, 112, 52 + 14 * i, "#9aa3b5") for i in range(5))
    return (
        rect(40, 30, 80, 104, "#ffffff")
        + rows
        + text(80, 44, "RECIPE 12", INK, 9)
        + rect(136, 44, 70, 52, "#1d2733")
        + text(171, 76, "12", "#7de3a5", 22)
    )


def s_ok_reject() -> str:
    return (
        circle(75, 72, 36, "#fff", GOOD, 5)
        + circle(165, 72, 36, "#fff", WARN, 5)
        + line(147, 54, 183, 90, WARN)
        + line(183, 54, 147, 90, WARN)
        + text(75, 130, "OK", GOOD, 14)
        + text(165, 130, "reject", WARN, 14)
    )


def s_wipe() -> str:
    cloth = (
        '<rect x="70" y="52" width="100" height="26" rx="6" fill="#ffffff" stroke="#6b7385" '
        'stroke-width="2" transform="rotate(-18 120 65)"/>'
    )
    return ring(120, 84, 40, 15) + cloth + line(60, 122, 180, 122, ACCENT)


def s_flat() -> str:
    flat = (
        f'<circle cx="120" cy="84" r="36" fill="#bfe3cf" fill-opacity="0.65" stroke="{GOOD}" '
        f'stroke-width="2"/>'
    )
    return ring(120, 84, 42, 14) + flat + circle(120, 84, 16, "none", ACCENT)


def s_bands() -> str:
    arcs = "".join(
        f'<path d="M80 {y} Q120 {y - 16} 160 {y}" fill="none" stroke="{ACCENT}" stroke-width="3"/>'
        for y in (66, 82, 98)
    )
    return (
        circle(120, 78, 46, "#e8f1fb") + arcs + text(120, 140, "2 bands or fewer = pass", ACCENT, 9)
    )


def s_tray() -> str:
    cells = "".join(ring(62 + 38 * i, 56 + 44 * j, 15, 5) for i in range(4) for j in range(2))
    return rect(40, 28, 160, 104, "#e3e8f1") + cells


def s_door() -> str:
    return (
        rect(70, 16, 100, 104, "#dfe6ef")
        + rect(84, 30, 72, 58, "#9fb3c8")
        + rect(150, 98, 10, 16, GOOD, INK)
        + text(120, 138, "latched", GOOD, 10)
    )


def s_chart() -> str:
    curve = (
        '<polyline points="44,118 80,96 110,64 140,52 175,52 205,50" fill="none" '
        f'stroke="{ACCENT}" stroke-width="3"/>'
    )
    return (
        line(40, 126, 210, 126)
        + line(40, 126, 40, 26)
        + curve
        + line(40, 52, 210, 52, GOOD, "5 4")
        + text(205, 44, "setpoint", GOOD, 9, "end")
    )


def s_dial() -> str:
    ticks = "".join(
        line(120 + 40 * c, 82 + 40 * s, 120 + 46 * c, 82 + 46 * s)
        for c, s in ((0, -1), (1, 0), (-1, 0), (0, 1))
    )
    return circle(120, 82, 48, "#ffffff", INK, 3) + line(120, 82, 150, 52, WARN) + ticks


def s_label() -> str:
    bars = "".join(rect(60 + 6 * i, 86, 3 if i % 2 else 2, 34, INK, INK) for i in range(18))
    return rect(44, 30, 152, 104, "#ffffff") + text(120, 56, "PN EX-2001  QTY 20", INK, 11) + bars


def s_box() -> str:
    return (
        rect(50, 50, 120, 76, "#d9b98a", "#7a5a2e")
        + rect(50, 38, 120, 14, "#c9a574", "#7a5a2e")
        + rect(166, 62, 24, 30, "#ffffff")
    )


def s_wheel() -> str:
    directions = (
        (1, 0),
        (-1, 0),
        (0, 1),
        (0, -1),
        (0.7, 0.7),
        (-0.7, -0.7),
        (0.7, -0.7),
        (-0.7, 0.7),
    )
    spokes = "".join(line(120, 82, 120 + 44 * c, 82 + 44 * s, "#8793a8") for c, s in directions)
    return circle(120, 82, 52, "#e6c9a8", INK, 3) + spokes + circle(120, 82, 12, PAPER)


def s_arbor() -> str:
    return (
        rect(40, 70, 130, 24, "#aeb9ca") + rect(40, 56, 16, 52, "#8793a8") + ring(142, 82, 26, 10)
    )


def s_stand_clear() -> str:
    return (
        circle(150, 80, 48, "none", WARN, 3).replace("/>", ' stroke-dasharray="7 5"/>')
        + circle(52, 60, 12, "#f3c9a5", "#8a5a3c")
        + rect(40, 74, 24, 42, "#3d5a80", INK)
        + text(150, 140, "outside the wheel plane", WARN, 9)
    )


def s_points() -> str:
    cross = line(60, 82, 180, 82, ACCENT, "4 3") + line(120, 22, 120, 142, ACCENT, "4 3")
    return ring(120, 82, 46, 18) + cross + text(120, 18, "90", ACCENT, 10)


def s_probe() -> str:
    return (
        line(120, 20, 120, 92)
        + circle(120, 106, 22, "#e8eef7", INK, 3)
        + rect(86, 128, 68, 10, "#8793a8")
    )


def s_locators() -> str:
    dots = "".join(circle(x, y, 6, ACCENT, ACCENT) for x, y in ((120, 48), (82, 105), (158, 105)))
    return rect(50, 40, 140, 90, "#cfd7e6") + ring(120, 85, 30, 12, "#e8eef7") + dots


def s_report() -> str:
    rows = "".join(
        line(52, 62 + 13 * i, 140, 62 + 13 * i, "#9aa3b5") + circle(168, 62 + 13 * i, 4, GOOD, GOOD)
        for i in range(6)
    )
    return rect(40, 24, 160, 116, "#ffffff") + text(120, 44, "REPORT  EX-1001", INK, 11) + rows


def s_spring() -> str:
    points = " ".join(f"{60 + 10 * i},{70 if i % 2 else 100}" for i in range(15))
    coil = f'<polyline points="{points}" fill="none" stroke="#5b6b82" stroke-width="3"/>'
    return coil + rect(44, 112, 152, 12, STEEL)


def s_oring() -> str:
    return circle(120, 80, 44, "none", INK, 14) + circle(120, 80, 44, "none", ACCENT, 5).replace(
        "/>", ' stroke-dasharray="3 9"/>'
    )


def s_ring_seat() -> str:
    return rect(60, 100, 120, 30, "#aeb9ca") + ring(120, 72, 34, 12) + line(120, 22, 120, 50, WARN)


def s_two_hand() -> str:
    return (
        rect(40, 90, 160, 36, STEEL)
        + rect(48, 70, 28, 20, GOOD, INK)
        + rect(164, 70, 28, 20, GOOD, INK)
        + finger(55, 40)
        + finger(171, 40)
    )


def s_star() -> str:
    points = [(120, 38), (162, 110), (78, 110)]
    marks = "".join(
        circle(x, y, 9, ACCENT, ACCENT) + text(x, y + 4, str(n), "#fff", 11)
        for n, (x, y) in enumerate(points, start=1)
    )
    return circle(120, 82, 52, "none", INK) + marks


def s_clips() -> str:
    return rect(60, 60, 120, 40, "#cfd7e6") + "".join(
        rect(x, 52, 10, 56, ACCENT, INK) for x in (80, 115, 150)
    )


def s_basket() -> str:
    verticals = "".join(line(50 + 28 * i, 36, 50 + 28 * i, 130, "#8793a8") for i in range(6))
    horizontals = "".join(line(50, 36 + 24 * j, 190, 36 + 24 * j, "#8793a8") for j in range(5))
    return rect(50, 36, 140, 94, "#f4f4f4") + verticals + horizontals


def s_rails() -> str:
    return (
        rect(30, 108, 180, 10, "#8793a8")
        + rect(30, 128, 180, 10, "#8793a8")
        + rect(70, 56, 100, 44, "#e9e1d4")
        + line(120, 40, 120, 150, WARN, "5 4")
    )


def s_lifter() -> str:
    return (
        rect(60, 90, 120, 40, "#e9e1d4")
        + line(50, 90, 90, 40)
        + line(190, 90, 150, 40)
        + line(90, 40, 150, 40)
    )


def s_chip_brush() -> str:
    bristles = "".join(line(70 + 8 * i, 96, 70 + 8 * i, 112, "#6b7385") for i in range(10))
    return (
        rect(60, 74, 100, 22, "#b88a52", "#6d4c1f") + bristles + line(160, 85, 210, 62, "#6d4c1f")
    )


def s_screen() -> str:
    return (
        rect(40, 30, 160, 96, "#1d2733")
        + text(120, 78, "0.8 Pa", "#7de3a5", 22)
        + text(120, 104, "PASS", "#7de3a5", 12)
    )


def s_pins() -> str:
    pins = "".join(
        f'<rect x="{x}" y="64" width="8" height="38" fill="{ACCENT}" stroke="{INK}" stroke-width="2"/>'
        for x in (86, 150)
    )
    return rect(50, 100, 140, 24, "#aeb9ca") + pins + ring(118, 60, 26, 10)


def s_cylinder() -> str:
    ticks = "".join(line(112, 44 + 14 * i, 124, 44 + 14 * i) for i in range(6))
    return (
        rect(104, 38, 32, 92, "#ffffff")
        + rect(104, 88, 32, 42, "#9ec9ef")
        + ticks
        + line(120, 12, 120, 38, "#4a90d9")
        + text(176, 88, "30 s", ACCENT, 14)
    )


def s_turn() -> str:
    arrow = (
        f'<path d="M72 64 A52 52 0 0 1 168 64" fill="none" stroke="{ACCENT}" stroke-width="4"/>'
        f'<polygon points="168,80 158,62 180,62" fill="{ACCENT}"/>'
    )
    return (
        ring(120, 104, 32, 12)
        + line(120, 74, 120, 84, WARN)
        + arrow
        + text(120, 146, "mark, turn", ACCENT, 10)
    )


def s_stack() -> str:
    layers = "".join(
        rect(70, 108 - 20 * i, 100, 16, STEEL)
        + rect(64, 124 - 20 * i, 112, 4, "#d9b98a", "#7a5a2e")
        for i in range(3)
    )
    return layers + text(120, 146, "cardboard between rings", INK, 9)


# fmt: off
SCENES: dict[str, Callable[[], str]] = {
    "cylinder": s_cylinder, "turn": s_turn, "stack": s_stack,
    "rings4": s_rings4, "fingers": s_fingers, "traveler": s_traveler,
    "ok_reject": s_ok_reject, "wipe": s_wipe, "flat": s_flat, "bands": s_bands, "tray": s_tray,
    "door": s_door, "chart": s_chart, "dial": s_dial, "label": s_label, "box": s_box,
    "wheel": s_wheel, "arbor": s_arbor, "stand_clear": s_stand_clear, "points": s_points,
    "probe": s_probe, "locators": s_locators, "report": s_report, "spring": s_spring,
    "oring": s_oring, "ring_seat": s_ring_seat, "two_hand": s_two_hand, "star": s_star,
    "clips": s_clips, "basket": s_basket, "rails": s_rails, "lifter": s_lifter,
    "chip_brush": s_chip_brush, "screen": s_screen, "pins": s_pins,
}

# Which drawing each step picture uses. Keyed by the path under img/ without the extension.
STEP_SCENES: dict[str, str] = {
    "sw-lap-010/s01-1": "door", "sw-lap-010/s02-1": "cylinder", "sw-lap-010/s03-1": "rings4",
    "sw-lap-010/s03-2": "fingers", "sw-lap-010/s04-1": "traveler", "sw-lap-010/s05-1": "turn",
    "sw-lap-010/s06-1": "stack", "sw-lap-010/s07-1": "wipe", "sw-lap-010/s07-2": "ok_reject",
    "sw-lap-010/s08-1": "flat", "sw-lap-010/s08-2": "bands",
    "sw-asm-010/s01-1": "tray", "sw-asm-010/s02-1": "oring", "sw-asm-010/s03-1": "ring_seat",
    "sw-asm-010/s03-2": "two_hand", "sw-asm-010/s04-1": "spring", "sw-asm-010/s05-1": "star",
    "sw-asm-010/s06-1": "clips",
    "sw-grd-010/s01-1": "wheel", "sw-grd-010/s02-1": "arbor", "sw-grd-010/s03-1": "stand_clear",
    "sw-grd-010/s04-1": "points",
    "sw-htt-010/s02-1": "basket", "sw-htt-010/s03-1": "rails", "sw-htt-010/s04-1": "chart",
    "sw-htt-010/s05-1": "lifter",
    "sw-met-010/s01-1": "probe", "sw-met-010/s03-1": "locators", "sw-met-010/s05-1": "report",
    "sw-pkg-010/s01-1": "label", "sw-pkg-010/s02-1": "tray", "sw-pkg-010/s03-1": "box",
    "sw-pkg-010/s04-1": "label",
    "sw-trn-010/s02-1": "arbor", "sw-trn-010/s03-1": "door", "sw-trn-010/s04-1": "chip_brush",
    "sw-trn-010/s05-1": "dial",
    "sw-tst-010/s02-1": "pins", "sw-tst-010/s03-1": "door", "sw-tst-010/s04-1": "screen",
}
# fmt: on


def tool_photo(tool_id: str, name: str, gauge: bool) -> str:
    """A stand-in for a photo of a tool, fixture or gauge, labeled with its id."""
    if gauge:
        body = s_dial()
    elif tool_id.startswith("FX-"):
        holes = "".join(circle(x, 77, 9, PAPER) for x in (80, 120, 160))
        body = rect(50, 44, 140, 66, "#aeb9ca") + holes
    else:
        body = (
            line(70, 112, 160, 48, "#5b6b82")
            + circle(168, 42, 16, "none", "#5b6b82", 6)
            + rect(54, 108, 34, 14, "#b88a52", "#6d4c1f")
        )
    return body + text(120, 148, f"{tool_id} {name}", INK, 10)


def wanted() -> dict[str, str]:
    """Every picture the seed documents name: path under the documents folder -> SVG text."""
    library = DocumentLibrary(ROOT)
    out: dict[str, str] = {}
    problems: list[str] = []
    for doc in library.documents():
        for step in doc.steps:
            for image in step.images:
                key = image.src.removeprefix("img/").removesuffix(".svg")
                scene = STEP_SCENES.get(key)
                if scene is None or not image.src.endswith(".svg"):
                    problems.append(f"{doc.doc_id} {step.key}: no drawing for {image.src}")
                    continue
                label = f"{doc.doc_id} step {step.n}: placeholder picture"
                out[image.src] = svg(SCENES[scene](), label)
        for tool in doc.tools:
            if tool.image is None:
                continue
            if not tool.image.endswith(".svg"):
                problems.append(f"{doc.doc_id}: {tool.image} is not an svg")
                continue
            out[tool.image] = svg(tool_photo(tool.id, tool.name, tool.gauge), "placeholder photo")
    if problems:
        raise SystemExit("\n".join(problems))
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--check", action="store_true", help="fail if any picture differs")
    args = parser.parse_args()
    files = wanted()
    bad = 0
    for rel, content in sorted(files.items()):
        target = ROOT / rel
        current = target.read_text(encoding="utf-8") if target.exists() else None
        if current == content:
            continue
        if args.check:
            print(f"out of date: {rel}")
            bad += 1
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8", newline="\n")
            print(f"wrote {rel}")
    on_disk = {p.relative_to(ROOT).as_posix() for p in (ROOT / "img").rglob("*") if p.is_file()}
    for stale in sorted(on_disk - set(files)):
        print(f"not referenced by any document: {stale}")
        bad += 1
    print(f"{len(files)} pictures {'checked' if args.check else 'written or up to date'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
