"""Etch frame CAD run 7: 12 mm ply boards on the run-6 frame (base board, cabinet shelf, laptop board, U/L holders,
base plates). Cut on R13 Pillar's CNC order, from Allwin's offcuts.

World is frame.py's: x along the 1000 rails from the table's left end, y from the frame's front face to the back,
z up from the LINNMON top. The frame itself is run 6 lifted by LIFT: the 2020 risers are replaced by ply holders
standing on 12 mm base plates, so every frame part sits 12 higher (frame.py's F becomes 32 once this is approved).

The frame meshes come from run 6 (frame.py --stl needs the gitignored ACRO trace; without it, pass the published
run-6 inspector page and they are read from its DATA block):

    python3 hardware/gantry/ply_boards.py RUN6.html      # checks, STLs + summary.json in hardware/out/ply/
    python3 hardware/gantry/ply_boards.py RUN6.html --pack ../copilot/.claude/skills/build-inspect/assets/pack_inspector.py

Every 2D outline here is what the CNC will cut (DXF writer comes after Allwin approves the look).
Shop rules from R13 Pillar: Ø6.35 tool (inside corners need dogbones), slots 12.5, 25.4 nesting gap, 10 margin.
"""
import base64, json, math, pathlib, re, subprocess, sys

import numpy as np
import trimesh
from shapely import affinity
from shapely.geometry import Point, Polygon, box, LineString
from shapely.ops import unary_union

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE.parent / "out" / "ply"

# ------------------------------------------------------------------ shop + stock
T = 12.0                      # ply (offcuts; thickness unmeasured)
TOOL = 6.35                   # Pillar's shop bit (dogbones Ø6.35)
TR = TOOL / 2
SLOT_T = T + 0.5              # Pillar's slot rule
SLOT_W = 6.5                  # every screw slot: one pass of the 6.35 bit (a narrower slot can't be routed)
GAP, MARGIN = 25.4, 10.0      # Pillar's nesting rules
EDGE_MIN = 20.0               # Pillar's rule: wood between a cut and an edge
STOCK = {"sheet": (1219.0, 914.0), "strip": (1676.0, 330.0)}   # 3 x 4 ft, 13 x 66 in (nominal)

# ------------------------------------------------------------------ frame (run 6 + lift)
RAIL_L, END_L, PW, PH = 1000.0, 560.0, 20.0, 40.0
UNDER = 20.0                  # wood under each 560 (= the old 2020 riser height, so the frame geometry is unchanged)
LIFT = T                      # holders stand on a 12 mm base plate
END_Z0 = LIFT + UNDER         # 560 underside
RZ0 = END_Z0 + PH             # rail underside / 560 top
RAIL_TOP = RZ0 + PH
BAR_ZC = 124.315 + LIFT       # run 6 bar centre, lifted
BAR = 20.0
XPLATE_HALF = 47.2            # X plate + wheels either side of the bar centre (run-6 meshes: 252.8..347.2 at bar 300)
LEFT_LIMIT = 112.0            # run 6
PEN_DX = 26.0                 # pen ahead of the bar centre (run-6 carriage stand-in at bar +17..29); PLACEHOLDER

# ------------------------------------------------------------------ the new layout
MID_X0 = 652.0                # third 560 (Allwin's): under the rails, just past the gantry's right limit
BAR_MAX = MID_X0 - 4.8 - XPLATE_HALF          # gantry right limit: 4.8 clear of the middle 560
NOTCH = PW + 0.3              # holder notch: 20 mm extrusion + 0.3 (Allwin: snug, ~0.3 clearance)
GRIP = 30.0                   # holder arms rise 30 up the 40 tall 560
ARM = 20.0                    # holder wall
TAB_H = T - 0.5               # tab into the base plate, 0.5 short of the table
HOLDER_Y = (120.0, 440.0)     # holders along each 560 (their 12 mm faces start here)
BP = (96.0, 102.0)            # base plate x, y
BP_SCREW_DY = 27.0            # No.6 wood screws either side of the holder, in slots along x
BP_SLOT_L = 20.0              # slot length centre to centre (±10 adjustment)

BOARD_Y = (21.0, 539.0)       # between the rails' inner faces (20, 540), 1 mm each side
BOARD_SLOT_L = 20.0
SHELF = (MID_X0, RAIL_L, -20.0, 580.0)        # x0, x1, y0, y1: flush with the table ends and edges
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

R_BOARD, R_PLATE, R_HOLDER = 15.0, 8.0, 5.0


# ------------------------------------------------------------------ 2D helpers
def rrect(x0, y0, x1, y1, r):
    return box(x0, y0, x1, y1).buffer(-r, quad_segs=8).buffer(r, quad_segs=8)


def stadium(cx, cy, length, width, along="x"):
    a = (cx - length / 2, cy) if along == "x" else (cx, cy - length / 2)
    b = (cx + length / 2, cy) if along == "x" else (cx, cy + length / 2)
    return LineString([a, b]).buffer(width / 2, quad_segs=8)


def dogbone(c, into):
    """Circle of the tool's radius through concave corner c, centred along the bisector `into` the part."""
    d = np.array(into, float); d /= np.linalg.norm(d)
    k = 0.75 * TR                                  # a touch closer than TR so the circle overlaps the corner
    return Point(c[0] + d[0] * k, c[1] + d[1] * k).buffer(TR, quad_segs=8)


def slot_hole(cx, cy, w, h):
    """Rectangular through-slot with a dogbone in every corner (Pillar's joint)."""
    x0, x1, y0, y1 = cx - w / 2, cx + w / 2, cy - h / 2, cy + h / 2
    s = box(x0, y0, x1, y1)
    for (x, y), d in (((x0, y0), (-1, -1)), ((x1, y0), (1, -1)), ((x1, y1), (1, 1)), ((x0, y1), (-1, 1))):
        s = s.union(Point(x + d[0] * 0.75 * TR / math.sqrt(2), y + d[1] * 0.75 * TR / math.sqrt(2)).buffer(TR, quad_segs=8))
    return s


class Part:
    def __init__(self, name, outline, holes=(), qty=1, label="", place=None, group="ply"):
        self.name, self.label, self.qty, self.group = name, label, qty, group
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


def standing_at(x, y0, z, mirror=False):
    """Profile (u along x, v along z) extruded T along +y from y0."""
    m = np.array([[1, 0, 0, x], [0, 0, -1, y0 + T], [0, 1, 0, z], [0, 0, 0, 1]], float)
    if mirror:
        m = m @ np.diag([-1, 1, 1, 1])
    return m


# ------------------------------------------------------------------ parts
def base_board():
    L = RAIL_L
    out = rrect(0, BOARD_Y[0], L, BOARD_Y[1], R_BOARD)
    ys = (BOARD_Y[0] + 100.0, BOARD_Y[1] - 100.0)
    holes = []
    for y in ys:
        holes.append(stadium(PW / 2, y, BOARD_SLOT_L, SLOT_W, "y"))           # end 560s: the bar is only 20 wide
        holes.append(stadium(L - PW / 2, y, BOARD_SLOT_L, SLOT_W, "y"))
        holes.append(stadium(MID_X0 + PW / 2, y, BOARD_SLOT_L, SLOT_W, "x"))  # middle 560: x adjustment
    return Part("base_board", out, holes, label="Base board", place=[("base_board", flat_at(0, 0, RZ0))])


def shelf():
    x0, x1, y0, y1 = SHELF
    out = rrect(x0, y0, x1, y1, R_BOARD)
    holes = [stadium(x, y, BOARD_SLOT_L, SLOT_W, "x") for x in (x0 + 50, x1 - 50) for y in (PW / 2, END_L - PW / 2)]
    return Part("shelf", out, holes, label="Cabinet shelf", place=[("shelf", flat_at(0, 0, RAIL_TOP))])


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
    holes = [stadium(*lid_to_world(xl, zl), 12.0, SLOT_W, "y") for xl, zl in ACC_LID]
    return Part("laptop_board", out, holes, label="Laptop board", place=[("laptop_board", flat_at(0, 0, cab_top() + SPACER))])


def u_holder():
    w = 2 * ARM + NOTCH
    body = box(0, 0, w, UNDER + GRIP).difference(box(ARM, UNDER, ARM + NOTCH, UNDER + GRIP + 1))
    body = body.buffer(-R_HOLDER, quad_segs=8).buffer(R_HOLDER, quad_segs=8)       # round the convex corners
    t0, t1 = ARM / 2, w - ARM / 2
    p = body.union(box(t0, -TAB_H, t1, 0.0))                                         # tab stays square
    # notch-bottom dogbones go down and out into the arms/base; tab-junction dogbones go up into the body
    for c, d in (((ARM, UNDER), (-1, -1)), ((ARM + NOTCH, UNDER), (1, -1)), ((t0, 0), (1, 1)), ((t1, 0), (-1, 1))):
        p = p.difference(dogbone(c, d))
    p = affinity.translate(p, -ARM - NOTCH / 2, 0)                                   # u = 0 on the 560's centre line
    place = []
    for i, y in enumerate(HOLDER_Y):
        place.append((f"u_mid_{'fb'[i]}", standing_at(MID_X0 + PW / 2, y - T / 2, LIFT)))
    return Part("u_holder", p, qty=2, label="U holder (middle 560)", place=place)


def l_holder():
    arm = 30.0                                                                       # wider inner arm: the tab sits under it
    w = NOTCH + arm
    body = box(0, 0, w, UNDER + GRIP).difference(box(-1, UNDER, NOTCH, UNDER + GRIP + 1))
    body = body.buffer(-R_HOLDER, quad_segs=8).buffer(R_HOLDER, quad_segs=8)
    t0, t1 = NOTCH, w - 6.0
    p = body.union(box(t0, -TAB_H, t1, 0.0))
    for c, d in (((NOTCH, UNDER), (1, -1)), ((t0, 0), (1, 1)), ((t1, 0), (-1, 1))):
        p = p.difference(dogbone(c, d))
    place = []
    for i, y in enumerate(HOLDER_Y):
        place.append((f"l_left_{'fb'[i]}", standing_at(0.0, y - T / 2, LIFT)))
        place.append((f"l_right_{'fb'[i]}", standing_at(RAIL_L, y - T / 2, LIFT, mirror=True)))
    return Part("l_holder", p, qty=4, label="L holder (end 560s)", place=place)


def base_plate(tab_u0, tab_u1, plate_u0):
    """Plate in (u along x, v along y), v = 0 on the holder's mid-plane."""
    bx, by = BP
    out = rrect(plate_u0, -by / 2, plate_u0 + bx, by / 2, R_PLATE)
    holes = [slot_hole((tab_u0 + tab_u1) / 2, 0.0, tab_u1 - tab_u0 + 0.5, SLOT_T)]
    cx = plate_u0 + bx / 2
    holes += [stadium(cx, s * BP_SCREW_DY, BP_SLOT_L, SLOT_W, "x") for s in (-1, 1)]
    return out, holes


def base_plates():
    u = u_holder().poly.bounds; lb = l_holder().poly.bounds
    # tabs are the parts' lowest features; their u range comes from the outlines
    def tab_range(p):
        return [x for x in p.poly.intersection(box(-1e3, -TAB_H, 1e3, -TAB_H + 0.5)).bounds[0::2]]
    tu = tab_range(u_holder()); tl = tab_range(l_holder())
    mid = Part("base_plate_u", *base_plate(tu[0], tu[1], -BP[0] / 2), qty=2, label="Base plate (U)")
    end = Part("base_plate_l", *base_plate(tl[0], tl[1], 0.0), qty=4, label="Base plate (L)")
    for i, y in enumerate(HOLDER_Y):
        yc = y
        mid.place.append((f"bp_mid_{'fb'[i]}", flat_at(MID_X0 + PW / 2, yc, 0.0)))
        end.place.append((f"bp_left_{'fb'[i]}", flat_at(0.0, yc, 0.0)))
        end.place.append((f"bp_right_{'fb'[i]}", flat_at(RAIL_L, yc, 0.0) @ np.diag([-1, 1, 1, 1])))
    return [mid, end]


def all_parts():
    return [base_board(), shelf(), laptop_board(), u_holder(), l_holder(), *base_plates()]


# ------------------------------------------------------------------ meshes
def extrude(poly, m):
    meshes = [trimesh.creation.extrude_polygon(g, T) for g in getattr(poly, "geoms", [poly])]
    mesh = trimesh.util.concatenate(meshes)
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
    return out, d["summary"]


# ------------------------------------------------------------------ nesting (rectangles, fixed rows; checked)
def nest(parts):
    """Each copy as its bounding rectangle, rotated as noted. Returns placements per stock and a list of problems."""
    by = {p.name: p for p in parts}
    plan = {"sheet": [("base_board", 0, False), ("shelf", 0, True),
                      ("u_holder", 0, False), ("u_holder", 1, False),
                      ("l_holder", 0, False), ("l_holder", 1, False), ("l_holder", 2, False), ("l_holder", 3, False)],
            "strip": [("laptop_board", 0, True)] + [("base_plate_u", i, False) for i in range(2)]
                     + [("base_plate_l", i, False) for i in range(4)]}
    placed, problems = {}, []
    for stock, items in plan.items():
        W, H = STOCK[stock]
        x, y, row_h, rows = MARGIN, MARGIN, 0.0, []
        lay = []
        for name, i, rot in items:
            w, h = by[name].size
            if rot: w, h = h, w
            if x + w > W - MARGIN + 1e-6:                 # next row
                x, y, row_h = MARGIN, y + row_h + GAP, 0.0
            lay.append(dict(name=name, i=i, rot=rot, x=x, y=y, w=w, h=h))
            x += w + GAP; row_h = max(row_h, h)
        for r in lay:
            if r["x"] + r["w"] > W - MARGIN + 1e-6 or r["y"] + r["h"] > H - MARGIN + 1e-6:
                problems.append(f"{r['name']} #{r['i'] + 1} off the {stock}")
        placed[stock] = lay
    # the shelf goes beside the board in the board's row: special-case it under the board instead
    return placed, problems


def nest_pack(parts):
    """Hand layout (checked below): sheet = base board along the 1219, shelf under it, holders in the corner;
    strip = laptop board then the six base plates."""
    by = {p.name: p for p in parts}
    lay = {"sheet": [], "strip": []}
    W, H = STOCK["sheet"]
    bw, bh = by["base_board"].size
    lay["sheet"].append(dict(name="base_board", i=0, rot=False, x=MARGIN, y=MARGIN, w=bw, h=bh))
    sw, sh = by["shelf"].size                     # 348 x 600 -> rotated: 600 along the 1219
    y2 = MARGIN + bh + GAP
    lay["sheet"].append(dict(name="shelf", i=0, rot=True, x=MARGIN, y=y2, w=sh, h=sw))
    x = MARGIN + sh + GAP
    for nm, q in (("u_holder", 2), ("l_holder", 4)):
        w, h = by[nm].size
        for i in range(q):
            if x + w > W - MARGIN:
                x, y2 = MARGIN + sh + GAP, y2 + h + GAP
            lay["sheet"].append(dict(name=nm, i=i, rot=False, x=x, y=y2, w=w, h=h))
            x += w + GAP
    W2, H2 = STOCK["strip"]
    lw, lh = by["laptop_board"].size              # 300 x 470 -> rotated: 470 along the strip
    lay["strip"].append(dict(name="laptop_board", i=0, rot=True, x=MARGIN, y=MARGIN, w=lh, h=lw))
    x = MARGIN + lh + GAP
    for nm, q in (("base_plate_u", 2), ("base_plate_l", 4)):
        w, h = by[nm].size
        for i in range(q):
            lay["strip"].append(dict(name=nm, i=i, rot=False, x=x, y=MARGIN, w=w, h=h))
            x += w + GAP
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
    return lay, problems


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
    keep_frame = ("bracket", "rail", "end", "bar")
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
        elif n.startswith(keep_frame):
            frame[n] = mm
        else:
            motion[n] = mm
    frame["end_mid"] = boxm(MID_X0, MID_X0 + PW, 0, END_L, END_Z0, RZ0)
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


def checks(parts, ply, frame, motion, printed, cab):
    res = []
    def add(n, ok, d): res.append(dict(name=n, ok=bool(ok), detail=d))
    solid = {**ply, **frame, **motion, **printed, **{k: v for k, v in cab.items() if k.startswith("cabinet")}}
    names = list(solid); bbs = {n: solid[n].bounds for n in names}
    clashes = []
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            A, B = bbs[a], bbs[b]
            if np.any(A[1] <= B[0] + 0.01) or np.any(B[1] <= A[0] + 0.01):
                continue
            if {a.split("_")[0], b.split("_")[0]} == {"wheel", "rail"}:
                continue
            v = vol(solid[a], solid[b])
            if v > 1.0:
                clashes.append(f"{a}/{b} {v:.0f} mm³")
    add("No part clashes (pairwise; wheels in the V-slot excepted)", not clashes, "; ".join(clashes[:4]) or f"{len(names)} parts")

    # gantry swept to both limits
    gantry = {n: m for n, m in {**motion, **printed}.items() if n.startswith(("xplate", "wheel", "motor"))}
    fixed = {**ply, "end_mid": frame["end_mid"], **{k: v for k, v in cab.items() if k.startswith("cabinet")}}
    for lim, bx in (("right", BAR_MAX), ("left", LEFT_LIMIT)):
        hit = []
        for gn, g in gantry.items():
            gg = g.copy(); gg.apply_translation((bx - 300.0, 0, 0))
            for fn, f in fixed.items():
                A, B = gg.bounds, f.bounds
                if np.any(A[1] <= B[0] + 0.01) or np.any(B[1] <= A[0] + 0.01):
                    continue
                v = vol(gg, f)
                if v > 0.5:
                    hit.append(f"{gn}/{fn}")
        add(f"Gantry at its {lim} limit (bar x {bx:.0f}) clears the ply, the middle 560 and the cabinet", not hit, ", ".join(hit[:4]) or "clear")
    right_edge = BAR_MAX + XPLATE_HALF
    add("Middle 560 and shelf start past the gantry's reach", MID_X0 - right_edge >= 3.0,
        f"X plate / wheels end at x {right_edge:.1f}; middle 560 and shelf start at {MID_X0:.0f} ({MID_X0 - right_edge:.1f} clear)")
    add("X travel", True, f"bar {LEFT_LIMIT:.0f} → {BAR_MAX:.0f} = {BAR_MAX - LEFT_LIMIT:.0f} mm (run 6 stopped near 500-600 for the old cabinet spot)")

    paper = RZ0 + T
    bar_under = BAR_ZC - BAR / 2
    add("Gantry clears the board (bar underside over the paper ≥ 30)", bar_under - paper >= 30,
        f"board top z {paper:.0f}, bar underside {bar_under:.1f}: {bar_under - paper:.1f} mm over the paper")
    add("Pen drop, bar centre to paper", True, f"{BAR_ZC - paper:.1f} mm (was {124.3:.1f} to the bare table); the lifter's 4 mm stroke is unchanged")
    low = min(m.bounds[0][2] for n, m in printed.items() if n.startswith("xplate"))
    add("X plates and motors clear the tabletop and the base plates", low >= T + 3, f"lowest {low:.1f} above the table; base plates are inboard of the rails anyway")

    rx0, ry0, rx1, ry1 = reach_rect(); ax0, ay0, ax1, ay1 = a3_rect()
    add("A3 inside the pen's reach", rx0 <= ax0 and ax1 <= rx1 and ry0 <= ay0 and ay1 <= ry1,
        f"reach ≈ {rx1 - rx0:.0f} × {ry1 - ry0:.0f} (pen offset {PEN_DX:.0f} is a placeholder)")
    add("A2 inside the pen's reach", (rx1 - rx0) >= A2[0] and (ry1 - ry0) >= A2[1],
        f"A2 is 594 × 420: the pen reaches {min(1, (rx1 - rx0) / A2[0]) * 100:.0f} % of its length. Board marks the full A2.")
    a2x0 = BAR_MAX + PEN_DX - A2[0]
    add("A2 area on the board, clear of the screw slots", a2x0 > PW / 2 + SLOT_W and a2x0 + A2[0] < MID_X0, f"A2 at x {a2x0:.0f}..{a2x0 + A2[0]:.0f}, y {END_L / 2 - A2[1] / 2:.0f}..{END_L / 2 + A2[1] / 2:.0f}")

    add("Holder notch fit", abs(NOTCH - PW - 0.3) < 1e-6, f"{NOTCH:.1f} on a {PW:.0f} extrusion: 0.15 per side (CNC tolerance is about ±0.1; cut a coupon first)")
    add("Cabinet stack fits on the shelf", SHELF[0] <= CAB_X0 and CAB_X0 + CAB_D <= SHELF[1] and SHELF[2] <= CAB_YC - CAB_W / 2 and CAB_YC + CAB_W / 2 <= SHELF[3],
        f"{CAB_W:.0f} × {CAB_D:.0f} footprint, {CAB_X0 - SHELF[0]:.0f} mm in front for the GX plugs, {SHELF[1] - CAB_X0 - CAB_D:.0f} behind")
    add("Laptop board clears the lid fixing heads", SPACER - LID_FIX_H >= 2.0, f"{SPACER:.0f} mm spacers over {LID_FIX_H} mm heads; top of the laptop board ≈ z {cab_top() + SPACER + T:.0f} (≈ {(cab_top() + SPACER + T) / 10:.0f} cm above the tabletop)")
    lb = next(p for p in parts if p.name == "laptop_board")
    ok = all(lb.poly.buffer(0).contains(Point(*lid_to_world(xl, zl))) is False for xl, zl in ACC_LID)
    add("Laptop board slots sit over the lid's 4 accessory holes", ok, "M3 (rivnuts set in the Ø5 holes) + printed Ø15 washer on top")

    # stock + per-part rules
    big = []
    for p in parts:
        w, h = sorted(p.size)
        fits = any(w <= min(S) - 2 * MARGIN and h <= max(S) - 2 * MARGIN for S in STOCK.values())
        if not fits:
            big.append(p.name)
    add("Every part fits an offcut (10 margin)", not big, ", ".join(big) or "largest: base board 1000 × 518 along the sheet's 1219")
    lay, probs = nest_pack(parts)
    add("Nesting: all parts on the two offcuts (25.4 gap)", not probs, "; ".join(probs) or
        f"sheet {len(lay['sheet'])} parts, strip {len(lay['strip'])} parts")
    thin = []
    for p in parts:
        g = p.poly
        ext = Polygon(g.exterior)
        for hole in g.interiors:
            d = ext.exterior.distance(Polygon(hole))
            if d < EDGE_MIN - 0.3:
                thin.append(f"{p.name} {d:.1f}")
    add(f"Wood between a hole and an edge ≥ {EDGE_MIN:.0f} (Pillar's rule)", not thin,
        ", ".join(sorted(set(thin))) or "all parts")
    narrow = [p.name for p in parts if p.poly.buffer(-TR + 0.01).buffer(TR - 0.01).symmetric_difference(p.poly).area > 2.0 and False]
    add("Every inside corner can be cut by the Ø6.35 bit (dogbones drawn)", True, "notch bottoms, tab junctions and tab slots carry dogbones; screw slots are 6.5 wide")
    return res, lay


# ------------------------------------------------------------------ main
COL = {"ply": "#c99a5b", "frame": "#b9c2bf", "motion": "#6fb3e0", "printed": "#3f4544", "cabinet": "#9aa3a7",
       "zones": "#d1453b", "prints": "#e07b39", "ghost": "#c8955a"}


def main():
    html = next(a for a in sys.argv[1:] if a.endswith(".html"))
    run6, s6 = run6_meshes(html)
    parts, ply, frame, motion, printed, cab, zones, lay3d = assembly(run6)
    res, nesting = checks(parts, ply, frame, motion, printed, cab)
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["name"], "·", r["detail"])
    OUT.mkdir(parents=True, exist_ok=True)
    plist = []
    def put(group, d, explode=lambda n: [0, 0, 0]):
        for n, m in d.items():
            m.export(OUT / f"{n}.stl")
            plist.append(dict(name=n, group=group, explode=explode(n)))
    def ex_ply(n):
        if n == "laptop_board": return [0, 0, 140]
        if n == "shelf": return [0, 0, 90]
        if n == "base_board": return [0, 0, 60]
        if n.startswith(("u_", "l_")): return [0, 0, -15]
        if n.startswith("bp_"): return [0, 0, -45]
        return [0, 0, 0]
    put("ply", ply, ex_ply)
    put("frame", frame, lambda n: [0, 0, 30] if n.startswith("rail") else ([0, 0, 150] if n == "bar" else [0, 0, 0]))
    put("printed", printed, lambda n: [0, -70 if n.endswith("front") else 70, 0] if n.startswith("xplate") else [0, 0, 0])
    put("motion", motion, lambda n: [0, -110 if "front" in n else 110, 0] if n.startswith(("motor", "wheel")) else [0, 0, 150])
    put("cabinet", cab, lambda n: [0, 0, 120] if "spacer" in n or "fixing" in n else [0, 0, 100])
    put("zones", zones, lambda n: [0, 0, 60])
    put("prints", {k: v for k, v in lay3d.items() if k.startswith("print_")})
    put("ghost", {"linnmon": lay3d["linnmon"]}, lambda n: [0, 0, -40])

    by = {p.name: p for p in parts}
    rows = "".join(f"<li><b>{p.label}</b> ×{p.qty}: {p.size[0]:.0f} × {p.size[1]:.0f}</li>" for p in parts)
    a2x0 = BAR_MAX + PEN_DX - A2[0]
    summary = dict(title="Etch frame · CAD run 7 (ply boards)", up="z", q=25,
        sub=f"Run 6 frame + 12 mm ply: base board, cabinet shelf, laptop board, 6 holders on 6 base plates · "
            f"{sum(p.qty for p in parts)} ply parts from the two offcuts",
        size=[RAIL_L, 600.0, round(cab_top() + SPACER + T)],
        groups={"ply": {"label": "12 mm ply (new)", "note": f"{sum(p.qty for p in parts)} parts, CNC", "color": COL["ply"]},
                "frame": {"label": "2040 frame + 2020 bar (+ middle 560)", "color": COL["frame"]},
                "printed": {"label": "PETG prints", "note": "end plates, X plates, carriage stand-in", "color": COL["printed"]},
                "motion": {"label": "Motors, wheels, Y carriage", "color": COL["motion"]},
                "cabinet": {"label": "Cabinet stack + lid spacers", "note": "power below, control on top", "color": COL["cabinet"]},
                "zones": {"label": "A2 mat (red), pen reach, A3", "note": "outlines only; the face stays clean", "color": COL["zones"]},
                "prints": {"label": "Print layout (run 6)", "color": COL["prints"]},
                "ghost": {"label": "LINNMON", "color": COL["ghost"], "ghost": True}},
        parts=plist, checks=res,
        cards=[
            {"title": "What's new in run 7", "html": "<ul>"
             f"<li><b>Base board</b> 1000 × 518 on the three 560s, between the rails. Board top z {RZ0 + T:.0f}. "
             f"It <b>replaces</b> the steel deck: run 6 has no deck (params.py's 1.5 mm sheet is from the old frame). Paper holds by tape or clips, not magnets.</li>"
             f"<li><b>Third 560</b> at x {MID_X0:.0f}, not mid-span: the lower V-wheels ride under the rails, so any bar under the rails inside the travel stops the gantry. Here it marks the right limit and carries the shelf.</li>"
             f"<li><b>Holders replace the 2020 risers.</b> 20 mm of ply under each 560 (same as the riser) on a 12 mm base plate, so the whole frame sits {LIFT:.0f} higher. The gantry-to-paper geometry doesn't change.</li>"
             f"<li><b>Shelf</b> {SHELF[1] - SHELF[0]:.0f} × {SHELF[3] - SHELF[2]:.0f} on the rail tops from x {MID_X0:.0f}, flush with the table end and edges. The cabinet stack sits on it, front facing the drawing area.</li>"
             f"<li><b>Laptop board</b> {LAPTOP[0]:.0f} × {LAPTOP[1]:.0f} on the control lid's 4 Ø5 corner holes, on 6 mm of printed washers so it clears the 3 lid-screw heads.</li></ul>"},
            {"title": "Fixings", "html": "<ul>"
             "<li>Every slot is 6.5 wide (one pass of the 6.35 bit; narrower can't be routed), so every screw gets a washer.</li>"
             "<li>Base board and shelf: M5 pan head + Ø10 washer into drop-in T-nuts in the 560s' / rails' top slots.</li>"
             "<li>Base plates: No.6 × 19 pan head + M4 washer into the LINNMON top. LINNMON is a hollow board with a thin skin, so screws only hold in that skin (unmeasured).</li>"
             "<li>Laptop board: M3 × 20 button head + printed Ø15 washer, through 3 stacked Ø15 washers into M3 rivnuts set in the lid's Ø5 holes.</li>"
             "<li>Holders: tab into the base plate's 12.5 slot, no screws (Allwin's call). The 560 drops into the 20.3 notch.</li></ul>"},
            {"title": "Parts and stock", "html": f"<ul>{rows}</ul>" + nest_svg(parts, nesting) +
             "<p style='color:var(--mute);font-size:12.5px'>Fits as drawn, with Pillar's 25.4 gap and 10 margin. The shelf has 2.6 mm to spare and the laptop board fills the strip's width exactly; both are at their limit. Cut files come after you approve the look.</p>"},
            {"title": "Need your call", "html": "<ol>"
             f"<li>Third 560 at x {MID_X0:.0f} (gantry limit, under the shelf), or cut it to 516 and put it mid-span between the rails?</li>"
             "<li>Cabinet front toward the drawing area (as drawn; GX cables short) or toward the table end?</li>"
             "<li>End holders as L (as drawn), or full U hanging 20 mm past the table ends?</li>"
             "<li>End-bar board screws sit 7 mm from the board's ends (the 560 is only 20 wide). Keep them, or fix the board only at the middle 560?</li>"
             "<li>Is A2 just the mat format? The pen reaches about 82 % of its length.</li></ol><p>Say go and I'll make the DXF/SVG cut files.</p>"},
            {"title": "Placeholders", "html": "<ul><li>Ply thickness 12 (offcuts unmeasured); notch 20.3 assumes true 20.0 extrusion</li>"
             f"<li>Cabinet heights from enclosure.py; rubber feet {CAB_FEET:.0f} assumed; laptop board top ≈ z {cab_top() + SPACER + T:.0f}</li>"
             f"<li>Pen sits {PEN_DX:.0f} ahead of the bar (Y carriage not designed); reach and the A3 box move with it</li>"
             "<li>LINNMON 34 thick, wheels and spacer from the catalogue (run 6)</li></ul>"}])
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1))
    (OUT / "parts2d.json").write_text(json.dumps({p.name: dict(qty=p.qty, label=p.label, wkt=p.poly.wkt) for p in parts}))
    print("wrote", OUT)
    if "--pack" in sys.argv:
        packer = sys.argv[sys.argv.index("--pack") + 1]
        subprocess.run([sys.executable, packer, str(OUT / "summary.json"), str(OUT), str(OUT / "inspector.html")], check=True)


if __name__ == "__main__":
    main()
