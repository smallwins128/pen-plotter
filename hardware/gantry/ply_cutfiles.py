"""Cut files for the Etch ply parts (CAD run 9), in R13 Pillar's CNC format. One copy of each part; the shop nests.

    python3 hardware/gantry/ply_boards.py RUN6.html      # writes hardware/out/ply/parts2d.json
    python3 hardware/gantry/ply_cutfiles.py "hardware/cutfiles/2026-12-03 Etch ply v1"

Layers (Pillar's): CUT_OUTSIDE (red, tool outside), CUT_INSIDE (blue, tool inside), LABEL (reference, don't cut).
Round holes are written as true circles, everything else as closed polylines. Units mm, DXF R2010.
"""
import json, math, pathlib, sys, zipfile

import ezdxf
from shapely import wkt
from shapely.affinity import translate

HERE = pathlib.Path(__file__).resolve().parent
SRC = HERE.parent / "out" / "ply" / "parts2d.json"
ORDER = ["base_board", "shelf", "laptop_board", "end_plate"]
GAP = 80.0
LAYERS = [("CUT_OUTSIDE", 1), ("CUT_INSIDE", 5), ("LABEL", 2)]
SVG_COL = {"CUT_OUTSIDE": "#e00000", "CUT_INSIDE": "#0050e0", "LABEL": "#888888"}


def as_circle(coords):
    pts = coords[:-1]
    cx = sum(p[0] for p in pts) / len(pts); cy = sum(p[1] for p in pts) / len(pts)
    rs = [math.hypot(x - cx, y - cy) for x, y in pts]
    return (cx, cy, sum(rs) / len(rs)) if max(rs) - min(rs) < 0.01 and len(pts) > 16 else None


def entities(poly):
    yield "CUT_OUTSIDE", "poly", list(poly.exterior.coords)
    for ring in poly.interiors:
        c = as_circle(list(ring.coords))
        yield ("CUT_INSIDE", "circle", c) if c else ("CUT_INSIDE", "poly", list(ring.coords))


def main(out):
    out = pathlib.Path(out); out.mkdir(parents=True, exist_ok=True)
    src = json.loads(SRC.read_text())
    parts = []
    for name in ORDER:
        p = src[name]
        g = wkt.loads(p["wkt"])
        x0, y0, x1, y1 = g.bounds
        parts.append(dict(name=name, label=p["label"], qty=p["qty"], g=translate(g, -x0, -y0), w=x1 - x0, h=y1 - y0))

    def doc():
        d = ezdxf.new("R2010", setup=True); d.units = ezdxf.units.MM
        for n, c in LAYERS:
            d.layers.add(n, color=c)
        return d

    def put(msp, p, ox):
        for layer, kind, data in entities(p["g"]):
            if kind == "poly":
                msp.add_lwpolyline([(x + ox, y) for x, y in data], close=True, dxfattribs={"layer": layer})
            else:
                msp.add_circle((data[0] + ox, data[1]), data[2], dxfattribs={"layer": layer})
        msp.add_text(f"{p['label'].upper()}  x{p['qty']}  {p['w']:.0f} x {p['h']:.0f}", height=14,
                     dxfattribs={"layer": "LABEL"}).set_placement((ox, -30))

    files = []
    alld = doc(); am = alld.modelspace(); ox = 0.0
    for p in parts:
        d = doc(); put(d.modelspace(), p, 0.0)
        fn = out / f"{p['name']}_x{p['qty']}.dxf"; d.saveas(fn); files.append(fn)
        put(am, p, ox); ox += p["w"] + GAP
    fn = out / "parts-one-of-each.dxf"; alld.saveas(fn); files.append(fn)

    # SVG, same layout, mm units, y flipped so it reads like the DXF
    W = ox - GAP; H = max(p["h"] for p in parts)
    el = []; ox = 0.0
    for p in parts:
        for layer, kind, data in entities(p["g"]):
            col = SVG_COL[layer]
            if kind == "poly":
                d = "M" + " L".join(f"{x + ox:.3f},{H - y:.3f}" for x, y in data) + " Z"
                el.append(f'<path d="{d}" fill="none" stroke="{col}" stroke-width="0.3" data-layer="{layer}"/>')
            else:
                el.append(f'<circle cx="{data[0] + ox:.3f}" cy="{H - data[1]:.3f}" r="{data[2]:.3f}" fill="none" stroke="{col}" stroke-width="0.3" data-layer="{layer}"/>')
        el.append(f'<text x="{ox:.1f}" y="{H + 25:.1f}" font-size="14" font-family="sans-serif" fill="{SVG_COL["LABEL"]}">'
                  f'{p["label"].upper()} x{p["qty"]} {p["w"]:.0f} x {p["h"]:.0f}</text>')
        ox += p["w"] + GAP
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W:.1f}mm" height="{H + 40:.1f}mm" viewBox="0 0 {W:.1f} {H + 40:.1f}">'
           + "".join(el) + "</svg>")
    fn = out / "parts-one-of-each.svg"; fn.write_text(svg); files.append(fn)

    rows = "\n".join(f"  {p['label']:<14} x{p['qty']}   {p['w']:.0f} x {p['h']:.0f}" for p in parts)
    readme = f"""Etch pen plotter - ply parts, CNC cut files (add to the A1 stand order)
Units: millimetres. Material: 12 mm plywood, Allwin's own offcuts (one 3 x 4 ft sheet, one 13 x 66 in strip).
One copy of each part is drawn; please nest them on the two offcuts yourselves (quantities below).

FILES
  parts-one-of-each.dxf / .svg   - all four parts side by side, labelled
  <part>_x<qty>.dxf              - each part on its own

LAYERS
  CUT_OUTSIDE  (red)    through-cut, tool OUTSIDE the line
  CUT_INSIDE   (blue)   through-cut, tool INSIDE the line (screw holes and slots, all 6.5 mm wide)
  LABEL                 reference only - do NOT cut

PARTS
{rows}

NOTES
  All outer corners are rounded (R15 boards, R10 end plates). There are no slots for joints, so no dogbones.
  Every hole and slot is 6.5 mm wide: one pass of a 6.35 mm (1/4 in) bit.
  The base board is 1030 long: please cut it along the 1219 side of the 3 x 4 ft sheet.
  A compression or down-cut bit keeps the faces clean (the base board's top face is a drawing surface).
"""
    fn = out / "README.txt"; fn.write_text(readme); files.append(fn)
    z = out / f"{out.name}.zip"
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in files:
            zf.write(f, f.name)
    for f in files + [z]:
        print(f)


if __name__ == "__main__":
    main(sys.argv[1])
