"""Scene-level settings and the editable rows filled by Scan."""

import bpy
from bpy.props import (BoolProperty, CollectionProperty, EnumProperty,
                       FloatProperty, FloatVectorProperty, IntProperty,
                       PointerProperty, StringProperty)

#: VMT shader choice → SourceIO VMT node type.
SHADER_NODE = {
    'VERTEXLIT': 'SourceIOVertexLitGenericVMTNode',
    'TEETH': 'SourceIOTeethVMTNode',
    'EYEREFRACT': 'SourceIOEyeRefractVMTNode',
    'UNLIT': 'SourceIOUnlitGenericVMTNode',
}

_ROLES = (
    ('MODEL', '$model', 'Always-on part of the model'),
    ('BODYGROUP', 'Bodygroup', 'Switchable part: to blank or to other meshes'),
    ('SKIP', 'Skip', 'Not exported'),
)
_SHADERS = (
    ('VERTEXLIT', 'VertexLitGeneric', 'Standard lit model shader'),
    ('TEETH', 'Teeth', 'Teeth shader'),
    ('EYEREFRACT', 'EyeRefract', 'Eye shader (eyes are not exported yet)'),
    ('UNLIT', 'UnlitGeneric', 'Unlit, full-bright shader'),
)
_COMPILERS = (
    ('BUILTIN', 'Built-in studiomdl', "SourceIO's bundled studiomdl"),
    ('STUDIOMDL', 'Blender Source Tools', "Blender Source Tools' studiomdl.exe"),
    ('COMMAND', 'Custom command', 'Run a custom compiler command'),
    ('DIRECT', 'Direct export', 'Build in memory (no QC files)'),
)


_BLANK = '__BLANK__'
# Enum item strings must stay referenced while Blender shows them, so only the
# items callback replaces a row's cached list.
_switch_items = {}


def _choices(row):
    """Dropdown items for ``row``: Blank plus every other bodygroup mesh."""
    settings = row.id_data.sio_character
    items = [(_BLANK, 'Blank', 'Switches to nothing', 'X', 0)]
    for index, other in enumerate(settings.meshes, start=1):
        if (other.role == 'BODYGROUP' and other.obj is not None
                and other.as_pointer() != row.as_pointer()):
            items.append((other.obj.name, other.entry_name or other.obj.name,
                          f'An alternative of {other.obj.name}', 'MESH_DATA', index))
    return items


def _switch_choices(row, _context):
    _switch_items[row.as_pointer()] = items = _choices(row)
    return items


def _get_switch(row):
    target = row.switch_to
    return next((number for identifier, _, _, _, number in _choices(row)
                 if target is not None and identifier == target.name), 0)


def _set_switch(row, number):
    identifier = next(item[0] for item in _choices(row) if item[4] == number)
    row.switch_to = None if identifier == _BLANK else bpy.data.objects[identifier]


class SCB_MeshRow(bpy.types.PropertyGroup):
    """One exported mesh and what it becomes in the QC."""
    obj: PointerProperty(name='Object', type=bpy.types.Object)
    role: EnumProperty(name='Role', items=_ROLES, default='BODYGROUP')
    entry_name: StringProperty(
        name='Name', description='Name written to the QC ($model or $bodygroup)')
    switch_to: PointerProperty(
        name='Switches to', type=bpy.types.Object,
        description='Empty: switches to blank. Otherwise the mesh whose '
                    'bodygroup this mesh is an alternative in')
    switch_target: EnumProperty(
        name='Switches to', items=_switch_choices, get=_get_switch, set=_set_switch,
        description='Blank: its own bodygroup that can be switched off. '
                    'A mesh: an alternative in that mesh\'s bodygroup')


class SCB_MaterialRow(bpy.types.PropertyGroup):
    """One Blender material and the VMT built for it."""
    mat: PointerProperty(name='Material', type=bpy.types.Material)
    shader: EnumProperty(name='Shader', items=_SHADERS, default='VERTEXLIT')
    base_image: PointerProperty(
        name='Base texture', type=bpy.types.Image,
        description='Empty: a 32x32 texture of the base colour')
    base_color: FloatVectorProperty(name='Base colour', subtype='COLOR',
                                    size=4, min=0.0, max=1.0,
                                    default=(0.8, 0.8, 0.8, 1.0))
    normal_image: PointerProperty(name='Normal map', type=bpy.types.Image)
    flip_green: BoolProperty(
        name='Flip green',
        description='Convert an OpenGL (Blender) normal map to DirectX (Source)')
    needs_check: BoolProperty(
        name='Check texture',
        description='The material mixes several images or adjusts colours; '
                    'only the first image is exported')


def _is_armature(_self, obj):
    return obj.type == 'ARMATURE'


class SCB_Settings(bpy.types.PropertyGroup):
    """Everything the Build step needs, stored on the scene."""
    rig: PointerProperty(name='Rig', type=bpy.types.Object, poll=_is_armature)
    model_path: StringProperty(name='Model path', default='models/character.mdl',
                               description='Path of the compiled .mdl, starting with models/')
    material_dir: StringProperty(name='Material folder', default='models/character',
                                 description='Folder under materials/ for VMT and VTF files')
    content_root: StringProperty(name='Content root', subtype='DIR_PATH',
                                 description='Folder receiving the QC and meshes')
    game_root: StringProperty(name='Game root', subtype='DIR_PATH',
                              description='Game folder (with gameinfo.txt) receiving '
                                          'materials and the compiled model')
    model_scale: FloatProperty(name='Scale', default=39.37, min=0.0001,
                               description='Blender units to Source units')
    compiler: EnumProperty(name='Compiler', items=_COMPILERS, default='BUILTIN')
    compiler_command: StringProperty(
        name='Compiler command',
        description='Custom command: studiomdl with {game} and {qc}, e.g. '
                    '"C:/SFM/game/bin/studiomdl.exe" -nop4 -game {game} {qc}')
    bst_engine_root: StringProperty(
        name='Engine bin folder', subtype='DIR_PATH',
        description='Blender Source Tools: folder containing studiomdl.exe')
    tree: PointerProperty(name='Node tree', type=bpy.types.NodeTree)
    meshes: CollectionProperty(type=SCB_MeshRow)
    mesh_index: IntProperty()
    materials: CollectionProperty(type=SCB_MaterialRow)
    material_index: IntProperty()


classes = (SCB_MeshRow, SCB_MaterialRow, SCB_Settings)
