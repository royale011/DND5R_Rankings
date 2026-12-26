"""Verify the exact same receipt at and on either side of the time boundary."""
from copy import deepcopy
from fractions import Fraction
import json
from pathlib import Path
import tempfile
import unittest

from strength.release import hydrate
from strength.adventure import study_baseline as study
from strength.adventure.expanded_courier import observe
from strength.adventure.party_expansion import subjects
from strength.adventure.validation import verify_bundle


class StudyControl(unittest.TestCase):
    def test_real_openings_and_exclusive_delivery(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            restored=hydrate(patterns=('resource-manifest.json','resource-index.sqlite3','public-scope.csv'),
                             destination=root/'rules',deep=True)
            work=root/'seven'
            names=['Bard','Wizard/School of Invention (UA)/UAThreeSubclasses',
                   'build:勇气吟游诗人 ／ 魔契师：咒唤微元素炮台','Rogue/Soulknife/XPHB']
            report=study.run(work,restored,7,names)
            self.assertEqual((report['identities'],report['seats']),(4,5))
            self.assertFalse(report['rankingEligible'])
            bundle=work/report['bundle']
            verify_bundle(bundle,bundle.name)
            recipe=json.loads((bundle/'recipe.json').read_bytes())
            self.assertFalse(recipe['spellAccess'])
            rows=json.loads((work/'receipts.json').read_bytes())
            self.assertEqual(len(rows),15)
            for row in rows:
                entry=recipe['selections'][row['seat']]
                self.assertEqual(study.assess(row,entry)['attempts'],12)
                if row['seat'].startswith('build:'):
                    self.assertEqual(7,sum(entry['career'].values()))
                    self.assertEqual(entry['profile']['cls'],'Named build')
            rogue=[r for r in rows if r['seat']=='Rogue/Soulknife/XPHB']
            self.assertEqual([r['delivered'] for r in rogue],[12,0,12])
            self.assertEqual([r['passed'] for r in rogue],[12,12,12])
            entry=recipe['selections'][rogue[0]['seat']]
            self.assertEqual([study.assess(row,entry)['arrival'] for row in rogue],[84,84,54])
            self.assertEqual([Fraction(study.assess(row,entry)['receivedChance']) for row in rogue],[1,0,1])
            for field in ('debit','late','speed','source','dice'):
                bad=deepcopy(rogue[2])
                if field=='debit':
                    bad['seeds'][0]['travel'][0]['dash']=False
                if field=='late':
                    bad['seeds'][0]['elapsed']=84
                if field=='speed':
                    bad['observed']['speed']*=2
                if field=='source':
                    bad['sourceId']='another'
                if field=='dice':
                    bad['seeds'][0]['rolls'][0]=0
                with self.assertRaises(ValueError):
                    study.assess(bad,entry)
            with self.assertRaisesRegex(ValueError,'new external'):
                study.build(work,restored,7,names)
            with self.assertRaisesRegex(ValueError,'no active'):
                study.build(root/'over',restored,17,['base:Ranger (Ambuscade)/UARanger'])
            with self.assertRaisesRegex(ValueError,'unregistered'):
                study.build(root/'foreign',restored,7,['build:unverified'])

    def test_bad_seeds_cannot_claim_a_delivery(self):
        with self.assertRaisesRegex(ValueError,'dice'):
            observe(subjects()[0],[{'seed':111}])
