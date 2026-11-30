# Bodygroup popover Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** All bodygroup editing in a popover on each `$bodygroup` row; no Bodygroups panel; Meshes → Models.

**Architecture:** `SCB_MeshRow.bodygroup_index` (IntProperty, get only; writes ignored) is the popover list's highlight and replaces the `bodygroup` enum; `sio_character.bodygroup_edit(action MOVE/NEW/UP/DOWN, row, group)` acts on a row index; `SCB_PT_bodygroup` draws for `context.scb_row` (fallback: selected row).

**Tech Stack:** Blender 5.2 Python, unittest in headless Blender.

**Spec:** `docs/superpowers/specs/2026-11-30-bodygroup-popover-design.md`

## Global Constraints
- Test command: `"/c/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup --python-exit-code 1 --python tests/run.py -- "$TEMP/scb_sandbox"` → `OK`.
- Copy: panel "Models", popover list, "+", "Blank".

## Review Focus
- MOVE to the current group or out of range: no change, no error; writing `bodygroup_index` moves nothing.
- A move that deletes a group before the target: the mesh lands in the target.
- NEW on a mesh alone in its group: name reused, no empty group left.
- UP/DOWN act on the row's own group, not a panel selection.
- Popover drawn without `scb_row` (Blender doesn't pass it): falls back to the selected row.

---

### Task 1: Row property, operator, popover, panels

**Files:** `properties.py`, `scan.py`, `ui.py`, `README.md`, `tests/test_scan.py`, `tests/test_build.py`

- [ ] Tests: replace enum identifiers with `bodygroup_index`; NEW via operator with `row`; UP/DOWN with `row`; out-of-range index ignored; drop the panel-selection test.
- [ ] RED, implement, suite green, GUI screenshot of the Models panel, commit, repack 0.8.0.
