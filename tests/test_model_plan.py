"""$model / $bodygroup resolution and asset naming."""

import unittest

from sourceio_character_builder.flex_plan import PlanError
from sourceio_character_builder.model_plan import (
    MeshRow, default_entry_name, resolve_parts, vmt_path, vtf_path)


class ModelPlanTest(unittest.TestCase):
    def test_loona_pants(self):
        body = MeshRow('ReVAmped_body', 'body', 'MODEL')
        pants = MeshRow('ReVAmped_pants_loona', 'pants', 'BODYGROUP')
        panties = MeshRow('ReVAmped_panties1', 'pants', 'BODYGROUP')
        parts = resolve_parts([body, pants, panties])
        self.assertEqual(parts.models, (body,))
        self.assertEqual(parts.bodygroups, (('pants', (pants, panties), True),))

    def test_choices_in_row_order(self):
        a, b, c = (MeshRow(key, 'grp', 'BODYGROUP') for key in 'abc')
        self.assertEqual(resolve_parts([c, a, b]).bodygroups, (('grp', (c, a, b), True),))

    def test_blank_off(self):
        a = MeshRow('a', 'grp', 'BODYGROUP', blank=False)
        b = MeshRow('b', 'grp', 'BODYGROUP', blank=False)
        self.assertEqual(resolve_parts([a, b]).bodygroups, (('grp', (a, b), False),))

    def test_choice_files_from_object_names(self):
        row = MeshRow('ReVAmped_panties1', 'pants', 'BODYGROUP')
        self.assertEqual(row.file, 'panties1')
        self.assertEqual(MeshRow('ReVAmped_body', 'body', 'MODEL').file, 'body')

    def test_skip_rows_ignored(self):
        parts = resolve_parts([MeshRow('eye', 'eye', 'SKIP')])
        self.assertEqual((parts.models, parts.bodygroups), ((), ()))

    def _rejects(self, rows, culprit):
        with self.assertRaises(PlanError) as ctx:
            resolve_parts(rows)
        self.assertIn(culprit, str(ctx.exception))

    def test_duplicate_names_rejected(self):
        self._rejects([MeshRow('a', 'top', 'MODEL'),
                       MeshRow('b', 'top', 'MODEL')], 'top')

    def test_group_name_clashes_with_model(self):
        self._rejects([MeshRow('a', 'top', 'MODEL'),
                       MeshRow('b', 'top', 'BODYGROUP')], 'top')

    def test_invalid_name_rejected(self):
        self._rejects([MeshRow('a', 'my top', 'MODEL')], 'my top')
        self._rejects([MeshRow('a', 'my top', 'BODYGROUP')], 'my top')

    def test_choice_files_unique(self):
        # Choice files come from object names, so x.001 and x.002 collide.
        self._rejects([MeshRow('x.001', 'one', 'BODYGROUP'),
                       MeshRow('x.002', 'two', 'BODYGROUP')], 'x.001')

    def test_choice_file_clashes_with_model(self):
        self._rejects([MeshRow('body', 'body', 'MODEL'),
                       MeshRow('ReVAmped_body', 'clothes', 'BODYGROUP')], 'ReVAmped_body')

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


if __name__ == '__main__':
    unittest.main()
