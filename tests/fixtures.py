"""Synthetic character scene shared by the bpy tests."""

import bmesh
import bpy
from mathutils import Vector

EYE_CENTRES = {'L': Vector((0.03, -0.04, 1.62)), 'R': Vector((-0.03, -0.04, 1.62))}
EYE_RADIUS = 0.012


def _image(name, rgba=(0.5, 0.5, 0.5, 1.0)):
    image = bpy.data.images.new(name, 4, 4)
    image.pixels.foreach_set(list(rgba) * 16)
    return image


def principled(material):
    return next(n for n in material.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')


def image_material(name, image=None):
    """Material whose Principled Base Color comes from an Image Texture."""
    material = bpy.data.materials.new(name)
    tree = material.node_tree
    tex = tree.nodes.new('ShaderNodeTexImage')
    tex.image = image or _image(f'{name}_BaseColor.png')
    tree.links.new(tex.outputs['Color'], principled(material).inputs['Base Color'])
    return material


def color_material(name, rgba):
    """Material with no textures, only a Base Color value."""
    material = bpy.data.materials.new(name)
    principled(material).inputs['Base Color'].default_value = rgba
    return material


def add_normal(material, image_name, directx_nodes=False):
    """Feed a normal map into Principled Normal, optionally via Separate/Combine."""
    tree = material.node_tree
    tex = tree.nodes.new('ShaderNodeTexImage')
    tex.image = _image(image_name)
    normal_map = tree.nodes.new('ShaderNodeNormalMap')
    source = tex.outputs['Color']
    if directx_nodes:
        separate = tree.nodes.new('ShaderNodeSeparateColor')
        combine = tree.nodes.new('ShaderNodeCombineColor')
        tree.links.new(source, separate.inputs['Color'])
        for channel in ('Red', 'Green', 'Blue'):
            tree.links.new(separate.outputs[channel], combine.inputs[channel])
        source = combine.outputs['Color']
    tree.links.new(source, normal_map.inputs['Color'])
    tree.links.new(normal_map.outputs['Normal'], principled(material).inputs['Normal'])
    return tex.image


def add_mesh(name, rig, materials=(), shapes=(), muted=()):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([(0, 0, 0), (1, 0, 0), (0, 1, 0)], [], [(0, 1, 2)])
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    for material in materials:
        mesh.materials.append(material)
    if rig is not None:
        obj.parent = rig
        obj.modifiers.new('Armature', 'ARMATURE').object = rig
        group = obj.vertex_groups.new(name='root')
        group.add([0, 1, 2], 1.0, 'REPLACE')
    if shapes:
        obj.shape_key_add(name='Basis')
        for index, shape in enumerate(shapes):
            key = obj.shape_key_add(name=shape)
            key.data[0].co.z = 0.1 * (index + 1)
            key.mute = shape in muted
    return obj


def make_scene():
    """Fresh file: rig, body, head (+eyelashes), Eye.L, shirt, unrigged widget."""
    bpy.ops.wm.read_homefile(use_empty=True)
    arm = bpy.data.armatures.new('rig')
    rig = bpy.data.objects.new('rig', arm)
    bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    bone = arm.edit_bones.new('root')
    bone.tail = (0, 0, 1)
    bpy.ops.object.mode_set(mode='OBJECT')

    body_mat = image_material('body_female')
    add_normal(body_mat, 'body_female_Normal.png')
    head_mat = image_material('head')
    lashes = color_material('eyelashes', (0.1, 0.1, 0.1, 1.0))
    eye_mat = color_material('eyeball_l', (1.0, 1.0, 1.0, 1.0))
    shirt_mat = color_material('shirt_loona', (0.2, 0.4, 0.6, 1.0))
    return {
        'rig': rig,
        'body': add_mesh('ReVAmped_body_x', rig, [body_mat],
                      ['BodyCurvy', 'Belly'], muted={'Belly'}),
        'head': add_mesh('ReVAmped_head_x', rig, [head_mat, lashes],
                      ['Smile.L', 'Smile.R', 'JawOpen', 'Smile.L_JawOpen',
                       'Smile.R_JawOpen']),
        'eye': add_mesh('Eye.L', rig, [eye_mat]),
        'shirt': add_mesh('shirt', rig, [shirt_mat], ['BodyCurvy', 'Belly']),
        'widget': add_mesh('WGT-x', None),
        'materials': {m.name: m for m in (body_mat, head_mat, lashes, eye_mat,
                                          shirt_mat)},
    }


def _rig_with_eye_bones():
    arm = bpy.data.armatures.new('rig')
    rig = bpy.data.objects.new('rig', arm)
    bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    root = arm.edit_bones.new('root')
    root.tail = (0, 0, 0.2)
    head = arm.edit_bones.new('DEF-head')
    head.head, head.tail, head.parent = (0, 0, 1.5), (0, 0, 1.8), root
    for side, centre in EYE_CENTRES.items():
        eye = arm.edit_bones.new(f'DEF-eye.{side}')
        eye.head, eye.tail, eye.parent = centre, centre + Vector((0, -0.04, 0)), head
    bpy.ops.object.mode_set(mode='OBJECT')
    return rig


def add_eye(side, rig, material, name=None):
    """Icosphere eye at ``EYE_CENTRES[side]``, weighted to ``DEF-eye.<side>``,
    with an X Displace modifier so the evaluated mesh sits elsewhere."""
    mesh = bpy.data.meshes.new(name or f'Eye.{side}')
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=EYE_RADIUS)
    bmesh.ops.translate(bm, verts=bm.verts, vec=EYE_CENTRES[side])
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name or f'Eye.{side}', mesh)
    bpy.context.scene.collection.objects.link(obj)
    mesh.materials.append(material)
    obj.parent = rig
    obj.modifiers.new('Armature', 'ARMATURE').object = rig
    group = obj.vertex_groups.new(name=f'DEF-eye.{side}')
    group.add(list(range(len(mesh.vertices))), 1.0, 'REPLACE')
    displace = obj.modifiers.new('Shift', 'DISPLACE')
    displace.direction, displace.strength = 'X', 0.2
    for vertex in mesh.vertices:
        vertex.select = True
    return obj


def make_eye_scene():
    """Rig ``root → DEF-head → DEF-eye.L/.R``, a body and two textured eyes."""
    bpy.ops.wm.read_homefile(use_empty=True)
    rig = _rig_with_eye_bones()
    body = add_mesh('ReVAmped_body_x', rig, [image_material('body_female')])
    return {
        'rig': rig, 'body': body,
        'eye_l': add_eye('L', rig, image_material('eyeball_l', _image('pupil_l.png'))),
        'eye_r': add_eye('R', rig, image_material('eyeball_r', _image('pupil_r.png'))),
    }


#: ``bone: (head, tail, parent)`` of the right arm in :func:`make_helper_scene` (a Rigify-like
#: chain); the left arm mirrors it across X.
ARM_BONES = {
    'DEF-upper_arm.R': ((-0.2, 0, 1), (-0.2, 0.3, 1), 'root'),
    'DEF-upper_arm.R.001': ((-0.2, 0.15, 1), (-0.2, 0.3, 1), 'DEF-upper_arm.R'),
    'DEF-forearm.R': ((-0.2, 0.3, 1), (-0.2, 0.6, 1), 'DEF-upper_arm.R'),
    'DEF-forearm.R.001': ((-0.2, 0.45, 1), (-0.2, 0.6, 1), 'DEF-forearm.R'),
    'DEF-hand.R': ((-0.2, 0.6, 1), (-0.15, 0.7, 1.02), 'DEF-forearm.R'),  # tilted: rest local isn't identity
}
ARM_BONES.update({
    name.replace('.R', '.L'): ((-head[0], *head[1:]), (-tail[0], *tail[1:]), parent.replace('.R', '.L'))
    for name, (head, tail, parent) in ARM_BONES.items()})
#: Dot-free exported names, as bip_ify.qci gives the ReVAmped rigs.
ARM_RENAMES = {
    'DEF-upper_arm.R': 'bip_upperArm_R', 'DEF-upper_arm.R.001': 'hlp_upperarm_R',
    'DEF-forearm.R': 'bip_lowerArm_R', 'DEF-forearm.R.001': 'hlp_forearm_R', 'DEF-hand.R': 'bip_hand_R',
}
ARM_RENAMES.update({name.replace('.R', '.L'): target[:-1] + 'L' for name, target in ARM_RENAMES.items()})


def make_helper_scene():
    """:func:`make_scene` plus a right arm with twist helpers and a bone rename Text.

    ``DEF-forearm.R.001`` copies half of ``DEF-hand.R``'s local Y rotation (an enabled
    Copy Rotation) and has a Limit Location the user muted.
    """
    scene = make_scene()
    rig = scene['rig']
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    for name, (head, tail, parent) in ARM_BONES.items():
        bone = rig.data.edit_bones.new(name)
        bone.head, bone.tail, bone.parent = head, tail, rig.data.edit_bones[parent]
    bpy.ops.object.mode_set(mode='OBJECT')
    helper = rig.pose.bones['DEF-forearm.R.001']
    twist = helper.constraints.new('COPY_ROTATION')
    twist.target, twist.subtarget = rig, 'DEF-hand.R'
    twist.use_x = twist.use_z = False
    twist.owner_space = twist.target_space = 'LOCAL'
    twist.influence = 0.5
    helper.constraints.new('LIMIT_LOCATION').mute = True
    table = bpy.data.texts.new('rig bone names')
    table.from_string(''.join(f'{source} = {target}\n' for source, target in ARM_RENAMES.items()))
    scene['bone_table'] = table
    return scene


#: ``bone: (head, tail, parent)`` of a Rigify-style deform biped (``.L`` on +X), as
#: ReVAmped's ``rig_deform`` names it.
BIPED_BONES = {
    'DEF-spine': ((0, 0, 1.0), (0, 0, 1.1), 'root'),
    'DEF-spine.001': ((0, 0, 1.1), (0, 0, 1.2), 'DEF-spine'),
    'DEF-spine.002': ((0, 0, 1.2), (0, 0, 1.3), 'DEF-spine.001'),
    'DEF-spine.003': ((0, 0, 1.3), (0, 0, 1.45), 'DEF-spine.002'),
    'DEF-neck': ((0, 0, 1.45), (0, 0, 1.55), 'DEF-spine.003'),
    'DEF-head': ((0, 0, 1.55), (0, 0, 1.75), 'DEF-neck'),
}
for _side, _x in (('L', 1), ('R', -1)):
    BIPED_BONES.update({
        f'DEF-shoulder.{_side}': ((0.02 * _x, 0, 1.42), (0.15 * _x, 0, 1.42), 'DEF-spine.003'),
        f'DEF-upper_arm.{_side}': ((0.15 * _x, 0, 1.42), (0.4 * _x, 0, 1.42), f'DEF-shoulder.{_side}'),
        f'DEF-forearm.{_side}': ((0.4 * _x, 0, 1.42), (0.65 * _x, -0.02, 1.42), f'DEF-upper_arm.{_side}'),
        f'DEF-hand.{_side}': ((0.65 * _x, -0.02, 1.42), (0.75 * _x, -0.02, 1.42), f'DEF-forearm.{_side}'),
        f'DEF-thigh.{_side}': ((0.1 * _x, 0, 1.0), (0.1 * _x, -0.02, 0.55), 'DEF-spine'),
        f'DEF-shin.{_side}': ((0.1 * _x, -0.02, 0.55), (0.1 * _x, 0, 0.1), f'DEF-thigh.{_side}'),
        f'DEF-foot.{_side}': ((0.1 * _x, 0, 0.1), (0.1 * _x, -0.12, 0.02), f'DEF-shin.{_side}'),
        f'DEF-toe.{_side}': ((0.1 * _x, -0.12, 0.02), (0.1 * _x, -0.18, 0.02), f'DEF-foot.{_side}'),
    })


def make_biped_scene():
    """:func:`make_scene` with a Rigify-style deform biped (:data:`BIPED_BONES`) under its root."""
    scene = make_scene()
    rig = scene['rig']
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    for name in BIPED_BONES:  # all first: parents may come later in the dict
        rig.data.edit_bones.new(name)
    for name, (head, tail, parent) in BIPED_BONES.items():
        bone = rig.data.edit_bones[name]
        bone.head, bone.tail, bone.parent = head, tail, rig.data.edit_bones[parent]
    bpy.ops.object.mode_set(mode='OBJECT')
    return scene
