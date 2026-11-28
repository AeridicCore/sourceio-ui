# QCI bone renames and named bodygroups

## Intent
Reuse existing `$RenameBone` QCI files (e.g. ReVAmped `bip_ify.qci`) instead of
retyping renames, and make bodygroups read the way SFM shows them: a named
group of mesh choices, with an optional blank choice.

## Bone renames from a .qci (user decisions)
- A file-browser button beside *Bone renames* imports a `.qci`.
- Each `$RenameBone old new` line (case-insensitive keyword, names optionally
  quoted, `//` comments ignored) becomes `old = new` in the rename Text.
- Bones the rig doesn't have are skipped.
- My calls: renames already in the Text are kept; the QCI wins on the same
  bone; within one QCI a later line wins; the Text is written in rig bone
  order; no rig picked → error "Pick the rig first"; the report gives
  imported and skipped counts.

## Bodygroups (user decisions)
- For a Bodygroup mesh, *QC name* is labelled **Bodygroup name** and is the
  group's name: meshes sharing it form one `$bodygroup`.
- The name field suggests existing bodygroup names; typing a new one starts a
  new group.
- Under it a **Switch** list shows the group's choices: only meshes whose role
  is Bodygroup, in mesh-list order.
- **Blank** is a toggle per bodygroup (kept named Blank); on adds the blank
  choice last.
- The *Switches to* dropdown is removed.
- My calls: Blank is stored on every member; toggling any member sets all;
  a mesh joining a group takes that group's Blank; new groups default to on
  (today's behaviour). Each choice's mesh file is the object's short name
  (`default_entry_name`), hidden; two choices with the same file name, or a
  group name equal to a `$model`/Eye QC name, are rejected at Build.
  $model and Eye rows keep the *QC name* label.

## Approaches
- A (chosen, refined by the user): per-mesh group name with a Switch list.
- B (rejected): a separate Bodygroups collection with add/reorder; more UI
  and a second source of truth for roles.

## Non-goals
Choice reordering beyond mesh-list order; migrating old `switch_to` links
(existing scenes: set the group name again on joined meshes).
