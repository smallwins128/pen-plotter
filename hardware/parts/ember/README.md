# R14 Ember: pin spanner for a CO2 laser's mirror retaining ring

Room state lives in Drive: `[R14 Ember] Handoff` (`1hJMFVowiMtaE9S5qGTYRoYi02_7csS7C8rvQ5eT_Xzk`). Open the room first.

- `ember.py`: the parametric model (manifold3d + numpy; trimesh for the inspector). Constants on top;
  every ring size is a PLACEHOLDER until measured at the shop.
- `python3 ember.py` runs the checks; `python3 ember.py --stl OUT` writes `OUT/print/*.stl` (print-oriented)
  and `OUT/view/` (inspector meshes + summary.json for build-inspect's pack_inspector.py).

Print (Bambu A1): PETG, 0.4 nozzle, 0.2 mm, flat with the hub face down, no supports, 5 walls, 5 top/bottom,
40% gyroid. Pins: 2 mm steel (dowel or HSS drill shank), pressed in from the handle side.
