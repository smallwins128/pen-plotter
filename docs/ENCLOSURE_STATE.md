# Stainless enclosure — state of the world (2026-10-11)

Start here for the stainless boxes. `ENCLOSURE_HANDOFF.md` is the earlier brief (why plastic was
dropped, grounding, parts); this file is what is true now and how to keep working on it.

## What it is

Two stacked 1 mm 304 boxes, **control on top, power below**, each 450 W × 295 D inside
(control 110 H, power 170 H). Each box: a folded **body** (base, front, sides; top lips, back lips,
base back lip, front corner tabs) and a folded **lid** (top + back, return lips), plus a flat
**2 mm Al base plate** on 6 × M4 5 mm standoffs with a Ø6 grid (40 mm rows, alternate rows shifted 20).

- Fans + IEC on the left walls, original printed jack panels on the right walls (on their sides),
  GX16 1×6 rail on the control front (rectangular cutout, panel like the rest), USB-C + antenna
  panel on the control left wall.
- **Panel rules (Allwin, 2026-10-18; `hardware/parts/panel_rules.py`)**: every printed panel on rivnuts is a 3 mm plate with
  countersunk M3 (Ø3.4 + 90° to Ø6.4), a Ø9 × 1.2 relief in the back over each rivnut flange, and a 2 mm wide × 2 mm tall
  locating lip 0.3 mm inside the steel opening. GX plates done this way (`hardware/parts/gx_plates.py`). Banana panels
  (already printed): M3 screw + washer + nyloc through Ø3.4 steel holes.
- Lid fixings: 3 top + 3 back per box, M3 rivnuts set from outside (flange Ø8, measured), lid holes Ø10,
  M3 button head + **printed Ø15 × Ø3.4 × 2.0 washer** (`hardware/parts/washers.py`; button heads only, pan heads overrun the stack). Front corner tabs: 2 solid Ø3 rivets each, set cold.
- Stacking: 4 printed **locating feet** under the control box (Ø24 × 6 flange + Ø7.6 peg) drop into
  the power lid: Ø8 front-left locates, 8 × 11 slot front-right, Ø10 at the back. Power box keeps
  rubber feet.
- Windows (v5, 2026-10-14): three identical **143 × 50 rectangles, R5** (`WIN`, `WIN_X` in `enclosure.py`): control
  front right of the GX plates, power front at both edges (u ±53.5…±196.5). 4 M3 rivnuts per window, one per side, 7 mm
  out from the edge. Panels (bezel 13 + rim 1.5) stay 15 mm from the box edges and the GX plates (corner tabs inside
  are 15 wide). Printed (`hardware/parts/window_inserts.py`): a bolted bezel (13 × 3.5, 4 Ø6 × 1.5 magnets glued
  flush, N out) stays on; panels carry 4 magnets (S in) and pull off from the front: **inlay** (3 mm pocket: the window
  acrylic, or a 149 × 56 card on a printed backer), **relief**, **pen cup** (one open cup, 70 % of the card height,
  22 deep). Logo spine + plate modelled too (`logo_parts`).
  **Window acrylic (2026-10-15), separate vendor:** screwed on instead: 169 × 76 × 3, R18 corners, 4 Ø3.4 holes over the
  window rivnuts (M3 button + nylon washer), resting on the 1 mm rivnut flanges; a thin printed snap bezel wraps the edge and
  hides the heads (lip under the acrylic edge). File: `hardware/cutfiles/2026-10-15 Acrylic windows v1/ACRYLIC_WINDOWS.dxf`
  (DXF 2004, all three). Any window can still swap to the magnet bezel + panels on the same rivnuts.
- Power front (v5): vent rows at 145 and 42 (middle top row dropped), 3 Ø5 accessory holes at 30 mm, and a **logo
  keyhole slot** in the middle (`LOGO`: 4.2 slot with two 13 × 13 entries; a printed spine's 2 dovetail lugs go out
  through the entries from inside and drop 15; a 48 × 79 logo plate slides down onto them, a hidden spring finger clicks
  under the bottom lug).
- Control front (2026-10-12): no GX holes in the steel. Three plain openings (`GX_GROUPS`, 6 mm play round each Ø22
  nut) with M3 rivnuts; printed GX plates carry the sockets (nut seat stops turning) and screw on from the front.
  Inspector shows the chamfered plates. Window: see Windows.
- Control lid top: no window (removed 2026-10-12); 4 corner accessory holes only.
- Accessory holes: plain Ø5 (M3 rivnut set later, or a printed plug). Control lid top: 4 corners. GX16 rail centred.
- Body flats are mirrored left-right (`mirror_x`): the shop reads the drawing from the inside face and folds UP,
  which mirrors the design frame. Found 2026-10-12 by `fold.py`; v1–v3 body DXFs would have folded mirrored.

## Files

| Path | Role |
|---|---|
| `hardware/sheet/enclosure.py` | **The single source.** Dimensions, flats, holes, folds, checks, DXF writer, and it writes the numbers into the inspector. `python3 hardware/sheet/enclosure.py` (`--report` = checks only). |
| `hardware/sheet/assembly_check.py` | Whole-assembly clearance: steel-to-steel gaps (≥ 2 mm unless a listed contact), lid fit, parts, fans, rivnuts, plate, feet, pegs. The generator refuses to write files on any clash. |
| `hardware/sheet/strokes.py` + `mark_etch.json` | ETCH mark outlines and the rejected brush strokes. **Unused** by the generator since 2026-10-12. |
| `hardware/sheet/fold.py` | Folds the DXFs as the shop will (real R1 bends, from the files alone), checks hole positions (no mirroring), sizes, self-collision, whole-assembly overlap, and lid/tab fit for shop radii R0.6–R2.5. Writes `out/fold/assembly.glb` + STLs for Blender. Run by `enclosure.py`; needs `pip install trimesh manifold3d mapbox_earcut scipy`. |
| `hardware/sheet/pack.py` | Fabricator cover sheet PDF + zip: `python3 hardware/sheet/pack.py v5`. |
| `hardware/web/enclosure_inspector.html` | **The 3D renderer.** Reads the generator's `GEN` block (walls, panels, fans, plate, stack). |
| `hardware/cutfiles/2026-10-14 v5/` | **Released pack** (6 steel parts + 3 acrylic, cover PDF, zip). v4 superseded before cutting (vendor had not cut); only the two bodies and the acrylic changed. v1–v3 superseded. |

## Using the renderer in another chat

Published at https://claude.ai/artifact/DqabBr8QGaitg9eDwsvwex (private; v29, with a filament colour picker for the printed parts). To change it:
1. Edit `enclosure.py` (or the inspector's drawing code), run `python3 hardware/sheet/enclosure.py` —
   it rewrites the `GEN` block in the inspector, so the 3D view always matches the cut files.
2. Republish: from a new chat, publish `hardware/web/enclosure_inspector.html` with
   `url = https://claude.ai/artifact/DqabBr8QGaitg9eDwsvwex` (read it first) to keep the same link.
3. Local check: Chromium headless shell + three@0.128.0 from npm (the CDN is blocked in the container);
   `camera` and `controls` are globals, so a script can set any view.

## Status (2026-10-12)

- **Cut pack v6 (2026-10-16): stainless now 1.2 mm 304** (vendor has no 1.0). T = R = 1.2, BD 2.086 assumed; inside sizes unchanged,
  outside +0.4 (body 452.4 × 297.4). Steel-only folder `hardware/cutfiles/2026-10-16 v6/` (+ DXF 2004 zip). Mild steel base plates were
  already cut from v5 and are unchanged; acrylic unchanged. Vendor to confirm his bend deduction for 1.2 mm 304.
- Cut pack v5 issued 2026-10-14 (v4 had not been cut): rectangular windows, logo slot, IEC/USB panels on M3 rivnuts
  (rivnut centres 7 out from the cutouts; IEC plate now 154 × 89, USB 104 × 54). Receiving and PSU panels are already
  printed: their Ø3.4 holes and cutouts stay.
- Steel cut pack v4 was sent to the vendor. Base plates: Allwin will get them in **1 mm 304 or 2 mm mild steel, not aluminium**
  (model still assumes 2 mm; 1 mm SS over 205 × 255 standoff spans will flex under the PSUs; mild steel needs plating or paint).
- Next: the 3D printed parts.

## Mains panel (power box left wall, printed 150 × 85 over the 130 × 65 cut) — parts chosen 2026-10-13

- 3-in-1 IEC C14 module (inlet + 5×20 fuse + lit rocker), snap-in, flange 50 × 30, cutout ~47.5 × 27.5 (confirm by
  coupon); clips want a 1–2 mm panel, so the print thins to 1.5 mm round it. Check the rocker is double-pole; fit a
  slow-blow T3.15–T4 A fuse.
- 2 × 12 mm 12–24 V green metal LEDs (Ø12 holes), stacked: one on 24 V, one on 12 V.
- LA38-11ZS latching stop: Ø22 hole, Ø29.6 head, 50.7 deep behind the face, block 42 × 29.5; NC contact in series with
  mains after the switch. Check its AC rating covers both supplies (~2–2.5 A at 230 V). Depth may touch the 24 V PSU
  placeholder (~60 mm from the wall): re-check when the PSUs are placed.
- Lofi: https://claude.ai/artifact/ALg9yatCVH13EWULpcy4EN

## Printed parts: fit kit (2026-10-13)

`hardware/parts/fit_kit.py` writes 23 small test prints to `hardware/out/fit_kit/` (A screws/inserts/rivnut recess,
B GX16 holes, C IEC frames, D LED/stop holes, E bezel corners, F base-plate pegs + accessory plugs, G LED strip holder,
H cable tie mount + saddles). `FIT` at the top holds the numbers every real part uses; update it from the results.
- Found: window bezel screws sit 5.5 mm out from the window (fixed by the cut steel) and the acrylic ends 3 mm out, so a
  Ø4.2 heat-set bore would leave 0.4 mm of plastic. Bezels use self-tapping M3 into a Ø2.6 pilot instead (E tests it).

## Later (parked)

- DIN-rail power box (someday): 35 mm rail on the base plate's M4 grid (no steel change), slim DIN-rail PSUs for
  24 V and 12 V, DIN terminal blocks. Box is 170 tall inside, so standard ~90 mm DIN modules fit.

- Interior light (2026-10-14): 12 V warm-white 5730 3-LED modules (1.5 W, 60 × 10), 1 in the control box, 2 in the
  power box, on the front wall aimed at the back so the windows show a glow, not the LEDs. Optional printed angled clip.
- Fan / light switches (2026-10-14): 2 mini toggles (MTS-102, Ø6 hole) per box, either on a window panel (needs a
  plug inside) or on the IEC / USB side panels. Fan switch only for idle quiet.

- Window lighting: status colours (12 V WS2811 strip, data from a spare FluidNC pin via a level shifter: idle /
  plotting / alarm). Own branch off the 12 V splitter, not the servo buck's input; check the 12 V PSU's rating
  first (est. load ~2.3 A with servo stall). Strip clips go in the bezel prints.
- Spare 6x capabilities, ports later if needed: 3 more motor outputs (one more GX16 in a reprinted plate), 6 spare
  inputs (feed hold / start / reset buttons, probe, lid switch), 2 × 3 A MOSFET outputs (window LEDs), microSD
  (extension to a printed panel). Steel stays as is; a bigger USB cutout (~110 × 30) was offered and skipped.
- Bezel and GX plate prints (Allwin will split the long ones); nut seat for GX sockets once nut sizes are in.

## Open questions: M5Dial pendant (logged 2026-10-12)

- Power the M5Dial from 12 V (it takes 6–36 V DC), not the board's 5 V. Only TX/RX come from the board.
- Socket: GX16 on the USB panel (cutout now 80 × 30, plate 100 × 50, centred z = -45). Pin count: GX16-7 proposed,
  so it cannot mate the servo's GX16-4. Undecided.
- Elecrow FluidDial RJ12 protection module (diodes + series resistors) between board and socket: recommended.
- 6x expansion-socket pinout for TX/RX: not verified.
- Pendant box (lofi https://claude.ai/artifact/9ojddVq95ED7KYcvP6qGKG): 1 mm 304 top 90 × 110 with a 34 mm bent lip
  holding a GX16, 3 mm Al base, 4 × M3 35 mm standoffs. Needs the M5Dial body diameter (48 is a placeholder) and its
  back fixing points before it goes in the model.

## Open before cutting

1. ~~Issue cut pack v4~~ done 2026-10-12. ~~v5~~ done and **sent to the vendor 2026-10-14** (Drive: R04 Outputs / 2026-10-14 Cut pack v5, 4 combined DXFs + read me). Vendor needed DXF 2004: re-saved (`to_r2004.py`, checked entity by entity). His nest showed dimensions ×100 (units setting); told him to cut the Visible layer only. **Cutting started 2026-10-15.**
2. Fabricator confirms bend deduction for 1 mm 304 at R1 (files assume K 0.44, BD 1.74). — Allwin
3. Front design: Allwin draws it; plain panels (vents only) for now. Awaiting his final changes before v4.

Still unmeasured: M4 rivnut hole (Ø6 assumed). Placeholder interior layout (drivers, PSUs) is soft:
one warning remains (GX rail parts 1.5 mm from driver D1) — move the driver when wiring.

## Learnings (process)

- **Check everything, not just steel.** v2 shipped with a fan through the base plate because only folds
  were checked. Now one gate checks parts, fasteners, fits and fold gaps before any DXF is written.
- **Design for bend tolerance (±0.5 per bend).** Flanges that must not touch: ≥ 2 mm (designed 2.5).
  Lid over body: 1.0 per side. Lap joints: 0.5 shy, closed by rivets. Locating features: one hole,
  one slot, the rest clearance.
- **One model.** The inspector drifted (round GX holes, wrong USB height) while it kept its own
  numbers. Everything it draws now comes from the generator.
- **Fold the files, not the model.** Every check passed on the model while the body DXFs folded mirrored. Now `fold.py` folds the DXFs and compares.
- **Every bend end needs a relief** (checked; mutation-tested by removing the reliefs).
- **Mutation-test the checks:** break a value on purpose and confirm the gate fails.

## Learnings (working with Allwin on this)

- Short, crisp messages. Discuss before building; show a preview before wiring anything in.
- Ask before adding components. "Tell, don't do" when he asks a question.
- Aesthetics: he leads. Rejected: full-face inlay/marquetry, corner emblems, hex-hole fades, brush-stroke
  waves. Kept: clean steel, original vents, one bold mark (Orbitron Black). Offer one restrained idea,
  not a gallery; never fill a face.
