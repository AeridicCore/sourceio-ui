# Procedural Bones panel

## Intent
Compiled characters need `$proceduralbones` (quaternion helper bones, VRD
`<helper>`/`<trigger>`). Today the add-on can't produce them, and SourceIO's
Helper bone nodes live in the tree Build replaces. The user wants to import an
existing `.vrd` (e.g. `ReVAmped_v4.1/QC/scripts/helperbones_loona.vrd`, values
in Source units, `$scale 39.37`) and set up / edit helpers from the sidebar.

## User decision
Option 2: full authoring. Import VRD, add/remove helpers, pick helper and
control bones, add/update a trigger from the current pose, pose a trigger, and
live preview that mutes the helper's constraints while it is on.

## Approaches
- A (chosen): helpers stored in `Scene.sio_character`, Build writes one
  SourceIO `SourceIOHelperBoneNode` per helper. Survives rebuilds, like every
  other panel.
- B (rejected): edit the Helper bone nodes in the generated tree and carry
  them across rebuilds. SourceIO's operators poll the node editor only, and
  rebuilds would have to copy node data.
- C (rejected): a second, hand-kept node tree. SourceIO links procedural bones
  only inside one model tree.

## Facts it relies on (checked on `ReVAmped_v5_Loona_SFM.blend`)
- SourceIO (since `3fcc221`, older than the required `271303c`) has
  `parse_vrd`, `helpers_from_vrd` (divides positions by model scale, refuses a
  `<basepos>`/rig mismatch), `helper_rows` (validation incl. dotted exported
  names), and node-level `capture_trigger`, `pose_trigger`, `preview_helper`
  that only read `bone`, `control_bone`, `triggers`, `recipe()`.
- `<basepos>` of `DEF-forearm.R.001` is 4.585241; the `rig_deform` rest offset
  × 39.37 is 4.5852.
- The Loona VRD holds helpers for two rig naming schemes; `rig_deform` has only
  the `DEF-*.001` ones.
- Every `rig_deform` helper and control bone has a Copy Transforms from `rig`.

## Design (my calls)
- Data: `SCB_HelperTrigger` (tolerance, control_rotation, helper_rotation,
  helper_location) and `SCB_Helper` (bone, control_bone, triggers,
  trigger_index, live_preview, muted constraints and their rig).
  `settings.helpers`, `settings.helper_index`, `settings.helper_preview`.
  Revised 2026-12-02 (owner): triggers store pose changes from rest, as pose
  bones show them (SourceIO's recipe values); the VRD values (parent-relative
  angles, position from `<basepos>` in Source units) are shown read only.
  Imported positions count from `<basepos>`, divided by Scale. Edits of a
  `.L`/`.R` helper are mirrored onto the opposite side automatically.
- Panel *Procedural Bones* between Flexes and Build: helper list (+, −,
  Import VRD), selected helper's bone pickers (from the rig), Live preview
  toggle, trigger list (tolerance, preview share, Pose / Update / Remove),
  Add trigger from pose, selected trigger's rotations and location.
- Import: helpers whose helper or control bone isn't in the rig (by Blender
  name or through the bone rename table) are skipped and listed in the report;
  the rest go through `helpers_from_vrd` with the panel's Scale. A helper for
  a bone already in the list replaces it; others are appended.
- Constraints: Live preview and Pose mute the enabled constraints of the
  helper (Pose also the control) and remember them; turning Live preview off,
  or *Restore constraints*, unmutes exactly those. Recording a trigger
  (Add/Update) is refused while Live preview is on (it poses the helper).
  With the constraints live, Add/Update records Rigify's own helper motion;
  after Pose (constraints muted) it records the hand-adjusted channels.
- Build: validates helpers with SourceIO's `helper_rows` (scale, rename table)
  and refuses with its message before writing; then creates the nodes, linked
  in list order to the output's *Procedural bones*.
- README: Procedural Bones section, remove `$proceduralbones` from "Not
  supported yet". Version 0.16.0.

## Left to the builder
Layout details, error wording, test fixtures (a small rig with a helper, a VRD
with one unknown helper and Source-unit positions).
