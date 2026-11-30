# Bodygroups: Assign / Remove by selection

Supersedes `2026-11-30-bodygroup-popover-design.md`.

## Intent
The per-row popover hopped to other rows' popovers on hover (Blender's menu
hopping between popover buttons of one region) and list rows couldn't be
selected. Drag and drop is not available to Python add-ons (UI lists have
none; tree views are C++ only; the Outliner would need collections, ruled
out). The user chose Blender's own bone-collection / vertex-group pattern.

## User decision
Approach A: a bodygroup list with Assign / Remove / Select / Deselect acting
on the meshes selected in the viewport or Outliner.

## Design (my calls, stated to the user)
- *Bodygroups* subpanel of *Models*: list (click selects, double-click
  renames), + / -; Assign, Remove, Select, Deselect; the selected
  bodygroup's choices with up/down and Blank.
- Assign: selected `$bodygroup` meshes move to the selected bodygroup (last,
  in Models-list order); other selected meshes are skipped and reported.
- Selection sources: viewport and Outliner (`selected_ids`, which includes
  hidden and viewport-disabled meshes; bodygroup alternatives often are).
  With no usable selection, Assign/Remove use the Models-list row. Found
  on Loona: `ReVAmped_bra1` has viewport display off and can't be
  selected in the viewport.
- Remove: selected meshes in the selected bodygroup each get a bodygroup of
  their own (every `$bodygroup` mesh stays in one).
- +: a new bodygroup with the selected `$bodygroup` meshes (empty if none).
- -: delete the bodygroup; its meshes each get one of their own.
- Select / Deselect: the bodygroup's meshes in the viewport.
- Models list third column: the mesh's bodygroup name (read-only).
- A bodygroup emptied by moving its meshes away is deleted; an empty one
  made with + stays until filled or deleted (not written to the QC; Scan
  deletes empty ones).

## Approaches
- A (chosen): Assign/Remove by selection; Blender-native, many meshes per click.
- B (rejected): per-mesh name field with search; one mesh at a time.
- Drag and drop: not available (see Intent).
