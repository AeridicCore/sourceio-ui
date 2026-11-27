"""$model / $bodygroup resolution and asset naming."""

import unittest

from sourceio_character_builder.flex_plan import PlanError
from sourceio_character_builder.model_plan import (
    MeshRow, default_entry_name, resolve_parts, vmt_path, vtf_path)


class ModelPlanTest(unittest.TestCase):
    def test_loona_pants(self):
        body = MeshRow('ReVAmped_body', 'body', 'MODEL', '')
        pants = MeshRow('ReVAmped_pants_loona', 'pants', 'BODYGROUP', '')
        panties = MeshRow('ReVAmped_panties1', 'panties1', 'BODYGROUP',
                          'ReVAmped_pants_loona')
        parts = resolve_parts([body, pants, panties])
        self.assertEqual(parts.models, (body,))
        self.assertEqual(parts.bodygroups, (('pants', (pants, panties)),))

    def test_chain_resolves_to_owner(self):
        a = MeshRow('a', 'a', 'BODYGROUP', '')
        b = MeshRow('b', 'b', 'BODYGROUP', 'a')
        c = MeshRow('c', 'c', 'BODYGROUP', 'b')
        # Owner first, then the other choices in row order.
        self.assertEqual(resolve_parts([c, a, b]).bodygroups,
                         (('a', (a, c, b)),))

    def test_skip_rows_ignored(self):
        parts = resolve_parts([MeshRow('eye', 'eye', 'SKIP', '')])
        self.assertEqual((parts.models, parts.bodygroups), ((), ()))

    def _rejects(self, rows, culprit):
        with self.assertRaises(PlanError) as ctx:
            resolve_parts(rows)
        self.assertIn(culprit, str(ctx.exception))

    def test_cycle_rejected(self):
        self._rejects([MeshRow('a', 'a', 'BODYGROUP', 'b'),
                       MeshRow('b', 'b', 'BODYGROUP', 'a')], 'a')

    def test_target_is_model_rejected(self):
        self._rejects([MeshRow('body', 'body', 'MODEL', ''),
                       MeshRow('shirt', 'shirt', 'BODYGROUP', 'body')], 'shirt')

    def test_target_is_skip_rejected(self):
        self._rejects([MeshRow('eye', 'eye', 'SKIP', ''),
                       MeshRow('shirt', 'shirt', 'BODYGROUP', 'eye')], 'shirt')

    def test_target_missing_rejected(self):
        self._rejects([MeshRow('shirt', 'shirt', 'BODYGROUP', 'gone')], 'shirt')

    def test_duplicate_names_rejected(self):
        self._rejects([MeshRow('a', 'top', 'MODEL', ''),
                       MeshRow('b', 'top', 'BODYGROUP', '')], 'top')

    def test_invalid_name_rejected(self):
        self._rejects([MeshRow('a', 'my top', 'MODEL', '')], 'my top')

    def test_choice_names_unique(self):
        # Choice names become mesh file names, so they must be unique too.
        self._rejects([MeshRow('a', 'pants', 'BODYGROUP', ''),
                       MeshRow('b', 'top', 'BODYGROUP', 'a'),
                       MeshRow('c', 'top', 'BODYGROUP', '')], 'top')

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
