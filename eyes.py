"""Eye geometry for SFM eyeballs: centre, size, bone, side, iris projection.

Source's ``Eyes`` shader projects ``$iris`` flat along the eye's forward
axis, which studiomdl sets to Blender -Y (its default 90° Z rotation undone)
with Blender +Z up. See ``docs/superpowers/specs/2026-11-27-eyes-design.md``.
"""

import re
from statistics import median

import bmesh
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
