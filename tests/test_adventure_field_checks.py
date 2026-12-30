"""A reported field outcome must still refer to the original patient or turn."""
import unittest

from strength.adventure.field_checks import care_cases, settings


class FieldChecks(unittest.TestCase):
    def test_condition_grid_does_not_repeat_irrelevant_worlds(self):
        by_environment={r['environment']:r['cells'] for r in settings()}
        self.assertEqual(by_environment['dispersing'],['11.0','11.1'])
        self.assertEqual(by_environment['relapse'],['1.0','1.1'])
        self.assertEqual(len(list(settings())),11)

    def test_healed_patient_need_not_be_safe_or_reach_an_own_turn(self):
        spec=dict(environment='standard',stock='none',seed=5,tiers=[1],cells=['1.0'],prior=False)
        r=dict(environment='standard',stock='none',priority='potion',seed=5,tier=1,cell='1.0',
               fieldParent='test',rankEligible=False,priorCare=None,
               arrival={'medicSlots':[2]},opening={'medicSlots':[2]},final={'medicSlots':[1]},
               turns=[dict(beforeSlots=[2],afterSlots=[1]),dict(beforeSlots=[1],afterSlots=[1])],
               rounds=2,outcomes=[dict(fromZero=[12],awakeOnOwnTurns=[],aliveAtSafety=False,missingAtClose=6)])
        d=dict(runs=[r],fieldParent='test')
        (_,counts),=care_cases(d,spec)
        self.assertEqual((counts['healedFromZero'],counts['ableOnOwnTurn'],counts['aliveAtSafety']),(1,0,0))
        r['turns'][1]['beforeSlots']=[2]
        with self.assertRaisesRegex(ValueError,'lost resource'):
            list(care_cases(d,spec))
