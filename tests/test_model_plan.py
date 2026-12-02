"""$model / $bodygroup resolution and asset naming."""

import unittest

from sourceio_ui.flex_plan import PlanError
from sourceio_ui.model_plan import (
    MeshRow, default_entry_name, resolve_parts, vmt_path, vtf_path)


class ModelPlanTest(unittest.TestCase):
    def test_loona_pants(self):
        body = MeshRow('ReVAmped_body', 'body', 'MODEL')
        pants = MeshRow('ReVAmped_pants_loona', 'pants_loona', 'BODYGROUP')
        panties = MeshRow('ReVAmped_panties1', 'panties1', 'BODYGROUP')
        parts = resolve_parts([body, panties, pants],
                              [('pants', (pants.key, panties.key), True)])
        self.assertEqual(parts.models, (body,))
        # The group's order wins over the mesh list's.
        self.assertEqual(parts.bodygroups, (('pants', (pants, panties), True),))

    def test_blank_off(self):
        a = MeshRow('a', 'a', 'BODYGROUP')
        self.assertEqual(resolve_parts([a], [('grp', ('a',), False)]).bodygroups,
                         (('grp', (a,), False),))

    def test_empty_group_omitted(self):
        self.assertEqual(resolve_parts([], [('later', (), True)]).bodygroups, ())

    def test_member_no_longer_bodygroup_skipped(self):
        body = MeshRow('body', 'body', 'MODEL')
        shirt = MeshRow('shirt', 'shirt', 'BODYGROUP')
        parts = resolve_parts([body, shirt], [('top', ('body', 'shirt', 'gone'), True)])
        self.assertEqual(parts.bodygroups, (('top', (shirt,), True),))

    def test_choice_files_from_object_names(self):
        row = MeshRow('ReVAmped_panties1', 'pants', 'BODYGROUP')
        self.assertEqual(row.file, 'panties1')
        self.assertEqual(MeshRow('ReVAmped_body', 'body', 'MODEL').file, 'body')

    def test_skip_rows_ignored(self):
        parts = resolve_parts([MeshRow('eye', 'eye', 'SKIP')])
        self.assertEqual((parts.models, parts.bodygroups), ((), ()))

    def _rejects(self, rows, culprit, groups=()):
        with self.assertRaises(PlanError) as ctx:
            resolve_parts(rows, groups)
        self.assertIn(culprit, str(ctx.exception))

    def test_bodygroup_mesh_without_group_rejected(self):
        self._rejects([MeshRow('shirt', 'shirt', 'BODYGROUP')], 'shirt')

    def test_mesh_in_two_groups_rejected(self):
        self._rejects([MeshRow('shirt', 'shirt', 'BODYGROUP')], 'shirt',
                      [('a', ('shirt',), True), ('b', ('shirt',), True)])

    def test_duplicate_names_rejected(self):
        self._rejects([MeshRow('a', 'top', 'MODEL'),
                       MeshRow('b', 'top', 'MODEL')], 'top')

    def test_group_name_clashes_with_model(self):
        self._rejects([MeshRow('a', 'top', 'MODEL'), MeshRow('b', 'b', 'BODYGROUP')], 'top',
                      [('top', ('b',), True)])

    def test_duplicate_group_names_rejected(self):
        self._rejects([MeshRow('a', 'a', 'BODYGROUP'), MeshRow('b', 'b', 'BODYGROUP')], 'top',
                      [('top', ('a',), True), ('top', ('b',), True)])

    def test_invalid_name_rejected(self):
        self._rejects([MeshRow('a', 'my top', 'MODEL')], 'my top')
        self._rejects([MeshRow('a', 'a', 'BODYGROUP')], 'my top', [('my top', ('a',), True)])

    def test_choice_files_unique(self):
        # Choice files come from object names, so x.001 and x.002 collide.
        self._rejects([MeshRow('x.001', 'one', 'BODYGROUP'),
                       MeshRow('x.002', 'two', 'BODYGROUP')], 'x.001',
                      [('g', ('x.001', 'x.002'), True)])

    def test_choice_file_clashes_with_model(self):
        self._rejects([MeshRow('body', 'body', 'MODEL'),
                       MeshRow('ReVAmped_body', 'clothes', 'BODYGROUP')], 'ReVAmped_body',
                      [('g', ('ReVAmped_body',), True)])

    def test_default_entry_name(self):
        self.assertEqual(default_entry_name('ReVAmped_shirt_loona'), 'shirt_loona')
        self.assertEqual(default_entry_name('ReVAmped_head_Loona.001'), 'head_loona')
        self.assertEqual(default_entry_name('Eye.L'), 'eye.l')
        self.assertEqual(default_entry_name('My Mesh'), 'my_mesh')

    def test_paths(self):
        self.assertEqual(vmt_path('models/aeridiccore/loona_v5/', 'body_female'),
                         'models/aeridiccore/loona_v5/body_female.vmt')
        self.assertEqual(vtf_path('models/x', 'collar', '_n'),
                         'models/x/collar_n.vtf')
        self.assertEqual(vtf_path('models\\x\\', 'collar'), 'models/x/collar.vtf')
        # Source cuts a path at its last dot: no dots in material file names.
        self.assertEqual(vmt_path('models/x', 'eyeball.L_shell'), 'models/x/eyeball_L_shell.vmt')
        self.assertEqual(vtf_path('models/x', 'Material.001', '_iris'),
                         'models/x/Material_001_iris.vtf')


if __name__ == '__main__':
    unittest.main()
