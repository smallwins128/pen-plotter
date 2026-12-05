"""Etch frame build book: the plotter frame (CAD run 9) in the same IKEA-style pages as the cabinet book (book.py).

Page furniture, icons and the parts box are book.py's own; pictures are hidden-line renders of the run-9 STLs
(frame_render.py), so every drawing is the CAD. Numbers come from hardware/gantry/ply_boards.py (run 9) and the
Workshop BOM; anything the repo doesn't settle is marked ⚠ unverified, decisions still open are 🚫 gates.

    python3 hardware/gantry/ply_boards.py RUN6.html          # run-9 STLs into hardware/out/ply/
    python3 hardware/book/frame_book.py                      # writes hardware/book/frame_book.html (+ the two TSVs)
    python3 hardware/book/print_pdf.py hardware/book/frame_book.html "hardware/book/<date> Etch Frame Build Book.pdf"
"""
import base64, math, pathlib, re, sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "gantry"))
import book as B          # noqa: E402  (style: Svg, page, icons, contents)
import ply_boards as PB   # noqa: E402  (run-9 geometry)
from frame_render import Renderer  # noqa: E402

Svg, page, wrap, ok_box, F = B.Svg, B.page, B.wrap, B.ok_box, B.F
INK, FAINT, MID, ACC = B.INK, B.FAINT, B.MID, B.ACC
PW, PH, TX = B.PW, B.PH, B.TX
TODAY = "2026-12-06"
RUN = "CAD run 9 (2026-12-03)"

S0, S1, S2, S3, S4, S5 = ("Stage F0 · Before you start", "Stage F1 · Frame on the table", "Stage F2 · Base board",
                          "Stage F3 · Cabinet and laptop", "Stage F4 · Cables (plan)", "Stage F5 · Pending parts")

# ------------------------------------------------------------------ numbers from run 9 (never typed twice)
PARTS = {p.name: p for p in PB.all_parts()}
N_EP = len(PARTS["end_plate"].cut_holes) * PARTS["end_plate"].qty        # 8 per plate x 2
N_BB = len(PARTS["base_board"].cut_holes)                                 # 6 slots
N_SH = len(PARTS["shelf"].cut_holes)                                      # 4 slots
N_LB = len(PARTS["laptop_board"].cut_holes)                               # 4 slots
N_PLY = N_EP + N_BB + N_SH                                                # M5 joints through 12 mm ply
# corner brackets (frame.py run 6, kept in run 9): 2 M5 into the 560's tapped end + 2 x 2 into the rail's outer slots
BRK_TAP, BRK_RAIL, N_BRK = 2, 2 * 2, 4
RX0, RX1 = PB.RISER_Y                                                     # riser / end plate span along y
TABLE_FRONT = -20.0                                                       # LINNMON front edge (frame face is y 0)
DIAG = math.hypot(PB.RAIL_L, PB.END_L)                                    # rail outer corners
GANTRY_X0, GANTRY_X1 = PB.LEFT_LIMIT - PB.XPLATE_HALF, PB.BAR_MAX + PB.XPLATE_HALF
CAB_Y0 = PB.CAB_YC - PB.CAB_W / 2
REACH = PB.reach_rect()
PAPER = PB.RZ0 + PB.T
BAR_UNDER = PB.BAR_ZC - PB.BAR / 2
SPARE_9216 = 3500 - 2 * PB.RAIL_L - 2 * PB.END_L                          # 2040 order #9216: 3500 cut to 4

# ------------------------------------------------------------------ parts groups (STL names)
TABLE = ["linnmon"]
RISERS = ["riser_left", "riser_mid", "riser_right"]
ENDS = ["end_left", "end_right"]
MID_560 = ["end_mid"]
RAILS = ["rail_front", "rail_back"]
BRACKETS = ["bracket_fl", "bracket_fr", "bracket_bl", "bracket_br"]
END_PLATES = ["end_plate_left", "end_plate_right"]
FRAME = RISERS + ENDS + MID_560 + RAILS
CAB = ["cabinet_power", "cabinet_control"]
LID = [f"lid_spacer_{i}" for i in range(4)] + [f"lid_fixing_{i}" for i in range(3)]
GANTRY = (["xplate_front", "xplate_back", "motor_front", "motor_back", "bar"] +
          [f"wheel_{s}{i}" for s in ("front", "back") for i in range(4)])
HEAD = ["y_carriage", "dumb_plate"]

R = Renderer()


def P(names, style, off=None, nofit=False):
    return [dict(name=n, style=style, **({"off": off} if off else {}), **({"nofit": True} if nofit else {})) for n in names]


# ------------------------------------------------------------------ picture + callouts
IMG = (10.0, 50.0, 150.0, 142.0)


def picture(parts, az=-35, el=28, anchors=None, labels=(), arrows=(), rect=IMG, margin=0.05, caption=""):
    """labels: (anchor, text, dx, dy[, colour]) with dx/dy in page mm from the anchor; arrows: (from, to)."""
    x, y, w, h = rect
    spec = dict(parts=parts, az=az, el=el, anchors={k: list(v) for k, v in (anchors or {}).items()}, margin=margin)
    png, a, _ = R.shot(spec, W=int(w * 10), H=int(h * 10))
    s = Svg()
    s.add(f'<image x="{F(x)}" y="{F(y)}" width="{F(w)}" height="{F(h)}" href="data:image/png;base64,{base64.b64encode(png).decode()}"/>')
    at = lambda k: (x + a[k][0] * w, y + a[k][1] * h)   # noqa: E731
    for k0, k1 in arrows:
        (x0, y0), (x1, y1) = at(k0), at(k1)
        s.arrow(x0, y0, x1, y1, ACC, .5)
    for lab in labels:
        k, t, dx, dy = lab[:4]
        c = lab[4] if len(lab) > 4 else INK
        ax, ay = at(k)
        s.circ(ax, ay, .7, .3, c, c)
        s.line(ax, ay, ax + dx, ay + dy, .25, c)
        lines = t.split("\n")
        anchor = "end" if dx < 0 else "start"
        tx = ax + dx + (-1 if dx < 0 else 1)
        for i, ln in enumerate(lines):
            s.text(tx, ay + dy + 1 + i * 3.1, ln, 2.6, anchor, 600 if i == 0 else 400, c if i == 0 else "#333")
    if caption:
        s.text(x, y + h + 3.5, caption, 2.5, c=MID)
    return s.out()


def pg(num, title, parts, pic, steps=(), notes=(), check="", stage=""):
    """book.page() with the CAD picture filling the left column under the parts box (instead of a scaled body)."""
    svg = page(num, title, parts, "", steps, notes, check, stage)
    m = re.search(r'<rect x="10" y="29" width="[\d.]+" height="([\d.]+)" rx="2"', svg)
    top = 29 + float(m.group(1)) + 5 if m else 32
    head, tail = svg.rsplit("</svg>", 1)
    return head + picture(rect=(10, top, TX - 14, PH - 17 - top), **pic) + "</svg>" + tail


# ------------------------------------------------------------------ icons for the parts box (≈ 1:1 mm)
def i_m5(L):
    return B.i_button(L, d=5, head=9.5, hh=2.75)


def i_m3(L):
    return B.i_button(L, d=3, head=5.7, hh=1.65)


def i_tnut():
    s = Svg()
    s.poly([(0, 2.2), (2.5, 0), (8.5, 0), (11, 2.2), (8.2, 4.2), (2.8, 4.2)], .3, INK, "#fff")
    s.rect(4.5, 4.2, 2, 1.6, .3, INK, "#fff")
    return s.out(), 11, 5.8


def i_ext(label, L):
    """An extrusion stick: length to scale (1:20) with its section label."""
    w = max(L / 30, 14)
    s = Svg()
    s.rect(0, 0, w, 4, .35, INK, "#fff")
    s.line(0, 2, w, 2, .15, MID)
    s.text(w / 2, 9, label, 2.6, "middle", 600)
    return s.out(), w, 10


def i_ply(name, wmax=28):
    """The ply part's real outline from run 9, scaled into the parts box."""
    p = PARTS[name].poly
    x0, y0, x1, y1 = p.bounds
    k = wmax / max(x1 - x0, y1 - y0)
    s = Svg()
    d = ""
    for ring in [p.exterior, *p.interiors]:
        d += "M" + " L".join(f"{F((px - x0) * k)},{F((y1 - py) * k)}" for px, py in ring.coords) + " Z "
    s.path(d, .3, INK, "#f3e7d3")
    return s.out(), (x1 - x0) * k, (y1 - y0) * k


def i_print(t, w=20, h=9):
    return B.i_label(t, w, h, "#fbe1dc")


def i_tool(t, w=None):
    return B.i_label(t, w, 8)


# ------------------------------------------------------------------ BOM + prints (counts from run 9 / Workshop BOM)
BOM = [  # id, item, spec, qty, step, status
    ("B70", "2040 V-slot × 1000", "rails; 3DPrintronics #9216", "2", "F1.4", "Have"),
    ("B71", "2040 V-slot × 560", "end crossbars; #9216", "2", "F1.2", "Have"),
    ("B72", "2040 V-slot × 560 (third)", f"middle crossbar; #9216 left only ~{SPARE_9216:.0f}", "1", "F1.3", "Source? ⚠"),
    ("B73", "4040 × 300", "risers, Ender 3 leftovers", "3", "F1.1", "To cut (T39)"),
    ("B74", "12 mm ply parts (CNC)", "base board, shelf, laptop board, 2 end plates", "5", "F1.6-F3.3", "Cut files v1; not cut"),
    ("B75", "M5 × 12 button head", "corner brackets into rail slots", f"{N_BRK * BRK_RAIL}", "F1.5", "Ordered (30)"),
    ("B76", "M5 × 20 button head", "corner brackets into tapped 560 ends", f"{N_BRK * BRK_TAP}", "F1.5", "Ordered (30)"),
    ("B77", "M5 T-nut, 20-series", f"brackets {N_BRK * BRK_RAIL} + ply joints {N_PLY}", f"{N_BRK * BRK_RAIL + N_PLY}", "F1.5-F3.1", "30 ordered + 20 in stock"),
    ("B78", "M5 button head, ply joints", "12 ply + washer + T-nut: length unverified", f"{N_PLY}", "F1.6-F3.1", "Check ⚠"),
    ("B79", "M5 washer Ø10", "one under every ply screw", f"{N_PLY}", "F1.6-F3.1", "22 spare: 4 short"),
    ("B80", "M3 rivnut", "control lid's Ø5 accessory holes", f"{N_LB}", "F3.3", "Have (B29)"),
    ("B81", "M3 × 20 button head", "laptop board; not in the stock set", f"{N_LB}", "F3.3", "Need ⚠"),
    ("B82", "Rubber feet", "power box (cabinet book B24)", "4", "F3.2", "Have"),
    ("B83", "Drag chain 10 × 15, 1 m", "moving cables; route open", "2", "F4.1", "Have"),
    ("B61", "Rivnut tool", "M3 (cabinet book)", "1", "F0.1", "Have"),
]
PRINTS = [  # id, part, source, qty, step, status
    ("P20", "Corner bracket (run-6 end plate)", "frame.py --print -> print_end_plate.stl", "4", "F1.5", "Not printed (T31/T32)"),
    ("P21", "Middle-560 L bracket", "not designed (T41)", "2", "F1.3", "To design"),
    ("P22", "Lid washer Ø15 × Ø3.4 × 2", "parts/washers.py -> lid_washer.stl", "16", "F3.3", "Not printed"),
    ("P14", "Stacking feet", "cabinet book; not modelled", "4", "F3.2", "To model"),
    ("P23", "X plate (ACRO outline), PETG", "frame.py --print -> print_x_plate.stl", "2", "F5.1", "Pending (T31/T32)"),
    ("P24", "Y carriage + pen lifter", "PEN_LIFTER.md; carriage not designed", "1 set", "F5.2", "Pending (T17/T33)"),
]
NAMES = {r[0]: r[2] for r in BOM} | {r[0]: r[1] for r in PRINTS}


def pt(icon, sc, qty, pid, spec=None):
    return (icon, sc, qty, pid, spec)


EXT1000 = pt(i_ext("2040 × 1000", 1000), 1, 2, "B70", "rails")
EXT560 = pt(i_ext("2040 × 560", 560), 1, 2, "B71", "end crossbars")
EXTMID = pt(i_ext("2040 × 560", 560), 1, 1, "B72", "middle crossbar")
RISER = pt(i_ext("4040 × 300", 300), 1, 3, "B73", "risers")
M5_12 = lambda n: pt(i_m5(12), 1.3, n, "B75", "M5 × 12 button")          # noqa: E731
M5_20 = lambda n: pt(i_m5(20), 1.3, n, "B76", "M5 × 20 button")          # noqa: E731
M5_PLY = lambda n: pt(i_m5(20), 1.3, n, "B78", "M5 button, length ⚠")    # noqa: E731
TNUT = lambda n: pt(i_tnut(), 1.6, n, "B77", "M5 T-nut")                  # noqa: E731
WASH = lambda n: pt(B.i_washer(10, 1.0), 1.6, n, "B79", "M5 washer Ø10")  # noqa: E731


# ============================================================================
# front matter
# ============================================================================
def p_cover():
    s = Svg()
    parts = (P(TABLE, "faint") + P(FRAME, "ink") + P(BRACKETS, "ink") + P(END_PLATES, "ink") + P(["base_board", "shelf", "laptop_board"], "ink")
             + P(CAB, "done") + P(LID, "done") + P(GANTRY + HEAD, "ghost"))
    s.add(picture(parts, az=-38, el=24, rect=(40, 66, 230, 136), margin=0.02))
    s.text(10, 40, "Etch", 26, weight=800)
    s.text(10, 52, "Build book · plotter frame", 5, c=MID)
    s.text(10, 62, "One complete A3 artwork. The frame first; the gantry when its prints exist.", 3.4)
    s.text(PW - 10, 40, f"{RUN} · LINNMON 100 × 60", 2.8, "end", c=MID)
    s.text(PW - 10, 45, "2040 rails on three 560s on 4040 risers · 12 mm ply", 2.8, "end", c=MID)
    s.text(PW - 10, 50, "Faint outline: gantry, pending parts", 2.8, "end", c=MID)
    return f'<svg class="page" id="cover" viewBox="0 0 {PW} {PH}" xmlns="http://www.w3.org/2000/svg" font-family="Helvetica, Arial, sans-serif">{s.out()}</svg>'


def p_legend():
    s = Svg()
    y = 58
    items = [("parts", "Parts box: what this step uses, how many, and its BOM or Prints ID (Bxx, Pxx) from the back pages."),
             ("ink", "Black lines: what you work on in this step. Grey lines: already built. Light grey: the table and context."),
             ("new", "Pale red fill: what this step adds. Tan fill: a ply part."),
             ("red", "Red outline: a printed part that doesn't exist yet, drawn so you know where it goes."),
             ("ghost", "Faint outline: pending parts (gantry, pen lifter), for clearance only."),
             ("check", "Check: do not start the next page until this passes."),
             ("warn", "⚠ unverified: a placeholder, a guess or an unmeasured number. Measure first."),
             ("gate", "🚫 gate: a part or a decision is missing before this step can be finished.")]
    for key, t in items:
        x = 30
        if key == "parts":
            s.rect(x - 8, y - 6, 16, 9, .4, r=1.5)
            s.text(x, y + 1, "4x", 3.2, "middle", 700)
        elif key == "ink":
            s.line(x - 8, y - 2.5, x + 8, y - 2.5, .45)
            s.line(x - 8, y + 1, x + 8, y + 1, .3, "#8c8c8c")
        elif key == "new":
            s.rect(x - 8, y - 4.5, 7, 6, .4, INK, "#fbe1dc")
            s.rect(x + 1, y - 4.5, 7, 6, .4, INK, "#f3e7d3")
        elif key == "red":
            s.rect(x - 8, y - 4.5, 16, 6, .45, ACC, "#fbe1dc")
        elif key == "ghost":
            s.rect(x - 8, y - 4.5, 16, 6, .3, "#d0d0d0")
        elif key == "check":
            ok_box(s, x - 3, y - 4, "")
        s.text(48, y, t, 3.3)
        y += 12.5
    steps = [f"Every number comes from {RUN}: hardware/gantry/ply_boards.py. x runs along the rails from the table's left end, "
             "y from the frame's front face toward the back, z up from the LINNMON top.",
             "Build F0 to F3 in order. F4 is a cable plan, not a build. F5 holds the gantry and pen lifter as placeholders: "
             "they list what the frame must leave for them.",
             "The frame Inspector (claude.ai/artifact/RYZArV4f7bo7fA559fdyH7) shows the same model in 3D."]
    return page("How to read", "", [], s.out(), steps, stage="")


def p_tools():
    s = Svg()
    rules = [("Measure from the table's left end and the frame's front face.", "Every x and y on these pages starts there."),
             ("Snug first, tighten last.", "Square and level the whole frame, then tighten (F1.7)."),
             ("A washer under every screw into ply.", "Every ply hole and slot is 6.5 wide: one pass of Pillar's 6.35 bit."),
             ("T-nuts go in before the part covers the slot.", "Hammer nuts drop in from the face and turn as you tighten."),
             ("Leave one end of the rails liftable until the gantry is on.", "The X plates can't slide on past a 560 (F5.1)."),
             ("Mark a placeholder number before you trust it.", "LINNMON 34 thick and ply 12 thick are not measured.")]
    y = 112
    for i, (a, b) in enumerate(rules):
        s.circ(17, y - 1.2, 4, .5, ACC if i in (1, 4) else INK, "#fff")
        s.text(17, y + .1, str(i + 1), 3.6, "middle", 700)
        s.text(26, y, a, 3.7, weight=700)
        s.text(26, y + 5, b, 3.1, c="#444")
        y += 13
    tools = [pt(i_tool("3 mm hex key", 26), 1.0, 1, "tool", "M5 button heads"), pt(i_tool("2 mm hex key", 26), 1.0, 1, "tool", "M3 button heads"),
             pt(i_tool("M5 tap + wrench", 30), 1.0, 1, "tool", "560 ends (F0.3)"), pt(i_tool("tape + square", 26), 1.0, 1, "tool", "diagonals"),
             pt(i_tool("rivnut tool", 22), 1.0, 1, "B61", "M3 (F3.3)")]
    steps = ["Lay out the tools before starting; a long tape for the 1.15 m diagonals.",
             "Two people for F1.4 (the rails) and F3.2 (the cabinet).",
             "The cabinet book (Etch Build Book) builds the boxes; this book only places them."]
    return page("F0.1", "Tools and frame rules", tools, s.out(), steps, stage=S0)


def p_kit():
    parts = (P(TABLE, "faint", [0, 0, -60]) + P(["riser_left", "riser_mid", "riser_right"], "ink", [0, 0, -25]) + P(ENDS + MID_560, "ink")
             + P(RAILS, "ink", [0, 0, 45]) + P(END_PLATES, "ply") + P(["end_plate_left"], "ply", [-70, 0, 0]) + P(["end_plate_right"], "ply", [70, 0, 0])
             + P(["base_board"], "ply", [0, 0, 110]) + P(["shelf"], "ply", [0, 0, 170]) + P(["laptop_board"], "ply", [0, 0, 230])
             + P(BRACKETS, "red", [0, 0, 45]))
    parts = [p for p in parts if not (p["name"].startswith("end_plate") and "off" not in p)]
    anchors = {"rail": (500, 0, 165), "riser": (20, RX0, -25), "mid": (662, 560, 60), "ep": (-82, RX0, 20), "bb": (1015, 300, 202),
               "sh": (1000, 580, 302), "lb": (PB.cab_xc() + 150, PB.CAB_YC + 235, PB.cab_top() + PB.SPACER + 230), "brk": (0, -6, 165)}
    pic = dict(parts=parts, az=-35, el=26, anchors=anchors, labels=[
        ("rail", "2 × 2040 × 1000", -18, -14), ("riser", "3 × 4040 × 300", -30, 2), ("mid", "third 560 ⚠", 14, -6, ACC),
        ("ep", "2 end plates", 14, 14), ("bb", "base board", 8, 8), ("sh", "shelf", 8, -4), ("lb", "laptop board", 6, -6),
        ("brk", "4 corner brackets\n(printed, pending)", -6, -14, ACC)])
    kit = [EXT1000, EXT560, EXTMID, RISER, pt(i_ply("base_board"), 1, 1, "B74", "base board"), pt(i_ply("shelf", 18), 1, 1, "B74", "shelf"),
           pt(i_ply("laptop_board", 18), 1, 1, "B74", "laptop board"), pt(i_ply("end_plate", 20), 1, 2, "B74", "end plate"),
           pt(i_print("bracket"), 1, 4, "P20", "corner bracket")]
    steps = ["Put every part on the bench and tick it against the BOM page at the back.",
             f"Ply: the five parts from cut files v1 (Pillar CNC order, T39), {PB.T:.0f} mm.",
             f"Risers: three 300 long pieces of 4040, ends cut square (T39)."]
    notes = [f"🚫 Third 2040 × 560: no BOM line. The #9216 order (3500 cut to 4) left about {SPARE_9216:.0f}. Buy or cut one first.",
             "🚫 Corner brackets P20 not printed (T31 test print, then T32). F1.5 waits for them.",
             f"⚠ Ply thickness {PB.T:.0f} is nominal: measure the offcuts."]
    return pg("F0.2", "Kit check", kit, pic, steps, notes, "Every part here, or its gate noted", S0)


def p_tap():
    parts = P(["end_left"], "ink") + P(["riser_left"], "faint")
    anchors = {"b1": (10, 0, PB.END_Z0 + 10), "b2": (10, 0, PB.END_Z0 + 30), "b3": (10, PB.END_L, PB.END_Z0 + 10)}
    pic = dict(parts=parts, az=-28, el=22, anchors=anchors, margin=.08, labels=[
        ("b1", "tap M5", -20, 12, ACC), ("b2", "tap M5", -20, -10, ACC), ("b3", "same at the far end", 10, -12)])
    steps = [f"Tap both bores at both ends of the two end 560s: {N_BRK * BRK_TAP} holes. The middle 560 is not tapped.",
             "Cutting oil, half a turn back every turn. Blow the chips out.",
             "Run an M5 × 20 in by hand to check each thread."]
    notes = ["The corner brackets (F1.5) screw in here. Tapping can be done now, before they're printed (Tracker T31)."]
    return pg("F0.3", "Tap the 560 ends", [pt(i_tool("M5 tap", 16), 1, 1, "tool", "M5 tap"), M5_20(1)], pic, steps, notes,
                f"All {N_BRK * BRK_TAP} take an M5 × 20 by hand", S0)


# ============================================================================
# stage 1: frame
# ============================================================================
def p_risers():
    parts = P(TABLE, "faint") + P(RISERS, "new")
    mx0, mx1 = PB.RISER_X["mid"]
    anchors = {"l": (0, RX0, 40), "m": ((mx0 + mx1) / 2, RX0, 40), "r": (1000, RX1, 40), "f": (20, RX0, 0), "e": (0, TABLE_FRONT, 0)}
    pic = dict(parts=parts, az=-35, el=30, anchors=anchors, labels=[
        ("l", "flush with the\ntable's left end", -6, -16), ("m", f"centre at x {(mx0 + mx1) / 2:.0f}", -4, -18),
        ("r", "flush with the\nright end", 6, -14), ("f", f"{RX0 - TABLE_FRONT:.0f} from the front edge", -8, 18, ACC)])
    steps = [f"Lay the three 4040 risers flat across the table, {PB.RISER_L:.0f} long front to back.",
             "Left riser flush with the table's left end; right riser flush with the right end.",
             f"Middle riser centred at x {(mx0 + mx1) / 2:.0f} from the left end (its faces at {mx0:.0f} and {mx1:.0f}).",
             f"Each riser {RX0 - TABLE_FRONT:.0f} in from the table's front edge and {PB.TABLE_Y if hasattr(PB, 'TABLE_Y') else 600 - (RX1 - TABLE_FRONT):.0f} from the back edge."]
    return pg("F1.1", "Risers on the table", [RISER], pic, steps, [], f"{RX0 - TABLE_FRONT:.0f} front and back on all three risers", S1)


def p_ends():
    parts = P(TABLE, "faint") + P(RISERS, "done") + P(ENDS, "new")
    anchors = {"l": (0, 0, 80), "o": (10, RX0, 40), "r": (1000, 560, 80), "fe": (0, 0, 40)}
    pic = dict(parts=parts, az=-35, el=30, anchors=anchors, labels=[
        ("l", "outer face flush\nwith the table end", -6, -16), ("o", f"{RX0:.0f} overhang", -10, 14),
        ("r", "same at the right end", 6, -10), ("fe", f"{-TABLE_FRONT:.0f} from the front edge", -4, 22, ACC)])
    steps = ["Stand a 2040 × 560 on each end riser, 40 side up.",
             "Outer face flush with the table's end, the same plane as the riser's end.",
             f"Centred on the riser: {RX0:.0f} overhangs it at the front and at the back.",
             f"Front end {-TABLE_FRONT:.0f} in from the table's front edge, back end {-TABLE_FRONT:.0f} in from the back edge."]
    return pg("F1.2", "End crossbars", [EXT560], pic, steps, ["Loose for now: the end plates (F1.6) fix them to the risers."],
                f"{-TABLE_FRONT:.0f} front and back, both ends", S1)


def p_mid():
    parts = P(TABLE, "faint") + P(RISERS + ENDS, "done") + P(MID_560, "new")
    anchors = {"m": (PB.MID_X0, 0, 80), "mb": (PB.MID_X0, 560, 80)}
    pic = dict(parts=parts, az=-35, el=30, anchors=anchors, labels=[
        ("m", f"left face at x {PB.MID_X0:.0f}", -8, -16, ACC), ("mb", f"x {PB.MID_X0:.0f} here too", 6, -10, ACC)])
    steps = [f"Stand the third 560 on the middle riser, its left face {PB.MID_X0:.0f} from the table's left end.",
             f"Measure {PB.MID_X0:.0f} at its front end and at its back end, so it's parallel to the end 560s.",
             f"Why {PB.MID_X0:.0f}: the gantry's right limit. Its wheels stop {PB.MID_X0 - GANTRY_X1:.1f} short of this face."]
    notes = ["It only sits on the riser. The base board's two slots lock it (F2.1); printed L brackets per rail come later (P21, not designed).",
             "🚫 Needs the third 560 (F0.2)."]
    return pg("F1.3", "Middle crossbar", [EXTMID], pic, steps, notes, f"{PB.MID_X0:.0f} at both ends of the middle 560", S1)


def p_rails():
    parts = P(TABLE, "faint") + P(RISERS + ENDS + MID_560, "done") + P(RAILS, "new")
    anchors = {"l": (0, 0, 120), "r": (1000, 560, 120), "m": (PB.MID_X0 + 10, 0, 80)}
    pic = dict(parts=parts, az=-35, el=30, anchors=anchors, labels=[
        ("l", "flush with the table end\nand the 560's front", -6, -16), ("r", "flush at the right end", 6, -12),
        ("m", "rests on the middle 560", 4, 18)])
    steps = ["Two people. Lay a 2040 × 1000 on the 560s at the front, 40 side up, and one at the back.",
             "Each rail flush with both table ends and with the 560s' outer faces (front face of the frame = y 0).",
             f"The rails sit at z {PB.RZ0:.0f} to {PB.RAIL_TOP:.0f} over the tabletop."]
    notes = ["Nothing holds them yet. Weight or clamp them until the corner brackets are on (F1.5)."]
    return pg("F1.4", "Rails", [EXT1000], pic, steps, notes, "Both rails touch all three 560s: a paper strip drags at each", S1)


def p_brackets():
    parts = P(TABLE, "faint") + P(FRAME, "done") + P(BRACKETS, "red")
    anchors = {"t": (10, -6, PB.END_Z0 + 20), "r": (22, -6, PB.RZ0 + 20), "fr": (1000, -6, PB.RZ0 + 20)}
    pic = dict(parts=parts, az=-35, el=24, anchors=anchors, labels=[
        ("t", f"{BRK_TAP} × M5 × 20\ninto the tapped end", -8, 16, ACC), ("r", f"{BRK_RAIL} × M5 × 12\n+ T-nuts in the rail", -10, -18, ACC),
        ("fr", "tighten this end (F1.7)", 6, -10)])
    steps = ["Two T-nuts in each outer slot of the rail end (two slots): 4 per corner.",
             f"Bracket flat on the frame's front (or back) face: {BRK_TAP} × M5 × 20 into the 560's tapped end, {BRK_RAIL} × M5 × 12 into the T-nuts.",
             "All four corners. Snug only: squaring is F1.7.",
             "Left end: stays snug, never tight, until the gantry is on (F5.1)."]
    notes = ["🚫 Not printed: P20 waits for the T31 test print (fits of the M5 holes), then T32. Until then do F1.6 with the rails clamped.",
             "⚠ Print material: PLA in the Tracker (T32), PETG in the run-9 inspector. Decide at T32."]
    return pg("F1.5", "Corner brackets", [pt(i_print("bracket"), 1, N_BRK, "P20", "corner bracket"), M5_20(N_BRK * BRK_TAP),
                                            M5_12(N_BRK * BRK_RAIL), TNUT(N_BRK * BRK_RAIL)], pic, steps, notes,
                "Rails can't slide on the 560s at any corner", S1)


def p_end_plates():
    parts = P(TABLE, "faint") + P(FRAME, "done") + P(BRACKETS, "ghost") + P(["end_plate_left"], "ply", [-60, 0, 0]) + P(["end_plate_right"], "ply")
    yh0, yh1 = PB.END_HOLE_Y["560"]
    anchors = {"h560": (-72, yh0, PB.END_HOLE_Z["560"][1]), "hr": (-72, yh0, PB.END_HOLE_Z["riser"][0]), "slot560": (0, yh0, PB.END_HOLE_Z["560"][1]),
               "lip": (-72, (RX0 + RX1) / 2, -PB.TABLE_T), "tr": (1012, RX1, 0)}
    pic = dict(parts=parts, az=-52, el=20, anchors=anchors, arrows=[("h560", "slot560")], labels=[
        ("h560", "4 into the 560's\ntwo outer slots", -6, -16), ("hr", "4 into the riser's\ntwo slots", -8, 10),
        ("lip", f"lip {PB.TABLE_T:.0f} down the\ntable's end edge", 4, 20, ACC), ("tr", "right plate: same", 6, -12)])
    steps = ["Two T-nuts in each outer slot of the end 560 and of its riser: 8 per end.",
             f"Ply end plate on, lip down over the LINNMON's end edge, centred like the riser ({PB.END_PLATE_Y[1] - PB.END_PLATE_Y[0]:.0f} long).",
             f"8 × M5 + washer: holes {yh1 - yh0:.0f} apart along the plate, rows at the 560's and the riser's slot centres.",
             "Push the lip hard against the table's end edge, then snug. Both ends."]
    notes = [f"⚠ Lip depth {PB.TABLE_T:.0f} = LINNMON top thickness, a placeholder: measure the table.",
             f"⚠ Screw length: {PB.T:.0f} ply + washer + T-nut is not set in the repo. Try one M5 × 20 first: it must pull tight without bottoming in the slot.",
             "Accepted in run 9: the top hole row is 6.8 from the plate's edge (Pillar's rule asks 20)."]
    return pg("F1.6", "End plates", [pt(i_ply("end_plate", 26), 1, 2, "B74", "end plate"), M5_PLY(N_EP), WASH(N_EP), TNUT(N_EP)],
                pic, steps, notes, "Push the frame along the table: it can't move either way", S1)


def p_square():
    parts = P(TABLE, "faint") + P(FRAME + BRACKETS + END_PLATES, "ink")
    anchors = {"a": (0, 0, 120), "b": (1000, 560, 120), "c": (1000, 0, 120), "d": (0, 560, 120)}
    pic = dict(parts=parts, az=0, el=72, anchors=anchors, arrows=[("a", "b"), ("c", "d")], margin=.08, labels=[
        ("a", "front-left corner", 4, 12), ("b", "back-right", 4, -8), ("c", "front-right", 4, 12), ("d", "back-left", 4, -8)])
    steps = [f"Measure both diagonals over the rail tops, outer corner to outer corner: each should be {DIAG:.1f}.",
             "Different? Tap the long diagonal's corners together, measure again.",
             f"Outer width {PB.END_L:.0f} at the left end, at the middle 560 and at the right end.",
             "Flat: press each corner of each rail; nothing rocks. Then tighten the right-end brackets and both end plates."]
    notes = [f"Diagonal {DIAG:.1f} is from the model (1000 × {PB.END_L:.0f}). Equal within 1 mm is a target, not from the repo.",
             "Left-end corner brackets stay snug (F5.1)."]
    return pg("F1.7", "Square and flat", [pt(i_tool("tape", 14), 1, 1, "tool", "long tape")], pic, steps, notes,
                "Diagonals equal, width the same at three places, no rocking", S1)


# ============================================================================
# stage 2: base board
# ============================================================================
def p_board():
    parts = P(TABLE, "faint") + P(FRAME + BRACKETS + END_PLATES, "done") + P(["base_board"], "ply", [0, 0, 70])
    s0, s1 = PB.BOARD_Y[0] + 100, PB.BOARD_Y[1] - 100
    anchors = {"se": (PB.PW / 2, s0, 162), "sm": (PB.MID_X0 + PB.PW / 2, s1, 162), "st": (PB.BOARD_X[1], 300, 162), "g": (500, 21, 80)}
    pic = dict(parts=parts, az=-35, el=30, anchors=anchors, labels=[
        ("se", "slots along y over\nthe end 560s", -8, -14), ("sm", "slots along x:\nmiddle 560 ±10", 2, -18, ACC),
        ("st", f"steps {PB.STEP:.0f} past\nthe table end", 6, 10), ("g", "1 mm gap to each rail", -4, 20)])
    steps = [f"Two T-nuts in the top slot of each 560, under the board's slots ({N_BB} in all).",
             f"Lower the board between the rails onto the 560s: {PB.BOARD_X[1] - PB.BOARD_X[0]:.0f} × {PB.BOARD_Y[1] - PB.BOARD_Y[0]:.0f}, 1 mm clear of each rail.",
             f"It steps {PB.STEP:.0f} past each table end, {PB.STEP - PB.T:.0f} past each end plate.",
             f"Slide the middle 560 in its slots until its left face reads x {PB.MID_X0:.0f} again, then M5 + washer in all {N_BB}."]
    notes = [f"⚠ Same screw length question as F1.6 ({PB.T:.0f} ply + washer + T-nut)."]
    return pg("F2.1", "Base board", [pt(i_ply("base_board"), 1, 1, "B74", "base board"), M5_PLY(N_BB), WASH(N_BB), TNUT(N_BB)], pic,
                steps, notes, f"Middle 560 at {PB.MID_X0:.0f}; board flat, {PB.RAIL_TOP - PAPER:.0f} below the rail tops (if the ply is {PB.T:.0f})", S2)


# ============================================================================
# stage 3: cabinet
# ============================================================================
def p_shelf():
    parts = P(TABLE, "faint") + P(FRAME + BRACKETS + END_PLATES + ["base_board"], "done") + P(["shelf"], "ply", [0, 0, 60])
    x0, x1, y0, y1 = PB.SHELF
    anchors = {"e": (x0, y0, 192), "s": (x0 + 50, PB.PW / 2, 192), "g": (GANTRY_X1, 0, 120)}
    pic = dict(parts=parts, az=-35, el=30, anchors=anchors, labels=[
        ("e", f"left edge at x {x0:.0f}", -8, -14, ACC), ("s", "4 slots over the\nrails' top slots", -6, 18),
        ("g", f"gantry stops at {GANTRY_X1:.1f}", -10, 22)])
    steps = [f"Two T-nuts in each rail's top slot, at x {x0 + 50:.0f} and {x1 - 50:.0f}.",
             f"Shelf on the rails from x {x0:.0f} to the table's right end, flush with the table's front and back edges.",
             f"{N_SH} × M5 + washer through its slots."]
    notes = [f"Its left edge is {x0 - GANTRY_X1:.1f} past where the X plates stop: keep it there."]
    return pg("F3.1", "Cabinet shelf", [pt(i_ply("shelf", 22), 1, 1, "B74", "shelf"), M5_PLY(N_SH), WASH(N_SH), TNUT(N_SH)], pic,
                steps, notes, "Shelf flat on both rails, left edge at its mark", S3)


def p_cabinet():
    parts = P(TABLE, "faint") + P(FRAME + BRACKETS + END_PLATES + ["base_board", "shelf"], "done") + P(CAB, "new")
    z0 = PB.RAIL_TOP + PB.T
    anchors = {"f": (PB.CAB_X0, CAB_Y0, z0 + 60), "gap": (PB.SHELF[0] + 20, CAB_Y0, z0), "back": (PB.CAB_X0 + PB.CAB_D, PB.CAB_YC + PB.CAB_W / 2, z0)}
    pic = dict(parts=parts, az=-35, el=24, anchors=anchors, labels=[
        ("f", "front (GX plugs) faces\nthe drawing area", -30, -22, ACC), ("gap", f"{PB.CAB_X0 - PB.SHELF[0]:.0f} gap for the plugs", -6, 16),
        ("back", f"{PB.SHELF[1] - PB.CAB_X0 - PB.CAB_D:.0f} to the table end", 6, 10)])
    steps = ["Build and stack the boxes per the cabinet book (Etch Build Book 3.3): power box below, control box on top.",
             "Two people: lift the stack onto the shelf, front toward the drawing area (toward the left end).",
             f"Front face {PB.CAB_X0 - PB.SHELF[0]:.0f} from the shelf's left edge; centred front to back ({CAB_Y0 - TABLE_FRONT:.0f} from the table's front edge)."]
    notes = [f"⚠ Box heights from enclosure.py; rubber feet {PB.CAB_FEET:.0f} assumed.", "🚫 Stacking feet P14 not modelled yet (cabinet book 3.3)."]
    return pg("F3.2", "Cabinet on the shelf", [pt(B.i_label("box stack", 20, 12, "#eee"), 1, 1, "book", "cabinet"),
                                                pt(B.i_label("feet", 12, 6, "#eee"), 1, 4, "B82", "rubber feet")], pic, steps, notes,
                f"{PB.CAB_X0 - PB.SHELF[0]:.0f} clear in front of the GX plugs; nothing overhangs the shelf", S3)


def p_laptop():
    parts = (P(TABLE, "faint") + P(FRAME + BRACKETS + END_PLATES + ["base_board", "shelf"], "done") + P(CAB, "ink") + P(LID, "new")
             + P(["laptop_board"], "ply", [0, 0, 60]))
    top = PB.cab_top()
    x, y = PB.lid_to_world(*PB.ACC_LID[0])
    fx, fy = PB.lid_to_world(*PB.LID_FIX[0])
    anchors = {"sp": (x, y, top + PB.SPACER), "fix": (fx, fy, top + PB.LID_FIX_H), "lb": (PB.cab_xc(), PB.CAB_YC + PB.LAPTOP[0] / 2, top + PB.SPACER + PB.T + 60)}
    pic = dict(parts=parts, az=-35, el=30, anchors=anchors, labels=[
        ("sp", "3 printed washers\nper corner", -10, 14, ACC), ("fix", "lid fixing heads:\n2.4 clear", -8, 22), ("lb", f"{PB.LAPTOP[0]:.0f} × {PB.LAPTOP[1]:.0f}", 6, -8)])
    ax = abs(PB.ACC_LID[0][0]) * 2
    az_ = abs(PB.ACC_LID[0][1]) * 2
    steps = [f"M3 rivnuts in the control lid's four Ø5 accessory holes ({ax:.0f} × {az_:.0f} apart).",
             "Three printed Ø15 × 2 washers on each rivnut: 6 mm, over the lid fixing heads (3.6 proud).",
             "Laptop board on, its slots over the rivnuts; a printed washer on top, then M3 × 20 button head."]
    notes = ["⚠ M3 × 20 button is not in the stock set (M3: 10/12/16 CSK, 8 pan): length unverified.",
             "Replaces the cabinet book's page 3.4 (\"board ≥ 40 cm\").",
             f"⚠ Laptop board top about z {top + PB.SPACER + PB.T:.0f} (about {(top + PB.SPACER + PB.T) / 10:.0f} cm over the table): box heights approximate."]
    return pg("F3.3", "Laptop board", [pt(i_ply("laptop_board", 18), 1, 1, "B74", "laptop board"), pt(B.i_rivnut(), 1.6, N_LB, "B80", "M3 rivnut"),
                                        pt(B.i_washer(15, 2, fill="#fbe1dc"), 1.4, N_LB * 4, "P22", "printed washer"), pt(i_m3(20), 1.5, N_LB, "B81", "M3 × 20 button")],
                pic, steps, notes, "Board flat; it doesn't touch the three lid fixing heads", S3)


# ============================================================================
# stage 4: cables, as far as known
# ============================================================================
def p_cables():
    parts = (P(TABLE, "faint") + P(FRAME + BRACKETS + END_PLATES + ["base_board", "shelf"], "done") + P(CAB, "ink")
             + P(GANTRY + HEAD, "ghost") + P(["zone_reach"], "red"))
    anchors = {"gx": (PB.CAB_X0, PB.CAB_YC, PB.RAIL_TOP + PB.T + 120), "gap": ((PB.SHELF[0] + PB.CAB_X0) / 2, PB.CAB_YC, PB.RAIL_TOP + PB.T),
               "mf": (300, -40, 60), "mb": (300, 600, 60), "yc": (330, 280, 160), "reach": (REACH[0], REACH[1], PAPER)}
    pic = dict(parts=parts, az=0, el=62, anchors=anchors, margin=.06, labels=[
        ("gx", "GX plugs: steppers,\nservo, endstops", 4, -18), ("gap", f"{PB.CAB_X0 - PB.SHELF[0]:.0f} plug gap", 6, 12),
        ("mf", "X motor, front\n(moves with the gantry)", -6, 14), ("mb", "X motor, back", -6, -12),
        ("yc", "Y motor + servo\non the carriage", 6, -16), ("reach", "pen reach (keep clear)", -8, 18, ACC)])
    steps = ["Known: every cable leaves the control box's front through GX16 plugs into the gap in front of it.",
             "Moving ends: two X motors (one per X plate), the Y motor and the pen-lift servo on the carriage.",
             "In stock for the route: two 1 m drag chains 10 × 15, stepper cable 4-core screened (B46), endstop cable (B47), servo cable high-flex (B48).",
             "Keep out of: the rails' top and bottom V-grooves over the wheel path, the gap between the X plates and the middle 560, the board's drawing area."]
    notes = ["🚫 Route not designed: drag-chain mounts, where the chains lie, endstop positions and their cables. Decide with the gantry (F5.1).",
             f"Wheel path from the model: X plates span x {GANTRY_X0:.0f} to {GANTRY_X1:.0f} over the full travel."]
    return pg("F4.1", "Cable plan (as far as known)", [pt(B.i_label("drag chain", 22, 8), 1, 2, "B83", "10 × 15, 1 m")], pic, steps, notes,
                "Nothing in the wheel path; nothing on the drawing area", S4)


# ============================================================================
# stage 5: pending parts (placeholders the book can grow into)
# ============================================================================
def p_gantry():
    parts = (P(TABLE, "faint") + P(FRAME + END_PLATES + ["base_board", "shelf"], "done") + P(BRACKETS, "ink")
             + P(GANTRY, "red") + P(CAB, "faint"))
    anchors = {"w": (300 - 35, 0, PB.RZ0), "brk": (32, -6, PB.RZ0 + 40), "mid": (PB.MID_X0, 0, PB.RZ0), "bar": (300, PB.END_L + 70, PB.BAR_ZC),
               "m": (300, -40, 40)}
    pic = dict(parts=parts, az=-35, el=24, anchors=anchors, labels=[
        ("w", "bottom wheels run under\nthe rail: they can't pass a 560", -8, 22, ACC), ("brk", "left limit: bar x 112\n(the bracket arm)", -6, -18),
        ("mid", f"right limit: bar x {PB.BAR_MAX:.0f},\n{PB.MID_X0 - GANTRY_X1:.1f} clear", 4, 22), ("bar", "700 bar through\nboth X plates", 4, -12),
        ("m", "motors ≥ 28.6\nover the table", -50, 2)])
    steps = ["Pending: 2 X plates (P23, ACRO outline, PETG), printed after the T31 test print. Bought parts in hand: 700 2020 bar, 2 NEMA17.",
             "Fitting: the X plates can't slide on past an end 560. Either fit the wheels round the rail in place, or lift one rail off the left end, slide both plates on, set it back.",
             "So: the left-end corner brackets stay snug (F1.5, F1.7). Rails' top and bottom grooves stay free of screws and T-nuts from x 65 to 647.",
             "Per X plate: 4 V-wheels on M5 × 30 + 6 mm spacer + washer + nyloc; NEMA17 on 4 × M3 × 10; bar collar M5 × 12 + T-nut."]
    notes = ["⚠ Wheel Ø24.4 × 10.2 and the 6 mm spacer are catalogue numbers; no eccentric spacers are in the BOM. Spacers: 8 needed, not ordered.",
             "⚠ V-wheels: frame.py lists 8 as bought; no Workshop BOM line found.",
             f"From the model: travel bar x {PB.LEFT_LIMIT:.0f} to {PB.BAR_MAX:.0f} = {PB.BAR_MAX - PB.LEFT_LIMIT:.0f}; bar underside {BAR_UNDER - PAPER:.1f} over the paper."]
    parts_box = [pt(i_print("X plate", 18, 12), 1, 2, "P23", "X plate PETG"), pt(i_m5(30), 1.2, 8, "M5×30", "wheel axles"),
                 pt(i_m3(10), 1.5, 8, "M3×10", "NEMA17")]
    return pg("F5.1", "Gantry plates (pending parts)", parts_box, pic, steps, notes, "Later: gantry rolls x 112 to 600 with no tight spot", S5)


def p_lifter():
    parts = P(["linnmon"], "faint") + P(["rail_front", "rail_back", "end_left", "riser_left", "base_board"], "done") + P(["bar"], "ink") + P(HEAD, "red") + P(["xplate_back"], "ghost")
    yc = PB.END_L / 2
    anchors = {"bar": (300, yc, PB.BAR_ZC), "under": (300, yc - 120, BAR_UNDER), "paper": (300, yc - 120, PAPER), "car": (300 + PB.BAR / 2 + 10, yc, PB.BAR_ZC + 30)}
    pic = dict(parts=parts, az=-90, el=0, anchors=anchors, margin=.06, labels=[
        ("bar", f"bar centre: {PB.BAR_ZC - PAPER:.1f} over the paper", -30, -14), ("under", f"bar underside {BAR_UNDER - PAPER:.1f} over the paper", -30, 8),
        ("paper", f"paper = board top, z {PAPER:.0f}", -30, 16), ("car", "Y carriage: plain-plate stand-in", 25, -18, ACC)])
    steps = ["Pending: the Y carriage (T33) and the pen lifter (T17, docs/PEN_LIFTER.md: gravity down, a 9 g servo only lifts, 4 mm stroke).",
             f"From the frame: pen drop from bar centre to paper {PB.BAR_ZC - PAPER:.1f}; bar underside {BAR_UNDER - PAPER:.1f} over the paper.",
             f"Reach about {REACH[2] - REACH[0]:.0f} × {REACH[3] - REACH[1]:.0f}: A3 fits, centred in it; the A2 mat is a format only.",
             "Servo cable from the carriage to the servo GX plug (F4.1); never stall the servo at end of travel (FINDINGS 7)."]
    notes = [f"⚠ Pen {PB.PEN_DX:.0f} ahead of the bar is a placeholder: reach and the A3 box move with it.",
             f"⚠ Drop assumes {PB.T:.0f} ply and catalogue wheels: re-measure on the built frame before the lifter is printed."]
    return pg("F5.2", "Pen lifter and Y carriage (pending)", [pt(i_print("lifter set", 22, 10), 1, "1 set", "P24", "lifter + carriage")],
                pic, steps, notes, "Later: pen down touches, pen up clears, servo never stalls", S5)


def p_open():
    s = Svg()
    rows = [("🚫", "Third 2040 × 560", f"No BOM line; #9216 left ~{SPARE_9216:.0f}", "F1.3"),
            ("🚫", "Corner brackets P20 ×4", "T31 test print, then T32", "F1.5"),
            ("🚫", "Ply parts, 4040 risers", "Pillar CNC order + cut risers (T39)", "F1.1-F3.3"),
            ("🚫", "Stacking feet P14", "Not modelled (cabinet book)", "F3.2"),
            ("🚫", "Cable route", "Chains, endstops not designed", "F4.1"),
            ("⚠", "Ply screw length", f"{N_PLY} joints; test one M5 × 20", "F1.6-F3.1"),
            ("⚠", "M5 stock", "T-nuts OK; M5 × 20, washers 4 short", "BOM"),
            ("⚠", "LINNMON thickness", f"{PB.TABLE_T:.0f} placeholder (end plate lip)", "F1.6"),
            ("⚠", "Ply thickness", f"{PB.T:.0f} nominal (board step, pen drop)", "F2.1"),
            ("⚠", "M3 × 20 button", "Not in the stock set", "F3.3"),
            ("⚠", "Lid washers P22 ×16", "washers.py COUNT 14; +16 here", "F3.3"),
            ("⚠", "Bracket material", "PLA (Tracker) vs PETG (inspector)", "F1.5"),
            ("·", "Middle-560 L brackets P21", "Not designed (T41)", "F1.3"),
            ("·", "frame.py", "Still run 6; run 9 is ply_boards.py", "all")]
    y = 52
    for mark, a, b, st in rows:
        s.text(12, y, mark, 3.4, c=ACC if mark != "·" else MID)
        s.text(20, y, a, 3.2, weight=700)
        s.text(78, y, b, 3.0, c="#333")
        s.text(160, y, st, 3.0, "end", c=MID)
        y += 9.6
    steps = ["Clear the 🚫 lines before the steps they block; F1.1 to F1.4 and F2.1 can start as soon as the ply, risers and third 560 exist.",
             "Each ⚠ is a measurement or a choice: write the answer in the Handoff, then this book gets redrawn.",
             "To add the gantry later: replace F5.1 and F5.2 with real steps; the frame steps don't change."]
    return page("F5.3", "Open items before the first move", [], s.out(), steps, stage=S5)


# ============================================================================
# back matter
# ============================================================================
def table_page(num, rows, cols, widths, title=""):
    s = Svg()
    y, x = 60, 10
    for c, w in zip(cols, widths):
        s.text(x, y, c, 2.8, weight=700)
        x += w
    s.line(10, y + 2, PW - 10, y + 2, .4)
    for i, r in enumerate(rows):
        y += 6
        if i % 2:
            s.rect(10, y - 4.2, PW - 20, 6, 0, fill="#f4f4f2")
        x = 10
        for c, w in zip(r, widths):
            s.text(x, y, c[: int(w / 1.45)], 2.7, c=ACC if ("⚠" in c or "short" in c or "Need" in c) else INK)
            x += w
    out = page(num, "", [], s.out(), [f"Counts from {RUN} and the Workshop BOM, as of {TODAY}.",
                                       "Workshop BOM (claude.ai/artifact/BYFjNCtQzwpjw3YpGsvE38) is where these get ordered."])
    B.TOC[-1] = (num, title, "", 0)
    return out


def write_tsvs():
    (HERE / "frame_bom.tsv").write_text("ID\tItem\tSpec\tQty\tStep\tStatus\n" + "\n".join("\t".join(r) for r in BOM) + "\n")
    (HERE / "frame_prints.tsv").write_text("ID\tPart\tSource\tQty\tStep\tStatus\n" + "\n".join("\t".join(r) for r in PRINTS) + "\n")


PAGES = [p_legend, p_tools, p_kit, p_tap, p_risers, p_ends, p_mid, p_rails, p_brackets, p_end_plates, p_square, p_board,
         p_shelf, p_cabinet, p_laptop, p_cables, p_gantry, p_lifter, p_open]


def html():
    B.TOC.clear()
    pages = [p_cover()] + [p() for p in PAGES]
    pages.append(table_page("BOM", BOM, ["ID", "Item", "Spec", "Qty", "Step", "Status"], [12, 50, 104, 18, 26, 67], "Frame parts and hardware"))
    pages.append(table_page("Prints", PRINTS, ["ID", "Part", "Source", "Qty", "Step", "Status"], [12, 62, 92, 16, 22, 73], "Printed parts"))
    pages.insert(1, B.p_contents([(i, t) for i, t in enumerate(B.TOC)], 3))
    return f"""<title>Etch Frame Build Book</title>
<meta name="claude:viewport-fit-sides" content="cover">
<style>
/* layout: a stack of A4-landscape pages on a desk-grey ground (same as the cabinet book) */
:root{{--desk:#e6e6e2;--paper:#fff;--shadow:rgba(0,0,0,.22)}}
@media (prefers-color-scheme: dark){{:root:not([data-theme="light"]){{--desk:#262624;--shadow:rgba(0,0,0,.6);color-scheme:dark}}}}
:root[data-theme="dark"]{{--desk:#262624;--shadow:rgba(0,0,0,.6);color-scheme:dark}}
body{{background:var(--desk);padding-block:16px;padding-left:max(16px,env(safe-area-inset-left,0px));padding-right:max(16px,env(safe-area-inset-right,0px))}}
.page{{display:block;width:100%;max-width:1100px;margin:0 auto 16px;background:var(--paper);box-shadow:0 1px 4px var(--shadow)}}
</style>
{chr(10).join(pages)}
"""


if __name__ == "__main__":
    try:
        out = HERE / "frame_book.html"
        out.write_text(html())
        write_tsvs()
        print("wrote", out, len(PAGES) + 1, "drawn pages")
    finally:
        R.close()
