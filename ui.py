"""3D Viewport sidebar tab *SFM Export*: settings, lists, flex summary, build."""

import re
from collections import Counter
from itertools import chain, count
from pathlib import Path

import bpy
from bpy_extras.io_utils import ImportHelper

from .build import (OUTPUT_NODE_NAME, TREE_TYPE, apply_output_settings,
                    sourceio_available,
                    sourceio_skips_muted)
from .eyes import eye_centre, eye_side
from .flex_plan import HLMV_FLEX_CONTROLLER_LIMIT, PlanError, plan_flex
from .scan import mesh_shapes

_LIST_PREVIEW = 5


def _exported_materials(settings):
    return {slot.material for row in settings.meshes
            if row.obj is not None and row.role != 'SKIP'
            for slot in row.obj.material_slots if slot.material}


def _eye_materials(settings):
    """Materials of Eye meshes: they only take the Eyes or EyeRefract shader."""
    return {slot.material for row in settings.meshes
            if row.obj is not None and row.role == 'EYE'
            for slot in row.obj.material_slots if slot.material}


def draw_eye_shader(layout, material_row):
    """The only two shader choices for an eye: Eyes and EyeRefract."""
    row = layout.row(align=True)
    row.use_property_split = False  # else each choice draws as "label: toggle"
    row.prop_enum(material_row, 'shader', 'EYES')
    row.prop_enum(material_row, 'shader', 'EYEREFRACT')


class SCB_UL_meshes(bpy.types.UIList):
    """Mesh rows: object, role, QC name."""

    def draw_item(self, context, layout, data, item, icon, active_data, active_property):
        if item.obj is None:
            layout.label(text='(deleted, scan again)', icon='ERROR')
            return
        split = layout.split(factor=0.62, align=True)
        split.label(text=item.obj.name, icon='MESH_DATA')
        split.prop(item, 'role', text='')


class SCB_UL_materials(bpy.types.UIList):
    """Material rows: material, VMT shader; greyed when nothing exports it."""

    def draw_item(self, context, layout, data, item, icon, active_data, active_property):
        if item.mat is None:
            layout.label(text='(deleted, scan again)', icon='ERROR')
            return
        layout.active = item.mat in _exported_materials(data)
        row = layout.row(align=True)
        row.label(text=item.mat.name, icon='ERROR' if item.needs_check else 'MATERIAL')
        if item.mat in _eye_materials(data):
            draw_eye_shader(row, item)
        else:
            row.prop(item, 'shader', text='')


def _loose_meshes(settings):
    """$bodygroup meshes that are in no bodygroup, in mesh-list order."""
    grouped = {choice.obj for group in settings.bodygroups for choice in group.choices}
    return [row.obj for row in settings.meshes
            if row.role == 'BODYGROUP' and row.obj is not None and row.obj not in grouped]


class SCB_UL_bodygroups(bpy.types.UIList):
    """Bodygroups: name (double-click to rename) and choice count."""

    def draw_item(self, context, layout, data, item, icon, active_data, active_property):
        row = layout.row()
        row.prop(item, 'name', text='', emboss=False, icon='GROUP')
        number = len(item.choices)
        row.label(text=f'{number} choice' if number == 1 else f'{number} choices')


class SCB_UL_choices(bpy.types.UIList):
    """A bodygroup's meshes in choice order; greyed when no longer $bodygroup."""

    def draw_item(self, context, layout, data, item, icon, active_data, active_property):
        if item.obj is None:
            layout.label(text='(deleted, scan again)', icon='ERROR')
            return
        row = next((r for r in context.scene.sio_character.meshes if r.obj == item.obj), None)
        layout.active = row is not None and row.role == 'BODYGROUP'
        layout.label(text=item.obj.name, icon='MESH_DATA')

    def draw_filter(self, context, layout):
        """No filter or sort options: the list must show the exported order."""


class SCB_MT_add_choice(bpy.types.Menu):
    """$bodygroup meshes not in a bodygroup yet."""
    bl_label = 'Add mesh'

    def draw(self, context):
        loose = _loose_meshes(context.scene.sio_character)
        if not loose:
            self.layout.label(text='Every $bodygroup mesh is in a bodygroup')
        for obj in loose:
            op = self.layout.operator('sio_character.bodygroup_edit', text=obj.name,
                                      icon='MESH_DATA')
            op.action, op.obj_name = 'ADD', obj.name


class SCB_OT_BodygroupEdit(bpy.types.Operator):
    """Add, delete, fill and reorder bodygroups"""
    bl_idname = 'sio_character.bodygroup_edit'
    bl_label = 'Edit bodygroups'
    bl_options = {'REGISTER', 'UNDO', 'INTERNAL'}

    action: bpy.props.EnumProperty(items=(
        ('ADD_GROUP', 'New bodygroup', 'Add a bodygroup; double-click it to rename'),
        ('REMOVE_GROUP', 'Delete bodygroup',
         'Delete the selected bodygroup; its meshes are no longer in one'),
        ('ADD', 'Add mesh', 'Add a $bodygroup mesh to the selected bodygroup'),
        ('REMOVE', 'Remove mesh', 'Take the selected mesh out of the bodygroup'),
        ('UP', 'Move up', 'Move the selected mesh up; the first is the default choice'),
        ('DOWN', 'Move down', 'Move the selected mesh down'),
    ))
    obj_name: bpy.props.StringProperty(options={'HIDDEN'})

    @classmethod
    def description(cls, _context, properties):
        return bpy.types.UILayout.enum_item_description(properties, 'action', properties.action)

    def execute(self, context):
        settings = context.scene.sio_character
        groups = settings.bodygroups
        if self.action == 'ADD_GROUP':
            names = {group.name for group in groups}
            groups.add().name = next(name for name in chain(
                ['bodygroup'], (f'bodygroup_{i}' for i in count(1))) if name not in names)
            settings.bodygroup_index = len(groups) - 1
            return {'FINISHED'}
        index = settings.bodygroup_index
        if not 0 <= index < len(groups):
            self.report({'ERROR'}, 'Select a bodygroup first')
            return {'CANCELLED'}
        group = groups[index]
        if self.action == 'REMOVE_GROUP':
            groups.remove(index)
            settings.bodygroup_index = max(min(index, len(groups) - 1), 0)
        elif self.action == 'ADD':
            obj = bpy.data.objects.get(self.obj_name)
            if obj is None or obj not in _loose_meshes(settings):
                self.report({'ERROR'}, f'{self.obj_name} is not a $bodygroup mesh outside '
                                       'every bodygroup')
                return {'CANCELLED'}
            group.choices.add().obj = obj
            group.choice_index = len(group.choices) - 1
        elif 0 <= group.choice_index < len(group.choices):
            current = group.choice_index
            if self.action == 'REMOVE':
                group.choices.remove(current)
                group.choice_index = max(min(current, len(group.choices) - 1), 0)
            else:
                target = current - 1 if self.action == 'UP' else current + 1
                if 0 <= target < len(group.choices):
                    group.choices.move(current, target)
                    group.choice_index = target
        return {'FINISHED'}


class _Panel:
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'SFM Export'


class SCB_PT_setup(_Panel, bpy.types.Panel):
    """Rig, bone names, where the model goes, how it compiles; and the Scan button."""
    bl_label = 'Model Setup'

    def draw(self, context):
        settings = context.scene.sio_character
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False
        layout.prop(settings, 'rig')
        row = layout.row(align=True)
        row.prop(settings, 'bone_table')
        row.operator('sio_character.new_bone_table', text='', icon='FILE_REFRESH')
        row.operator('sio_character.import_qci', text='', icon='FILEBROWSER')
        for name in ('model_path', 'material_dir', 'content_root', 'game_root',
                     'model_scale', 'compiler'):
            layout.prop(settings, name)
        if settings.compiler == 'COMMAND':
            layout.prop(settings, 'compiler_command')
        elif settings.compiler == 'STUDIOMDL':
            layout.prop(settings, 'bst_engine_root')
        layout.operator('sio_character.scan', icon='VIEWZOOM')


def _read_table(table):
    """``{Blender name: exported name}`` from a rename Text (``None``: empty)."""
    renames = {}
    for line in table.as_string().splitlines() if table is not None else ():
        if line.count('=') == 1 and not line.strip().startswith(('#', '//')):
            source, target = (part.strip() for part in line.split('='))
            renames[source] = target
    return renames


def _write_table(settings, pairs):
    """Replace the rename Text's lines with ``pairs``, creating the Text if needed."""
    table = settings.bone_table
    if table is None:
        table = settings.bone_table = bpy.data.texts.new(f'{settings.rig.name} bone names')
    lines = ['# Blender bone name = exported bone name',
             '# Edit the right side; lines may be removed.']
    lines += [f'{source} = {target}' for source, target in pairs]
    table.from_string('\n'.join(lines) + '\n')
    return table


_QCI_RENAME = re.compile(r'\s*\$renamebone\s+("[^"]*"|\S+)\s+("[^"]*"|\S+)', re.IGNORECASE)


def parse_qci_renames(text):
    """``$RenameBone old new`` lines of a QC/QCI → ``{old: new}``; a later line wins."""
    renames = {}
    for line in text.splitlines():
        match = _QCI_RENAME.match(line.split('//', 1)[0])
        if match:
            source, target = (name.strip('"') for name in match.groups())
            renames[source] = target
    return renames


class SCB_OT_NewBoneTable(bpy.types.Operator):
    """Fill the bone rename table with every bone of the rig, each keeping its
    name; existing renames are kept. Edit the right-hand names afterwards"""
    bl_idname = 'sio_character.new_bone_table'
    bl_label = 'Bone table from rig'
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        settings = context.scene.sio_character
        if settings.rig is None:
            self.report({'ERROR'}, 'Pick the rig first')
            return {'CANCELLED'}
        existing = _read_table(settings.bone_table)
        bones = settings.rig.data.bones
        table = _write_table(settings, [(bone.name, existing.get(bone.name, bone.name))
                                        for bone in bones])
        self.report({'INFO'}, f'{table.name}: {len(bones)} bones')
        return {'FINISHED'}


class SCB_OT_ImportQci(bpy.types.Operator, ImportHelper):
    """Add the $RenameBone lines of a .qci to the bone rename table; bones the
    rig doesn't have are skipped, renames already in the table are kept"""
    bl_idname = 'sio_character.import_qci'
    bl_label = 'Import .qci renames'
    bl_options = {'REGISTER', 'UNDO'}

    filename_ext = '.qci'
    filter_glob: bpy.props.StringProperty(default='*.qci;*.qc', options={'HIDDEN'})

    def execute(self, context):
        settings = context.scene.sio_character
        if settings.rig is None:
            self.report({'ERROR'}, 'Pick the rig first')
            return {'CANCELLED'}
        try:
            text = Path(self.filepath).read_text(encoding='utf-8-sig', errors='replace')
        except OSError as exc:
            self.report({'ERROR'}, f'Cannot read {self.filepath}: {exc}')
            return {'CANCELLED'}
        imported = parse_qci_renames(text)
        bones = [bone.name for bone in settings.rig.data.bones]
        renames = _read_table(settings.bone_table)
        renames.update((source, target) for source, target in imported.items()
                       if source in bones)
        table = _write_table(settings, [(name, renames[name]) for name in bones
                                        if name in renames])
        used = len(imported.keys() & set(bones))
        self.report({'INFO'}, f'{table.name}: {used} renames imported, '
                              f'{len(imported) - used} skipped (not in {settings.rig.name})')
        return {'FINISHED'}


class SCB_PT_meshes(_Panel, bpy.types.Panel):
    """Which meshes become $model entries or bodygroups."""
    bl_label = 'Meshes'

    def draw(self, context):
        settings = context.scene.sio_character
        layout = self.layout
        if not settings.meshes:
            layout.label(text='Press Scan scene first')
            return
        layout.template_list('SCB_UL_meshes', '', settings, 'meshes',
                             settings, 'mesh_index', rows=6)
        if not 0 <= settings.mesh_index < len(settings.meshes):
            return
        row = settings.meshes[settings.mesh_index]
        if row.obj is None or row.role == 'SKIP':
            return
        col = layout.column()
        col.use_property_split = True
        col.label(text=row.obj.name, icon='MESH_DATA')
        if row.role != 'BODYGROUP':
            col.prop(row, 'entry_name', text='QC name')
            return
        group = next((g for g in settings.bodygroups
                      if any(choice.obj == row.obj for choice in g.choices)), None)
        if group is None:
            col.label(text='Not in a bodygroup: add it in Bodygroups', icon='ERROR')
        else:
            col.label(text=f'Bodygroup: {group.name}', icon='GROUP')


class SCB_PT_bodygroups(_Panel, bpy.types.Panel):
    """Bodygroups: names, mesh choices in order, and the blank choice."""
    bl_label = 'Bodygroups'

    def draw(self, context):
        settings = context.scene.sio_character
        layout = self.layout
        edit = 'sio_character.bodygroup_edit'
        row = layout.row()
        row.template_list('SCB_UL_bodygroups', '', settings, 'bodygroups',
                          settings, 'bodygroup_index', rows=4)
        col = row.column(align=True)
        col.operator(edit, text='', icon='ADD').action = 'ADD_GROUP'
        col.operator(edit, text='', icon='REMOVE').action = 'REMOVE_GROUP'
        loose = _loose_meshes(settings)
        if loose:
            layout.label(text=f'Not in a bodygroup: {", ".join(obj.name for obj in loose)}',
                         icon='ERROR')
        if not 0 <= settings.bodygroup_index < len(settings.bodygroups):
            return
        group = settings.bodygroups[settings.bodygroup_index]
        layout.label(text=f'Choices of "{group.name}"')
        row = layout.row()
        row.template_list('SCB_UL_choices', '', group, 'choices', group, 'choice_index', rows=3)
        col = row.column(align=True)
        col.menu('SCB_MT_add_choice', text='', icon='ADD')
        col.operator(edit, text='', icon='REMOVE').action = 'REMOVE'
        if len(group.choices) > 1:
            col.separator()
            col.operator(edit, text='', icon='TRIA_UP').action = 'UP'
            col.operator(edit, text='', icon='TRIA_DOWN').action = 'DOWN'
        layout.prop(group, 'blank')


class SCB_PT_materials(_Panel, bpy.types.Panel):
    """VMT shader and textures per material."""
    bl_label = 'Materials'

    def draw(self, context):
        settings = context.scene.sio_character
        layout = self.layout
        if not settings.materials:
            layout.label(text='Press Scan scene first')
            return
        layout.template_list('SCB_UL_materials', '', settings, 'materials',
                             settings, 'material_index', rows=6)
        if not 0 <= settings.material_index < len(settings.materials):
            return
        row = settings.materials[settings.material_index]
        if row.shader == 'EYES':
            on_eye = any(r.obj is not None and r.role == 'EYE'
                         and any(slot.material == row.mat for slot in r.obj.material_slots)
                         for r in settings.meshes)
            if on_eye:
                layout.label(text='Eye material: set it up in the Eyes panel', icon='INFO')
                return
            col = layout.column()
            col.use_property_split = True
            col.prop(row, 'iris_image')
            col.prop(row, 'base_image', text='Eyeball texture')
            if row.base_image is None:
                col.prop(row, 'base_color', text='Eyeball colour')
            if row.iris_image is None:
                col.label(text='No iris texture: pick one, or choose another shader',
                          icon='ERROR')
            return
        col = layout.column()
        col.use_property_split = True
        col.prop(row, 'base_image')
        if row.base_image is None:
            col.prop(row, 'base_color', text='Solid colour')
        col.prop(row, 'normal_image')
        if row.normal_image is not None:
            col.prop(row, 'flip_green')
        if row.needs_check:
            col.label(text='Several images or colour changes: only the '
                           'first image is exported', icon='ERROR')


class SCB_PT_eyes(_Panel, bpy.types.Panel):
    """Eyeballs: bone, size, iris texture, and the eyes attachment."""
    bl_label = 'Eyes'

    def draw(self, context):
        settings = context.scene.sio_character
        layout = self.layout
        eyes = [row for row in settings.meshes if row.obj is not None and row.role == 'EYE']
        if not eyes:
            layout.label(text='Set the eye meshes to Eye in Meshes', icon='INFO')
            return
        materials = {row.mat: row for row in settings.materials if row.mat}
        sided = sorted(((eye_side(row.obj, eye_centre(row.obj)), row) for row in eyes),
                       key=lambda item: item[0])
        for side, row in sided:
            box = layout.box()
            box.label(text=f'{"Left" if side == "lefteye" else "Right"} eye: {row.obj.name}',
                      icon='HIDE_OFF')
            col = box.column()
            col.use_property_split = True
            if settings.rig is not None:
                col.prop_search(row, 'eye_bone', settings.rig.data, 'bones')
            else:
                col.prop(row, 'eye_bone')
            col.prop(row, 'eye_diameter')
            col.prop(row, 'iris_angle')
            material = next((slot.material for slot in row.obj.material_slots if slot.material),
                            None)
            material_row = materials.get(material)
            if material_row is None:
                col.label(text='Press Scan scene', icon='ERROR')
                continue
            split = col.split(factor=0.4)
            label = split.row()
            label.alignment = 'RIGHT'
            label.label(text='Shader')
            draw_eye_shader(split, material_row)
            col.prop(material_row, 'iris_image')
            col.operator('sio_character.bake_iris',
                         icon='RENDER_STILL').object_name = row.obj.name
            col.prop(row, 'iris_size')
            if material_row.shader == 'EYES':  # EyeRefract has no eyeball base texture
                col.prop(material_row, 'base_image', text='Eyeball texture')
                if material_row.base_image is None:
                    col.prop(material_row, 'base_color', text='Eyeball colour')
            if material_row.iris_image is None:
                col.label(text='No iris texture: pick one or bake it', icon='ERROR')
            box.label(text='Centre: median of the selected vertices (before modifiers)',
                      icon='INFO')
        layout.prop(settings, 'eyes_attachment')


class SCB_PT_flexes(_Panel, bpy.types.Panel):
    """Flex counts and what Build will mute or rename."""
    bl_label = 'Flexes'

    def draw(self, context):
        layout = self.layout
        try:
            plan = plan_flex(mesh_shapes(context.scene.sio_character.meshes))
        except PlanError as exc:
            layout.label(text=str(exc), icon='ERROR')
            return
        layout.label(text=f'{plan.slider_count} sliders, {plan.mdl_count} flex '
                          'controllers (stereo counts twice)')
        if plan.mdl_count > HLMV_FLEX_CONTROLLER_LIMIT:
            box = layout.box()
            box.alert = True
            box.label(text=f'Over {HLMV_FLEX_CONTROLLER_LIMIT}: SFM\'s studiomdl '
                           'fails to compile', icon='ERROR')
            box.label(text=f'Mute shape keys to remove {plan.mdl_count - HLMV_FLEX_CONTROLLER_LIMIT} '
                           'controllers (stereo counts as 2)')
        mutes = Counter(shape for _, shape in plan.to_mute)
        self._list(layout, 'Will be muted (muted elsewhere or a divider):',
                   [f'{name}: on {count} mesh{"es" if count > 1 else ""}'
                    for name, count in mutes.items()])
        self._list(layout, 'Renamed controllers:',
                   [f'{source} → {target}' for source, target in plan.renamed])

    @staticmethod
    def _list(layout, title, lines):
        if not lines:
            return
        box = layout.box()
        box.label(text=title)
        for line in lines[:_LIST_PREVIEW]:
            box.label(text=line)
        if len(lines) > _LIST_PREVIEW:
            box.label(text=f'and {len(lines) - _LIST_PREVIEW} more')


class SCB_PT_build(_Panel, bpy.types.Panel):
    """Build the node tree and run SourceIO's export buttons."""
    bl_label = 'Build'

    def draw(self, context):
        settings = context.scene.sio_character
        layout = self.layout
        if not sourceio_available():
            layout.label(text='Enable the SourceIO add-on first', icon='ERROR')
            return
        if not sourceio_skips_muted() and any(
                key.mute for row in settings.meshes if row.obj is not None
                and row.obj.data.shape_keys
                for key in row.obj.data.shape_keys.key_blocks[1:]):
            layout.label(text='Update SourceIO: muted shape keys would still '
                              'be exported', icon='ERROR')
        layout.operator('sio_character.build', icon='NODETREE')
        layout.label(text='Rebuilding replaces the generated node tree', icon='INFO')
        if settings.tree is None:
            return
        layout.operator('sio_character.open_tree', icon='WINDOW')
        row = layout.row(align=True)
        for action, text, icon in (('PREVIEW', 'Preview', 'HIDE_OFF'),
                                   ('EXPORT', 'Export', 'EXPORT'),
                                   ('COMPILE', 'Compile', 'PLAY')):
            row.operator('sio_character.run', text=text, icon=icon).action = action


def _node_editor(context, tree):
    """``(window, area)`` of a node editor, preferring one showing ``tree``."""
    areas = [(window, area) for window in context.window_manager.windows
             for area in window.screen.areas if area.type == 'NODE_EDITOR']
    for window, area in areas:
        if area.spaces.active.node_tree == tree:
            return window, area
    return areas[0] if areas else (None, None)


def _show_tree(context, tree):
    window, area = _node_editor(context, tree)
    if area is None:
        bpy.ops.wm.window_new()
        window = context.window_manager.windows[-1]
        area = window.screen.areas[0]
        area.type = 'NODE_EDITOR'
    space = area.spaces.active
    space.tree_type = TREE_TYPE
    space.node_tree = tree
    return window, area


class SCB_OT_OpenTree(bpy.types.Operator):
    """Show the generated SourceIO node tree in a node editor"""
    bl_idname = 'sio_character.open_tree'
    bl_label = 'Open node tree'

    @classmethod
    def poll(cls, context):
        return context.scene.sio_character.tree is not None

    def execute(self, context):
        _show_tree(context, context.scene.sio_character.tree)
        return {'FINISHED'}


_SOURCEIO_ACTIONS = {
    'PREVIEW': 'preview_export_graph',
    'EXPORT': 'export_model_graph',
    'COMPILE': 'compile_model_graph',
}


class SCB_OT_RunSourceIO(bpy.types.Operator):
    """Run SourceIO's preview, export or compile on the generated tree"""
    bl_idname = 'sio_character.run'
    bl_label = 'Run SourceIO'

    action: bpy.props.EnumProperty(items=(
        ('PREVIEW', 'Preview', 'Write the QC and manifest to a Text, nothing to disk'),
        ('EXPORT', 'Export', 'Write meshes, materials and the QC'),
        ('COMPILE', 'Compile', 'Export, then compile the .mdl'),
    ))

    @classmethod
    def poll(cls, context):
        tree = context.scene.sio_character.tree
        return tree is not None and OUTPUT_NODE_NAME in tree.nodes

    def execute(self, context):
        settings = context.scene.sio_character
        output = settings.tree.nodes[OUTPUT_NODE_NAME]
        apply_output_settings(output, settings)  # edits made after Build apply
        window, area = _show_tree(context, settings.tree)
        region = next(r for r in area.regions if r.type == 'WINDOW')
        operator = getattr(bpy.ops.sourceio, _SOURCEIO_ACTIONS[self.action])
        with context.temp_override(window=window, area=area, region=region):
            return operator(output_node=OUTPUT_NODE_NAME)


classes = (SCB_UL_meshes, SCB_UL_materials, SCB_UL_bodygroups, SCB_UL_choices, SCB_MT_add_choice,
           SCB_OT_BodygroupEdit, SCB_PT_setup, SCB_OT_NewBoneTable, SCB_OT_ImportQci,
           SCB_PT_meshes, SCB_PT_bodygroups, SCB_PT_materials, SCB_PT_eyes, SCB_PT_flexes,
           SCB_PT_build, SCB_OT_OpenTree, SCB_OT_RunSourceIO)
