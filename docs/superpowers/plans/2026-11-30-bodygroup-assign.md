# Bodygroup Assign/Remove Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Move meshes between bodygroups by viewport selection, Blender's Assign/Remove pattern.

**Architecture:** `settings.bodygroup_index` (active bodygroup) returns; `sio_character.bodygroup_edit(action)` with ADD, DELETE, ASSIGN, REMOVE, SELECT, DESELECT, UP, DOWN acts on it and `context.selected_objects`; `SCB_PT_bodygroups` is a subpanel of Models. The popover, its row property and move helpers go.

**Tech Stack:** Blender 5.2 Python, unittest in headless Blender.

**Spec:** `docs/superpowers/specs/2026-11-30-bodygroup-assign-design.md`

## Global Constraints
- Test command: `"/c/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup --python-exit-code 1 --python tests/run.py -- "$TEMP/scb_sandbox"` → `OK`.

## Review Focus
- Assign of a mesh already in the target: stays, no duplicate.
- Assign that empties a group before the active one: the active selection stays on the same bodygroup.
- Remove/Delete: every affected mesh ends in a bodygroup of its own with a unique name.
- Selected objects that are not rows or not `$bodygroup`: skipped, counted in the report.
- No bodygroup selected / none exist: actions cancel without errors.

---

### Task 1
- [ ] Tests for each action and the review focus; RED; implement; suite green; GUI screenshot; commit; repack 0.9.0.
