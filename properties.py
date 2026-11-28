"""Scene-level settings and the editable rows filled by Scan."""

import bpy
from bpy.props import (BoolProperty, CollectionProperty, EnumProperty,
                       FloatProperty, FloatVectorProperty, IntProperty,
                       PointerProperty, StringProperty)

from .eyes import eye_bone, eye_centre, eye_diameter, iris_coverage
from .scan import trace_base

#: VMT shader choice → SourceIO VMT node type.
SHADER_NODE = {
    'VERTEXLIT': 'SourceIOVertexLitGenericVMTNode',
    'TEETH': 'SourceIOTeethVMTNode',
    'EYEREFRACT': 'SourceIOEyeRefractVMTNode',
    'EYES': 'SourceIOEyesVMTNode',
    'UNLIT': 'SourceIOUnlitGenericVMTNode',
}

# Explicit numbers: .blend files store the number, so existing ones never change
# and new choices get the next free number wherever they appear in the list.
_ROLES = (
    ('MODEL', '$model', 'Always-on part of the model', 'NONE', 0),
    ('BODYGROUP', 'Bodygroup', 'Switchable part: to blank or to other meshes', 'NONE', 1),
    ('EYE', 'Eye', 'An eyeball: its own $model with an eyeball (set up in the Eyes panel)',
     'NONE', 3),
    ('SKIP', 'Skip', 'Not exported', 'NONE', 2),
)
_SHADERS = (
    ('VERTEXLIT', 'VertexLitGeneric', 'Standard lit model shader', 'NONE', 0),
    ('TEETH', 'Teeth', 'Teeth shader', 'NONE', 1),
    ('EYES', 'Eyes', 'dx8 eye shader most SFM models use (set up in the Eyes panel)',
     'NONE', 4),
    ('EYEREFRACT', 'EyeRefract', 'Refracting eye shader', 'NONE', 2),
    ('UNLIT', 'UnlitGeneric', 'Unlit, full-bright shader', 'NONE', 3),
)
_COMPILERS = (
    ('BUILTIN', 'Built-in studiomdl', "SourceIO's bundled studiomdl"),
    ('STUDIOMDL', 'Blender Source Tools', "Blender Source Tools' studiomdl.exe"),
    ('COMMAND', 'Custom command', 'Run a custom compiler command'),
    ('DIRECT', 'Direct export', 'Build in memory (no QC files)'),
)


def _group_rows(row, name):
    """Other Bodygroup rows named ``name``."""
    return [other for other in row.id_data.sio_character.meshes
            if other.role == 'BODYGROUP' and other.entry_name == name
            and other.as_pointer() != row.as_pointer()]


def group_names(row, _context, _edit_text):
    """Name field suggestions for a Bodygroup row: every bodygroup name in use."""
    if row.role != 'BODYGROUP':
        return []
    return sorted({other.entry_name for other in row.id_data.sio_character.meshes
                   if other.role == 'BODYGROUP' and other.entry_name})


def _name_changed(row, _context):
    """Joining a bodygroup takes on its Blank setting."""
    if row.role == 'BODYGROUP':
        members = _group_rows(row, row.entry_name)
        if members and row.blank != members[0].blank:
            row.blank = members[0].blank


def _blank_changed(row, _context):
    """Blank belongs to the whole bodygroup: copy it to every member."""
    if row.role == 'BODYGROUP':
        for other in _group_rows(row, row.entry_name):
            if other.blank != row.blank:
                other.blank = row.blank


def _role_changed(row, _context):
    """A row that becomes a Bodygroup joins its named group's Blank setting. A
    row that becomes an Eye: its materials get an eye shader (Eyes unless
    already EyeRefract), and the eye is measured the first time (diameter 0)."""
    _name_changed(row, _context)
    if row.role != 'EYE' or row.obj is None:
        return
    settings = row.id_data.sio_character
    for material_row in settings.materials:
        if (material_row.shader not in ('EYES', 'EYEREFRACT')
                and any(slot.material == material_row.mat for slot in row.obj.material_slots)):
            material_row.shader = 'EYES'
    if row.eye_diameter:
        return
    centre = eye_centre(row.obj)
    row.eye_bone = row.eye_bone or eye_bone(row.obj, settings.rig)
    row.eye_diameter = eye_diameter(row.obj, centre)
    row.iris_size = row.iris_size or iris_coverage(row.obj, centre, settings.rig)


def _shader_changed(row, _context):
    """Switching to an eye shader (Eyes, EyeRefract): the material's picture
    becomes the iris and the eyeball white. Switching back to a non-eye shader
    undoes that, so a mistaken switch costs nothing."""
    eye = row.shader in ('EYES', 'EYEREFRACT')
    if eye and row.iris_image is None:
        row.iris_image, row.base_image = row.base_image, None
        row.base_color, row.needs_check = (1.0, 1.0, 1.0, 1.0), False
    elif not eye and row.iris_image is not None and row.base_image is None:
        row.base_image, row.base_color, row.needs_check = trace_base(row.mat)
        row.iris_image = None


class SCB_MeshRow(bpy.types.PropertyGroup):
    """One exported mesh and what it becomes in the QC."""
    obj: PointerProperty(name='Object', type=bpy.types.Object)
    role: EnumProperty(name='Role', items=_ROLES, default='BODYGROUP', update=_role_changed)
    entry_name: StringProperty(
        name='Name', search=group_names, search_options={'SORT', 'SUGGESTION'},
        update=_name_changed,
        description='Name written to the QC. Bodygroup meshes sharing a name are '
                    'the choices of one bodygroup')
    blank: BoolProperty(name='Blank', default=True, update=_blank_changed,
                        description='The bodygroup can also be switched to nothing')
    eye_bone: StringProperty(name='Bone', description='Bone the eyeball turns with, usually the head')
    eye_diameter: FloatProperty(name='Diameter', min=0.0, precision=4, subtype='DISTANCE',
                                description='Eyeball diameter in Blender units')
    iris_size: FloatProperty(
        name='Iris size', min=0.0, precision=4, subtype='DISTANCE',
        description='Width the iris texture covers on the eye, in Blender units')
    iris_angle: FloatProperty(
        name='Iris angle', soft_min=-10.0, soft_max=10.0,
        description='Degrees the iris is turned outward from straight ahead (Valve uses 2-4)')


class SCB_MaterialRow(bpy.types.PropertyGroup):
    """One Blender material and the VMT built for it."""
    mat: PointerProperty(name='Material', type=bpy.types.Material)
    shader: EnumProperty(name='Shader', items=_SHADERS, default='VERTEXLIT',
                         update=_shader_changed)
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
    iris_image: PointerProperty(
        name='Iris texture', type=bpy.types.Image,
        description='Front view of the iris (Eyes shader); bake it from the material if '
                    'the eye has no texture')


def _is_armature(_self, obj):
    return obj.type == 'ARMATURE'


class SCB_Settings(bpy.types.PropertyGroup):
    """Everything the Build step needs, stored on the scene."""
    rig: PointerProperty(name='Rig', type=bpy.types.Object, poll=_is_armature)
    bone_table: PointerProperty(
        name='Bone renames', type=bpy.types.Text,
        description="Text with 'Blender name = exported name' lines (SourceIO's bone "
                    'rename table); empty: bones keep their names')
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
    eyes_attachment: BoolProperty(
        name='Eyes attachment', default=True,
        description='Add the "eyes" attachment and $eyeposition between the two eyes '
                    '(SFM\'s viewTarget aims from it)')
    tree: PointerProperty(name='Node tree', type=bpy.types.NodeTree)
    meshes: CollectionProperty(type=SCB_MeshRow)
    mesh_index: IntProperty()
    materials: CollectionProperty(type=SCB_MaterialRow)
    material_index: IntProperty()


classes = (SCB_MeshRow, SCB_MaterialRow, SCB_Settings)
