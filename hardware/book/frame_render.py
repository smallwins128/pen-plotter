"""Line renders of the Etch frame (CAD run 9) for the frame build book, straight from the run-9 STLs.

Each shot is a list of parts with a style, a view direction and optional explode offsets. A headless Chromium draws
them with three.js (white faces, black edges, hidden lines removed) and returns a PNG plus the 2D position of any
named 3D anchor, so book pages can put labels and arrows on top.

Needs: the STLs from `python3 hardware/gantry/ply_boards.py RUN6.html` in hardware/out/ply/, and Python playwright
with Chromium (`pip install playwright && playwright install chromium-headless-shell`). three.js r128 is fetched
once into hardware/out/vendor/.
"""
import base64, hashlib, json, os, pathlib, struct, urllib.request

HERE = pathlib.Path(__file__).resolve().parent
STL = HERE.parent / "out" / "ply"
CACHE = HERE.parent / "out" / "book_frame"
VENDOR = HERE.parent / "out" / "vendor"
JS = {"three.min.js": "https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js",
      "LineSegmentsGeometry.js": "https://cdn.jsdelivr.net/npm/three@0.128.0/examples/js/lines/LineSegmentsGeometry.js",
      "LineSegments2.js": "https://cdn.jsdelivr.net/npm/three@0.128.0/examples/js/lines/LineSegments2.js",
      "LineMaterial.js": "https://cdn.jsdelivr.net/npm/three@0.128.0/examples/js/lines/LineMaterial.js"}

# style -> (fill, edge colour, edge width px, fill opacity)
STYLES = {
    "ink":   ("#ffffff", "#111111", 2.2, 1.0),    # what this step works on
    "new":   ("#fbe1dc", "#111111", 2.4, 1.0),    # what this step adds (pale red fill)
    "ply":   ("#f3e7d3", "#111111", 2.2, 1.0),    # ply part being fitted
    "done":  ("#ffffff", "#8c8c8c", 1.4, 1.0),    # already built
    "faint": ("#ffffff", "#c4c4c4", 1.2, 1.0),    # context (table, cabinet)
    "ghost": ("#ffffff", "#d8d8d8", 1.0, 0.0),    # outline only, see-through (pending parts)
    "red":   ("#fbe1dc", "#d33333", 2.4, 1.0),    # pending part, called out
}


def read_stl(path):
    """Binary STL -> flat float list of triangle vertices (x, y, z per vertex)."""
    b = path.read_bytes()
    n = struct.unpack_from("<I", b, 80)[0]
    out = []
    for i in range(n):
        o = 84 + i * 50 + 12
        out.extend(struct.unpack_from("<9f", b, o))
    return out


def vendor():
    VENDOR.mkdir(parents=True, exist_ok=True)
    for name, url in JS.items():
        p = VENDOR / name
        if not p.exists():
            p.write_bytes(urllib.request.urlopen(url, timeout=60).read())
    return [VENDOR / n for n in JS]


PAGE_JS = r"""
window.MESH = {};
window.loadMesh = (name, b64) => {
  const bin = atob(b64), buf = new Float32Array(bin.length / 4), dv = new DataView(new ArrayBuffer(bin.length));
  for (let i = 0; i < bin.length; i++) dv.setUint8(i, bin.charCodeAt(i));
  for (let i = 0; i < buf.length; i++) buf[i] = dv.getFloat32(i * 4, true);
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(buf, 3));
  g.computeVertexNormals(); window.MESH[name] = g;
};
window.shoot = (spec, W, H) => {
  const r = new THREE.WebGLRenderer({antialias: true, alpha: true, preserveDrawingBuffer: true});
  r.setPixelRatio(1); r.setSize(W, H); r.setClearColor(0xffffff, 0);
  const scene = new THREE.Scene(), box = new THREE.Box3();
  const objs = [];
  for (const p of spec.parts) {
    const g = window.MESH[p.name]; if (!g) continue;
    const st = spec.styles[p.style], off = p.off || [0, 0, 0];
    const grp = new THREE.Group(); grp.position.set(off[0], off[1], off[2]);
    if (st[3] > 0) {
      const m = new THREE.Mesh(g, new THREE.MeshBasicMaterial({color: st[0], polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 1}));
      grp.add(m);
    }
    const e = new THREE.EdgesGeometry(g, 28), lg = new THREE.LineSegmentsGeometry().fromEdgesGeometry(e);
    const lm = new THREE.LineMaterial({color: st[1], linewidth: st[2], resolution: new THREE.Vector2(W, H)});
    if (st[3] === 0) { lm.depthWrite = false; }
    grp.add(new THREE.LineSegments2(lg, lm));
    scene.add(grp); objs.push(grp);
    if (!p.nofit) { g.computeBoundingBox(); const bb = g.boundingBox.clone(); bb.translate(new THREE.Vector3(...off)); box.union(bb); }
  }
  // draw order: opaque first, see-through outlines last
  const az = spec.az * Math.PI / 180, el = spec.el * Math.PI / 180;
  const dir = new THREE.Vector3(Math.cos(el) * Math.sin(az), -Math.cos(el) * Math.cos(az), Math.sin(el));
  const c = box.getCenter(new THREE.Vector3()), size = box.getSize(new THREE.Vector3()).length();
  const cam = new THREE.OrthographicCamera(-1, 1, 1, -1, -10 * size, 10 * size);
  cam.up.set(0, 0, 1); cam.position.copy(c.clone().add(dir.clone().multiplyScalar(size))); cam.lookAt(c); cam.updateMatrixWorld();
  // fit: project the box corners, scale the frustum to the image with a margin
  let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
  const inv = cam.matrixWorldInverse;
  for (let i = 0; i < 8; i++) {
    const v = new THREE.Vector3(i & 1 ? box.max.x : box.min.x, i & 2 ? box.max.y : box.min.y, i & 4 ? box.max.z : box.min.z).applyMatrix4(inv);
    x0 = Math.min(x0, v.x); x1 = Math.max(x1, v.x); y0 = Math.min(y0, v.y); y1 = Math.max(y1, v.y);
  }
  const m = spec.margin || 0.04, cx = (x0 + x1) / 2, cy = (y0 + y1) / 2;
  let hw = (x1 - x0) / 2 * (1 + 2 * m), hh = (y1 - y0) / 2 * (1 + 2 * m);
  if (hw / hh > W / H) hh = hw * H / W; else hw = hh * W / H;
  cam.left = cx - hw; cam.right = cx + hw; cam.top = cy + hh; cam.bottom = cy - hh; cam.updateProjectionMatrix();
  r.render(scene, cam);
  const anchors = {};
  for (const [k, p] of Object.entries(spec.anchors || {})) {
    const v = new THREE.Vector3(...p).project(cam);
    anchors[k] = [(v.x + 1) / 2, (1 - v.y) / 2];
  }
  const url = r.domElement.toDataURL('image/png');
  r.dispose();
  return {url, anchors, mmPerPx: (2 * hw) / W};
};
"""


GL_ARGS = ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]


def launch(pw):
    """Playwright's own Chromium if installed; else $BOOK_CHROME, the cloud image's /opt/pw-browsers, or local Chrome."""
    for kw in ({}, {"executable_path": os.environ.get("BOOK_CHROME", "")}, {"executable_path": "/opt/pw-browsers/chromium"},
               {"channel": "chrome"}):
        if kw.get("executable_path") == "" or (kw.get("executable_path") and not pathlib.Path(kw["executable_path"]).exists()):
            continue
        try:
            return pw.chromium.launch(args=GL_ARGS, **kw)
        except Exception as e:  # noqa: BLE001 (try the next browser)
            last = e
    raise last


class Renderer:
    def __init__(self):
        self.pw = self.browser = self.page = None
        self.loaded = set()

    def _start(self):
        from playwright.sync_api import sync_playwright
        self.pw = sync_playwright().start()
        self.browser = launch(self.pw)
        self.page = self.browser.new_page()
        self.page.set_content("<!doctype html><html><body></body></html>")
        for p in vendor():
            self.page.add_script_tag(path=str(p))
        self.page.add_script_tag(content=PAGE_JS)

    def _mesh(self, name):
        if name in self.loaded:
            return
        vals = read_stl(STL / f"{name}.stl")
        b64 = base64.b64encode(struct.pack(f"<{len(vals)}f", *vals)).decode()
        self.page.evaluate("([n, b]) => window.loadMesh(n, b)", [name, b64])
        self.loaded.add(name)

    def shot(self, spec, W=1500, H=1400):
        """spec: {parts: [{name, style, off?, nofit?}], az, el, anchors?: {key: [x, y, z]}, margin?}.
        Returns (png bytes, anchors {key: (u, v) in 0..1}, mm per px). Cached on disk by spec."""
        key = hashlib.sha1(json.dumps([spec, W, H, STYLES, PAGE_JS], sort_keys=True).encode()).hexdigest()[:16]
        CACHE.mkdir(parents=True, exist_ok=True)
        png, meta = CACHE / f"{key}.png", CACHE / f"{key}.json"
        if png.exists() and meta.exists():
            m = json.loads(meta.read_text())
            return png.read_bytes(), m["anchors"], m["mmPerPx"]
        if self.page is None:
            self._start()
        for p in spec["parts"]:
            self._mesh(p["name"])
        res = self.page.evaluate("([s, W, H]) => window.shoot(s, W, H)", [dict(spec, styles=STYLES), W, H])
        data = base64.b64decode(res["url"].split(",", 1)[1])
        png.write_bytes(data)
        meta.write_text(json.dumps({"anchors": res["anchors"], "mmPerPx": res["mmPerPx"]}))
        return data, res["anchors"], res["mmPerPx"]

    def close(self):
        if self.browser:
            self.browser.close()
            self.pw.stop()
