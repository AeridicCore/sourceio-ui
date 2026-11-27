"""Build the SourceIO model definition tree from the scan."""

import re
import tempfile
import time
import unittest
from pathlib import Path

import bpy

from SourceIO.blender_bindings.ui.export_nodes.build_graph import export_plan, plan_model
from SourceIO.library.utils import datamodel_v2
from sourceio_character_builder.build import OUTPUT_NODE_NAME, build_tree, linear_to_srgb
from sourceio_character_builder.flex_plan import PlanError, plan_flex
from sourceio_character_builder.model_plan import vmt_path
from sourceio_character_builder.scan import mesh_shapes, scan_scene
from sourceio_character_builder.tests import fixtures


def nodes_of(tree, bl_idname):
    return [n for n in tree.nodes if n.bl_idname == bl_idname]


class BuildTest(unittest.TestCase):
    def setUp(self):
        self.s = fixtures.make_scene()
        self.scene = bpy.context.scene
        scan_scene(self.scene)
        settings = self.settings = self.scene.sio_character
        # Eyes have their own tests (EyeBuildTest); this fixture's eye has no iris.
        next(r for r in settings.meshes if r.obj == self.s['eye']).role = 'SKIP'
        settings.model_path = 'models/test/char.mdl'
        settings.material_dir = 'models/test'
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        (root / 'game').mkdir()
        (root / 'game' / 'gameinfo.txt').write_text('')
        settings.content_root = str(root / 'content')
        settings.game_root = str(root / 'game')

    def tearDown(self):
        self.tmp.cleanup()

    def inner(self, tree):
        return nodes_of(tree, 'SourceIOFlexGroupNode')[0].node_tree

    def test_qc_structure(self):
        tree = build_tree(self.scene)
        output = tree.nodes[OUTPUT_NODE_NAME]
        self.assertAlmostEqual(output.model_scale, 39.37, places=4)
        qc = plan_model(output).qc_text
        models = re.findall(r'\$model "([^"]+)"', qc)
        self.assertEqual(models, ['body_x', 'head_x'])
        self.assertRegex(qc, r'\$bodygroup "shirt"\s*\{\s*studio "[^"]*shirt[^"]*"\s*blank\s*\}')
        self.assertNotIn('eye', qc.lower().replace('eyelashes', ''))

    def test_materials_bound(self):
        tree = build_tree(self.scene)
        vmts = {n.mat.name: n for n in tree.nodes if hasattr(n, 'vmt_path')}
        # Eye material belongs to a skipped mesh: no VMT.
        self.assertEqual(set(vmts), {'body_female', 'head', 'eyelashes', 'shirt_loona'})
        for name, node in vmts.items():
            self.assertEqual(node.vmt_path, vmt_path('models/test', name))
        plan_model(tree.nodes[OUTPUT_NODE_NAME])  # raises if a slot is unbound

    def test_solid_texture(self):
        tree = build_tree(self.scene)
        vmt = next(n for n in tree.nodes if getattr(n, 'mat', None)
                   and n.mat.name == 'shirt_loona')
        vtf = vmt.inputs['Base texture'].links[0].from_node
        self.assertEqual(vtf.vtf_name, 'models/test/shirt_loona.vtf')
        image = vtf.inputs['Texture'].links[0].from_node.image
        self.assertEqual(tuple(image.size), (32, 32))
        self.assertTrue(image.packed_file)
        expected = [linear_to_srgb(c) for c in (0.2, 0.4, 0.6)]
        for got, want in zip(image.pixels[:3], expected):
            self.assertAlmostEqual(got, want, delta=1 / 255)

    def test_normal_chain(self):
        tree = build_tree(self.scene)
        vmt = next(n for n in tree.nodes if getattr(n, 'mat', None)
                   and n.mat.name == 'body_female')
        vtf = vmt.inputs['Normal texture'].links[0].from_node
        self.assertEqual(vtf.vtf_name, 'models/test/body_female_n.vtf')
        self.assertTrue(vtf.is_normal)
        ops = vtf.inputs['Texture'].links[0].from_node
        self.assertEqual(ops.bl_idname, 'SourceIONormalOpsNode')
        self.assertTrue(ops.flip_green)

    def test_flex_graph(self):
        tree = build_tree(self.scene)
        inner = self.inner(tree)
        names = {n.control_name for n in nodes_of(inner, 'SourceIOFlexControllerNode')}
        self.assertEqual(names, {'BodyCurvy', 'Smile', 'JawOpen'})
        corrective = next(n for n in nodes_of(inner, 'SourceIOFlexShapeRuleNode')
                          if n.shape_name == 'Smile.L_JawOpen')
        expression = corrective.inputs['Value'].links[0].from_node
        self.assertEqual((expression.bl_idname, expression.expression),
                         ('SourceIOFlexRawExpressionNode', 'left_Smile * JawOpen'))
        curvy = [n for n in nodes_of(inner, 'SourceIOFlexShapeRuleNode')
                 if n.shape_name == 'BodyCurvy']
        self.assertEqual(len(curvy), 2)
        self.assertEqual(len({n.inputs['Value'].links[0].from_node for n in curvy}), 1)

    def test_exported_controllers_match_panel_count(self):
        # SourceIO splits every controller used in a Stereo rule; a mono part
        # of a one-sided corrective (JawOpen) must stay one controller.
        tree = build_tree(self.scene)
        export_plan(plan_model(tree.nodes[OUTPUT_NODE_NAME]))
        head = next(Path(self.settings.content_root).rglob('head_x.dmx'))
        controls = {c.name for c in datamodel_v2.load(head).root['combinationOperator']['controls']}
        self.assertEqual(controls, {'right_Smile', 'left_Smile', 'JawOpen'})
        self.assertEqual(plan_flex(mesh_shapes(self.settings.meshes)).mdl_count, 4)

    def test_muted_propagated(self):
        tree = build_tree(self.scene)
        self.assertTrue(self.s['shirt'].data.shape_keys.key_blocks['Belly'].mute)
        inner = self.inner(tree)
        self.assertFalse([n for n in inner.nodes if getattr(n, 'shape_name', '') == 'Belly'])

    def test_rebuild_idempotent(self):
        build_tree(self.scene)
        build_tree(self.scene)
        trees = [t.name for t in bpy.data.node_groups]
        self.assertEqual(len([t for t in trees if t.startswith('SFM character - ')]), 1)
        self.assertEqual(len([t for t in trees if t.startswith('Flex rules - ')]), 1)
        solids = [i.name for i in bpy.data.images if i.name.endswith('_solid')]
        self.assertEqual(sorted(solids), ['eyelashes_solid', 'shirt_loona_solid'])

    def test_plan_error_writes_nothing(self):
        shirt = next(r for r in self.settings.meshes if r.obj == self.s['shirt'])
        shirt.switch_to = self.s['eye']
        with self.assertRaises(PlanError):
            build_tree(self.scene)
        self.assertFalse(bpy.data.node_groups)
        self.assertFalse(self.s['shirt'].data.shape_keys.key_blocks['Belly'].mute)

    def test_external_compiler_settings_reach_output(self):
        self.settings.compiler = 'COMMAND'
        self.settings.compiler_command = 'studiomdl.exe -nop4 -game {game} {qc}'
        self.settings.bst_engine_root = 'C:/sfm/game/bin'
        output = build_tree(self.scene).nodes[OUTPUT_NODE_NAME]
        self.assertEqual(output.compiler_backend, 'COMMAND')
        self.assertEqual(output.compiler_command, 'studiomdl.exe -nop4 -game {game} {qc}')
        self.assertEqual(output.bst_engine_root, 'C:/sfm/game/bin')

    def test_many_shape_keys_build_quickly(self):
        # Was 127 s for 100 keys while SourceIO re-synced the flex graph on
        # every new node and link.
        for index in range(100):
            key = self.s['head'].shape_key_add(name=f'Extra{index}')
            key.data[0].co.z = 0.01 * index
        scan_scene(self.scene)
        start = time.perf_counter()
        tree = build_tree(self.scene)
        self.assertLess(time.perf_counter() - start, 20)
        inner = self.inner(tree)
        # 101 head shapes, BodyCurvy on body and shirt, 2 one-sided correctives.
        self.assertEqual(len(nodes_of(inner, 'SourceIOFlexShapeRuleNode')), 105)
        plan_model(tree.nodes[OUTPUT_NODE_NAME])


if __name__ == '__main__':
    unittest.main()
