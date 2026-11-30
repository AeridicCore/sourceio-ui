# Bodygroup per mesh (dropdown)

Supersedes the editing half of `2026-11-29-bodygroups-panel-design.md`.

## Intent
Moving a mesh between bodygroups took four clicks across a long list. The
user picks a mesh's bodygroup from the mesh list instead: one click.

## User decisions
- Approach A: a bodygroup dropdown on each `$bodygroup` row of the Meshes
  list (all bodygroups + "New bodygroup").
- Nothing in the scene changes (no generated collections, no merging of
  `$model` meshes). SFM listing `$model` entries as single-choice
  bodygroups is studiomdl behaviour (every `$model` is a bodypart; the
  owner's hand-made Loona models show it too) and stays.

## My calls (approved)
- Invariant: every `$bodygroup` mesh is in exactly one bodygroup. Scan and a
  role change to `$bodygroup` put it in the group named after its row name
  (joining one of that name); a role change away takes it out.
- A bodygroup left without meshes is deleted.
- "New bodygroup" creates a group named after the mesh (made unique).
- A moved mesh goes last in its new group.
- Bodygroups panel: group list (double-click rename, choice count), the
  selected group's choices with up/down when 2+, Blank. The +/- group
  buttons, add-mesh menu, remove button and loose-mesh warning go.

## Approaches
- A (chosen): pick the group on the mesh; one click; works from the list
  the user already scans.
- B (rejected): "Move to" on the selected choice; two clicks and still
  browsing the group list.

## Non-goals
Merging `$model` meshes; drag and drop (Blender UI lists have none).
