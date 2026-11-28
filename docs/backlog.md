# Backlog

## viewTarget: eye flex controllers (waiting on SourceIO)

**Status:** blocked. REDxEYE will add eye controllers to SourceIO himself;
pick this up when that patch lands. Do not patch SourceIO from here.

**Symptom:** a model compiled from the add-on has eyeballs and the `"eyes"`
attachment, but SFM shows no viewTarget for it.

**Cause (verified 2026-11-28):** SFM needs the flex controllers
`eyes_updown` and `eyes_rightleft`.

- Tested model `usermod/models/character.mdl` (Direct export): neither
  controller.
- Working `usermod/models/reVAmped_v4.1/revamped_loona.mdl`: both, category
  `eyes`, range −90…90.
- `C:/Cloud/Sourcefiles/ReVAmped_v5/QC/loona.qc` writes, inside the eyes
  `$model` block: `flexcontroller eyes range -120 120 eyes_updown` and
  `... eyes_rightleft`.
- The engine finds them by name and uses their range
  (`game/client/c_baseflex.cpp`, `m_iEyeUpdown` / `m_iEyeRightleft`).

**Why the add-on can't add them through SourceIO today (each tried):**

- Raw QC node: only top-level `$` lines; `flexcontroller` is only parsed
  inside `$model { }` (studiomdl `Option_Flexcontroller`).
- Virtual controllers in the shared flex group: `bind_flex_rules` drops any
  controller no rule expression mentions.
- A Model entry's own controllers: each must drive an existing shape key.
- A flex group on the eye entry: refused, eye meshes have no shape keys.
- DMX `flexMin`/`flexMax`: Valve's studiomdl ignores them (0…1, category =
  controller name); only SourceIO's own compilers honour them.

**What SourceIO needs:** a `$model` with eyeballs gets both controllers,
written **once** (Valve's studiomdl doesn't merge duplicate
`flexcontroller` lines): in the first eyeball `$model` block for QC
compilers, and `Model.add_flex_controller(name, 'eyes', min, max)` for
Direct export.

**Owner's range:** ±180 degrees.

**When the patch lands:**

1. See what SourceIO expects from the graph (nothing, or a range); if a
   range, expose it in the Eyes panel, default ±180.
2. Compile Loona and read the controllers back from the `.mdl`: category
   `eyes`, range ±180.
3. Owner checks viewTarget in SFM.
