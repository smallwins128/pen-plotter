"""Room R05 Harbor: build the two multi-page artifacts (Harbor Now, Harbor Plans).

Sub-pages ship as extra files of one artifact, so each needs its own document
shell and a link back to its index page.

    python3 build_harbor.py         # writes build/now/ and build/plans/
    python3 build_harbor.py now     # only Harbor Now

Pages may embed an STL as "@@STL:name@@" (base64 of hardware/out/harbor/name.stl) or a JSON file as "@@JSON:name@@"
(hardware/out/harbor/name.json, e.g. wall_d from pack_wall_d.py); run the part's script first.
"""
import base64
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LOFI = os.path.join(HERE, "lofi")
SHELL = ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
         '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
         '<style>html,body{{margin:0}}</style></head><body>\n{body}\n</body></html>\n')
NAV = ('<p style="margin:0;font:500 .85rem \'IBM Plex Mono\',ui-monospace,monospace">'
       '<a href="./" style="color:inherit">← {back}</a></p>\n')
SETS = {
    "now": ("Harbor Now", ["room3d.html"]),
    "plans": ("Harbor Plans", ["ipad_sleeve.html", "car_rack.html", "skadis_rail.html", "skadis_layout.html", "printer_tower.html", "island_bench.html", "bench_power.html", "side_tower.html"]),
}

for folder, (back, pages) in SETS.items():
    if len(sys.argv) > 1 and folder not in sys.argv[1:]:
        continue
    out = os.path.join(HERE, "build", folder)
    os.makedirs(out, exist_ok=True)
    for name in pages:
        with open(os.path.join(LOFI, name), encoding="utf-8") as f:
            body = f.read()
        i = body.find("<main>")
        if i >= 0:
            body = body[:i + 6] + "\n" + NAV.format(back=back) + body[i + 6:]
        body = re.sub(r"@@STL:(\w+)@@", lambda m: base64.b64encode(open(
            os.path.join(HERE, "..", "out", "harbor", m.group(1) + ".stl"), "rb").read()).decode(), body)
        body = re.sub(r"@@JSON:(\w+)@@", lambda m: open(
            os.path.join(HERE, "..", "out", "harbor", m.group(1) + ".json"), encoding="utf-8").read(), body)
        with open(os.path.join(out, name), "w", encoding="utf-8") as f:
            f.write(SHELL.format(body=body))
