import json
import math
from pathlib import Path
import shutil
import subprocess
from statistics import median
from types import SimpleNamespace as NS
import unittest

from strength.reader_guides import (capability_section, capability_texts, class_members,
                                    class_distributions, distribution)


class ReaderGuideContractTests(unittest.TestCase):
    def test_medians_use_full_precision_and_extremes_keep_all_ties(self):
        self.assertIsNone(distribution([]))
        a = distribution([('one', 1.00044), ('two', 1.00046)])
        self.assertAlmostEqual(a.middle, 1.00045, places=14)
        self.assertNotEqual(a.middle, median([round(1.00044, 3), round(1.00046, 3)]))
        b = distribution([('c', 9), ('b', 2), ('a', 2), ('d', 9)])
        self.assertEqual((b.count, b.middle, b.low_keys, b.high_keys), (4, 5.5, ('a', 'b'), ('c', 'd')))
        self.assertEqual(distribution([('one', 7)]).middle, 7)
        with self.assertRaises(ValueError):
            distribution([('a', 1), ('a', 2)])
        with self.assertRaises(ValueError):
            distribution([('a', math.nan)])

    def test_only_eligible_subclasses_in_the_selected_family_and_printed_tier(self):
        kinds = [('base', 'base', 'same', 'wotc_official'),
                 ('official', 'subclass', 'same', 'wotc_official'),
                 ('digital', 'subclass', 'same', 'wotc_official_digital'),
                 ('ua', 'subclass', 'same', 'wotc_ua_named_mapping'),
                 ('partner', 'subclass', 'same', 'partnered_publication'),
                 ('related', 'subclass', 'related', 'wotc_official'),
                 ('build', 'build', 'same', 'wotc_official')]
        board = NS(all_results={k: NS(kind=kind, shelf=shelf, identity_key=k, class_name='Test')
                                for k, kind, shelf, _ in kinds},
                   docs={k: {'authority': family} for k, _, _, family in kinds},
                   stages={(k, t): NS(primary=NS(continuous=10 if k == 'official' else 20))
                           for k, _, _, _ in kinds for t in (1, 2)})
        self.assertEqual(class_members(board), {'Test': ('digital', 'official')})
        self.assertEqual(class_members(board, family='UA'), {'Test': ('ua',)})
        summary = class_distributions(board)['Test']
        self.assertEqual(summary[0].middle, 15)
        self.assertEqual(summary[2:], (None, None))

    def test_guide_does_not_drop_delayed_access_cost_or_conditions(self):
        paragraph = '10级才可花反应使用；目标须在30尺内且已经失败。尚未取得时不得计入。'
        note = {'identity': 'sample', 'sources': ['rules.json'], 'tiers': {'2': paragraph}}
        self.assertEqual(capability_texts(note, [2]), [paragraph])
        block = capability_section(note, [NS(tier=2, levels=6)])
        self.assertIn(paragraph, block)
        self.assertIn('T2 · 5–10 级', block)
        with self.assertRaises(ValueError):
            capability_texts(note, [1, 2])


class PublishedReaderGuideTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from strength.formal_measures import minimum_folder
        from strength.scoring import Scores
        from strength.weight_preview import dataset
        from strength.formal_assessments import notes
        cls.folder = minimum_folder()
        cls.bank = Scores(cls.folder)
        cls.model = dataset(cls.folder)
        cls.notes = notes()

    def test_every_published_identity_and_tier_has_its_own_attested_guide(self):
        from strength.storage import ROOT
        self.assertEqual(len(self.model['guides']), 574)
        for s, guide in zip(self.model['subjects'], self.model['guides'], strict=True):
            self.assertEqual(guide['capabilities'], capability_texts(self.notes[s[0]], list(range(1, len(s[6])+1))))
            path = ROOT / guide['path']
            self.assertTrue(path.is_file(), s[0])
            self.assertTrue(path.resolve().is_relative_to(ROOT / 'Rankings'))
        self.assertEqual(sum(len(g['capabilities']) for g in self.model['guides']), 2252)

    @unittest.skipUnless(shutil.which('node'), 'Node.js checks browser aggregation')
    def test_browser_cohorts_and_medians_match_independent_python_scores(self):
        from strength.contracts import GROUP_WEIGHTS
        from strength.policy import Policy
        from strength.weight_preview import ASSETS, compact, position_score
        cases = [([.5, .1, .22, .18], .5), ([0, 1, 0, 0], 1), ([.25, .3, .2, .25], .7)]
        script = r'''const E=require(process.argv[1]), fs=require('fs');
          const [d,cases]=JSON.parse(fs.readFileSync(0,'utf8'));
          const result=cases.map(([w,mix])=>{const p=E.project(d,w,mix),before=JSON.stringify(p);
            const rows=['官方','UA','合作方与出版第三方','@XPHB'].map(f=>[0,1,2,3].map(t=>E.classOverview(d,p,t,f)));
            if(JSON.stringify(p)!==before)throw Error('Overview mutated existing scores');return rows;});
          process.stdout.write(JSON.stringify(result));'''
        values = json.loads(subprocess.run(['node', '-e', script, str(ASSETS/'engine.js')],
                                          input=compact([self.model, cases]), capture_output=True, check=True).stdout)
        for c, ((weights, mix), groups) in enumerate(zip(cases, values, strict=True)):
            policy = Policy.from_dict({'groups': dict(zip(GROUP_WEIGHTS, weights, strict=True)),
                                       'teams': {'mixed': mix, 'bard': 1-mix}})
            scored = self.bank.evaluate(policy)
            for family, stages in zip(('官方', 'UA', '合作方与出版第三方', '@XPHB'), groups, strict=True):
                for t, entries in enumerate(stages, 1):
                    expected = {}
                    for i, s in enumerate(self.model['subjects']):
                        if s[3] != 'subclass' or (s[5] != 'XPHB' if family == '@XPHB' else s[4] != family):
                            continue
                        if (s[0], t) not in scored:
                            continue
                        score = position_score(scored[s[0], t].primary.continuous, standard=c == 0)
                        expected.setdefault(s[2], []).append((i, score))
                    self.assertEqual([e['name'] for e in entries], sorted(expected))
                    for entry in entries:
                        rows = expected[entry['name']]
                        scores = [v for _, v in rows]
                        self.assertEqual(entry['count'], len(rows))
                        self.assertAlmostEqual(entry['middle'], median(scores), places=9)
                        self.assertAlmostEqual(entry['low'], min(scores), places=9)
                        self.assertAlmostEqual(entry['high'], max(scores), places=9)
                        self.assertEqual(set(entry['members']), {i for i, _ in rows})
                        self.assertEqual(set(entry['lowIndices']), {i for i, v in rows if v == min(scores)})
                        self.assertEqual(set(entry['highIndices']), {i for i, v in rows if v == max(scores)})


if __name__ == '__main__':
    unittest.main()
