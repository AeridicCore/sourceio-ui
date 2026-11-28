# Bodygroups panel Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** User-defined bodygroups with ordered mesh choices and a Blank toggle.

**Architecture:** `settings.bodygroups` (name, blank, ordered `choices` of objects) is the source of truth; `resolve_parts` takes it as plain tuples; one edit operator handles add/remove/reorder.

**Tech Stack:** Blender 5.2 Python, SourceIO export nodes, unittest in headless Blender.

**Spec:** `docs/superpowers/specs/2026-11-29-bodygroups-panel-design.md`

## Global Constraints
- Test command: `"/c/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup --python-exit-code 1 --python tests/run.py -- "$TEMP/scb_sandbox" [pattern]` → `OK`.
- UI copy: role "$bodygroup", panel "Bodygroups", toggle "Blank".

## Review Focus
- Mesh switched from $bodygroup to $model while in a group: skipped from the QC, no error (Task 1).
- Group renamed to a $model's name: Build error (Task 1).
- Object deleted while in a group: Scan drops the choice; Build ignores a None choice (Tasks 1, 2).
- Reordering at list ends: no-op, no IndexError (Task 3).
- Removing the active group/choice: index stays in range (Task 3).

---

### Task 1: `resolve_parts` from groups; Build

**Files:** `model_plan.py`, `build.py`, `tests/test_model_plan.py`, `tests/test_build.py`

**Interfaces:**
- Produces: `MeshRow(key, name, role)` (no `blank`; `file` unchanged); `resolve_parts(rows, groups=()) -> Parts` with `groups: Sequence[tuple[str, tuple[str, ...], bool]]` = (name, member object names in order, blank); `Parts.bodygroups` unchanged shape `(name, choices, blank)`.
- [ ] Tests: order follows the group tuple, not rows; empty group omitted; member that is not a BODYGROUP row skipped; BODYGROUP row in no group → PlanError naming the object; mesh in two groups → PlanError; group name clash with $model.
- [ ] RED, implement, build passes `[(g.name, tuple(c.obj.name for c in g.choices if c.obj), g.blank) for g in settings.bodygroups]`.

### Task 2: Properties and Scan

**Files:** `properties.py`, `scan.py`, `tests/test_scan.py`
- Produces: `SCB_BodygroupChoice.obj`, `SCB_Bodygroup(name, blank, choices, choice_index)`, `SCB_Settings.bodygroups`, `bodygroup_index`; role label `$bodygroup`; remove `blank`, `group_names`, `_name_changed`, `_blank_changed`, `_group_rows` from mesh rows.
- [ ] Tests: scan creates one group per $bodygroup mesh named `entry_name`; two rows with the same 0.4.0 name land in one group in row order; rescan keeps user groups/order; deleted object's choice removed.

### Task 3: Operator, lists and panel

**Files:** `ui.py`, `README.md`, `tests/smoke_loona.py`, `tests/test_build.py`
- Produces: `sio_character.bodygroup_edit(action in ADD_GROUP, REMOVE_GROUP, ADD, REMOVE, UP, DOWN; obj_name)`; `SCB_UL_bodygroups`, `SCB_UL_choices`, `SCB_MT_add_choice`, `SCB_PT_bodygroups` (registered between Meshes and Materials).
- [ ] Tests: add group → unique name, active; ADD refuses a mesh already in a group; UP/DOWN at ends no-op; REMOVE keeps index in range.
- [ ] Full suite, Loona headless check, repack 0.5.0.
