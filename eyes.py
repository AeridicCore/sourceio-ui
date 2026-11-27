"""Eye geometry for SFM eyeballs: centre, size, bone, side, iris projection.

Source's ``Eyes`` shader projects ``$iris`` flat along the eye's forward
axis, which studiomdl sets to Blender -Y (its default 90° Z rotation undone)
with Blender +Z up. See ``docs/superpowers/specs/2026-11-27-eyes-design.md``.
"""

import re
from contextlib import contextmanager
from statistics import median

import bmesh
import bpy
from mathutils import Matrix, Vector

from .sourceio_api import sourceio_module

_LEFT = re.compile(r'(?i)(^|[._\s-])(l|left)([._\s-]|$)|left')
_RIGHT = re.compile(r'(?i)(^|[._\s-])(r|right)([._\s-]|$)|right')
#: World axes of an eye looking straight ahead: forward, left, up.
_FORWARD, _LEFT_AXIS, _UP = Vector((0, -1, 0)), Vector((1, 0, 0)), Vector((0, 0, 1))


def _rest_world(obj):
    """``obj``'s world matrix with its armature parents at rest, as SourceIO exports."""
    capture = sourceio_module('source1.model_export.dmx_capture')
    return capture.rest_world_matrix(obj) if capture else obj.matrix_world.copy()


def _original_vertices(obj):
    """``(co, selected)`` of the mesh before modifiers (live edit mesh in Edit Mode)."""
    if obj.mode == 'EDIT':
        bm = bmesh.from_edit_mesh(obj.data)
        return [(v.co.copy(), v.select) for v in bm.verts]
    return [(v.co.copy(), v.select) for v in obj.data.vertices]


def eye_centre(obj) -> Vector:
    """World centre: median of the selected original vertices (all if none)."""
    vertices = _original_vertices(obj)
    picked = [co for co, selected in vertices if selected] or [co for co, _ in vertices]
    return _rest_world(obj) @ (sum(picked, Vector()) / len(picked))


def eye_diameter(obj, centre) -> float:
    """Twice the median distance of the original vertices from ``centre``."""
    world = _rest_world(obj)
    return 2 * median((world @ co - centre).length for co, _ in _original_vertices(obj))


def eye_bone(obj, rig) -> str:
    """Bone the eyeball turns with: the parent of the main eye bone, else that bone."""
    weights = {}
    for vertex in obj.data.vertices:
        for element in vertex.groups:
            name = obj.vertex_groups[element.group].name
            weights[name] = weights.get(name, 0.0) + element.weight
    bones = [name for name in sorted(weights, key=weights.get, reverse=True)
             if rig is not None and name in rig.data.bones]
    if not bones:
        return ''
    bone = rig.data.bones[bones[0]]
    if 'eye' in bone.name.lower() and bone.parent is not None:
        return bone.parent.name
    return bone.name


def eye_side(obj, centre) -> str:
    """``lefteye`` or ``righteye``: from the object name, else +X is the character's left."""
    if _LEFT.search(obj.name) and not _RIGHT.search(obj.name):
        return 'lefteye'
    if _RIGHT.search(obj.name) and not _LEFT.search(obj.name):
        return 'righteye'
    return 'lefteye' if centre.x >= 0 else 'righteye'


def front_uv(point, centre, size) -> tuple[float, float]:
    """Image UV of ``point`` in the ``$iris`` projection ``size`` wide around ``centre``."""
    offset = Vector(point) - Vector(centre)
    return (0.5 + offset.dot(_LEFT_AXIS) / size, 0.5 + offset.dot(_UP) / size)


def eyes_attachment(rig, bone, centres):
    """``(position, rotation)`` of the ``eyes`` attachment relative to ``bone``.

    Halfway between ``centres``, X forward and Z up. ``rotation`` is in the
    Attachment node's radians: pitch, yaw, roll (XYZ euler y, z, x).
    """
    world = Matrix((_FORWARD, _LEFT_AXIS, _UP)).transposed().to_4x4()
    world.translation = sum(centres, Vector()) / len(centres)
    local = (rig.matrix_world @ rig.data.bones[bone].matrix_local).inverted() @ world
    location, rotation, _ = local.decompose()
    angles = rotation.to_euler('XYZ')
    return tuple(location), (angles.y, angles.z, angles.x)


def _emit_base_colour(material):
    """Rewire ``material`` (a temporary copy) to emit its Principled Base Color.

    Exact base colour, unlike the Diffuse Color pass, which leaves out what the
    specular layer reflects. Returns ``False`` when there is no Principled BSDF.
    """
    tree = material.node_tree
    output = next((n for n in tree.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output),
                  None)
    principled = next((n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if output is None or principled is None:
        return False
    base = principled.inputs['Base Color']
    emission = tree.nodes.new('ShaderNodeEmission')
    if base.is_linked:
        tree.links.new(base.links[0].from_socket, emission.inputs['Color'])
    else:
        emission.inputs['Color'].default_value = base.default_value
    tree.links.new(emission.outputs['Emission'], output.inputs['Surface'])
    return True


@contextmanager
def _rest_pose(rig):
    """Evaluate the scene with ``rig`` in its rest pose, as SourceIO exports it."""
    pose = rig.data.pose_position if rig is not None else 'REST'
    if pose != 'REST':
        rig.data.pose_position = 'REST'
        bpy.context.view_layer.update()
    try:
        yield
    finally:
        if pose != 'REST':
            rig.data.pose_position = pose
            bpy.context.view_layer.update()


def iris_coverage(obj, centre, rig) -> float:
    """Iris size holding the whole exported eye: twice its furthest reach from
    ``centre`` across the front. Modifiers (e.g. a lattice) may shift the visible
    eye off its pivot, so the exported shape is measured, not the original mesh."""
    world = _rest_world(obj)
    with _rest_pose(rig):
        evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
        mesh = evaluated.to_mesh()
        try:
            offsets = [world @ vertex.co - centre for vertex in mesh.vertices]
        finally:
            evaluated.to_mesh_clear()
    return 2 * max(max(abs(d.dot(_LEFT_AXIS)), abs(d.dot(_UP))) for d in offsets)


@contextmanager
def _bake_state(scene):
    """Restore mode, selection and render settings."""
    view_layer = bpy.context.view_layer
    active = view_layer.objects.active
    mode = active.mode if active is not None else 'OBJECT'
    selected = [obj for obj in view_layer.objects if obj.select_get()]
    render = (scene.render.engine, scene.cycles.device, scene.cycles.samples)
    if mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    try:
        yield
    finally:
        scene.render.engine, scene.cycles.device, scene.cycles.samples = render
        for obj in view_layer.objects:
            obj.select_set(obj in selected)
        view_layer.objects.active = active
        if mode != 'OBJECT':
            bpy.ops.object.mode_set(mode=mode)


def bake_iris(scene, row, resolution=512):
    """Bake the eye material's colour as the ``$iris`` front view; returns the image.

    Works on temporary copies (the eye with its modifiers applied at rest pose,
    and its material), so the user's mesh and material are not changed. The
    packed image ``<material>_iris`` becomes the material row's iris texture.
    """
    obj, settings = row.obj, scene.sio_character
    material = next(slot.material for slot in obj.material_slots if slot.material)
    centre = eye_centre(obj)  # before leaving Edit Mode: uses the live selection
    size = row.iris_size or row.eye_diameter
    name = f'{material.name}_iris'
    image = bpy.data.images.get(name)
    if image is None:
        image = bpy.data.images.new(name, resolution, resolution)
    elif tuple(image.size) != (resolution, resolution):
        image.scale(resolution, resolution)
    with _bake_state(scene), _rest_pose(settings.rig):
        depsgraph = bpy.context.evaluated_depsgraph_get()
        mesh = bpy.data.meshes.new_from_object(obj.evaluated_get(depsgraph))
        temp_material = material.copy()
        temp = bpy.data.objects.new('sio_iris_bake', mesh)
        try:
            mesh.materials.clear()
            mesh.materials.append(temp_material)
            for polygon in mesh.polygons:
                polygon.material_index = 0
            scene.collection.objects.link(temp)
            world = _rest_world(obj)
            temp.matrix_world = world
            uv = mesh.uv_layers.new(name='sio_iris')
            mesh.uv_layers.active = uv  # bake target; the material keeps its render UVs
            for loop in mesh.loops:
                uv.data[loop.index].uv = front_uv(world @ mesh.vertices[loop.vertex_index].co,
                                                  centre, size)
            target = temp_material.node_tree.nodes.new('ShaderNodeTexImage')
            target.image = image
            temp_material.node_tree.nodes.active = target
            for other in bpy.context.view_layer.objects:
                other.select_set(other is temp)
            bpy.context.view_layer.objects.active = temp
            scene.render.engine = 'CYCLES'
            scene.cycles.device, scene.cycles.samples = 'CPU', 4  # no eGPU dependency
            if _emit_base_colour(temp_material):
                bpy.ops.object.bake(type='EMIT', margin=16, use_clear=True,
                                    target='IMAGE_TEXTURES')
            else:
                bpy.ops.object.bake(type='DIFFUSE', pass_filter={'COLOR'}, margin=16,
                                    use_clear=True, target='IMAGE_TEXTURES')
        finally:
            bpy.data.objects.remove(temp)
            bpy.data.meshes.remove(mesh)
            bpy.data.materials.remove(temp_material)
    image.pack()
    material_row = next(r for r in settings.materials if r.mat == material)
    material_row.iris_image = image
    return image


class SCB_OT_BakeIris(bpy.types.Operator):
    """Bake the eye material's colour into an iris texture (saves the file first)"""
    bl_idname = 'sio_character.bake_iris'
    bl_label = 'Bake from material'
    bl_options = {'REGISTER', 'UNDO'}

    object_name: bpy.props.StringProperty()

    def execute(self, context):
        settings = context.scene.sio_character
        row = next((r for r in settings.meshes
                    if r.obj is not None and r.obj.name == self.object_name), None)
        if row is None or not any(slot.material for slot in row.obj.material_slots):
            self.report({'ERROR'}, f'{self.object_name}: no eye mesh with a material')
            return {'CANCELLED'}
        if bpy.data.filepath:
            bpy.ops.wm.save_mainfile()  # baking runs Cycles: keep the work safe
        try:
            image = bake_iris(context.scene, row)
        except RuntimeError as exc:
            self.report({'ERROR'}, f'Bake failed: {exc}')
            return {'CANCELLED'}
        self.report({'INFO'}, f'Baked {image.name}')
        return {'FINISHED'}


classes = (SCB_OT_BakeIris,)
