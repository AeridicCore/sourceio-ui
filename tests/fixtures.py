"""Synthetic character scene shared by the bpy tests."""

import bpy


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
