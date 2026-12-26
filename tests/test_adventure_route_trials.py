"""Protect the interpretation of the three structural challenge designs."""
import unittest

from strength.adventure.route_trials import crossed_worlds, paired_change, summarize


class RouteDiagnostics(unittest.TestCase):
    def test_conditions_vary_independently_of_dice(self):
        for label, dimensions in (
            ('1E', {'variant':3, 'returnFixture':3}),
            ('3A', {'variant':2, 'access':2}),
            ('4B', {'visitor':3, 'night':2, 'brief':2, 'border':2}),
        ):
            with self.subTest(study=label):
                worlds = crossed_worlds(label)
                expected = 1
                for key,n in dimensions.items():
                    self.assertEqual(len({w[key] for w in worlds}),n)
                    expected *= n
                self.assertEqual(len(worlds),expected)
                self.assertEqual(len({tuple(w[k] for k in dimensions) for w in worlds}),expected)
                self.assertTrue(all('seed' not in w for w in worlds))

    def test_missing_observation_does_not_become_a_loss(self):
        def build(outcomes):
            return [dict(seed=i,world={'variant':'card'},faults=[],witnesses={'case':i},
                         gaps=[] if obs is not None else ['unresolved'],
                         observed={'entry':obs} if obs is not None else None)
                    for i,obs in enumerate(outcomes)]
        a,b = build([True,False,True]),build([False,True,None])
        self.assertEqual(summarize(a)['fractions'],{'entry':2/3})
        s=summarize(b)
        self.assertIsNone(s['fractions'])
        self.assertEqual(s['unresolved'],[dict(seed=2,reasons=['unresolved'],witnesses={'case':2})])
        self.assertEqual(paired_change(a,b),dict(paired=2,unknown=1,changes={'entry':dict(gained=1,lost=1)}))
        with self.assertRaisesRegex(ValueError,'duplicate'):
            summarize(a+a)
        with self.assertRaisesRegex(ValueError,'unpaired'):
            paired_change(a,b[::-1])
        b[0]['world']={'variant':'book'}
        with self.assertRaisesRegex(ValueError,'mixed'):
            summarize(b)
        with self.assertRaisesRegex(ValueError,'inconsistent'):
            summarize(build([1]))
