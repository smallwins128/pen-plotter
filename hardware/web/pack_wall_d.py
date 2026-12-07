"""Harbor Now: pack the real Pillar stand (R13) and the Etch frame (R04, CAD run 9) for room3d.html.

Places both on wall D in room millimetres (x: wall A -> C, y up, z: wall B -> D), splits every painted
part into its paintable faces and its edges, and writes int16 triangles (0.25 mm steps) as base64 JSON:

    python3 hardware/gantry/ply_boards.py          # Etch STLs + summary.json in hardware/out/ply/
    (in the pillar repo) tools/build.sh             # out/palette-geo.json
    python3 hardware/web/pack_wall_d.py ~/ClaudeWorkspace/repos/pillar/out/palette-geo.json
                                                    # -> hardware/out/harbor/wall_d.json, embedded by build_harbor.py

Placement is from Allwin's words, not measured: Pillar stands where the slotted-angle tower stood (centre
2240 from wall A, back 20 off wall D), the Etch frame sits on the LINNMON beside it,
turned so the cabinet stack is at the wardrobe end, away from Pillar (Allwin, 2026-12-07).
"""
import base64
import json
import pathlib
import struct
import sys

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
PLY = HERE.parent / "out" / "ply"
OUT = HERE.parent / "out" / "harbor" / "wall_d.json"
Q = 0.25  # mm per int16 step: +-8.19 m, the room is 3.3 x 3.8 m

PILLAR_X, WALL_D, BACK_GAP = 2240.0, 3800.0, 20.0
LINNMON = dict(x0=940.0, z0=3200.0, top=750.0)  # Harbor Now's LINNMON item: x 0.94-1.94, z 3.2-3.8, top 0.75


def enc(tris):
    t = np.asarray(tris, dtype=np.float64).reshape(-1, 3)
    if not len(t):
        return ""
    q = np.round(t / Q)
    assert np.abs(q).max() < 32767, "out of int16 range"
    return base64.b64encode(q.astype("<i2").tobytes()).decode()


def dec(b64):
    return np.frombuffer(base64.b64decode(b64), dtype="<f4").astype(np.float64).reshape(-1, 3, 3)


def normals(t):
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


def stl(path):
    d = path.read_bytes()
    n = struct.unpack("<I", d[80:84])[0]
    a = np.frombuffer(d, dtype=np.dtype([("n", "<3f4"), ("v", "<9f4"), ("a", "<u2")]), count=n, offset=84)
    return a["v"].astype(np.float64).reshape(-1, 3, 3)


# ---------- Pillar: local mm, y up, x centred, back at z = -D/2, front (doors) at +z ----------
def pillar(geo_path):
    G = json.loads(pathlib.Path(geo_path).read_text())
    D = G["size"][2]
    zc = WALL_D - BACK_GAP - D / 2

    def place(t):  # turn 180 deg so the doors face into the room (-z)
        t = t.copy()
        t[..., 0] = PILLAR_X - t[..., 0]
        t[..., 2] = zc - t[..., 2]
        return t

    def pl(pt):  # a door pin (x, z)
        return [PILLAR_X - pt[0], zc - pt[1]]

    shell = np.concatenate([dec(G[k]) for k in ("out", "side", "in", "edge", "sedge")])
    pulls = []
    for b in G["pull"]:
        t = dec(b)
        top = normals(t)[:, 1] > 0.9
        pulls.append({"top": enc(place(t[top])), "rest": enc(place(t[~top]))})
    doors = [{"side": d["side"], "pin": pl(d["pin"]),
              "out": enc(place(dec(d["out"]))),
              "white": enc(place(np.concatenate([dec(d["in"]), dec(d["edge"])]))),
              "hw": enc(place(dec(d["hw"]))), "metal": enc(place(dec(d["metal"]))),
              "glass": enc(place(dec(d["glass"])))} for d in G["doors"]]

    def box(bb):
        (x0, y0, z0), (x1, y1, z1) = bb
        a = place(np.array([[x0, y0, z0], [x1, y1, z1]]))
        return [sorted(a[:, 0]), [y0, y1], sorted(a[:, 2])]

    return {"white": enc(place(shell)), "hinges": enc(place(dec(G["hinges"]))), "castor": enc(place(dec(G["castor"]))),
            "pull": pulls, "doors": doors, "a1": box(G["a1"]), "samla": box(G["samla"]),
            "size": G["size"], "centre": [PILLAR_X, zc]}


# ---------- Etch frame: CAD run 9, z up, LINNMON top at z = 0, front rail at y = 0 ----------
def etch():
    S = json.loads((PLY / "summary.json").read_text())

    def place(t):
        t = t.copy()
        x, y, z = t[..., 0].copy(), t[..., 1].copy(), t[..., 2].copy()
        x, y = 1000 - x, 560 - y  # turned 180 deg: cabinet stack at the wardrobe end (Allwin, 2026-12-07)
        t[..., 0] = LINNMON["x0"] + x
        t[..., 1] = LINNMON["top"] + z
        t[..., 2] = LINNMON["z0"] + 20 + y  # LINNMON spans y -20..580 in the model
        return t

    groups = {"frame": [], "printed": [], "motion": [], "cabinet": []}
    face, edge, names = [], [], []
    for p in S["parts"]:
        g = p.get("group")
        f = PLY / (p.get("file") or p["name"] + ".stl")
        if g not in ("ply", *groups) or not f.exists():
            continue
        t = place(stl(f))
        if g == "ply":
            ext = np.ptp(t.reshape(-1, 3), axis=0)
            thin = int(np.argmin(ext))  # the board's thickness axis
            big = np.abs(normals(t)[:, thin]) > 0.9
            face.append(t[big]); edge.append(t[~big]); names.append(p["name"])
        else:
            groups[g].append(t)
    out = {k: enc(np.concatenate(v)) for k, v in groups.items() if v}
    out.update(plyFace=enc(np.concatenate(face)), plyEdge=enc(np.concatenate(edge)), plyParts=names, title=S["title"])
    return out


if __name__ == "__main__":
    data = {"q": Q, "pillar": pillar(sys.argv[1]), "etch": etch()}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, separators=(",", ":")))
    print(f"{OUT} {OUT.stat().st_size / 1e6:.1f} MB; ply parts: {', '.join(data['etch']['plyParts'])}")
