"""Pack the window-insert STLs into one small binary for the enclosure inspector.

    python3 hardware/parts/web_bundle.py      # after window_meccano.py (and window_inserts.py for the logo)
    pack(src_dir, dst_file)                   # any other set of STLs (+ optional meta.json), e.g. pen_lifter.py

Layout of hardware/web/window_inserts.b64.txt (base64 of): uint32 header length, JSON header (padded to 4 bytes),
then per part: int16 xyz in 0.01 mm (shared vertices) and uint32 triangle indices.
Coordinates stay as the parts were modelled: u = x along the front, v = height in the wall, w = out of the steel.
"""
import base64
import json
import pathlib
import struct

import numpy as np
import trimesh

HW = pathlib.Path(__file__).resolve().parent.parent
SRC, DST = HW / "out" / "window_inserts", HW / "web" / "window_inserts.b64.txt"   # base64 text: artifacts serve no raw binary
# 2026-10-21: the window inserts are the Meccano panels (window_meccano.py); the magnet / acrylic / card / relief / pen
# designs are retired. The logo mount stays.
FILES = sorted((HW / "out" / "window_meccano").glob("meccano_*.stl")) + sorted(SRC.glob("logo_*.stl"))
Q = 100.0   # 0.01 mm steps; ±327 mm fits int16


def main():
    pack(SRC, DST, FILES)


def pack(src, dst, files=None):
    """files defaults to every STL in src; meta.json in src, if present, is merged into the header."""
    head, blobs, off = [], [], 0
    for f in (files if files is not None else sorted(src.glob("*.stl"))):
        m = trimesh.load(f)
        m.merge_vertices()
        v = np.round(m.vertices * Q).astype(np.int16).tobytes()
        i = m.faces.astype(np.uint32).tobytes()
        head.append(dict(name=f.stem, nv=len(m.vertices), nt=len(m.faces), v=off, i=off + len(v)))
        blobs += [v, i]
        off += len(v) + len(i)
        if off % 4:
            blobs.append(b"\0" * (4 - off % 4)); off += 4 - off % 4
    meta = json.loads((src / "meta.json").read_text()) if (src / "meta.json").exists() else {}
    h = json.dumps(dict(q=Q, parts=head, **meta)).encode()
    h += b" " * (-len(h) % 4)
    dst.write_bytes(base64.b64encode(struct.pack("<I", len(h)) + h + b"".join(blobs)))
    print(f"{len(head)} parts -> {dst.relative_to(HW.parent)} ({dst.stat().st_size / 1e6:.2f} MB)")


if __name__ == "__main__":
    main()
