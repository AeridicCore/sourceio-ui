# SourceIO Character Builder

A Blender 5.2 extension that sets up [SourceIO](https://github.com/REDxEYE/SourceIO)'s
Source 1 export nodes for a rigged character, so it can be compiled for
Source Filmmaker without wiring the node graph by hand.

You scan the scene, check the results in a few plain lists, and press
**Build nodes**. The add-on writes a complete SourceIO "model definition" tree:
model entries, bodygroups, one VMT per material with its VTFs, and a flex rule
graph built from the shape keys. SourceIO's own Preview / Export / Compile then
do the rest.

## Requirements

- Blender 5.2 or newer.
- SourceIO `86b0440` with the eye position patch (`sourceio_eye_position.diff`,
  sent to REDxEYE), installed and enabled. The Build panel says so if it is
  missing.

## Install

Blender → *Edit → Preferences → Get Extensions → ⌄ → Install from Disk…* and
pick a zip of this folder. For development, link the folder into
`%APPDATA%/Blender Foundation/Blender/5.2/extensions/user_default/` and
enable it in the preferences.

## Using it

Open the **SFM Export** tab in the 3D Viewport sidebar (N).

1. **Model Setup**: pick the rig (detected automatically), set the model
   path (`models/.../name.mdl`), the material folder under `materials/`, the
   content root (receives QC and meshes) and the game root (the folder with
   `gameinfo.txt`). Scale defaults to 39.37 (Blender metres to SFM units).
   *Compiler* picks SourceIO's backend; *Custom command* takes a command such
   as `"C:/…/SourceFilmmaker/game/bin/studiomdl.exe" -nop4 -game {game} {qc}`
   and *Blender Source Tools* the folder containing `studiomdl.exe`.
   *Bone renames* is optional: a Text of `Blender name = exported name`
   lines (SourceIO's bone rename table). The refresh button fills the Text
   with every bone of the rig, keeping renames already in it; edit the
   right-hand names. The folder button imports the `$RenameBone` lines of a
   `.qci` (e.g. `bip_ify.qci`) into the Text, skipping bones the rig doesn't
   have. Names match in any case, as in studiomdl (`DEF-Head` renames
   `DEF-head`); a line in the rig's own case wins. A rename from the file
   replaces the same bone's line. Press **Scan scene**.
2. **Models**: every mesh deformed by the rig, each as `$model` (always on),
   **$bodygroup** (switchable), **Eye** or **Skip**. *QC name* is a `$model`
   or Eye mesh's name in the QC and its mesh file name. A `$bodygroup` row
   shows its bodygroup in the third column.

   **Bodygroups** (inside Models) works like Blender's bone collections:
   pick a bodygroup in the list (double-click renames it; the arrows beside
   it set the order of SFM's bodygroup list), select meshes in
   the viewport or Outliner, then **Assign** moves the selected `$bodygroup`
   meshes to it (last, in Models-list order; other selected meshes are
   skipped). Hidden meshes (common for alternatives) can't be selected in the
   viewport: select them in the Outliner (any window, with Sync Selection on),
   or, when no selected mesh is a `$bodygroup`, Assign and Remove use the
   mesh selected in the Models list. **Remove** takes the
   selected meshes out; each gets a bodygroup of its own. **Select** /
   **Deselect** pick the bodygroup's meshes in the viewport.
   **+** adds a bodygroup with the selected `$bodygroup` meshes (empty if
   none); **−** deletes it, giving its meshes bodygroups of their own.
   Below: the bodygroup's choices (with two or more, the arrows reorder
   them; the first is the one SFM shows by default) and **Blank**, a
   switched-off choice last.

   Every `$bodygroup` mesh is in exactly one bodygroup: setting a mesh to
   `$bodygroup` (or Scan) puts it in the bodygroup named after it, and a
   bodygroup emptied by moving its meshes away is deleted (empty ones are
   not written to the QC). A choice's mesh file is named after its object.

   SFM also lists every `$model` (and each Eye) as a bodygroup with one
   choice: studiomdl makes each `$model` a bodypart, as in any compiled model.
3. **Materials**: the VMT shader per material (VertexLitGeneric by default,
   teeth included: SFM renders the Teeth shader broken, so it isn't offered).
   The base texture and normal
   map are read from the material's Principled BSDF. A material with no
   texture gets a 32×32 texture of its base colour. VMTs and VTFs are named
   after the material: `<material>.vmt`, `<material>.vtf`, `<material>_n.vtf`.
   A warning icon means the material mixes several images or adjusts
   colours, so only the first image is exported.
4. **Eyes**: meshes made only of eye materials become **Eye** (a merged
   mesh mixing eye and other materials stays Skip). Each eye is its own
   `$model` with an `eyeball`. The shader, one for both eyes, is **Eyes**
   (dx8, the default) or **EyeRefract**; eye materials offer no other choice.
   - Shared by both eyes, in the Eye position box: *Iris angle* (how far the
     irises turn outward; Build gives the left eye the QC's negative sign),
     *Diameter* (measured from the mesh) and *Iris size*, a percentage of the
     measured or baked iris width (100%), which only sets how big the iris
     texture is drawn; the width it gives is listed below it.
   - Per eye, under **Advanced** (collapsed): *Bone* (the eye bone's parent,
     usually the head), then:
   - *Iris texture*: the image found in the eye material, or **Bake from
     material**, which renders the eye straight from the front (the view
     Source projects onto the eye), so procedural and parallax irises work.
     Everything around the eye takes the colour of the eye's edge, so the
     texture has no transparent area. It saves the file first, uses CPU
     Cycles in a temporary scene and doesn't change your mesh or material.
     It takes the colour from the material's Principled BSDF Base Color.
   - *Eyeball colour/texture* (Eyes only): the rest of the eye, white by
     default. EyeRefract has no base texture; its `$eyeballradius` is set
     from the eye's diameter.
   - The eye's centre is the median of its **selected vertices**, read
     before modifiers: select the eyeball's vertices in Edit Mode and Build
     again to move it.
   - SFM viewTarget: **Place eye position** spawns an empty between the eyes
     (parented to the head); move it where the viewTarget attachment belongs,
     usually the bridge of the nose, then **Store eye position** keeps the
     point (listed in the box) and deletes the empty. The first Store also
     sets *Pupil Angle* to the centred value below it.
     The `"eyes"` attachment sits there, facing
     it from between the eyes, and `$eyeposition` copies it. Each eye also
     gets one, `"lefteye"` and `"righteye"`: the same rotation, at its own
     eye's side and height, the same distance ahead. Not placed: SourceIO
     puts the attachments between and at the eyes, facing forward, and warns.
     Rotations are written the way QC authors write them (`rotate -90 -90 0`
     on an upright head bone; a tilted bone shows its tilt in the first value).
     *Eye range* sets the `eyes_updown` / `eyes_rightleft` controllers'
     range (±90 by default).
   - *Pupil Angle* (degrees, both eyes, mirrored): how far a pupil looking
     straight ahead moves toward the outer corners (negative: toward the
     nose). Source turns the pupil around the exported eyeball centre; when a
     lattice moves the visible eye away from it, the pupil reaches one corner
     early and rolls past it while never reaching the other. Build moves the
     exported centre sideways along the head bone's X by radius × tan(angle);
     the meshes stay as they are, and the per-eye attachments follow. The hint
     below it is the angle that centres it under the visible eye (after
     modifiers), where the pupil travels equally far both ways.
   - Model scale is applied by SourceIO; never add `$scale` yourself.
5. **Flexes**: how many sliders and flex controllers the model will have.
   Muting a shape key is how you leave a flex out: a name muted on any mesh
   is left out on every mesh (Build mutes the other copies too; Ctrl+Z
   undoes it). Keys named like `=== Section ===` are dividers and are always
   left out. Keep it at 128 flex controllers or fewer (a stereo controller
   counts as two, and the eyes add two): SFM's studiomdl crashes at 129, and
   so does HLMV.

   Known issue: SourceIO's *Built-in studiomdl* currently fails on large
   flex heads (`FixedVector: capacity exceeded`, e.g. the ReVAmped Loona
   head) that SFM's own studiomdl compiles. Use *Custom command* with SFM's
   `studiomdl.exe` for those.
6. **Build**: **Build nodes** creates (or replaces) the generated node tree.
   Then **Preview**, **Export** or **Compile** run SourceIO on it.

Rescanning keeps your choices for meshes and materials that still exist.
Rebuilding replaces the generated tree, so make changes in the panel, not in
the nodes.

## Shape-key naming

| Shape keys | Becomes |
|---|---|
| `Smile` | controller `Smile` |
| `Smile.L`, `Smile.R` | one stereo controller `Smile` |
| `EyesAngry_EyesSad` (both parts are shape keys) | corrective driven by `EyesAngry × EyesSad`, no controller of its own |
| `A.L_B.L` / `A.R_B.R`, `A_B.L` / `A_B.R` | stereo corrective: each side driven by its half of `A × B` |
| Same name on several meshes | one controller driving all of them |
| `Key 1` (not a valid controller name) | controller `Key_1` (listed under *Renamed*) |

## Not done yet

- `eyelid` flexes, `$proceduralbones`, jigglebones, other attachments,
  hitboxes, skins and LODs. Add them in the node tree with SourceIO's own
  nodes after building (they are replaced on the next Build).

## Tests

Run inside headless Blender against a *copy* of SourceIO:

```bash
blender -b --factory-startup --python-exit-code 1 --python tests/run.py -- SANDBOX [test_flex_plan*]
```

`SANDBOX` is a folder containing a `SourceIO` package. `tests/smoke_loona.py`
builds and compiles the ReVAmped Loona file end to end (run it on a copy of
the .blend).

## License

MIT, like SourceIO.
