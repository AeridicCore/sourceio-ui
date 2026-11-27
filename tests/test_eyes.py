"""Eye geometry: centre, diameter, bone, side, iris projection, attachment."""

import unittest

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

from sourceio_character_builder.eyes import (
    eye_bone, eye_centre, eye_diameter, eye_side, eyes_attachment, front_uv, iris_coverage)
from sourceio_character_builder.tests import fixtures

CENTRE_L = fixtures.EYE_CENTRES['L']


def assert_vector(test, got, want, places=5):
    for a, b in zip(got, want):
        test.assertAlmostEqual(a, b, places=places)


class EyeGeometryTest(unittest.TestCase):
    def setUp(self):
        self.s = fixtures.make_eye_scene()
        self.eye = self.s['eye_l']

    def test_centre_ignores_modifiers(self):
        # The Displace modifier shifts the evaluated eye by 0.1 in X.
        assert_vector(self, eye_centre(self.eye), CENTRE_L)

    def test_centre_uses_selection(self):
        mesh = self.eye.data
        picked = [v for v in mesh.vertices if v.co.x > CENTRE_L.x]
        for vertex in mesh.vertices:
            vertex.select = vertex in picked
        want = sum((v.co for v in picked), Vector()) / len(picked)
        assert_vector(self, eye_centre(self.eye), want)

    def test_centre_all_when_none_selected(self):
        for vertex in self.eye.data.vertices:
            vertex.select = False
        assert_vector(self, eye_centre(self.eye), CENTRE_L)

    def test_centre_follows_edit_mode_selection(self):
        bpy.context.view_layer.objects.active = self.eye
        bpy.ops.object.mode_set(mode='EDIT')
        try:
            bm = bmesh.from_edit_mesh(self.eye.data)
            for vertex in bm.verts:
                vertex.select = vertex.co.z > CENTRE_L.z
            picked = [v.co.copy() for v in bm.verts if v.select]
            want = sum(picked, Vector()) / len(picked)
            assert_vector(self, eye_centre(self.eye), want)
        finally:
            bpy.ops.object.mode_set(mode='OBJECT')

    def test_centre_follows_object_transform(self):
        self.eye.location = (0.0, 0.0, 0.5)
        bpy.context.view_layer.update()
        assert_vector(self, eye_centre(self.eye), CENTRE_L + Vector((0, 0, 0.5)))

    def test_diameter(self):
        self.assertAlmostEqual(eye_diameter(self.eye, eye_centre(self.eye)),
                               2 * fixtures.EYE_RADIUS, places=5)

    def test_iris_coverage_holds_the_exported_eye(self):
        # The exported eye (Displace: +0.1 X) must land inside the iris picture.
        centre = eye_centre(self.eye)
        size = iris_coverage(self.eye, centre, self.s['rig'])
        depsgraph = bpy.context.evaluated_depsgraph_get()
        mesh = self.eye.evaluated_get(depsgraph).to_mesh()
        uvs = [front_uv(self.eye.matrix_world @ v.co, centre, size) for v in mesh.vertices]
        self.eye.evaluated_get(depsgraph).to_mesh_clear()
        self.assertTrue(all(0.0 <= c <= 1.0 for uv in uvs for c in uv))
        self.assertAlmostEqual(size, 2 * 1.05 * (0.1 + fixtures.EYE_RADIUS), delta=0.002)

    def test_bone_is_eye_bone_parent(self):
        self.assertEqual(eye_bone(self.eye, self.s['rig']), 'DEF-head')

    def test_bone_without_eye_bone(self):
        self.eye.vertex_groups[0].name = 'root'
        self.assertEqual(eye_bone(self.eye, self.s['rig']), 'root')

    def test_bone_from_bone_parent_without_groups(self):
        self.eye.vertex_groups.clear()
        self.eye.modifiers.remove(self.eye.modifiers['Armature'])
        self.eye.parent_type, self.eye.parent_bone = 'BONE', 'DEF-eye.L'
        self.assertEqual(eye_bone(self.eye, self.s['rig']), 'DEF-head')

    def test_bone_falls_back_to_rig_root(self):
        self.eye.vertex_groups.clear()
        self.assertEqual(eye_bone(self.eye, self.s['rig']), 'root')

    def test_side(self):
        self.assertEqual(eye_side(self.eye, CENTRE_L), 'lefteye')
        self.assertEqual(eye_side(self.s['eye_r'], fixtures.EYE_CENTRES['R']), 'righteye')
        self.eye.name = 'Eyeball'  # no side in the name: +X is the character's left
        self.assertEqual(eye_side(self.eye, CENTRE_L), 'lefteye')
        self.assertEqual(eye_side(self.eye, Vector((-0.03, 0, 0))), 'righteye')

    def test_front_uv(self):
        size = 0.05
        self.assertEqual(front_uv(CENTRE_L, CENTRE_L, size), (0.5, 0.5))
        # mathutils vectors are 32-bit.
        assert_vector(self, front_uv(CENTRE_L + Vector((size / 2, -1.0, 0)), CENTRE_L, size),
                      (1.0, 0.5))
        assert_vector(self, front_uv(CENTRE_L + Vector((0, 0, -size / 2)), CENTRE_L, size),
                      (0.5, 0.0))

    def test_eyes_attachment_frame(self):
        rig = self.s['rig']
        centres = [CENTRE_L, fixtures.EYE_CENTRES['R']]
        position, rotation = eyes_attachment(rig, 'DEF-head', centres)
        # Rebuild the attachment the way SourceIO reads it: QC pitch, yaw, roll
        # are turns around Y, Z and X of an XYZ euler.
        local = Matrix.Translation(position) @ Euler(
            (rotation[2], rotation[0], rotation[1]), 'XYZ').to_matrix().to_4x4()
        world = rig.matrix_world @ rig.data.bones['DEF-head'].matrix_local @ local
        assert_vector(self, world.translation, (CENTRE_L + centres[1]) / 2)
        assert_vector(self, world.col[0][:3], (0, -1, 0))
        assert_vector(self, world.col[2][:3], (0, 0, 1))


if __name__ == '__main__':
    unittest.main()
