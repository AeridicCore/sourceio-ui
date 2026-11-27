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


class SCB_MeshRow(bpy.types.PropertyGroup):
    """One exported mesh and what it becomes in the QC."""
    obj: PointerProperty(name='Object', type=bpy.types.Object)
    role: EnumProperty(name='Role', items=_ROLES, default='BODYGROUP')
    entry_name: StringProperty(
        name='Name', description='Name written to the QC ($model or $bodygroup)')
    switch_to: StringProperty(
        name='Switches to',
        description="Empty: switches to blank. Otherwise the object name of "
                    "the bodygroup this mesh is an alternative of")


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
    tree: PointerProperty(name='Node tree', type=bpy.types.NodeTree)
    meshes: CollectionProperty(type=SCB_MeshRow)
    mesh_index: IntProperty()
    materials: CollectionProperty(type=SCB_MaterialRow)
    material_index: IntProperty()


classes = (SCB_MeshRow, SCB_MaterialRow, SCB_Settings)
