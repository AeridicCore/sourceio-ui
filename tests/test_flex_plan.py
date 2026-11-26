"""Shape-key naming → flex controllers and rules."""

import unittest

from sourceio_character_builder.flex_plan import (
    Controller, CorrectiveRule, MeshShapes, PlanError, ShapeRule, StereoRule,
    plan_flex)


def m(obj, *shapes, muted=()):
    """One mesh's shape keys, ``muted`` naming the muted ones."""
    return MeshShapes(obj, tuple((s, s in muted) for s in shapes))


class FlexPlanTest(unittest.TestCase):
    def test_mono_and_stereo(self):
        plan = plan_flex([m('head', 'Smile.L', 'Smile.R', 'JawOpen')])
        self.assertEqual(plan.controllers, (Controller('JawOpen', False),
                                            Controller('Smile', True)))
        self.assertIn(StereoRule('head', 'Smile.L', 'Smile.R', ('Smile',)),
                      plan.rules)
        self.assertIn(ShapeRule('head', 'JawOpen', 'JawOpen'), plan.rules)
        self.assertEqual(plan.slider_count, 2)
        self.assertEqual(plan.mdl_count, 3)

    def test_plain_corrective(self):
        plan = plan_flex([m('head', 'EyesAngry', 'EyesSad',
                            'EyesAngry_EyesSad')])
        self.assertIn(CorrectiveRule('head', 'EyesAngry_EyesSad',
                                     ('EyesAngry', 'EyesSad')), plan.rules)
        self.assertEqual(len(plan.controllers), 2)

    def test_stereo_corrective_both_sided(self):
        plan = plan_flex([m('head', 'A.L', 'A.R', 'B.L', 'B.R',
                            'A.L_B.L', 'A.R_B.R')])
        self.assertIn(StereoRule('head', 'A.L_B.L', 'A.R_B.R', ('A', 'B')),
                      plan.rules)
        self.assertEqual({c.name for c in plan.controllers}, {'A', 'B'})
        self.assertEqual(len(plan.rules), 3)

    def test_stereo_corrective_mixed_forms(self):
        plan = plan_flex([m('head', 'MouthOpen', 'MouthO', 'MouthGrin.L',
                            'MouthGrin.R', 'MouthOpen_MouthGrin.L',
                            'MouthOpen_MouthGrin.R', 'MouthGrin.L_MouthO',
                            'MouthGrin.R_MouthO')])
        self.assertIn(StereoRule('head', 'MouthOpen_MouthGrin.L',
                                 'MouthOpen_MouthGrin.R',
                                 ('MouthOpen', 'MouthGrin')), plan.rules)
        self.assertIn(StereoRule('head', 'MouthGrin.L_MouthO',
                                 'MouthGrin.R_MouthO',
                                 ('MouthGrin', 'MouthO')), plan.rules)
        self.assertEqual({c.name for c in plan.controllers},
                         {'MouthOpen', 'MouthO', 'MouthGrin'})

    def test_underscore_non_corrective(self):
        plan = plan_flex([m('body', 'FootReshape_REVERSED')])
        self.assertEqual(plan.rules, (ShapeRule('body', 'FootReshape_REVERSED',
                                                'FootReshape_REVERSED'),))

    def test_unpaired_sided_corrective(self):
        plan = plan_flex([m('head', 'A.L', 'A.R', 'B', 'A.L_B')])
        self.assertIn(CorrectiveRule('head', 'A.L_B', ('A', 'B')), plan.rules)
        self.assertIn(('head', 'A.L_B'), plan.unpaired)

    def test_shared_names_one_controller(self):
        plan = plan_flex([m('body', 'BodyCurvy'), m('shirt', 'BodyCurvy')])
        self.assertEqual(plan.controllers, (Controller('BodyCurvy', False),))
        self.assertEqual(plan.rules, (ShapeRule('body', 'BodyCurvy', 'BodyCurvy'),
                                      ShapeRule('shirt', 'BodyCurvy', 'BodyCurvy')))

    def test_muted_anywhere_skips_everywhere(self):
        plan = plan_flex([m('body', 'BellyStuffed', 'Keep',
                            muted={'BellyStuffed'}),
                          m('bra', 'BellyStuffed')])
        self.assertFalse([r for r in plan.rules
                          if 'BellyStuffed' in str(r)])
        self.assertIn('BellyStuffed', plan.skipped_names)
        self.assertEqual(plan.to_mute, (('bra', 'BellyStuffed'),))

    def test_divider_keys_skipped(self):
        plan = plan_flex([m('head', '=== Mouth Shapes ===', 'Smile')])
        self.assertIn('=== Mouth Shapes ===', plan.skipped_names)
        self.assertEqual(plan.to_mute, (('head', '=== Mouth Shapes ==='),))
        self.assertEqual(plan.rules, (ShapeRule('head', 'Smile', 'Smile'),))

    def test_bad_name_kept_and_renamed(self):
        plan = plan_flex([m('head', 'Key 1')])
        self.assertEqual(plan.rules, (ShapeRule('head', 'Key 1', 'Key_1'),))
        self.assertIn(('Key 1', 'Key_1'), plan.renamed)

    def test_stereo_mono_conflict(self):
        with self.assertRaises(PlanError):
            plan_flex([m('a', 'X'), m('b', 'X.L', 'X.R')])

    def test_identifier_collision(self):
        with self.assertRaises(PlanError):
            plan_flex([m('a', 'Key 1', 'Key_1')])


if __name__ == '__main__':
    unittest.main()
