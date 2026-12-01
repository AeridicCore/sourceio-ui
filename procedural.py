"""Procedural Bones: ``$proceduralbones`` quaternion helpers kept on the scene.

A helper row (:class:`properties.SCB_Helper`) has the fields of SourceIO's Helper bone node, so
SourceIO's VRD conversion and its trigger capture, pose and preview functions work on it
unchanged. Build turns the rows into Helper bone nodes.

Helper bones on a Rigify deform rig follow the control rig through constraints, which would
override a preview. Live preview and Pose mute the enabled constraints of the bones they pose and
record them on the row, so turning the preview off (or Restore constraints) unmutes exactly
those, also after the .blend is saved and reopened.
"""

from pathlib import Path

import bpy
from bpy.app.handlers import persistent
from bpy_extras.io_utils import ImportHelper
from mathutils import Matrix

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


def import_vrd(settings, text):
    """Add a helper row per VRD helper whose bones the rig has; a row for the same helper bone
    is replaced in place.

    VRD names may be Blender names or exported names (through the bone rename table); positions
    are in Source units and divided by the model scale. Returns ``(imported, skipped)``: the
    Blender names of the imported helpers and the VRD names of the helpers left out. Raises
    ``ValueError`` (nothing changed) for an unreadable VRD, a scale mismatch or no usable helper.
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
    recipes = math.helpers_from_vrd(usable, rest_bones(rig), renames, settings.model_scale)
    # Indices, not rows: adding to a collection can move its items in memory.
    existing = {row.bone: index for index, row in enumerate(settings.helpers)}
    for recipe in recipes:
        if recipe.bone not in existing:
            settings.helpers.add().bone = recipe.bone
            existing[recipe.bone] = len(settings.helpers) - 1
        row = settings.helpers[existing[recipe.bone]]
        row.control_bone = recipe.control
        row.triggers.clear()
        for item in recipe.triggers:
            trigger = row.triggers.add()
            trigger.tolerance = item.tolerance
            trigger.control_rotation = item.control_rotation
            trigger.helper_rotation = item.helper_rotation
            trigger.helper_location = item.helper_location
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
                nodes = _bone_nodes()
                changed |= nodes.preview_helper(row, rig)
                # SourceIO keeps the trigger weights by the previewed object's pointer.
                _preview_state[key] = (nodes._preview_state.pop(key, ((), None))[0], None)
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
        bones = (row.control_bone.strip(), row.bone.strip())
        for label, name in zip(('control', 'helper'), bones):
            if name not in rig.pose.bones:
                self.report({'ERROR'}, f'Set a {label} bone of {rig.name}')
                return {'CANCELLED'}
        nodes = _bone_nodes()
        if self.action == 'POSE':
            try:
                mute_constraints(row, rig, bones)
            except ValueError as exc:
                self.report({'ERROR'}, str(exc))
                return {'CANCELLED'}
            nodes.pose_trigger(row, row.triggers[index], rig)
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
        nodes.capture_trigger(row, trigger, rig)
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
