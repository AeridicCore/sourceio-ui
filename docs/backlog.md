# Backlog

## viewTarget: check in SFM (owner)

**Status:** add-on side done (0.6.0) with SourceIO `86b0440` (2026-11-28).
SourceIO declares `eyes_updown` / `eyes_rightleft` in the first `$model`
and adds the `"eyes"` attachment itself; the add-on only builds the eyeballs
and `$eyeposition`.

**Verified 2026-11-30** on a compiled copy of Loona (built-in compiler), read
back from the `.mdl`:

- `eyes_updown`, `eyes_rightleft`: category `eyes`, range −45…45.
- `eyes` attachment on `DEF-head`, halfway between the eyes, X forward
  (Blender −Y), Z up.
- Eyeball centres, forward axis and iris value match the scene.
- The eye controllers count toward the 128 limit: this run had 130 in the
  `.mdl` for 128 planned shape-key controllers, so the Flexes panel (and the
  smoke test's muting) now count them.

**Range:** the owner asked for ±180; SourceIO fixes it at ±45 with no graph
input (`prop_qc.py` QC line, `direct_build.py`). Changing it needs SourceIO.

**Left:** owner checks viewTarget in SFM.
