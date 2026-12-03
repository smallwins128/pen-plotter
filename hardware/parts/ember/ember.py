#!/usr/bin/env python3
"""R14 Ember: pin spanner for the mirror retaining ring on a Han's Yueming CMA1309-B-A CO2 laser.

Goodwill tool for the laser shop. One flat PETG print (hub plus handle) with two hardened steel pins
pressed through the hub. The pins engage two opposite holes of the ring's 4-hole face. The hub is open in
the middle, so nothing ever touches the mirror.

    python3 ember.py               # run the checks, print PASS/FAIL
    python3 ember.py --stl OUT     # also write print-oriented STLs + summary.json (for the inspector)

Needs numpy + manifold3d (+ trimesh for the inspector). build123d isn't used here: this Mac has Python 3.9.

EVERY dimension marked PLACEHOLDER is a guess until Allwin measures the real ring at the shop
(Ember Handoff, "Measure at the shop"). Do not print the spanner for keeps before those are filled in;
print the fit coupon first.
"""
import json
import math
import pathlib
import sys

import manifold3d as m3
import numpy as np

# ---------------------------------------------------------------- measured at the shop (PLACEHOLDERS)
RING_OD = 32.0        # PLACEHOLDER outer diameter of the retaining ring (25 mm mirror, unverified)
HOLE_PCD = 26.0       # PLACEHOLDER centre-to-centre distance between two OPPOSITE spanner holes
HOLE_D = 2.5          # PLACEHOLDER spanner hole diameter
HOLE_DEPTH = 2.5      # PLACEHOLDER spanner hole depth
RING_ID = 20.0        # PLACEHOLDER clear opening of the ring (the mirror shows through it)
CLEAR_R = 75.0        # PLACEHOLDER free radius around the ring's axis before the handle hits something
CLEAR_FRONT = 25.0    # PLACEHOLDER free space straight out in front of the ring face (hub + fingers)

# ---------------------------------------------------------------- pins (bought, not printed)
PIN_D = 2.0           # steel pin: 2 mm dowel, or the shank of a 2 mm HSS drill bit cut to length
PIN_FIT = 0.05        # printed hole = PIN_D - PIN_FIT (light press in PETG; a drop of CA if loose)
PIN_PROTRUDE = HOLE_DEPTH - 0.3   # stops 0.3 mm short of the hole bottom so the hub face sits on the ring

# ---------------------------------------------------------------- printed body
T = 6.0               # body thickness (prints flat, hub face down)
HUB_WALL = 3.0        # plastic around each pin
HANDLE_W = 13.0
HANDLE_L = min(70.0, CLEAR_R - HANDLE_W / 2 - 1.0)   # hub centre to tip-hole centre
HANG_D = 6.0          # hang hole at the tip (lanyard or a hook on the machine)
SEG = 96              # circle resolution

BED = 256.0           # Bambu A1 bed


def circle(d, x=0.0, y=0.0):
    return m3.CrossSection.circle(d / 2, SEG).translate((x, y))


def hub_od():
    return HOLE_PCD + PIN_D + 2 * HUB_WALL


def bore_d():
    """Open middle: clear of the mirror, with 1.5 mm of plastic left inside the pins."""
    return min(RING_ID - 1.0, HOLE_PCD - PIN_D - 3.0)


def spanner():
    """Flat body, z = 0 is the hub face that sits on the ring; pins point down (-z) in use."""
    ho = hub_od()
    handle = m3.CrossSection.square((HANDLE_L, HANDLE_W)).translate((0, -HANDLE_W / 2))
    tip = circle(HANDLE_W, HANDLE_L, 0)
    body2d = m3.CrossSection.batch_boolean([circle(ho), handle, tip], m3.OpType.Add)
    holes = [circle(bore_d()), circle(HANG_D, HANDLE_L, 0)]
    for a in (90, 270):   # pins across the handle so the pull is square to the pin pair
        r = HOLE_PCD / 2
        holes.append(circle(PIN_D - PIN_FIT, r * math.cos(math.radians(a)), r * math.sin(math.radians(a))))
    body2d = m3.CrossSection.batch_boolean([body2d] + holes, m3.OpType.Subtract)
    body = m3.Manifold.extrude(body2d, T)
    # grip: three shallow finger grooves on the handle's top face
    for i in range(3):
        x = ho / 2 + 10 + i * 9
        if x + 3 > HANDLE_L - HANDLE_W / 2:
            break
        g = m3.Manifold.cube((3.0, HANDLE_W + 2, 1.0)).translate((x - 1.5, -HANDLE_W / 2 - 1, T - 1.0))
        body = body - g
    return body


def pins():
    """Stand-ins for the two steel pins, in their installed place (through the hub, sticking out below)."""
    length = T + PIN_PROTRUDE
    out = []
    for a in (90, 270):
        r = HOLE_PCD / 2
        p = m3.Manifold.cylinder(length, PIN_D / 2, PIN_D / 2, 32).translate(
            (r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), -PIN_PROTRUDE))
        out.append(p)
    return out


def ring_standin():
    """The machine's retaining ring (PLACEHOLDER sizes), face at z = 0, holes going down."""
    h = 6.0
    r = m3.Manifold.cylinder(h, RING_OD / 2, RING_OD / 2, SEG).translate((0, 0, -h))
    r = r - m3.Manifold.cylinder(h + 2, RING_ID / 2, RING_ID / 2, SEG).translate((0, 0, -h - 1))
    for a in (0, 90, 180, 270):
        x, y = HOLE_PCD / 2 * math.cos(math.radians(a)), HOLE_PCD / 2 * math.sin(math.radians(a))
        r = r - m3.Manifold.cylinder(HOLE_DEPTH + 0.01, HOLE_D / 2, HOLE_D / 2, 32).translate((x, y, -HOLE_DEPTH))
    return r


def coupon():
    """Fit coupon: press-fit holes for the pin (PIN_D -0.15 .. +0.10) and the hole-spacing check.

    The bar's two end holes sit at HOLE_PCD: lay the coupon on the ring and the holes must line up with
    two opposite ring holes. Print this first (10 minutes), take it to the shop with the calipers.
    """
    fits = [-0.15, -0.10, -0.05, 0.0, 0.05, 0.10]
    L = max(HOLE_PCD + 10, len(fits) * 6 + 8)
    bar = m3.CrossSection.square((L, 12)).translate((-L / 2, -6))
    holes = []
    for i, f in enumerate(fits):
        holes.append(circle(PIN_D + f, -L / 2 + 6 + i * 6, 2.5))
    for x in (-HOLE_PCD / 2, HOLE_PCD / 2):
        holes.append(circle(HOLE_D, x, -3.0))
    bar = m3.CrossSection.batch_boolean([bar] + holes, m3.OpType.Subtract)
    c = m3.Manifold.extrude(bar, 3.0)
    # a notch on the tighter end so the sizes can be read off in order (smallest at the notch)
    notch = m3.Manifold.cube((2, 2, 4)).translate((-L / 2 - 1, 5, -0.5))
    return c - notch


def as_np(man):
    mesh = man.to_mesh()
    return np.asarray(mesh.vert_properties)[:, :3], np.asarray(mesh.tri_verts)


def bbox(man):
    return man.bounding_box()


def checks():
    out = []
    ho = hub_od()
    s, ps, ring = spanner(), pins(), ring_standin()

    def add(name, ok, detail):
        out.append(dict(name=name, ok=bool(ok), detail=detail))

    add("Body is one watertight solid", s.status() == m3.Error.NoError and s.genus() >= 0 and s.volume() > 0,
        f"volume {s.volume() / 1000:.1f} cm³")
    for i, p in enumerate(ps):
        inter = (p ^ s).volume()
        # pin in a hole that is PIN_FIT smaller: the overlap is the press-fit ring only
        add(f"Pin {i + 1} is held by the hub (press fit)", 0 < inter < math.pi * PIN_D * PIN_FIT * T,
            f"interference {inter:.2f} mm³ over {T:.0f} mm grip")
        add(f"Pin {i + 1} enters a ring hole without touching the ring", (p ^ ring).volume() < 1e-6,
            f"pin Ø{PIN_D} in hole Ø{HOLE_D} (placeholder), {PIN_PROTRUDE:.1f} mm deep")
    add("Pin fits the spanner hole", PIN_D <= HOLE_D - 0.2, f"{HOLE_D - PIN_D:.2f} mm clearance (want ≥ 0.2)")
    add("Hub stays off the mirror", bore_d() < HOLE_PCD - PIN_D - 2.9 and bore_d() <= RING_ID - 1.0,
        f"open middle Ø{bore_d():.1f} vs ring opening Ø{RING_ID} (placeholder)")
    add("Plastic around each pin ≥ 1.5 mm", (HOLE_PCD - PIN_D - bore_d()) / 2 >= 1.5,
        f"{(HOLE_PCD - PIN_D - bore_d()) / 2:.1f} mm inside, {HUB_WALL} mm outside")
    add("Hub no wider than the ring + 6 mm", ho <= RING_OD + 6,
        f"hub Ø{ho:.1f}, ring Ø{RING_OD} (placeholder)")
    add("Handle fits the free radius around the mount", HANDLE_L + HANDLE_W / 2 <= CLEAR_R,
        f"reach {HANDLE_L + HANDLE_W / 2:.0f} mm vs {CLEAR_R:.0f} mm free (placeholder)")
    add("Fits in front of the ring face", T + 15 <= CLEAR_FRONT,
        f"{T:.0f} mm body + 15 mm fingers vs {CLEAR_FRONT:.0f} mm (placeholder)")
    b = bbox(s)
    add("Fits the A1 bed", b[3] - b[0] < BED and b[4] - b[1] < BED, f"{b[3] - b[0]:.0f} × {b[4] - b[1]:.0f} mm")
    return out


def write_stl(man, path):
    v, f = as_np(man)
    tri = v[f]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    rec = np.zeros(len(f), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    rec["n"], rec["v"] = n, tri
    with open(path, "wb") as fh:
        fh.write(b"R14 Ember".ljust(80, b" "))
        fh.write(np.uint32(len(f)).tobytes())
        fh.write(rec.tobytes())


def main():
    res = checks()
    for c in res:
        print(("PASS " if c["ok"] else "FAIL ") + c["name"] + " - " + c["detail"])
    if "--stl" not in sys.argv:
        return
    out = pathlib.Path(sys.argv[sys.argv.index("--stl") + 1])
    (out / "print").mkdir(parents=True, exist_ok=True)
    (out / "view").mkdir(parents=True, exist_ok=True)
    s = spanner()
    write_stl(s, out / "print" / "ember_spanner.stl")          # hub face down = as printed
    write_stl(coupon(), out / "print" / "ember_fit_coupon.stl")
    # inspector view: in use, z up, ring below; the packer expects y up, so rotate -90° about x
    rot = lambda man: man.rotate((-90, 0, 0))
    write_stl(rot(s), out / "view" / "spanner.stl")
    for i, p in enumerate(pins()):
        write_stl(rot(p), out / "view" / f"pin_{i + 1}.stl")
    write_stl(rot(ring_standin()), out / "view" / "ring.stl")
    write_stl(rot(coupon().translate((0, -hub_od() / 2 - 20, 0))), out / "view" / "coupon.stl")
    b = bbox(s)
    grams = s.volume() / 1000 * 1.27 * 0.75   # PETG 1.27 g/cm³, ~75% solid at 5 walls + 40% infill (estimate)
    summary = {
        "title": "Ember Spanner",
        "sub": f"{b[3] - b[0]:.0f} × {b[4] - b[1]:.0f} × {T:.0f} mm · 1 print + 2 steel pins · ring sizes NOT measured yet",
        "size": [b[3] - b[0], T + 6, b[4] - b[1]],
        "groups": {
            "printed": {"label": "Printed (PETG)", "note": "spanner + fit coupon", "color": "#e9a23b",
                        "grams": round(grams + 2)},
            "steel": {"label": "Steel pins Ø2", "color": "#9aa3ad"},
            "machine": {"label": "Machine ring (placeholder)", "color": "#6fb3e0", "ghost": True},
        },
        "parts": [
            {"name": "spanner", "group": "printed", "explode": [0, 30, 0]},
            {"name": "coupon", "group": "printed", "explode": [0, 30, 0]},
            {"name": "pin_1", "group": "steel", "explode": [0, 15, 0]},
            {"name": "pin_2", "group": "steel", "explode": [0, 15, 0]},
            {"name": "ring", "group": "machine", "explode": [0, -10, 0]},
        ],
        "checks": res,
        "cards": [
            {"title": "What it is",
             "html": "<p>A pin spanner for the mirror retaining ring (the 4-hole face) on the shop's Yueming "
                     "CMA1309. Two steel pins grip two opposite holes; the hub is open in the middle so it "
                     "never touches the mirror. The handle has a hang hole so it can live on the machine.</p>"},
            {"title": "Every ring size is a placeholder",
             "html": "<p>Ring OD, hole spacing, hole Ø and depth, and the free space around the mount are guesses. "
                     "Measure them at the shop, change the constants at the top of ember.py, run it again.</p>"},
            {"title": "Measure at the shop (calipers, machine off)",
             "html": "<ol><li>Ring OD</li><li>Spanner holes: count, Ø, depth</li>"
                     "<li>Centre-to-centre of two OPPOSITE holes (outside edge to outside edge minus one Ø)</li>"
                     "<li>Ring opening Ø (how much mirror shows)</li>"
                     "<li>Free radius around the ring axis, at the tightest mirror (likely mirror 2 or 3 on the gantry)</li>"
                     "<li>Free space straight out from the ring face</li>"
                     "<li>Is the ring flush or recessed in its cup? How deep?</li>"
                     "<li>Lens tube on the head: OD, ring type (slots or holes), lens Ø</li>"
                     "<li>Photo of each with the caliper in shot</li></ol>"},
            {"title": "Print (Bambu A1)",
             "html": "<ul><li>PETG, 0.4 nozzle, 0.2 mm layers, flat, hub face down, no supports</li>"
                     "<li>5 walls, 5 top / 5 bottom, 40% gyroid</li>"
                     "<li>Fit coupon first (about 10 min), then the spanner (about 45 min)</li></ul>"},
            {"title": "Pins",
             "html": "<p>2 mm steel: a dowel pin, or the smooth shank of a 2 mm HSS drill bit cut to "
                     f"{T + PIN_PROTRUDE:.1f} mm. Press in from the handle side until {PIN_PROTRUDE:.1f} mm "
                     "sticks out of the hub face; a drop of CA if loose.</p>"},
        ],
    }
    (out / "view" / "summary.json").write_text(json.dumps(summary, indent=1))
    print("wrote", out)


if __name__ == "__main__":
    main()
