"""Procedural Bones: ``$proceduralbones`` quaternion helpers kept on the scene.

Triggers are stored the way a VRD writes them (and srcprocbones shows them): the control's and
the helper's rotations relative to their parents, and the helper's offset from its rest position
in its parent's space, in Blender units. :func:`helper_recipe` converts a row into SourceIO's
rest-relative recipe for the preview and for Build, which writes Helper bone nodes.

Helper bones on a Rigify deform rig follow the control rig through constraints, which would
override a preview. Live preview and Pose mute the enabled constraints of the bones they pose and
record them on the row, so turning the preview off (or Restore constraints) unmutes exactly
those, also after the .blend is saved and reopened.
"""

from pathlib import Path
from math import radians

import bpy
import numpy as np
from bpy.app.handlers import persistent
from bpy_extras.io_utils import ImportHelper
from mathutils import Euler, Matrix, Vector

from .sourceio_api import sourceio_module


def _bones_math():
    return sourceio_module('source1.model_export.procedural_bones')


def _bone_nodes():
    return sourceio_module('ui.export_nodes.nodes.procedural_bone_nodes')


def bone_names(settings):
    """``{Blender name: exported name}`` of the bone rename table; raises ``ValueError`` when
    SourceIO would reject the table."""
    if settings.bone_table is None:
        return {}
    prop_qc = sourceio_module('source1.model_export.prop_qc')
    return dict(prop_qc.parse_bone_table(settings.bone_table.as_string()))


def rest_bones(rig):
    """``bone → (parent, matrix_local)`` of a rig, as SourceIO's VRD functions take it."""
    return _bone_nodes().armature_rest_bones(rig)


def _rest_local(bone):
    """Parent-relative rest matrix of a Blender bone."""
    matrix = bone.matrix_local
    return np.array(bone.parent.matrix_local.inverted() @ matrix if bone.parent else matrix)


def _local(pose_bone):
    """Current parent-relative matrix of a pose bone, scale removed."""
    matrix = pose_bone.parent.matrix.inverted() @ pose_bone.matrix
    location, rotation, _ = matrix.decompose()
    return Matrix.LocRotScale(location, rotation, None)


def _helper_bones(row, rig):
    """The (helper, control) Blender bones of a row; raises ``ValueError`` like Build would."""
    bones = rig.data.bones
    helper, control = bones.get(row.bone.strip()), bones.get(row.control_bone.strip())
    if helper is None or control is None:
        raise ValueError(f'Set the helper and control bones of {rig.name} '
                         f'({row.bone or "no helper"}, {row.control_bone or "no control"})')
    if helper.parent is None or control.parent is None:
        raise ValueError(f'{row.bone}: helper and control bones need parent bones')
    ancestor = control
    while ancestor is not None:
        if ancestor == helper:
            raise ValueError(f'{row.bone}: the control bone is a child of the helper')
        ancestor = ancestor.parent
    return helper, control


def helper_recipe(row, rig):
    """SourceIO's rest-relative ``HelperBoneRecipe`` of a row on ``rig``; raises ``ValueError``."""
    math = _bones_math()
    helper, control = _helper_bones(row, rig)
    helper_rest, control_rest = _rest_local(helper), _rest_local(control)
    triggers = []
    for trigger in row.triggers:
        control_delta = control_rest[:3, :3].T @ math.euler_matrix(tuple(trigger.control_rotation))
        target = np.eye(4)
        target[:3, :3] = math.euler_matrix(tuple(trigger.helper_rotation))
        target[:3, 3] = helper_rest[:3, 3] + np.array(trigger.helper_location)
        rotation, location = math.pose_delta(helper_rest, target)
        triggers.append(math.HelperTriggerRecipe(
            trigger.tolerance, tuple(float(v) for v in math.matrix_euler(control_delta)), rotation, location))
    try:
        return math.HelperBoneRecipe(helper.name, control.name, tuple(triggers))
    except ValueError as exc:
        raise ValueError(f'{row.bone}: {exc}') from exc


def capture_trigger(row, trigger, rig):
    """Store the current pose of the control and helper bones in a trigger."""
    helper, control = (rig.pose.bones[bone.name] for bone in _helper_bones(row, rig))
    trigger.control_rotation = _local(control).to_euler('XYZ')
    local = _local(helper)
    trigger.helper_rotation = local.to_euler('XYZ')
    trigger.helper_location = local.translation - Matrix(_rest_local(helper.bone).tolist()).translation


def pose_trigger(row, trigger, rig):
    """Pose the control and helper bones like a trigger, through their pose channels."""
    helper, control = _helper_bones(row, rig)
    for bone, rotation, offset in ((control, trigger.control_rotation, (0, 0, 0)),
                                   (helper, trigger.helper_rotation, trigger.helper_location)):
        rest = Matrix(_rest_local(bone).tolist())
        local = Matrix.LocRotScale(rest.translation + Vector(offset), Euler(rotation, 'XYZ'), None)
        rig.pose.bones[bone.name].matrix_basis = rest.inverted() @ local


def preview_helper(row, rig):
    """Pose a row's helper from its control the way the game does; returns ``(changed, shares)``."""
    recipe = helper_recipe(row, rig)
    helper, control = rig.pose.bones[recipe.bone], rig.pose.bones[recipe.control]
    helper_rest = _rest_local(helper.bone)
    result = _bones_math().evaluate_helper(recipe, helper_rest, _rest_local(control.bone), np.array(_local(control)))
    basis = np.linalg.inv(helper_rest) @ result.matrix
    if np.allclose(np.array(helper.matrix_basis), basis, atol=1e-6):
        return False, result.weights
    helper.matrix_basis = Matrix(basis.tolist())
    return True, result.weights


def import_vrd(settings, text):
    """Add a helper row per VRD helper whose bones the rig has; a row for the same helper bone
    is replaced in place.

    VRD names may be Blender names or exported names (through the bone rename table). Angles are
    kept as the VRD writes them; positions become offsets from ``<basepos>`` (so helpers stay on
    their rest bones when the rig's proportions changed since) divided by the model scale.
    Returns ``(imported, skipped)``: the Blender names of the imported helpers and the VRD names
    of the helpers left out. Raises ``ValueError`` (nothing changed) for an unreadable VRD, parents
    that don't match the rig, a scale mismatch or no usable helper.
    """
    rig = settings.rig
    if rig is None:
        raise ValueError('Pick the rig in Model Setup first')
    renames = bone_names(settings)
    bones = rig.data.bones
    known = set(bones.keys()) | {target for source, target in renames.items() if source in bones}
    math = _bones_math()
    parsed = math.parse_vrd(text)
    usable = [helper for helper in parsed if helper.bone in known and helper.control in known]
    skipped = [helper.bone for helper in parsed if helper.bone not in known or helper.control not in known]
    if not usable:
        raise ValueError(f'No helper of the VRD is in {rig.name}: {", ".join(skipped)}')
    # SourceIO's conversion checks names, parents and scale; only its Blender names are kept.
    recipes = math.helpers_from_vrd(usable, rest_bones(rig), renames, settings.model_scale)
    scale = settings.model_scale
    # Indices, not rows: adding to a collection can move its items in memory.
    existing = {row.bone: index for index, row in enumerate(settings.helpers)}
    for recipe, helper in zip(recipes, usable):
        if recipe.bone not in existing:
            settings.helpers.add().bone = recipe.bone
            existing[recipe.bone] = len(settings.helpers) - 1
        row = settings.helpers[existing[recipe.bone]]
        row.control_bone = recipe.control
        row.triggers.clear()
        for item in helper.triggers:
            trigger = row.triggers.add()
            trigger.tolerance = item.tolerance
            trigger.control_rotation = [radians(v) for v in item.trigger]
            # shortcut: target angles are re-read from the parsed matrix (rotateaxis/jointorient
            # applied), so a pitch beyond ±90 shows as its equivalent angles.
            trigger.helper_rotation = math.matrix_euler(item.rotation)
            trigger.helper_location = (np.array(item.position) - np.array(item.basepos)) / scale
        row.trigger_index = 0
    return [recipe.bone for recipe in recipes], skipped


def _records(row):
    return [tuple(line.split('\t', 1)) for line in row.muted.splitlines() if '\t' in line]


def _write_records(row, records):
    text = '\n'.join(f'{bone}\t{constraint}' for bone, constraint in dict.fromkeys(records))
    if row.muted != text:  # writing unchanged data would trigger another depsgraph update
        row.muted = text


def mute_constraints(row, rig, bones):
    """Mute the enabled constraints of ``bones`` and record them on ``row`` with ``rig``.

    Records of another rig are restored first; raises ``ValueError`` (nothing muted) when some
    of them can't be, since a row records one rig.
    """
    if row.muted_rig not in (None, rig):
        left = restore_constraints(row)
        if left:
            raise ValueError(f'Restore the constraints muted on {row.muted_rig.name} first: '
                             + ', '.join(f'{bone}: {name}' for bone, name in left))
    records = _records(row)
    for name in bones:
        pose_bone = rig.pose.bones.get(name)
        for constraint in pose_bone.constraints if pose_bone else ():
            if not constraint.mute:
                constraint.mute = True
                records.append((name, constraint.name))
    if records and row.muted_rig != rig:
        row.muted_rig = rig
    _write_records(row, records)


def restore_constraints(row):
    """Unmute the constraints ``row`` muted, on the rig it muted them on, and clear the pose
    channels of their bones.

    Returns the ``(bone, constraint)`` records it couldn't find (bone or constraint renamed);
    they stay recorded. Records of a deleted rig are dropped with it.
    """
    rig = row.muted_rig
    left = []
    for bone, name in _records(row) if rig is not None else ():
        pose_bone = rig.pose.bones.get(bone)
        constraint = pose_bone.constraints.get(name) if pose_bone else None
        if constraint is None:
            left.append((bone, name))
            continue
        constraint.mute = False
        pose_bone.matrix_basis = Matrix.Identity(4)
    _write_records(row, left)
    if not left and row.muted_rig is not None:
        row.muted_rig = None
    return left


# Row pointer -> (trigger shares, error) of the last live preview.
_preview_state = {}
_previewing = False


def preview_shares(row):
    """``(shares, error)`` of a row's last live preview: each trigger's part of the blend (all
    zero when none is in range and the game uses trigger 1), or why it could not run."""
    return _preview_state.get(row.as_pointer(), ((), None))


def update_previews(scene):
    """Pose every live-previewed helper of ``scene`` from its control the way the game does.

    Returns whether a pose or a displayed share changed.
    """
    global _previewing
    settings = getattr(scene, 'sio_character', None)
    if _previewing or settings is None:
        return False
    _previewing = True
    changed = False
    try:
        rig = settings.rig
        for row in settings.helpers:
            if not row.live_preview:
                continue
            key = row.as_pointer()
            before = _preview_state.get(key)
            try:
                if rig is None:
                    raise ValueError('Pick the rig in Model Setup')
                mute_constraints(row, rig, (row.bone.strip(),))
                pose_changed, shares = preview_helper(row, rig)
                changed |= pose_changed
                _preview_state[key] = (shares, None)
            except ValueError as exc:
                _preview_state[key] = ((), str(exc))
            changed |= _preview_state.get(key) != before
    finally:
        _previewing = False
    return changed


def preview_toggled(row, scene):
    """Live preview switched: start posing the helper, or give it back to its constraints."""
    if row.live_preview:
        update_previews(scene)
        return
    _preview_state.pop(row.as_pointer(), None)
    rig = row.muted_rig or scene.sio_character.rig
    restore_constraints(row)
    helper = rig.pose.bones.get(row.bone.strip()) if rig else None
    if helper is not None:
        helper.matrix_basis = Matrix.Identity(4)


@persistent
def _on_update(scene, *_):
    if not update_previews(scene):
        return
    for window in getattr(bpy.context.window_manager, 'windows', ()):
        for area in window.screen.areas:
            if area.type == 'VIEW_3D':
                area.tag_redraw()


_HANDLERS = (bpy.app.handlers.depsgraph_update_post, bpy.app.handlers.frame_change_post)


def register():
    for handlers in _HANDLERS:
        if _on_update not in handlers:
            handlers.append(_on_update)


def unregister():
    for handlers in _HANDLERS:
        if _on_update in handlers:
            handlers.remove(_on_update)


def active_helper(settings):
    """The helper row selected in the panel, or ``None``."""
    index = settings.helper_index
    return settings.helpers[index] if 0 <= index < len(settings.helpers) else None


def release_helper(row, scene):
    """Stop a row's preview and unmute every constraint it muted; returns the records it
    couldn't restore (see :func:`restore_constraints`)."""
    if row.live_preview:
        row.live_preview = False  # its update restores the constraints
    return restore_constraints(row)


class SCB_OT_HelperEdit(bpy.types.Operator):
    """Add or remove a procedural helper bone, or give its bones back to their constraints"""
    bl_idname = 'sio_character.helper_edit'
    bl_label = 'Edit helper bones'
    bl_options = {'REGISTER', 'UNDO'}

    action: bpy.props.EnumProperty(items=(
        ('ADD', 'Add', 'Add a helper bone; pick its helper and control bones below'),
        ('REMOVE', 'Remove', 'Remove the selected helper bone (its constraints are restored)'),
        ('RESTORE', 'Restore constraints',
         'Turn off Live preview and unmute the constraints Live preview and Pose muted'),
    ))

    @classmethod
    def description(cls, context, properties):
        return next(item.description for item in cls.bl_rna.properties['action'].enum_items
                    if item.identifier == properties.action)

    def execute(self, context):
        settings = context.scene.sio_character
        if self.action == 'ADD':
            settings.helpers.add()
            settings.helper_index = len(settings.helpers) - 1
            return {'FINISHED'}
        row = active_helper(settings)
        if row is None:
            self.report({'ERROR'}, 'Select a helper bone')
            return {'CANCELLED'}
        left = release_helper(row, context.scene)
        if left:
            muted = ', '.join(f'{bone}: {name}' for bone, name in left)
            self.report({'WARNING'}, f'Not found, so still muted (unmute them by hand): {muted}'
                        if self.action == 'REMOVE' else
                        f'Not found, so still muted (rename them back and Restore again): {muted}')
        if self.action == 'REMOVE':
            settings.helpers.remove(settings.helper_index)
            settings.helper_index = min(settings.helper_index, len(settings.helpers) - 1)
        return {'FINISHED'}


class SCB_OT_HelperTrigger(bpy.types.Operator):
    """Add, recapture, pose or remove a trigger of the selected helper bone"""
    bl_idname = 'sio_character.helper_trigger'
    bl_label = 'Edit helper triggers'
    bl_options = {'REGISTER', 'UNDO'}

    action: bpy.props.EnumProperty(items=(
        ('ADD', 'Add', 'Add a trigger from the current pose of the control and helper bones '
                       '(constraints included: pose the control rig and its helper motion is recorded)'),
        ('UPDATE', 'Update', 'Replace the trigger with the current pose of the control and helper bones'),
        ('POSE', 'Pose', 'Pose the control and helper bones like the trigger, muting their '
                         'constraints (Restore constraints unmutes them)'),
        ('REMOVE', 'Remove', 'Remove the trigger'),
    ))
    index: bpy.props.IntProperty(default=-1, options={'SKIP_SAVE'})

    @classmethod
    def description(cls, context, properties):
        return next(item.description for item in cls.bl_rna.properties['action'].enum_items
                    if item.identifier == properties.action)

    def execute(self, context):
        settings = context.scene.sio_character
        row = active_helper(settings)
        if row is None:
            self.report({'ERROR'}, 'Select a helper bone')
            return {'CANCELLED'}
        index = self.index if self.index >= 0 else row.trigger_index
        if self.action != 'ADD' and not 0 <= index < len(row.triggers):
            self.report({'ERROR'}, f'{row.bone or "The helper"} has no trigger {index + 1}')
            return {'CANCELLED'}
        if self.action == 'REMOVE':
            row.triggers.remove(index)
            row.trigger_index = min(row.trigger_index, len(row.triggers) - 1)
            return {'FINISHED'}
        rig = settings.rig
        if rig is None:
            self.report({'ERROR'}, 'Pick the rig in Model Setup first')
            return {'CANCELLED'}
        try:
            _helper_bones(row, rig)
            if self.action == 'POSE':
                mute_constraints(row, rig, (row.control_bone.strip(), row.bone.strip()))
        except ValueError as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        if self.action == 'POSE':
            pose_trigger(row, row.triggers[index], rig)
            row.trigger_index = index
            context.view_layer.update()
            return {'FINISHED'}
        if row.live_preview:
            self.report({'ERROR'}, 'Turn off Live preview to record a trigger: it is posing the helper')
            return {'CANCELLED'}
        if self.action == 'ADD':
            limit = _bones_math().MAX_TRIGGERS
            if len(row.triggers) >= limit:
                self.report({'ERROR'}, f'Source allows at most {limit} triggers')
                return {'CANCELLED'}
            trigger = row.triggers.add()
            if len(row.triggers) > 1:
                trigger.tolerance = row.triggers[-2].tolerance
            index = len(row.triggers) - 1
        trigger = row.triggers[index]
        row.trigger_index = index
        context.view_layer.update()
        capture_trigger(row, trigger, rig)
        return {'FINISHED'}


class SCB_OT_ImportVrd(bpy.types.Operator, ImportHelper):
    """Add the helpers of a $proceduralbones .vrd whose bones the rig has (names through the bone
    rename table, positions in Source units divided by Scale); a helper already listed is replaced"""
    bl_idname = 'sio_character.import_vrd'
    bl_label = 'Import .vrd'
    bl_options = {'REGISTER', 'UNDO'}

    filename_ext = '.vrd'
    filter_glob: bpy.props.StringProperty(default='*.vrd', options={'HIDDEN'})

    def execute(self, context):
        settings = context.scene.sio_character
        try:
            text = Path(self.filepath).read_text(encoding='utf-8-sig', errors='replace')
            imported, skipped = import_vrd(settings, text)
        except (OSError, ValueError) as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        message = f'{len(imported)} helper bones imported'
        if skipped:
            message += f'; skipped (not in {settings.rig.name}): {", ".join(skipped)}'
        self.report({'WARNING'} if skipped else {'INFO'}, message)
        return {'FINISHED'}


classes = (SCB_OT_HelperEdit, SCB_OT_HelperTrigger, SCB_OT_ImportVrd)
