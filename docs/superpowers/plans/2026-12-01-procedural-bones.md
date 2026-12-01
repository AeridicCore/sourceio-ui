# Procedural Bones Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A *Procedural Bones* sidebar panel that imports, authors and previews quaternion helper bones and has Build emit them as SourceIO Helper bone nodes.

**Architecture:** Helper rows live in `Scene.sio_character` (`properties.py`). `procedural.py` holds the logic (VRD import, constraint muting, preview handler, operators) and reuses SourceIO's `procedural_bones` math and its node-level `capture_trigger` / `pose_trigger` / `preview_helper`, which only read `bone`, `control_bone`, `triggers`, `recipe()`, `as_pointer()`. `build.py` validates and writes the nodes; `ui.py` draws the panel.

**Tech Stack:** Blender 5.2 Python, SourceIO ≥ `271303c`, unittest in headless Blender.

**Spec:** `docs/superpowers/specs/2026-12-01-procedural-bones-design.md`

## Global Constraints

- SourceIO modules only through `sourceio_module(...)` in add-on code; tests may import `SourceIO.*`.
- Operator idnames `sio_character.*`, classes `SCB_*`.
- Tests: `blender -b --factory-startup --python-exit-code 1 --python tests/run.py -- C:/Users/aerid/AppData/Local/Temp/scb_sandbox [pattern]`.
- Version 0.16.0. No push to GitHub.

## Review Focus

- Rig not set / helper bone renamed or deleted after import: panel and Build report, never raise from draw.
- .blend saved with Live preview on: constraints stay recorded; Restore works after reload.
- A constraint the user had muted themselves is never unmuted by Restore.
- VRD in the wrong scale: import refuses with SourceIO's message, rows unchanged.
- Removing a helper with Live preview on restores its constraints.

---

### Task 1: Rows, VRD import, constraints, preview

**Files:** Modify `properties.py`, `__init__.py`; Create `procedural.py`, `tests/test_procedural.py`, fixture in `tests/fixtures.py`.

**Interfaces (produces):**
- `SCB_HelperTrigger`: `tolerance` (default 90), `control_rotation`, `helper_rotation` (EULER), `helper_location` (TRANSLATION); `recipe()`.
- `SCB_Helper`: `bone`, `control_bone`, `triggers`, `trigger_index`, `live_preview` (update → `preview_toggled`), `muted` (hidden, `bone\tconstraint` lines); `recipe()`.
- `SCB_Settings.helpers`, `helper_index`.
- `procedural.bone_names(settings) -> dict`, `import_vrd(settings, text) -> (imported, skipped)`, `mute_constraints(row, rig, bones)`, `restore_constraints(row, rig)`, `update_previews(scene) -> bool`, `preview_shares(row) -> (shares, error)`, `register()` / `unregister()` (handlers).
- `fixtures.make_helper_scene()`: rig `root → DEF-forearm.R → (DEF-forearm.R.001, DEF-hand.R)`, bone table renaming them to dot-free names.

- [ ] Tests: import round trip (imported/skipped lists, scale), replace same bone, wrong scale refused, preview mutes / restores only its own constraints and poses the helper like the trigger, Add trigger from pose, capture refused during preview.
- [ ] Run: fail. Implement. Run: pass.

### Task 2: Build writes helpers

**Files:** Modify `build.py`; tests in `tests/test_procedural.py`.

- [ ] Tests: Build creates one `SourceIOHelperBoneNode` per row, linked in order, and SourceIO's `helper_rows` on the built output reproduces the imported VRD values; dotted exported name → `PlanError`, no tree written.
- [ ] `_plan_helpers(settings) -> tuple` (raises `PlanError`) before writing; nodes at x 1200 below the bone rename node.
- [ ] Run: pass; full suite passes.

### Task 3: Panel, docs, smoke

**Files:** Modify `ui.py`, `README.md`, `blender_manifest.toml`, `tests/smoke_loona.py`, `MEMORY.md`.

- [ ] `SCB_UL_helpers`, `SCB_UL_triggers`, `SCB_PT_procedural` (between Flexes and Build).
- [ ] Smoke on a copy of `ReVAmped_v5_Loona_SFM.blend`: bip_ify renames + `helperbones_loona.vrd` import, compile, read helpers back from the `.mdl`.
- [ ] README section, "Not supported yet" updated, 0.16.0. Commit locally.
