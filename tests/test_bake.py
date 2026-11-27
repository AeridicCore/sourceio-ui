"""Iris bake: the eye material's colour as a front view, nothing left behind."""

import unittest

import bpy

from sourceio_character_builder.build import linear_to_srgb
from sourceio_character_builder.eyes import bake_iris
from sourceio_character_builder.scan import scan_scene
from sourceio_character_builder.tests import fixtures

RED = (0.8, 0.1, 0.1, 1.0)


class BakeIrisTest(unittest.TestCase):
    def setUp(self):
        self.s = fixtures.make_eye_scene()
        eye = self.s['eye_l']
        # The fixture's Displace moves the exported eye off its centre; a real eye
        # (Loona's lattice) only reshapes it around the centre.
        eye.modifiers['Shift'].strength = 0.0
        eye.data.materials[0] = fixtures.color_material('eyeball_plain', RED)
        self.scene = bpy.context.scene
        scan_scene(self.scene)
        settings = self.scene.sio_character
        self.row = next(r for r in settings.meshes if r.obj == eye)
        self.material_row = next(r for r in settings.materials if r.mat.name == 'eyeball_plain')

    def test_bakes_material_colour_front_view(self):
        image = bake_iris(self.scene, self.row, resolution=64)
        self.assertEqual((image.name, tuple(image.size)), ('eyeball_plain_iris', (64, 64)))
        self.assertTrue(image.packed_file)
        self.assertEqual(self.material_row.iris_image, image)
        centre = (32 * 64 + 32) * 4
        for got, want in zip(image.pixels[centre:centre + 3], RED[:3]):
            self.assertAlmostEqual(got, linear_to_srgb(want), delta=2 / 255)

    def test_leaves_scene_untouched(self):
        eye, rig = self.s['eye_l'], self.s['rig']
        rig.data.pose_position = 'POSE'
        engine = self.scene.render.engine
        before = (len(bpy.data.objects), len(bpy.data.meshes), len(bpy.data.materials),
                  [uv.name for uv in eye.data.uv_layers],
                  len(eye.data.materials[0].node_tree.nodes))
        bpy.context.view_layer.objects.active = self.s['body']
        bake_iris(self.scene, self.row, resolution=16)
        after = (len(bpy.data.objects), len(bpy.data.meshes), len(bpy.data.materials),
                 [uv.name for uv in eye.data.uv_layers],
                 len(eye.data.materials[0].node_tree.nodes))
        self.assertEqual(before, after)
        self.assertEqual(rig.data.pose_position, 'POSE')
        self.assertEqual(self.scene.render.engine, engine)
        self.assertEqual(bpy.context.view_layer.objects.active, self.s['body'])

    def test_rebake_reuses_image(self):
        first = bake_iris(self.scene, self.row, resolution=16)
        second = bake_iris(self.scene, self.row, resolution=32)
        self.assertIs(first, second)
        self.assertEqual(tuple(second.size), (32, 32))


if __name__ == '__main__':
    unittest.main()
