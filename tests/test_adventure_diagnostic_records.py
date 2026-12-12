"""Validate the archived numerical evidence independently of future model runs."""
import csv
from collections import Counter
import hashlib
import json
import unittest

from strength.adventure.live_pilot import ROOT


EVIDENCE=ROOT/'docs/work-notes/adventure-policy-evidence'


def report(name):
    return json.loads((EVIDENCE/f'{name}-20261212.json').read_bytes())


class DiagnosticRecords(unittest.TestCase):
    def test_partial_results_and_duplicate_cells_cannot_inflate_control_totals(self):
        summary=report('controlled-conditions')
        self.assertIs(summary['rankingEligible'],False)
        table=EVIDENCE/'controlled-cells-20261212.csv'
        self.assertEqual(hashlib.sha256(table.read_bytes()).hexdigest(),summary['table'])
        seen=set()
        counts=Counter()
        with table.open(encoding='utf8',newline='') as f:
            for row in csv.DictReader(f):
                key=tuple(row[k] for k in ('level','task','arm','mode','actor','kit','variant'))
                self.assertNotIn(key,seen)
                seen.add(key)
                values={k:int(row[k]) for k in summary['diagnosticOnly']['all']}
                self.assertTrue(all(v>=0 for v in values.values()))
                self.assertEqual(values['trials'],len(summary['seeds']))
                self.assertEqual(values['trials'],values['delivered']+values['not_delivered']+values['incomplete'])
                self.assertEqual(values['incomplete'],sum(values[k] for k in ('partial_yes','partial_no','measurement','unobserved')))
                counts.update(values)
        self.assertEqual(len(seen),summary['cells'])
        self.assertEqual(len({k[1] for k in seen}),176)
        self.assertEqual(dict(counts),summary['diagnosticOnly']['all'])

    def test_population_denominators_are_distinct(self):
        source=report('source-census-corrected')
        self.assertFalse(source['rankingEligible'])
        self.assertFalse(source['allEffectsCovered'])
        self.assertEqual(source['subjects']*20,source['eligible']+source['outsideCareer'])
        self.assertEqual(sum(v['identities'] for v in source['levels'].values()),source['eligible'])
        self.assertEqual(sum(v['alternatives'] for v in source['levels'].values()),sum(source['alternatives'].values()))
        replay=source['independentColdMatches']
        self.assertEqual(len(replay),len({(c['identity'],c['level']) for c in replay}))
        self.assertGreater(len(replay),0)
        growth=report('bard-trajectory')
        self.assertFalse(growth['rankingEligible'])
        self.assertIsNone(growth['populationWeights'])
        for route in growth['routes']:
            self.assertEqual([r['level'] for r in route['levels']],list(range(9,21)))
            for row in route['levels']:
                self.assertLessEqual(len(row['replace']),1)
                self.assertEqual(row['kept']+len(row['added'])+len(row['replace']),row['preparedOrdinary'])
