# Bodygroups panel

Supersedes the bodygroup half of `2026-11-29-qci-renames-bodygroup-names-design.md`.

## Intent
The user names bodygroups themselves, adds $bodygroup meshes to them and
orders the choices (the first is SFM's default).

## User decisions
- Mesh role label "Bodygroup" → "$bodygroup".
- Bodygroups are a list the user creates, names and deletes.
- $bodygroup meshes are added to a group; a group with several meshes has
  a reorder control.
- Blank stays a per-group toggle named Blank.

## My calls (approved with the sketch)
- New *Bodygroups* panel under *Meshes*: group list (+/−, rename by
  double-click), choices list of the active group (+ menu of $bodygroup
  meshes in no group, −, ▲/▼), Blank toggle.
- A mesh is in at most one group. Choice order is list order.
- Groups are scene data (`settings.bodygroups`), so empty groups persist;
  empty groups are not written to the QC.
- Build refuses a $bodygroup mesh in no group, naming it. A choice whose
  mesh is no longer $bodygroup is greyed in the list and not exported.
- Scan puts each $bodygroup mesh not in a group into the group named after
  its row name (created if missing, Blank from the 0.4.0 row value), so
  0.4.0 setups and single-mesh groups need no clicks; Scan drops choices
  whose object is gone.
- Meshes panel shows a $bodygroup mesh's group read-only (or an error line
  when it has none). The 0.4.0 name field, Switch box and suggestions go.

## Approaches
- Chosen: groups own ordered member lists (only shape that allows empty
  groups and explicit order).
- Rejected: name + order index on mesh rows (no empty groups; reorder
  across derived groups is awkward).

## Non-goals
A mesh in two groups; picking a mesh's group from the Meshes panel.
