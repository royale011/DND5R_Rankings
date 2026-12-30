"""Long-rest choices are runtime changes on a joined Actor, not edits to its build."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from strength.adventure import party_edition as party, source_access
from test_adventure_wizard_growth import GROWTH, PREP

ROOT = Path(__file__).resolve().parents[1]


class CantripRest(unittest.TestCase):
    def test_shared_party_lifetime(self):
        projection = source_access.build('Wizard', 9, window=2, stock=1)
        family = next(i for i,r in enumerate(projection['profiles']) if r['alternatives'][0]['featureEvidence'])
        wizard = f'Wizard:9:2:1:{family}:0'
        picks = [wizard, 'Artificer:1:0:0:0:0', 'Cleric:1:0:0:0:0', 'Warlock:1:0:0:0:0', 'Wizard:1:0:0:0:0']
        choices = {pick: [n+'|XPHB' for n in names] for pick,names in zip(picks, [
            ['Fire Bolt', 'Message', 'Light', 'Mending'], ['Guidance', 'Message'],
            ['Light', 'Resistance', 'Sacred Flame'], ['Mind Sliver', 'Eldritch Blast']])}
        with tempfile.TemporaryDirectory() as tmp:
            cp, gp = (Path(tmp)/n for n in ('cantrips.json', 'growth.json'))
            cp.write_text(json.dumps(choices))
            gp.write_text(json.dumps({wizard: dict(growth=GROWTH, prepared=PREP)}))
            cmd = [sys.executable, '-m', 'strength.adventure.party_edition', '--work', tmp,
                   '--growth-choices', str(gp), '--cantrip-choices', str(cp)]
            for pick in picks:
                cmd.extend(('--pick', pick))
            edition = Path(subprocess.check_output(cmd, cwd=ROOT, text=True).strip())
            path = edition/'packet.json'
            data = path.read_bytes()
            packet = json.loads(data)
            for pick in picks:
                sel = packet['selections'][pick]
                if pick not in picks[:2]:
                    self.assertNotIn('cantripReplacement', sel)
                    continue
                window, child = sel['cantripReplacement'], sel['sourcePacket']
                self.assertEqual(window['printingScope'], 'XPHB')
                self.assertEqual(window['ruleRef'], child['rules']['sectionRef'])
                self.assertIn('one of your cantrips from this feature', str(party.read_ref(window['ruleRef'])['entries']))
                self.assertEqual(sel['inputSha256'], source_access.stamp(child))
                self.assertEqual(sel['projectionSha256'], source_access.stamp(sel['access']))
                cls = sel['identity']
                owners = party.document('5etools-src/data/spells/sources.json')[1]['XPHB']
                expected = {s['ref']['name']+'|XPHB' for s in packet['index']['spells'] if s['level'] == 0 and any(
                    (c['name'], c['source']) == (cls, party.CLASS_SOURCE[cls]) for c in owners[s['ref']['name']]['class'])}
                self.assertEqual({opt['uid'] for opt in window['options']}, expected)
                for opt in window['options']:
                    rule = sel['rules'][opt['grantId']]
                    self.assertEqual(rule['families'], ['cantrip'])
                    evidence = opt['membershipEvidence']
                    self.assertTrue(party.same(evidence['spellRef'], rule['printRef']))
                    self.assertIn(evidence['membershipRef'], packet['sources'])
                    self.assertEqual(party.read_ref(rule['printRef'])['name']+'|XPHB', opt['uid'])
                    if opt['uid'] not in choices[pick]:
                        [g] = [g for g in sel['direct'] if g['id'] == opt['grantId']]
                        self.assertEqual(g['acquisition'], 'eligible')
            subprocess.run(['node', 'tests/adventure_cantrip_rest.mjs', str(edition), *picks], cwd=ROOT, check=True)
            self.assertEqual(path.read_bytes(), data)  # cantrip and parent growth journals remain replayable


if __name__ == '__main__':
    unittest.main()
