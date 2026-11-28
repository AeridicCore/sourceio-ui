"""Scene scan into editable mesh/material rows."""

import unittest

import bpy

from sourceio_character_builder.scan import (
    mesh_shapes, scan_scene, trace_base, trace_normal)
from sourceio_character_builder.properties import group_names
from sourceio_character_builder.tests import fixtures


class ScanTest(unittest.TestCase):
    def setUp(self):
        self.s = fixtures.make_scene()
        self.scene = bpy.context.scene
        scan_scene(self.scene)
        self.settings = self.scene.sio_character

    def row(self, obj):
        return next(r for r in self.settings.meshes if r.obj == obj)

    def material_row(self, name):
        return next(r for r in self.settings.materials if r.mat.name == name)

    def test_candidates_and_roles(self):
        s = self.s
        self.assertEqual({r.obj.name for r in self.settings.meshes},
                         {s['body'].name, s['head'].name, s['eye'].name,
                          s['shirt'].name})
        self.assertEqual(self.row(s['body']).role, 'MODEL')
        self.assertEqual(self.row(s['head']).role, 'MODEL')
        self.assertEqual(self.row(s['eye']).role, 'EYE')
        self.assertEqual(self.row(s['shirt']).role, 'BODYGROUP')
        self.assertTrue(self.row(s['shirt']).blank)
        self.assertEqual(self.row(s['head']).entry_name, 'head_x')
        self.assertEqual(self.settings.rig, s['rig'])

    def test_eyelashes_not_eye(self):
        self.assertEqual(self.row(self.s['head']).role, 'MODEL')
        self.assertEqual(self.material_row('eyelashes').shader, 'VERTEXLIT')
        self.assertEqual(self.material_row('eyeball_l').shader, 'EYES')
        for name in ('Eye_Lashes', 'eye lash', 'Eye.Brow', 'eye_shadow', 'EyeLid'):
            mesh = fixtures.add_mesh(name + ' mesh', self.s['rig'],
                                     [fixtures.color_material(name, (0, 0, 0, 1))])
            scan_scene(self.scene)
            self.assertEqual(self.row(mesh).role, 'BODYGROUP', name)
            self.assertEqual(self.material_row(name).shader, 'VERTEXLIT', name)

    def test_mesh_mixing_eye_and_other_materials_skipped(self):
        # e.g. a merged VRChat eyes mesh: export the separate eye meshes instead
        merged = fixtures.add_mesh('eyes_merged', self.s['rig'],
                                   [self.s['materials']['head'], self.s['materials']['eyeball_l']])
        scan_scene(self.scene)
        self.assertEqual(self.row(merged).role, 'SKIP')

    def test_switching_material_to_eyes_moves_image_to_iris(self):
        row = self.material_row('head')  # scanned as VertexLitGeneric with an image
        image = row.base_image
        row.shader = 'EYES'
        self.assertEqual(row.iris_image, image)
        self.assertIsNone(row.base_image)
        self.assertEqual(tuple(row.base_color), (1.0, 1.0, 1.0, 1.0))
        row.shader = 'VERTEXLIT'  # a mistaken switch is undone by switching back
        self.assertEqual(row.base_image, image)

    def test_rescan_preserves_edits(self):
        shirt = self.row(self.s['shirt'])
        shirt.entry_name = 'top'
        shirt.blank = False
        head_mat = self.material_row('head')
        head_mat.shader = 'UNLIT'
        override = bpy.data.images.new('override', 4, 4)
        head_mat.base_image = override
        bpy.data.objects.remove(self.s['eye'])
        scan_scene(self.scene)
        shirt = self.row(self.s['shirt'])
        self.assertEqual((shirt.entry_name, shirt.blank), ('top', False))
        self.assertEqual(self.material_row('head').shader, 'UNLIT')
        self.assertEqual(self.material_row('head').base_image, override)
        self.assertEqual(len(self.settings.meshes), 3)
        self.assertFalse([r for r in self.settings.meshes if r.obj is None])

    def test_material_rows(self):
        names = {r.mat.name for r in self.settings.materials}
        self.assertEqual(names, set(self.s['materials']))
        body = self.material_row('body_female')
        self.assertEqual(body.base_image.name, 'body_female_BaseColor.png')
        self.assertEqual(body.normal_image.name, 'body_female_Normal.png')
        self.assertTrue(body.flip_green)
        shirt = self.material_row('shirt_loona')
        self.assertIsNone(shirt.base_image)
        self.assertAlmostEqual(shirt.base_color[2], 0.6, places=5)

    def test_trace_base_image_and_solid(self):
        mats = self.s['materials']
        image, _, check = trace_base(mats['head'])
        self.assertEqual((image.name, check), ('head_BaseColor.png', False))
        image, color, check = trace_base(mats['shirt_loona'])
        self.assertIsNone(image)
        self.assertEqual(tuple(round(c, 5) for c in color), (0.2, 0.4, 0.6, 1.0))
        self.assertFalse(check)

    def test_trace_base_from_rgb_node(self):
        material = bpy.data.materials.new('rgb')
        rgb = material.node_tree.nodes.new('ShaderNodeRGB')
        rgb.outputs[0].default_value = (0.1, 0.2, 0.3, 1.0)
        material.node_tree.links.new(rgb.outputs[0],
                                     fixtures.principled(material).inputs['Base Color'])
        image, color, check = trace_base(material)
        self.assertIsNone(image)
        self.assertEqual(tuple(round(c, 5) for c in color), (0.1, 0.2, 0.3, 1.0))
        self.assertFalse(check)
        mix = material.node_tree.nodes.new('ShaderNodeMix')
        mix.data_type = 'RGBA'
        material.node_tree.links.new(rgb.outputs[0], mix.inputs['A'])
        material.node_tree.links.new(mix.outputs['Result'],
                                     fixtures.principled(material).inputs['Base Color'])
        self.assertTrue(trace_base(material)[2])  # colour is a guess: flag it

    def test_trace_base_mix_needs_check(self):
        material = fixtures.image_material('mixed')
        tree = material.node_tree
        mix = tree.nodes.new('ShaderNodeMix')
        mix.data_type = 'RGBA'
        tex_b = tree.nodes.new('ShaderNodeTexImage')
        tex_b.image = bpy.data.images.new('second', 4, 4)
        base = fixtures.principled(material).inputs['Base Color']
        first = base.links[0].from_socket
        tree.links.new(first, mix.inputs['A'])
        tree.links.new(tex_b.outputs['Color'], mix.inputs['B'])
        tree.links.new(mix.outputs['Result'], base)
        image, _, check = trace_base(material)
        self.assertIsNotNone(image)
        self.assertTrue(check)

    def test_trace_base_through_group(self):
        material = bpy.data.materials.new('grouped')
        group = bpy.data.node_groups.new('layers', 'ShaderNodeTree')
        group.interface.new_socket('Color', in_out='OUTPUT', socket_type='NodeSocketColor')
        out = group.nodes.new('NodeGroupOutput')
        tex = group.nodes.new('ShaderNodeTexImage')
        tex.image = bpy.data.images.new('inner_color', 4, 4)
        group.links.new(tex.outputs['Color'], out.inputs['Color'])
        node = material.node_tree.nodes.new('ShaderNodeGroup')
        node.node_tree = group
        material.node_tree.links.new(node.outputs['Color'],
                                     fixtures.principled(material).inputs['Base Color'])
        self.assertEqual(trace_base(material)[0].name, 'inner_color')

    def test_trace_normal_flip(self):
        gl = fixtures.image_material('gl')
        fixtures.add_normal(gl, 'gl_Normal.png')
        self.assertTrue(trace_normal(gl)[1])
        dx = fixtures.image_material('dx')
        fixtures.add_normal(dx, 'dx_Normal.png', directx_nodes=True)
        self.assertEqual(trace_normal(dx)[0].name, 'dx_Normal.png')
        self.assertFalse(trace_normal(dx)[1])
        named = fixtures.image_material('named')
        fixtures.add_normal(named, 'x_Normal_DirectX.png')
        self.assertFalse(trace_normal(named)[1])
        self.assertEqual(trace_normal(self.s['materials']['head']), (None, False))

    def test_mesh_shapes_muted(self):
        shapes = {m.object_name: m.shapes for m in mesh_shapes(self.settings.meshes)}
        self.assertEqual(shapes[self.s['body'].name],
                         (('BodyCurvy', False), ('Belly', True)))
        self.assertNotIn(self.s['eye'].name, shapes)

    def test_blank_is_per_group(self):
        shirt, head, body = (self.row(self.s[key]) for key in ('shirt', 'head', 'body'))
        head.role = body.role = 'BODYGROUP'
        head.entry_name = 'shirt'
        shirt.blank = False  # toggling one member sets the whole group
        self.assertFalse(head.blank)
        self.assertTrue(body.blank)  # another group keeps its own
        body.entry_name = 'shirt'  # joining adopts the group's blank
        self.assertFalse(body.blank)
        body.entry_name = 'body_x'  # leaving: the group left behind is unchanged
        body.blank = True
        self.assertFalse(shirt.blank)

    def test_group_name_suggestions(self):
        shirt, head = self.row(self.s['shirt']), self.row(self.s['head'])
        self.assertEqual(group_names(head, None, ''), [])  # a $model gets none
        head.role = 'BODYGROUP'
        self.assertEqual(group_names(shirt, None, ''), ['head_x', 'shirt'])


class EyeScanTest(unittest.TestCase):
    def setUp(self):
        self.s = fixtures.make_eye_scene()
        self.scene = bpy.context.scene
        scan_scene(self.scene)
        self.settings = self.scene.sio_character

    def row(self, obj):
        return next(r for r in self.settings.meshes if r.obj == obj)

    def material_row(self, name):
        return next(r for r in self.settings.materials if r.mat.name == name)

    def test_eye_rows_filled(self):
        row = self.row(self.s['eye_l'])
        self.assertEqual(row.role, 'EYE')
        self.assertEqual(row.eye_bone, 'DEF-head')
        self.assertAlmostEqual(row.eye_diameter, 2 * fixtures.EYE_RADIUS, places=5)
        # Iris size covers the exported eye, which the fixture's Displace moves 0.1 in X.
        self.assertAlmostEqual(row.iris_size, 2 * 1.05 * (0.1 + fixtures.EYE_RADIUS), delta=0.002)
        self.assertEqual(row.iris_angle, 0.0)
        self.assertTrue(self.settings.eyes_attachment)

    def test_eye_material_defaults(self):
        row = self.material_row('eyeball_l')
        self.assertEqual(row.shader, 'EYES')
        self.assertEqual(row.iris_image.name, 'pupil_l.png')
        self.assertIsNone(row.base_image)
        self.assertEqual(tuple(row.base_color), (1.0, 1.0, 1.0, 1.0))

    def test_rescan_keeps_eye_edits(self):
        row = self.row(self.s['eye_l'])
        row.eye_bone, row.eye_diameter, row.iris_size, row.iris_angle = 'root', 0.03, 0.05, 4.0
        other = bpy.data.images.new('other_iris', 4, 4)
        self.material_row('eyeball_l').iris_image = other
        scan_scene(self.scene)
        row = self.row(self.s['eye_l'])
        self.assertEqual((row.eye_bone, row.iris_angle), ('root', 4.0))
        self.assertAlmostEqual(row.eye_diameter, 0.03, places=6)
        self.assertAlmostEqual(row.iris_size, 0.05, places=6)
        self.assertEqual(self.material_row('eyeball_l').iris_image, other)

    def test_switching_to_eye_fills_defaults(self):
        # Rows scanned before (e.g. as Skip) get eye settings when set to Eye.
        row = self.row(self.s['eye_l'])
        row.role, row.eye_bone, row.eye_diameter, row.iris_size = 'SKIP', '', 0.0, 0.0
        row.role = 'EYE'
        self.assertEqual(row.eye_bone, 'DEF-head')
        self.assertAlmostEqual(row.eye_diameter, 2 * fixtures.EYE_RADIUS, places=5)
        self.assertAlmostEqual(row.iris_size, 2 * 1.05 * (0.1 + fixtures.EYE_RADIUS), delta=0.002)
        row.eye_bone = 'root'
        row.role, row.role = 'SKIP', 'EYE'  # existing settings are kept
        self.assertEqual(row.eye_bone, 'root')

    def test_switching_to_eye_sets_an_eye_shader(self):
        # Eyes are always Eyes (default) or EyeRefract.
        row, material = self.row(self.s['eye_l']), self.material_row('eyeball_l')
        row.role, material.shader = 'SKIP', 'VERTEXLIT'
        row.role = 'EYE'
        self.assertEqual(material.shader, 'EYES')
        row.role, material.shader = 'SKIP', 'EYEREFRACT'
        row.role = 'EYE'
        self.assertEqual(material.shader, 'EYEREFRACT')  # an eye shader is kept


if __name__ == '__main__':
    unittest.main()
