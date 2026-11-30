# Bodygroup dropdown Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Pick a mesh's bodygroup from the Meshes list in one click.

**Architecture:** Membership helpers in `properties.py` keep the invariant (every `$bodygroup` mesh in one group, no empty groups); a per-row `bodygroup` enum with get/set moves meshes; Scan and role changes call the same helpers. `model_plan`/`build` unchanged.

**Tech Stack:** Blender 5.2 Python, unittest in headless Blender.

**Spec:** `docs/superpowers/specs/2026-11-30-bodygroup-dropdown-design.md`

## Global Constraints
- Test command: `"/c/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup --python-exit-code 1 --python tests/run.py -- "$TEMP/scb_sandbox"` → `OK`.
- Copy: "New bodygroup", "Bodygroup".

## Review Focus
- Moving a mesh empties and deletes a group listed before the target: the mesh still lands in the target (index shift).
- "New bodygroup" when the mesh's name is taken: unique name.
- Role $bodygroup → $model → $bodygroup: back in a group, no empty group left.
- 0.5.0 files with empty or greyed (non-$bodygroup) choices: Scan cleans them.
- `bodygroup_index` stays in range after a group is deleted.

---

### Task 1: Membership, dropdown, Scan, panel

**Files:** `properties.py`, `scan.py`, `ui.py`, `README.md`, `tests/test_scan.py`

**Interfaces:** `join_bodygroup(settings, row)`, `leave_bodygroup(settings, obj) -> int | None` (deleted group index); `SCB_MeshRow.bodygroup` enum (`G<i>` per group, `NEW`); `sio_character.bodygroup_edit` keeps only `UP`/`DOWN`.

- [ ] Tests: dropdown moves (source group deleted, target keeps order + mesh last); NEW creates unique name; role change leaves/joins; rescan deletes empty groups and non-$bodygroup choices; UP/DOWN unchanged. Delete ADD_GROUP/ADD/REMOVE/REMOVE_GROUP tests.
- [ ] RED, implement, suite green, commit, repack 0.7.0.
