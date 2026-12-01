"""Procedural Bones panel: VRD import, constraint muting, live preview, trigger capture, Build."""

import re
import tempfile
import unittest
from math import radians
from pathlib import Path

import bpy
import numpy as np
from mathutils import Euler, Matrix

from SourceIO.blender_bindings.source1.model_export.procedural_bones import (
    HelperBoneRecipe, HelperTriggerRecipe, euler_matrix, parse_vrd, render_vrd)
from SourceIO.blender_bindings.ui.export_nodes.build_graph import plan_model
from SourceIO.blender_bindings.ui.export_nodes.nodes.procedural_bone_nodes import armature_rest_bones
from sourceio_ui import procedural
from sourceio_ui.build import OUTPUT_NODE_NAME, build_tree
from sourceio_ui.flex_plan import PlanError
from sourceio_ui.scan import scan_scene
from sourceio_ui.tests import fixtures

SCALE = 39.37
#: Trigger 1 (rest) only reaches 60 degrees, so with the hand twisted 80 degrees trigger 2 alone applies.
FOREARM = HelperBoneRecipe('DEF-forearm.R.001', 'DEF-hand.R', (
    HelperTriggerRecipe(60.0, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)),
    HelperTriggerRecipe(90.0, (0.0, radians(80), 0.0), (0.0, radians(40), 0.0), (0.0, 0.01, 0.0)),
))
UPPER_ARM = HelperBoneRecipe('DEF-upper_arm.R.001', 'DEF-forearm.R', (
    HelperTriggerRecipe(90.0, (radians(30), 0.0, 0.0), (radians(15), 0.0, 0.0), (0.0, 0.0, 0.0)),
))
#: A helper of the other ReVAmped naming scheme, as in helperbones_loona.vrd.
UNKNOWN = ('<helper> DEF-RightHam.001 DEF-RightHam DEF-RightHam DEF-RightFoot\n'
           '<basepos> 0.0 5.510927 0.0\n'
           '<trigger> 90 -40.023464 5.676542 7.897972 4e-06 -2e-06 0.0 0 0 0\n')


def close(a, b, places=4):
    return np.allclose(tuple(a), tuple(b), atol=10 ** -places)


class ProceduralTest(unittest.TestCase):
    def setUp(self):
        self.s = fixtures.make_helper_scene()
        self.scene = bpy.context.scene
        scan_scene(self.scene)
        self.settings = self.scene.sio_character
        self.settings.bone_table = self.s['bone_table']
        self.rig = self.s['rig']
        self.renames = dict(fixtures.ARM_RENAMES)

    def vrd(self, helpers=(FOREARM,), renames=True):
        """VRD text in Source units, written by SourceIO the way studiomdl reads it; with
        ``renames`` off it names the Blender bones, like helperbones_loona.vrd."""
        text = render_vrd(helpers, armature_rest_bones(self.rig), self.renames, SCALE)
        for source, target in () if renames else self.renames.items():
            text = text.replace(f' {target}', f' {source}')
        return text + '\n' + UNKNOWN

    def helper_constraints(self):
        return {c.type: c.mute for c in self.rig.pose.bones['DEF-forearm.R.001'].constraints}

    def local(self, name):
        bone = self.rig.pose.bones[name]
        return bone.parent.matrix.inverted() @ bone.matrix

    def rest_local(self, name):
        bone = self.rig.data.bones[name]
        return bone.parent.matrix_local.inverted() @ bone.matrix_local


class ImportTest(ProceduralTest):
    def test_import_keeps_the_vrd_angles_and_offsets_in_blender_units(self):
        text = self.vrd()
        imported, skipped = procedural.import_vrd(self.settings, text)
        self.assertEqual(imported, ['DEF-forearm.R.001'])
        self.assertEqual(skipped, ['DEF-RightHam.001'])
        (row,) = self.settings.helpers
        self.assertEqual((row.bone, row.control_bone), ('DEF-forearm.R.001', 'DEF-hand.R'))
        source = parse_vrd(text)[0].triggers
        self.assertEqual(len(row.triggers), 2)
        for trigger, vrd_trigger, want in zip(row.triggers, source, FOREARM.triggers):
            self.assertAlmostEqual(trigger.tolerance, want.tolerance, places=4)
            # The VRD's own numbers: the control's rotation relative to its parent.
            self.assertTrue(close(np.degrees(trigger.control_rotation), vrd_trigger.trigger, places=3))
        # The helper's rest is unrotated in its parent, so its VRD angles are the pose rotations.
        self.assertTrue(close(row.triggers[1].helper_rotation, (0, radians(40), 0)))
        self.assertTrue(close(row.triggers[0].helper_location, (0, 0, 0), places=6))
        self.assertTrue(close(row.triggers[1].helper_location, (0, 0.01, 0), places=5))

    def test_import_keeps_helpers_on_their_rest_bones_when_basepos_differs(self):
        # A VRD written for slightly other proportions: offsets count from <basepos>, not the rig.
        text = re.sub(r'<basepos> (\S+) (\S+) (\S+)',
                      lambda m: f'<basepos> {m[1]} {float(m[2]) + 0.2} {m[3]}', self.vrd(), count=1)
        procedural.import_vrd(self.settings, text)
        self.assertTrue(close(self.settings.helpers[0].triggers[0].helper_location, (0, 0, 0), places=6))

    def test_import_reads_blender_bone_names(self):
        imported, _ = procedural.import_vrd(self.settings, self.vrd(renames=False))
        self.assertEqual(imported, ['DEF-forearm.R.001'])

    def test_import_replaces_a_helper_of_the_same_bone_in_place(self):
        procedural.import_vrd(self.settings, self.vrd((UPPER_ARM, FOREARM)))
        self.settings.helpers[1].triggers.clear()
        procedural.import_vrd(self.settings, self.vrd())
        self.assertEqual([row.bone for row in self.settings.helpers], ['DEF-upper_arm.R.001', 'DEF-forearm.R.001'])
        self.assertEqual(len(self.settings.helpers[1].triggers), 2)

    def test_import_in_the_wrong_scale_is_refused_unchanged(self):
        self.settings.model_scale = 1.0
        with self.assertRaisesRegex(ValueError, 'scale'):
            procedural.import_vrd(self.settings, self.vrd())
        self.assertEqual(len(self.settings.helpers), 0)

    def test_import_with_no_known_helper_is_refused(self):
        with self.assertRaisesRegex(ValueError, 'DEF-RightHam.001'):
            procedural.import_vrd(self.settings, UNKNOWN)


class PreviewTest(ProceduralTest):
    def setUp(self):
        super().setUp()
        procedural.import_vrd(self.settings, self.vrd())
        self.row = self.settings.helpers[0]

    def twist_hand(self, degrees):
        self.rig.pose.bones['DEF-hand.R'].rotation_mode = 'XYZ'
        self.rig.pose.bones['DEF-hand.R'].rotation_euler = (0, radians(degrees), 0)
        bpy.context.view_layer.update()

    def test_live_preview_mutes_only_enabled_constraints_and_restores_them(self):
        self.row.live_preview = True
        self.assertEqual(self.helper_constraints(), {'COPY_ROTATION': True, 'LIMIT_LOCATION': True})
        self.row.live_preview = False
        self.assertEqual(self.helper_constraints(), {'COPY_ROTATION': False, 'LIMIT_LOCATION': True})
        self.assertEqual(self.row.muted, '')

    def test_live_preview_poses_the_helper_like_the_engine(self):
        self.row.live_preview = True
        self.twist_hand(80)
        procedural.update_previews(self.scene)
        bpy.context.view_layer.update()
        want = self.rest_local('DEF-forearm.R.001') @ Matrix.LocRotScale(
            (0, 0.01, 0), Euler((0, radians(40), 0)), None)
        self.assertTrue(close(np.array(self.local('DEF-forearm.R.001')).ravel(), np.array(want).ravel()))
        shares, error = procedural.preview_shares(self.row)
        self.assertIsNone(error)
        self.assertTrue(close(shares, (0.0, 1.0)))

    def test_live_preview_reports_a_missing_bone(self):
        self.row.bone = 'DEF-gone'
        self.row.live_preview = True
        _, error = procedural.preview_shares(self.row)
        self.assertIn('helper and control bones', error)

    def test_add_trigger_records_the_constraint_driven_pose(self):
        self.row.triggers[1].tolerance = 45.0
        self.twist_hand(80)
        self.assertEqual(bpy.ops.sio_character.helper_trigger(action='ADD'), {'FINISHED'})
        trigger = self.row.triggers[-1]
        want = self.rest_local('DEF-hand.R').to_3x3() @ Euler((0, radians(80), 0)).to_matrix()
        self.assertTrue(close(np.ravel(Euler(trigger.control_rotation).to_matrix()), np.ravel(want)))
        self.assertTrue(close(trigger.helper_rotation, (0, radians(40), 0)))
        self.assertTrue(close(trigger.helper_location, (0, 0, 0), places=6))
        self.assertEqual(trigger.tolerance, 45.0)  # the previous trigger's

    def test_add_trigger_is_refused_during_live_preview(self):
        self.row.live_preview = True
        with self.assertRaisesRegex(RuntimeError, 'Turn off Live preview'):
            bpy.ops.sio_character.helper_trigger(action='ADD')
        self.assertEqual(len(self.row.triggers), 2)

    def test_pose_trigger_mutes_both_bones_and_restore_undoes_it(self):
        self.rig.pose.bones['DEF-hand.R'].constraints.new('COPY_LOCATION')
        self.assertEqual(bpy.ops.sio_character.helper_trigger(action='POSE', index=1), {'FINISHED'})
        self.assertTrue(self.helper_constraints()['COPY_ROTATION'])
        self.assertTrue(self.rig.pose.bones['DEF-hand.R'].constraints[0].mute)
        self.assertTrue(close(self.rig.pose.bones['DEF-hand.R'].matrix_basis.to_euler(), (0, radians(80), 0)))
        self.assertEqual(bpy.ops.sio_character.helper_edit(action='RESTORE'), {'FINISHED'})
        self.assertEqual(self.helper_constraints(), {'COPY_ROTATION': False, 'LIMIT_LOCATION': True})
        self.assertFalse(self.rig.pose.bones['DEF-hand.R'].constraints[0].mute)
        self.assertEqual(self.rig.pose.bones['DEF-hand.R'].matrix_basis, Matrix.Identity(4))

    def test_removing_a_previewed_helper_restores_its_constraints(self):
        self.row.live_preview = True
        self.assertEqual(bpy.ops.sio_character.helper_edit(action='REMOVE'), {'FINISHED'})
        self.assertEqual(len(self.settings.helpers), 0)
        self.assertFalse(self.helper_constraints()['COPY_ROTATION'])

    def test_restore_uses_the_rig_the_constraints_were_muted_on(self):
        self.row.live_preview = True
        self.settings.rig = None
        self.assertEqual(bpy.ops.sio_character.helper_edit(action='RESTORE'), {'FINISHED'})
        self.assertFalse(self.helper_constraints()['COPY_ROTATION'])
        self.assertEqual(self.row.muted, '')

    def test_restore_keeps_the_records_it_cannot_resolve(self):
        bpy.ops.sio_character.helper_trigger(action='POSE', index=1)
        twist = self.rig.pose.bones['DEF-forearm.R.001'].constraints['Copy Rotation']
        twist.name = 'Twist'
        bpy.ops.sio_character.helper_edit(action='RESTORE')
        self.assertEqual(self.row.muted, 'DEF-forearm.R.001\tCopy Rotation')
        twist.name = 'Copy Rotation'
        bpy.ops.sio_character.helper_edit(action='RESTORE')
        self.assertFalse(twist.mute)
        self.assertEqual(self.row.muted, '')

    def test_switching_rig_during_preview_restores_the_old_rig_only(self):
        other = self.rig.copy()
        other.data = self.rig.data.copy()
        self.scene.collection.objects.link(other)
        other.pose.bones['DEF-forearm.R.001'].constraints['Copy Rotation'].mute = True  # the user's
        self.row.live_preview = True
        self.settings.rig = other
        procedural.update_previews(self.scene)
        self.assertFalse(self.helper_constraints()['COPY_ROTATION'])
        self.row.live_preview = False
        self.assertTrue(other.pose.bones['DEF-forearm.R.001'].constraints['Copy Rotation'].mute)


class BuildHelperTest(ProceduralTest):
    def setUp(self):
        super().setUp()
        next(r for r in self.settings.meshes if r.obj == self.s['eye']).role = 'SKIP'
        procedural.import_vrd(self.settings, self.vrd((UPPER_ARM, FOREARM)))
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        (root / 'game').mkdir()
        (root / 'game' / 'gameinfo.txt').write_text('')
        self.settings.content_root = str(root / 'content')
        self.settings.game_root = str(root / 'game')

    def tearDown(self):
        self.tmp.cleanup()

    def test_build_writes_the_helpers_in_list_order(self):
        tree = build_tree(self.scene)
        output = tree.nodes[OUTPUT_NODE_NAME]
        nodes = [link.from_node for link in output.inputs['Procedural bones'].links]
        self.assertEqual([node.bone for node in nodes], ['DEF-upper_arm.R.001', 'DEF-forearm.R.001'])
        plan = plan_model(output)
        self.assertIn('$proceduralbones', plan.qc_text)
        vrd = next(data for path, data in plan.assets if path.suffix == '.vrd').decode()
        # The imported helpers come back out as the VRD they were read from.
        source = parse_vrd(self.vrd((UPPER_ARM, FOREARM)))[:2]
        for built, original in zip(parse_vrd(vrd), source):
            for got, want in zip(built.triggers, original.triggers):
                self.assertTrue(close(np.ravel(euler_matrix(np.radians(got.trigger))),
                                      np.ravel(euler_matrix(np.radians(want.trigger)))))
                self.assertTrue(close(np.ravel(got.rotation), np.ravel(want.rotation)))
                self.assertTrue(close(got.position, want.position, places=3))
        self.assertIn('<helper> hlp_forearm_R bip_lowerArm_R bip_lowerArm_R bip_hand_R', vrd)

    def test_build_refuses_dotted_exported_names_before_writing(self):
        self.settings.bone_table = None
        with self.assertRaisesRegex(PlanError, r"contains '\.'"):
            build_tree(self.scene)
        self.assertIsNone(self.settings.tree)

    def test_build_refuses_a_helper_bone_missing_from_the_rig(self):
        self.settings.helpers[0].bone = 'DEF-gone'
        with self.assertRaisesRegex(PlanError, 'DEF-gone'):
            build_tree(self.scene)
