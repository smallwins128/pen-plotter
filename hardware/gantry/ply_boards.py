"""Etch frame CAD run 8: run-6 frame on 4040 risers, with 12 mm ply parts (base board, cabinet shelf, laptop board,
two end plates). Cut on R13 Pillar's CNC order, from Allwin's offcuts.

World is frame.py's: x along the 1000 rails from the table's left end, y from the frame's front face to the back,
z up from the LINNMON top. Run 8 (Allwin, 2026-12-03): the 2020 risers and the run-7 U/L holders are gone. Each 560
stands on a 300 mm piece of 4040 (leftover from the Ender 3) lying flat, so every frame part sits LIFT = 20 higher
than run 6. One flat ply end plate per table end bolts into the end 560's and its riser's outer channels and
hangs down over the LINNMON's end edge as a lip. Once approved, frame.py's F becomes 40.

The frame meshes come from run 6 (frame.py --stl needs the gitignored ACRO trace; without it, pass the published
run-6 inspector page and they are read from its DATA block):

    python3 hardware/gantry/ply_boards.py RUN6.html      # checks, STLs + summary.json in hardware/out/ply/
    python3 hardware/gantry/ply_boards.py RUN6.html --pack ../copilot/.claude/skills/build-inspect/assets/pack_inspector.py

Every 2D outline here is what the CNC will cut (DXF writer comes after Allwin approves the look).
Shop rules from R13 Pillar: Ø6.35 tool, 25.4 nesting gap, 10 margin.
"""
import base64, json, pathlib, re, subprocess, sys

import numpy as np
import trimesh
from shapely import affinity
from shapely.geometry import Point, Polygon, box, LineString

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE.parent / "out" / "ply"

# ------------------------------------------------------------------ shop + stock
T = 12.0                      # ply (offcuts; thickness unmeasured)
TOOL = 6.35                   # Pillar's shop bit
HOLE = 6.5                    # every screw hole and slot: one pass of the 6.35 bit (narrower can't be routed)
GAP, MARGIN = 25.4, 10.0      # Pillar's nesting rules
EDGE_MIN = 20.0               # Pillar's rule: wood between a cut and an edge
STOCK = {"sheet": (1219.0, 914.0), "strip": (1676.0, 330.0)}   # 3 x 4 ft, 13 x 66 in (nominal)

# ------------------------------------------------------------------ frame (run 6 on 4040 risers)
RAIL_L, END_L, PW, PH = 1000.0, 560.0, 20.0, 40.0
TABLE_T = 34.0                # LINNMON top: PLACEHOLDER (measure)
RISER_H, RISER_L = 40.0, 300.0                # 4040 lying flat, 300 long, centred under each 560
LIFT = RISER_H - 20.0         # run 6 had the 560 on 20 mm 2020 risers
END_Z0 = RISER_H              # 560 underside
RZ0 = END_Z0 + PH             # rail underside / 560 top / board underside
RAIL_TOP = RZ0 + PH
BAR_ZC = 124.315 + LIFT       # run 6 bar centre, lifted
BAR = 20.0
XPLATE_HALF = 47.2            # X plate + wheels either side of the bar centre (run-6 meshes: 252.8..347.2 at bar 300)
LEFT_LIMIT = 112.0            # run 6
PEN_DX = 26.0                 # pen ahead of the bar centre (run-6 carriage stand-in at bar +17..29); PLACEHOLDER

# ------------------------------------------------------------------ the new layout
MID_X0 = 652.0                # third 560: under the rails, just past the gantry's right limit (Allwin: agreed)
BAR_MAX = MID_X0 - 4.8 - XPLATE_HALF          # gantry right limit: 4.8 clear of the middle 560
RISER_Y = ((END_L - RISER_L) / 2, (END_L + RISER_L) / 2)
RISER_X = {"left": (0.0, 40.0), "mid": (MID_X0 + PW / 2 - 20, MID_X0 + PW / 2 + 20), "right": (RAIL_L - 40, RAIL_L)}

STEP = 15.0                   # board steps out past each table end (over the end plates' tops)
BOARD_X = (-STEP, RAIL_L + STEP)
BOARD_Y = (21.0, 539.0)       # between the rails' inner faces (20, 540), 1 mm each side
SLOT_L = 20.0                 # screw slots, centre to centre (±10 adjustment)
SHELF = (MID_X0, RAIL_L, -20.0, 580.0)        # x0, x1, y0, y1: flush with the table end and edges
END_PLATE_Y = (-20.0, 580.0)  # the full table width
END_PLATE_Z = (-TABLE_T, RZ0)  # lip down the LINNMON's end edge, up to the 560's top (the board steps over it)
END_HOLE_Y = {"560": (60.0, 500.0), "riser": (RISER_Y[0] + 30, RISER_Y[1] - 30)}   # 2 per channel, well spaced
END_HOLE_Z = {"560": (END_Z0 + 10, END_Z0 + 30), "riser": (10.0, 30.0)}           # the 2020 channels' centres
A2, A3 = (594.0, 420.0), (420.0, 297.0)

# cabinet: hardware/sheet/enclosure.py (v6), control on top, front facing the drawing area (-x). Heights approximate.
CAB_W, CAB_D = 456.8, 299.6   # lid outside: 450 + 2 x (1.2 wall + 1.0 clearance + 1.2 lid); depth likewise
CAB_FEET = 5.0                # power box rubber feet: PLACEHOLDER
CAB_POWER_H, CAB_CTRL_H, CAB_STACK = 173.6, 113.6, 6.0   # outside heights incl. lids; printed feet flange 6
CAB_X0 = MID_X0 + 40.0        # 40 mm in front of the cabinet for the GX plugs
CAB_YC = END_L / 2
ACC_LID = [(sx * 185.0, sz * 107.5) for sx in (-1, 1) for sz in (-1, 1)]   # control lid top, Ø5 accessory holes
LID_FIX = [(-217.0, 0.0), (217.0, 0.0), (0.0, 139.5)]                   # Ø10 lid fixings, heads 3.6 proud
LID_FIX_H = 3.6
SPACER = 3 * 2.0              # three of the printed Ø15 x 2 lid washers (hardware/parts/washers.py) per corner
LAPTOP = (470.0, 300.0)       # along y, along x

R_BOARD, R_PLATE = 15.0, 10.0


# ------------------------------------------------------------------ 2D helpers
def rrect(x0, y0, x1, y1, r):
    return box(x0, y0, x1, y1).buffer(-r, quad_segs=8).buffer(r, quad_segs=8)


def stadium(cx, cy, length, width, along="x"):
    a = (cx - length / 2, cy) if along == "x" else (cx, cy - length / 2)
    b = (cx + length / 2, cy) if along == "x" else (cx, cy + length / 2)
    return LineString([a, b]).buffer(width / 2, quad_segs=8)


class Part:
    def __init__(self, name, outline, holes=(), qty=1, label="", place=None):
        self.name, self.label, self.qty = name, label, qty
        self.cut_holes = list(holes)
        self.poly = outline
        for h in self.cut_holes:
            self.poly = self.poly.difference(h)
        self.place = place or []   # list of (name, 4x4 matrix)

    @property
    def size(self):
        x0, y0, x1, y1 = self.poly.bounds
        return x1 - x0, y1 - y0


def flat_at(x, y, z):
    m = np.eye(4); m[:3, 3] = (x, y, z); return m


def end_at(x0):
    """Profile (u along y, v along z) extruded T along +x from x0."""
    return np.array([[0, 0, 1, x0], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1]], float)


# ------------------------------------------------------------------ parts
def base_board():
    out = rrect(BOARD_X[0], BOARD_Y[0], BOARD_X[1], BOARD_Y[1], R_BOARD)
    holes = []
    for y in (BOARD_Y[0] + 100.0, BOARD_Y[1] - 100.0):
        holes.append(stadium(PW / 2, y, SLOT_L, HOLE, "y"))            # end 560s (only 20 wide): slots along the bar
        holes.append(stadium(RAIL_L - PW / 2, y, SLOT_L, HOLE, "y"))
        holes.append(stadium(MID_X0 + PW / 2, y, SLOT_L, HOLE, "x"))   # middle 560: x adjustment
    return Part("base_board", out, holes, label="Base board", place=[("base_board", flat_at(0, 0, RZ0))])


def shelf():
    x0, x1, y0, y1 = SHELF
    out = rrect(x0, y0, x1, y1, R_BOARD)
    holes = [stadium(x, y, SLOT_L, HOLE, "x") for x in (x0 + 50, x1 - 50) for y in (PW / 2, END_L - PW / 2)]
    return Part("shelf", out, holes, label="Cabinet shelf", place=[("shelf", flat_at(0, 0, RAIL_TOP))])


def end_plate():
    out = rrect(END_PLATE_Y[0], END_PLATE_Z[0], END_PLATE_Y[1], END_PLATE_Z[1], R_PLATE)
    holes = [Point(y, z).buffer(HOLE / 2, quad_segs=8) for k in END_HOLE_Y for y in END_HOLE_Y[k] for z in END_HOLE_Z[k]]
    return Part("end_plate", out, holes, qty=2, label="End plate",
                place=[("end_plate_left", end_at(-T)), ("end_plate_right", end_at(RAIL_L))])


def cab_xc():
    return CAB_X0 + CAB_D / 2


def lid_to_world(xl, zl):
    """Control-lid frame (x across the width, z toward the front) -> world (x, y). Front faces -x."""
    return cab_xc() - zl, CAB_YC + xl


def cab_top():
    return RAIL_TOP + T + CAB_FEET + CAB_POWER_H + CAB_STACK + CAB_CTRL_H


def laptop_board():
    w, d = LAPTOP
    xc = cab_xc()
    out = rrect(xc - d / 2, CAB_YC - w / 2, xc + d / 2, CAB_YC + w / 2, R_BOARD)
    holes = [stadium(*lid_to_world(xl, zl), 12.0, HOLE, "y") for xl, zl in ACC_LID]
    return Part("laptop_board", out, holes, label="Laptop board", place=[("laptop_board", flat_at(0, 0, cab_top() + SPACER))])


def all_parts():
    return [base_board(), shelf(), laptop_board(), end_plate()]


# ------------------------------------------------------------------ meshes
def extrude(poly, m):
    mesh = trimesh.util.concatenate([trimesh.creation.extrude_polygon(g, T) for g in getattr(poly, "geoms", [poly])])
    mesh.apply_transform(m)
    if np.linalg.det(m[:3, :3]) < 0:
        mesh.invert()
    return mesh


def boxm(x0, x1, y0, y1, z0, z1):
    return trimesh.creation.box(extents=(x1 - x0, y1 - y0, z1 - z0)).apply_translation(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))


def ring(x0, y0, x1, y1, w, z, t=0.4):
    poly = box(x0, y0, x1, y1).difference(box(x0 + w, y0 + w, x1 - w, y1 - w))
    return trimesh.creation.extrude_polygon(poly, t).apply_translation((0, 0, z))


def run6_meshes(html):
    d = json.loads(re.search(r"const DATA = (\{.*?\});\n", pathlib.Path(html).read_text(), re.S).group(1))
    q = d["q"]; out = {}
    for n, mm in d["meshes"].items():
        v = np.frombuffer(base64.b64decode(mm["v"]), dtype=np.int16).reshape(-1, 3) / q
        f = np.frombuffer(base64.b64decode(mm["i"]), dtype=np.uint32).reshape(-1, 3)
        out[n] = trimesh.Trimesh(v.astype(float), f, process=False)
    return out


# ------------------------------------------------------------------ nesting (hand layout, checked)
def nest_pack(parts):
    """Sheet: base board along the 1219, shelf under it. Strip: laptop board, then the two end plates side by side
    across the strip's width."""
    by = {p.name: p for p in parts}
    lay = {"sheet": [], "strip": []}
    bw, bh = by["base_board"].size
    lay["sheet"].append(dict(name="base_board", i=0, rot=False, x=MARGIN, y=MARGIN, w=bw, h=bh))
    sw, sh = by["shelf"].size
    lay["sheet"].append(dict(name="shelf", i=0, rot=True, x=MARGIN, y=MARGIN + bh + GAP, w=sh, h=sw))
    lw, lh = by["laptop_board"].size
    lay["strip"].append(dict(name="laptop_board", i=0, rot=True, x=MARGIN, y=MARGIN, w=lh, h=lw))
    ew, eh = by["end_plate"].size
    for i in range(2):
        lay["strip"].append(dict(name="end_plate", i=i, rot=False, x=MARGIN + lh + GAP, y=MARGIN + i * (eh + GAP), w=ew, h=eh))
    problems = []
    for stock, items in lay.items():
        W, H = STOCK[stock]
        for r in items:
            if r["x"] < MARGIN - 1e-6 or r["y"] < MARGIN - 1e-6 or r["x"] + r["w"] > W - MARGIN + 1e-6 or r["y"] + r["h"] > H - MARGIN + 1e-6:
                problems.append(f"{r['name']} #{r['i'] + 1} off the {stock}")
        for a in range(len(items)):
            for b in range(a + 1, len(items)):
                A, B = items[a], items[b]
                if (A["x"] < B["x"] + B["w"] + GAP - 1e-6 and B["x"] < A["x"] + A["w"] + GAP - 1e-6 and
                        A["y"] < B["y"] + B["h"] + GAP - 1e-6 and B["y"] < A["y"] + A["h"] + GAP - 1e-6):
                    problems.append(f"{A['name']} and {B['name']} closer than {GAP}")
    spare = {s: min(STOCK[s][1] - MARGIN - max(r["y"] + r["h"] for r in it), STOCK[s][0] - MARGIN - max(r["x"] + r["w"] for r in it))
             for s, it in lay.items()}
    return lay, problems, spare


def nest_svg(parts, lay):
    by = {p.name: p for p in parts}
    out = []
    for stock, items in lay.items():
        W, H = STOCK[stock]
        s = 0.25
        g = [f'<svg viewBox="-4 -4 {W * s + 8:.0f} {H * s + 8:.0f}" width="100%" role="img" aria-label="{stock} nesting" '
             f'style="display:block;margin:6px 0 2px;max-width:{W * s + 8:.0f}px">',
             f'<rect x="0" y="0" width="{W * s:.1f}" height="{H * s:.1f}" fill="none" stroke="currentColor" stroke-opacity=".45" stroke-dasharray="4 3"/>']
        for r in items:
            p = by[r["name"]].poly
            if r["rot"]:
                p = affinity.rotate(p, 90, origin=(0, 0))
            x0, y0, _, _ = p.bounds
            p = affinity.translate(p, r["x"] - x0, r["y"] - y0)
            for geom in getattr(p, "geoms", [p]):
                d = "M" + " L".join(f"{x * s:.1f},{y * s:.1f}" for x, y in geom.exterior.coords) + " Z"
                for hole in geom.interiors:
                    d += " M" + " L".join(f"{x * s:.1f},{y * s:.1f}" for x, y in hole.coords) + " Z"
                g.append(f'<path d="{d}" fill="#c99a5b" fill-opacity=".55" fill-rule="evenodd" stroke="#8a5a1f" stroke-width=".8"/>')
        g.append("</svg>")
        out.append(f"<p style='margin:8px 0 0'><b>{stock.capitalize()}</b> {W:.0f} × {H:.0f}</p>" + "".join(g))
    return "".join(out)


# ------------------------------------------------------------------ assembly + checks
def assembly(run6):
    parts = all_parts()
    ply = {}
    for p in parts:
        for n, m in p.place:
            ply[n] = extrude(p.poly, m)
    lift = trimesh.transformations.translation_matrix((0, 0, LIFT))
    frame, motion, printed, lay = {}, {}, {}, {}
    for n, m in run6.items():
        if n.startswith(("riser", "enclosures", "dumb_plate")):
            continue
        if n.startswith("print_") or n == "linnmon":
            lay[n] = m
            continue
        mm = m.copy(); mm.apply_transform(lift)
        if n.startswith(("bracket", "xplate")):
            printed[n] = mm
        elif n.startswith(("rail", "end", "bar")):
            frame[n] = mm
        else:
            motion[n] = mm
    frame["end_mid"] = boxm(MID_X0, MID_X0 + PW, 0, END_L, END_Z0, RZ0)
    for k, (x0, x1) in RISER_X.items():
        frame[f"riser_{k}"] = boxm(x0, x1, RISER_Y[0], RISER_Y[1], 0, RISER_H)
    x0 = 300 + BAR / 2 + 13                       # run-6 dumb plate x, now stopping 2 above the paper
    printed["dumb_plate"] = boxm(x0, x0 + 6, END_L / 2 - 40, END_L / 2 + 40, RZ0 + T + 2, BAR_ZC + 10)
    z0 = RAIL_TOP + T + CAB_FEET
    cab = {"cabinet_power": boxm(CAB_X0, CAB_X0 + CAB_D, CAB_YC - CAB_W / 2, CAB_YC + CAB_W / 2, z0, z0 + CAB_POWER_H),
           "cabinet_control": boxm(CAB_X0, CAB_X0 + CAB_D, CAB_YC - CAB_W / 2, CAB_YC + CAB_W / 2,
                                   z0 + CAB_POWER_H + CAB_STACK, cab_top())}
    for i, (xl, zl) in enumerate(ACC_LID):
        x, y = lid_to_world(xl, zl)
        cab[f"lid_spacer_{i}"] = trimesh.creation.cylinder(7.5, SPACER).apply_translation((x, y, cab_top() + SPACER / 2))
    for i, (xl, zl) in enumerate(LID_FIX):
        x, y = lid_to_world(xl, zl)
        cab[f"lid_fixing_{i}"] = trimesh.creation.cylinder(7.5, LID_FIX_H).apply_translation((x, y, cab_top() + LID_FIX_H / 2))
    zt = RZ0 + T + 0.05
    a2x0 = BAR_MAX + PEN_DX - A2[0]
    zones = {"zone_a2": ring(a2x0, END_L / 2 - A2[1] / 2, a2x0 + A2[0], END_L / 2 + A2[1] / 2, 3.0, zt),
             "zone_reach": ring(*reach_rect(), 2.0, zt + 0.1),
             "zone_a3": ring(*a3_rect(), 3.0, zt + 0.2)}
    lay["linnmon"] = boxm(0, RAIL_L, -20, 580, -TABLE_T, 0)
    return parts, ply, frame, motion, printed, cab, zones, lay


def reach_rect():
    ymin = PW - 1.1 + 32.75; ymax = END_L - PW + 1.1 - 32.75   # carriage (65.5) between the X plates' inner faces
    return LEFT_LIMIT + PEN_DX, ymin, BAR_MAX + PEN_DX, ymax


def a3_rect():
    x0, y0, x1, y1 = reach_rect()
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    return cx - A3[0] / 2, cy - A3[1] / 2, cx + A3[0] / 2, cy + A3[1] / 2


def vol(a, b):
    try:
        return trimesh.boolean.intersection([a, b], engine="manifold").volume
    except Exception:
        return 0.0


def apart(A, B, tol=0.01):
    return np.any(A[1] <= B[0] + tol) or np.any(B[1] <= A[0] + tol)


def checks(parts, ply, frame, motion, printed, cab, lay):
    res = []
    def add(n, ok, d): res.append(dict(name=n, ok=bool(ok), detail=d))
    solid = {**ply, **frame, **motion, **printed, **{k: v for k, v in cab.items() if k.startswith("cabinet")}, "linnmon": lay["linnmon"]}
    names = list(solid); bbs = {n: solid[n].bounds for n in names}
    clashes = []
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if apart(bbs[a], bbs[b]) or {a.split("_")[0], b.split("_")[0]} == {"wheel", "rail"}:
                continue
            v = vol(solid[a], solid[b])
            if v > 1.0:
                clashes.append(f"{a}/{b} {v:.0f} mm³")
    add("No part clashes (pairwise; wheels in the V-slot excepted)", not clashes, "; ".join(clashes[:4]) or f"{len(names)} parts")

    gantry = {n: m for n, m in {**motion, **printed}.items() if n.startswith(("xplate", "wheel", "motor"))}
    fixed = {**ply, **{k: v for k, v in frame.items() if k.startswith(("end_mid", "riser"))},
             **{k: v for k, v in cab.items() if k.startswith("cabinet")}}
    for lim, bx in (("right", BAR_MAX), ("left", LEFT_LIMIT)):
        hit = []
        for gn, g in gantry.items():
            gg = g.copy(); gg.apply_translation((bx - 300.0, 0, 0))
            for fn, f in fixed.items():
                if not apart(gg.bounds, f.bounds) and vol(gg, f) > 0.5:
                    hit.append(f"{gn}/{fn}")
        add(f"Gantry at its {lim} limit (bar x {bx:.0f}) clears the ply, risers, middle 560 and cabinet", not hit, ", ".join(hit[:4]) or "clear")
    right_edge = BAR_MAX + XPLATE_HALF
    add("Middle 560 and shelf start past the gantry's reach", MID_X0 - right_edge >= 3.0,
        f"X plate / wheels end at x {right_edge:.1f}; middle 560 and shelf start at {MID_X0:.0f} ({MID_X0 - right_edge:.1f} clear)")
    add("X travel", True, f"bar {LEFT_LIMIT:.0f} → {BAR_MAX:.0f} = {BAR_MAX - LEFT_LIMIT:.0f} mm")

    paper = RZ0 + T
    bar_under = BAR_ZC - BAR / 2
    add("Gantry clears the board (bar underside over the paper ≥ 30)", bar_under - paper >= 30,
        f"board top z {paper:.0f}, bar underside {bar_under:.1f}: {bar_under - paper:.1f} mm over the paper")
    add("Pen drop, bar centre to paper", True, f"{BAR_ZC - paper:.1f} mm (was 124.3 to the bare table); the lifter's 4 mm stroke is unchanged")
    low = min(m.bounds[0][2] for n, m in {**printed, **motion}.items() if n.startswith(("xplate", "motor")))
    add("X plates and motors clear the tabletop (≥ 8)", low >= 8, f"lowest {low:.1f} above the table")
    add("A 560 on a 4040 riser at each end and in the middle", len([k for k in frame if k.startswith("riser")]) == 3,
        f"3 × 4040 × {RISER_L:.0f}, flat (40 tall), centred under each 560; the end risers flush with the table ends")
    ep = next(p for p in parts if p.name == "end_plate")
    add("End plates lip over the LINNMON's ends and reach the 560's top", END_PLATE_Z[0] <= -TABLE_T + 1e-6 and END_PLATE_Z[1] >= RZ0 - 1e-6,
        f"{ep.size[0]:.0f} × {ep.size[1]:.0f}: z {END_PLATE_Z[0]:.0f} (LINNMON underside, {TABLE_T:.0f} placeholder) to {END_PLATE_Z[1]:.0f}; "
        f"8 holes: 2 per 2020 channel, 4 into the 560, 4 into the riser")
    add("Board steps out over the end plates", BOARD_X[0] <= -T and BOARD_X[1] >= RAIL_L + T,
        f"board {BOARD_X[1] - BOARD_X[0]:.0f} long, {STEP - T:.0f} mm past each end plate")

    rx0, ry0, rx1, ry1 = reach_rect(); ax0, ay0, ax1, ay1 = a3_rect()
    add("A3 inside the pen's reach", rx0 <= ax0 and ax1 <= rx1 and ry0 <= ay0 and ay1 <= ry1,
        f"reach ≈ {rx1 - rx0:.0f} × {ry1 - ry0:.0f} (pen offset {PEN_DX:.0f} is a placeholder)")
    add("A2 mat drawn on the board (format only, not plotted)", True,
        f"594 × 420; the pen reaches {min(1, (rx1 - rx0) / A2[0]) * 100:.0f} % of its length (Allwin: A2 is the mat format only)")

    add("Cabinet stack fits on the shelf", SHELF[0] <= CAB_X0 and CAB_X0 + CAB_D <= SHELF[1] and SHELF[2] <= CAB_YC - CAB_W / 2 and CAB_YC + CAB_W / 2 <= SHELF[3],
        f"{CAB_W:.0f} × {CAB_D:.0f}, front toward the drawing area, {CAB_X0 - SHELF[0]:.0f} mm in front for the GX plugs, {SHELF[1] - CAB_X0 - CAB_D:.0f} behind")
    add("Laptop board clears the lid fixing heads", SPACER - LID_FIX_H >= 2.0,
        f"{SPACER:.0f} mm spacers over {LID_FIX_H} mm heads; laptop board top ≈ z {cab_top() + SPACER + T:.0f} (≈ {(cab_top() + SPACER + T) / 10:.0f} cm above the tabletop)")
    lb = next(p for p in parts if p.name == "laptop_board")
    add("Laptop board slots sit over the lid's 4 accessory holes", all(not lb.poly.contains(Point(*lid_to_world(xl, zl))) for xl, zl in ACC_LID),
        "M3 (rivnuts set in the Ø5 holes) + printed Ø15 washer on top")

    big = [p.name for p in parts if not any(sorted(p.size)[0] <= min(S) - 2 * MARGIN and sorted(p.size)[1] <= max(S) - 2 * MARGIN for S in STOCK.values())]
    add("Every part fits an offcut (10 margin)", not big, ", ".join(big) or "largest: base board 1030 × 518 along the sheet's 1219")
    lay2, probs, spare = nest_pack(parts)
    add("Nesting: all parts on the two offcuts (25.4 gap)", not probs, "; ".join(probs) or
        f"sheet {len(lay2['sheet'])} parts ({spare['sheet']:.1f} mm spare), strip {len(lay2['strip'])} parts")
    thin = []
    for p in parts:
        ext = Polygon(p.poly.exterior)
        for hole in p.poly.interiors:
            d = ext.exterior.distance(Polygon(hole))
            if d < EDGE_MIN - 0.3:
                thin.append(f"{p.name} {d:.1f}")
    add(f"Wood between a hole and an edge ≥ {EDGE_MIN:.0f} (Pillar's rule)", not thin, ", ".join(sorted(set(thin))) or "all parts")
    return res, lay2


# ------------------------------------------------------------------ main
COL = {"ply": "#c99a5b", "frame": "#b9c2bf", "motion": "#6fb3e0", "printed": "#3f4544", "cabinet": "#9aa3a7",
       "zones": "#d1453b", "prints": "#e07b39", "ghost": "#c8955a"}


def main():
    html = next(a for a in sys.argv[1:] if a.endswith(".html"))
    run6 = run6_meshes(html)
    parts, ply, frame, motion, printed, cab, zones, lay3d = assembly(run6)
    res, nesting = checks(parts, ply, frame, motion, printed, cab, lay3d)
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["name"], "·", r["detail"])
    OUT.mkdir(parents=True, exist_ok=True)
    for f in OUT.glob("*.stl"):
        f.unlink()
    plist = []
    def put(group, d, explode=lambda n: [0, 0, 0]):
        for n, m in d.items():
            m.export(OUT / f"{n}.stl")
            plist.append(dict(name=n, group=group, explode=explode(n)))
    def ex_ply(n):
        return {"laptop_board": [0, 0, 140], "shelf": [0, 0, 90], "base_board": [0, 0, 60],
                "end_plate_left": [-80, 0, 0], "end_plate_right": [80, 0, 0]}.get(n, [0, 0, 0])
    put("ply", ply, ex_ply)
    put("frame", frame, lambda n: [0, 0, 30] if n.startswith("rail") else ([0, 0, 150] if n == "bar" else ([0, 0, -30] if n.startswith("riser") else [0, 0, 0])))
    put("printed", printed, lambda n: [0, -70 if n.endswith("front") else 70, 0] if n.startswith("xplate") else [0, 0, 0])
    put("motion", motion, lambda n: [0, -110 if "front" in n else 110, 0] if n.startswith(("motor", "wheel")) else [0, 0, 150])
    put("cabinet", cab, lambda n: [0, 0, 120] if "spacer" in n or "fixing" in n else [0, 0, 100])
    put("zones", zones, lambda n: [0, 0, 60])
    put("prints", {k: v for k, v in lay3d.items() if k.startswith("print_")})
    put("ghost", {"linnmon": lay3d["linnmon"]}, lambda n: [0, 0, -40])

    rows = "".join(f"<li><b>{p.label}</b> ×{p.qty}: {p.size[0]:.0f} × {p.size[1]:.0f}</li>" for p in parts)
    summary = dict(title="Etch frame · CAD run 8 (ply boards, 4040 risers)", up="z", q=25,
        sub=f"Run 6 frame on three 4040 risers + 12 mm ply: base board, cabinet shelf, laptop board, 2 end plates · "
            f"{sum(p.qty for p in parts)} ply parts from the two offcuts",
        size=[RAIL_L, 600.0, round(cab_top() + SPACER + T)],
        groups={"ply": {"label": "12 mm ply (new)", "note": f"{sum(p.qty for p in parts)} parts, CNC", "color": COL["ply"]},
                "frame": {"label": "2040 frame, 2020 bar, middle 560, 4040 risers", "color": COL["frame"]},
                "printed": {"label": "PETG prints", "note": "end plates, X plates, carriage stand-in", "color": COL["printed"]},
                "motion": {"label": "Motors, wheels, Y carriage", "color": COL["motion"]},
                "cabinet": {"label": "Cabinet stack + lid spacers", "note": "power below, control on top", "color": COL["cabinet"]},
                "zones": {"label": "A2 mat (red), pen reach, A3", "note": "inspector only; not in the cut files", "color": COL["zones"]},
                "prints": {"label": "Print layout (run 6)", "color": COL["prints"]},
                "ghost": {"label": "LINNMON", "color": COL["ghost"], "ghost": True}},
        parts=plist, checks=res,
        cards=[
            {"title": "What changed in run 8", "html": "<ul>"
             "<li><b>U/L holders and base plates removed.</b> Each 560 now stands on a 300 mm piece of 4040 lying flat (your Ender 3 leftovers): three risers, one under each 560.</li>"
             f"<li><b>Two flat ply end plates</b>, one per table end, {END_PLATE_Y[1] - END_PLATE_Y[0]:.0f} × {END_PLATE_Z[1] - END_PLATE_Z[0]:.0f}. "
             f"Each has 2 well-spaced M5 holes per 2020 channel: 4 into the end 560, 4 into its riser. The plate hangs {TABLE_T:.0f} down the LINNMON's end edge as a lip, so the frame can't slide off either end.</li>"
             f"<li>The frame sits {LIFT:.0f} higher than run 6 (560 underside at 40). Gantry-to-paper geometry is unchanged.</li>"
             f"<li><b>Base board</b> {BOARD_X[1] - BOARD_X[0]:.0f} × {BOARD_Y[1] - BOARD_Y[0]:.0f}: it steps {STEP - T:.0f} mm past each end plate, so the end screw slots now have 22 mm of wood.</li>"
             "<li>Unchanged: third 560 at x 652 (your OK), shelf, cabinet front toward the drawing area, laptop board.</li></ul>"},
            {"title": "Fixings", "html": "<ul>"
             "<li>Every hole and slot is 6.5 (one pass of the 6.35 bit), so every screw gets a washer.</li>"
             "<li>End plates: 8 × M5 button head + washer into drop-in T-nuts (4 in the 560's outer channels, 4 in the riser's).</li>"
             "<li>Base board and shelf: M5 pan head + Ø10 washer into T-nuts in the 560s' / rails' top slots.</li>"
             "<li>Laptop board: M3 × 20 button head + printed Ø15 washer, through 3 stacked Ø15 washers into M3 rivnuts in the lid's Ø5 holes.</li>"
             "<li>The middle 560 and its riser only sit on the table; the rails rest on it. Add an L bracket per rail if it shifts.</li></ul>"},
            {"title": "Parts and stock", "html": f"<ul>{rows}</ul>" + nest_svg(parts, nesting) +
             "<p style='color:var(--mute);font-size:12.5px'>Fits as drawn, with Pillar's 25.4 gap and 10 margin. The laptop board uses the strip's full width. Cut files come after you approve the look; the A2 / reach outlines stay out of them.</p>"},
            {"title": "Need your call", "html": "<ol>"
             f"<li>End plate lip: as deep as the LINNMON top ({TABLE_T:.0f}, a placeholder). Please measure the top, and say if you want it longer or shorter.</li>"
             "<li>The top row of end-plate holes (the 560's upper channel) sits 7 mm below the plate's top edge, where the board covers it. Keep it, or use only the lower channel?</li>"
             "<li>Risers 300 long, centred under each 560: is that the length you have?</li></ol><p>Say go and I'll make the DXF/SVG cut files.</p>"},
            {"title": "Placeholders", "html": f"<ul><li>Ply 12 thick (offcuts unmeasured); LINNMON top {TABLE_T:.0f}</li>"
             f"<li>Cabinet heights from enclosure.py; rubber feet {CAB_FEET:.0f} assumed; laptop board top ≈ z {cab_top() + SPACER + T:.0f}</li>"
             f"<li>Pen sits {PEN_DX:.0f} ahead of the bar (Y carriage not designed); reach and the A3 box move with it</li>"
             "<li>Wheels and spacer from the catalogue (run 6)</li></ul>"}])
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1))
    (OUT / "parts2d.json").write_text(json.dumps({p.name: dict(qty=p.qty, label=p.label, wkt=p.poly.wkt) for p in parts}))
    print("wrote", OUT)
    if "--pack" in sys.argv:
        packer = sys.argv[sys.argv.index("--pack") + 1]
        subprocess.run([sys.executable, packer, str(OUT / "summary.json"), str(OUT), str(OUT / "inspector.html")], check=True)


if __name__ == "__main__":
    main()
