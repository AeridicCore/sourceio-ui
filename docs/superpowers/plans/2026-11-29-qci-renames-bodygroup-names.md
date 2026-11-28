# QCI bone renames and named bodygroups Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Import `$RenameBone` QCIs into the rename Text; bodygroups grouped by a shared name with a Blank toggle.

**Architecture:** Pure grouping stays in `model_plan.resolve_parts`; the bpy side keeps one `entry_name` per row plus a `blank` bool. The QCI import is an operator beside `SCB_OT_NewBoneTable` sharing its Text read/write.

**Tech Stack:** Blender 5.2 Python, SourceIO export nodes, unittest in headless Blender.

**Spec:** `docs/superpowers/specs/2026-11-29-qci-renames-bodygroup-names-design.md`

## Global Constraints
- Test command: `"/c/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup --python-exit-code 1 --python tests/run.py -- "$TEMP/scb_sandbox" [pattern]` → ends with `OK`.
- UI copy: "Bodygroup name", "Switch", "Blank".

## Review Focus
- Two bodygroup objects `x.001`/`x.002` → same file name: Build error naming both objects (test in Task 1).
- Group name equal to a `$model` name: rejected (Task 1).
- Mesh joins a group whose Blank is off: it adopts off (Task 2).
- QCI with quoted names and `//` comments, bones missing from the rig (Task 3).
- Role switched from Bodygroup to Model: leaves the Switch list (Task 2, list built from role).

---

### Task 1: Group by name in `resolve_parts` and Build

**Files:** Modify `model_plan.py`, `build.py:262-352`; Test `tests/test_model_plan.py`, `tests/test_build.py`

**Interfaces:**
- Produces: `MeshRow(key: str, name: str, role: str, blank: bool = True)` with property `file -> str` (`default_entry_name(key)` for BODYGROUP, else `name`); `Parts.bodygroups: tuple[tuple[str, tuple[MeshRow, ...], bool], ...]` (name, choices in row order, blank of the first choice).

- [ ] Rewrite `test_model_plan.py` bodygroup tests: `test_loona_pants` (pants+panties named `pants` → `(('pants', (pants, panties), True),)`), `test_blank_off` (first member blank False → group blank False), `test_group_name_clashes_with_model` rejected with `'top'`, `test_choice_files_unique` (keys `x.001`,`x.002` both BODYGROUP different groups → rejected, message contains `x.001`). Delete cycle/target tests.
- [ ] Run `test_model_plan*` → FAIL.
- [ ] Implement; validation: names valid; QC names (models, eyes, one per group) unique; `file` unique across exported rows.
- [ ] `build.py`: rows → `MeshRow(obj.name, entry_name, role, blank)`; geometry `basename=row.file`; eyes construct `MeshRow(..., 'EYE')`; blank node only when the group's blank. Update `test_plan_error_writes_nothing` to an invalid name; add `test_bodygroup_without_blank` (shirt.blank False → `$bodygroup "shirt_loona" { studio ... }` without `blank`).
- [ ] Run full suite → OK except scan tests (Task 2). Commit.

### Task 2: Properties and Meshes panel

**Files:** Modify `properties.py:45-123`, `ui.py:125-154`, `tests/smoke_loona.py:53-56`, README Meshes step; Test `tests/test_scan.py`

**Interfaces:** Consumes Task 1. Produces `SCB_MeshRow.blank: BoolProperty(default=True, update=…)`; `entry_name` gains `search=` (bodygroup names of other rows, only when row.role == 'BODYGROUP') and `update=` (adopt an existing group's blank).

- [ ] Replace `test_switch_target_dropdown` with `test_blank_is_per_group` (two rows same name; toggle one → both; third row renamed into the group with blank False group → adopts False) and update `test_rescan_preserves_edits` (entry_name/blank kept).
- [ ] Remove `switch_to`, `switch_target`, `_BLANK`, `_switch_items`, `_choices`, `_get/_set_switch`.
- [ ] Panel: BODYGROUP → `prop(entry_name, text='Bodygroup name')`, label "Switch", box listing member objects (role BODYGROUP, same name, row order), `prop(row, 'blank', text='Blank')` as the box's last line. Others keep "QC name".
- [ ] smoke_loona: panties and chipped ears take the pants/ears row's `entry_name`.
- [ ] Full suite → OK. Commit.

### Task 3: Import a .qci

**Files:** Modify `ui.py:82-122`, README Model Setup step; Test `tests/test_build.py` (BoneRenameTest)

**Interfaces:** Produces `parse_qci_renames(text: str) -> dict[str, str]` and operator `sio_character.import_qci` (`filepath`, `filter_glob='*.qci;*.qc'`).

- [ ] Test `test_import_qci`: file with `$RenameBone DEF-head bip_head`, `$renamebone "DEF-eye.L" "bip_eye_L" // c`, `$RenameBone DEF-gone x`; existing Text `root = base`, `DEF-head = old` → Text lines `root = base`, `DEF-head = bip_head`, `DEF-eye.L = bip_eye_L`; report skip count 1; Build accepts the Text.
- [ ] Implement with shared `_read_table(table) -> dict` / `_write_table(settings, renames, bones)` used by both operators; button `icon='FILEBROWSER'` beside the refresh button.
- [ ] Full suite → OK; live Blender check of the panel with `look`. Commit; bump manifest to 0.4.0.
