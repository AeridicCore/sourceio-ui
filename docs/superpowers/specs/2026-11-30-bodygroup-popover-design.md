# Bodygroup popover

Supersedes the UI half of `2026-11-30-bodygroup-dropdown-design.md`; its
membership rules (every `$bodygroup` mesh in exactly one bodygroup, empty
bodygroups deleted) stay.

## Intent
Rename a bodygroup where it is picked (double-click), and do all bodygroup
editing there, so the separate Bodygroups panel can go.

## User decisions
- Rename by double-clicking a bodygroup's name where the mesh's bodygroup
  is picked.
- Remove the Bodygroups panel; rename the Meshes panel to **Models**.
- Keep a way to add a bodygroup (the **+**).

## Design (approved sketch)
- A `$bodygroup` row's third column is a popover button showing its
  bodygroup. The popover holds: the bodygroup list (click = move the mesh
  there, double-click = rename, choice count per group), **+** (the mesh
  moves to a new bodygroup named after it), the mesh's bodygroup choices
  with up/down when 2+, and **Blank**.
- Blender dropdown menus can't edit text; a popover's list can, which is
  why this is a popover.
- The same popover sits under the list for the selected mesh.

## My calls
- Per-row popovers get their row through `context_pointer_set` (Blender
  copies a popover button's context into the popover's draw; read in the
  5.0 source, `UI_paneltype_draw`). Fallback: the selected mesh. Buttons in
  the popover pass the row index explicitly.
- The row's bodygroup is an int property with get/set (the list's active
  index), so picking a list item moves the mesh.
- `settings.bodygroup_index` goes with the panel.

## Non-goals
Multi-select moves; drag and drop.
