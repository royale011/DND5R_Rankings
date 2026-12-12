"""Snapshot regressions for exact grant rows, provenance, and access boundaries."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from strength.adventure.grant_audit import Audit, ROOT, main
from strength.adventure.source_inventory import pointer

INVENTION = 'Wizard/School of Invention (UA)/UAThreeSubclasses'
MISSILE = 'Wizard/Magic Missile Mage/ValdaPlayerPack2'
PSIONICS = 'Wizard/Psionics (UA)/UAFighterRogueWizard'
COVEN = 'Warlock/Coven Patron/ObojimaTalesYatamon'


class GrantAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = Audit().scan()

    def rows(self, identity, classification):
        return [r for r in self.report['rows'] if (r['identity'], r['classification']) == (identity, classification)]

    def original(self, ref):
        data = (ROOT / ref['path']).read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(), ref['sha256'])
        obj = pointer(json.loads(data), ref['pointer'])
        stable = json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()
        self.assertEqual(hashlib.sha256(stable).hexdigest(), ref['objectSha256'])
        return obj

    def test_invention_random_faces_are_not_levels(self):
        rows = self.rows(INVENTION, 'random_table_as_grant')
        self.assertEqual(len(rows), 45)
        self.assertEqual(Counter(r['featureRef']['pointer'] for r in rows), {'/subclassFeature/15': 45})
        self.assertEqual({r['axis'] for r in rows}, {'d10'})
        self.assertEqual({r['printedGate'] for r in rows}, {None})
        fireball, = [r for r in rows if r['producer']['spell'] == 'Fireball']
        self.assertEqual(fireball['axisValue'], '4')
        self.assertEqual(fireball['featureLevel'], 2)
        self.assertEqual(fireball['producer'], dict(gate=4, kind='always', spell='Fireball', resolvedPrint='XPHB', rank=3))
        self.assertEqual(self.original(fireball['sourceRef']), '{@spell fireball}')
        feature = self.original(fireball['featureRef'])
        self.assertEqual(feature['name'], 'Reckless Casting')
        self.assertIn('roll', str(feature['entries'][:4]).lower())
        self.assertEqual(fireball['adventureDay']['levels'], [4, 20])
        self.assertFalse(fireball['adventureDay']['paymentVerified'])

    def test_missile_book_entry_slotless_and_prepared_are_distinct(self):
        row, = self.rows(MISSILE, 'book_known_as_always')
        self.assertEqual(row['sourceRef']['pointer'], '/subclass/5/additionalSpells/0/known/3/0')
        self.assertEqual(self.original(row['sourceRef']), 'Magic Missile|XPHB')
        book, = row['printedClauses']['bookEntry']
        cast, = row['printedClauses']['slotlessCast']
        self.assertEqual(book['featureRef']['pointer'], '/subclassFeature/36')
        self.assertIn('to your spellbook for free', self.original(book['clauseRef']))
        recovery = self.original(cast['clauseRef'])
        self.assertIn('Intelligence modifier', recovery)
        self.assertIn('one expended use', recovery)
        self.assertIn('all expended uses', recovery)
        self.assertNotIn('preparedText', row['printedClauses'])
        self.assertEqual(row['adventureDay']['kind'], 'fixed_excluded_from_ordinary_preparations')

    def test_choice_and_legacy_feature_level(self):
        rows = self.rows(PSIONICS, 'choice_flattened')
        self.assertEqual([(r['encodedGate'], r['producer']['gate'], r['producer']['spell']) for r in rows],
                         [('2', 3, 'Friends'), ('10', 10, 'Dominate Person')])
        refs = [r['printedClauses']['chooseText'][0]['featureRef'] for r in rows]
        self.assertEqual([r['pointer'] for r in refs], ['/subclassFeature/15', '/subclassFeature/21'])
        self.assertIn('once without expending a spell slot', ' '.join(self.original(refs[1])['entries']))
        self.assertEqual(rows[1]['sourceRef']['pointer'], '/subclass/0/additionalSpells/0/known/10/daily/1e/0/choose/from/0')

    def test_false_negatives_and_canonical_controls(self):
        coven = self.rows(COVEN, 'prepared_table_row_not_emitted')
        self.assertEqual([(r['uid'], r['printedGate']) for r in coven],
                         [('Shared Vision|ObojimaTallGrass', 3), ('Pacify Monster|ObojimaTallGrass', 7)])
        omitted = self.rows(COVEN, 'explicit_spell_not_emitted')
        self.assertEqual([self.original(r['sourceRef']) for r in omitted],
                         ['shared vision|ObojimaTallGrass', 'pacify monster|ObojimaTallGrass'])
        self.assertTrue(all(r['producer'] is None for r in [*coven, *omitted]))
        for row in coven:
            self.assertIn('always have the listed spells prepared', self.original(row['preparedClauseRef']))
        life = self.rows('Cleric/Life Domain/XPHB', 'explicit_prepared')
        revivify, = [r for r in life if r['producer']['spell'] == 'Revivify']
        self.assertEqual(revivify['encodedGate'], '5')
        self.assertEqual(revivify['requestedPrint'], 'xphb')
        self.assertEqual(revivify['adventureDay']['levels'], [5, 20])
        self.assertFalse(revivify['versionMismatch'])
        self.assertFalse(self.rows('Cleric/Life Domain/XPHB', 'random_table_as_grant'))
        fallback = self.rows('Cleric/Nornbound/NorthlandsWorldbook', 'level_table_fallback_prepared')
        self.assertEqual(len(fallback), 10)
        self.assertTrue(all(row['printedGate'] == row['producer']['gate'] for row in fallback))
        self.assertTrue(self.rows('Warlock/The Fathomless/TCE', 'explicit_list_only'))

    def test_unbound_snapshot_rows_do_not_become_findings(self):
        scanned = set(self.report['scannedIdentities'])
        gaps = set(self.report['gaps'])
        self.assertEqual(len(scanned | gaps), self.report['admittedCount'])
        self.assertEqual(self.report['admittedCount'], 559)
        self.assertTrue(self.report['coverageComplete'])
        self.assertEqual(gaps,set())
        r=self.report['revisionEvidence']
        self.assertEqual(Counter(x['basis'] for x in r.values()),{
            'page-or-capitalization':17,'registry-included-unlinked-siblings':1})
        self.assertEqual([self.original(x)['name'] for x in r['base:Psion/XUA2025PsionUpdate']['inactive']],
                         ['Attack Mode','Defense Mode'])
        self.assertTrue(all(row['registered']!=row['live'] for row in r.values()))
        self.assertTrue(all(set(row.get('edits',{}))<={'page','capitalization'} for row in r.values()))
        self.assertTrue(set(r['identity'] for r in self.report['rows']) <= scanned)
        self.assertFalse(self.report['eligibilityChanged'])
        self.assertFalse(self.report['scoresComputed'])

    def test_wrong_branch_and_legacy_level_are_not_omissions(self):
        for name in ('Paladin/Oath of the Ebon Blade/WoW','Ranger/Demon Hunter/WoW',
                     'Druid/Circle of Shadows/BookOfEbonTides','Druid/Circle of Wildfire/TCE'):
            self.assertFalse(self.rows(name,'prepared_table_row_not_emitted'))
        from strength.adventure.grant_terms import revision
        result=revision(self.report)
        self.assertFalse(result['rankingEligible'] or result['paymentAuthority'])
        self.assertEqual(len(result['changes']),65)
        self.assertEqual(len(result['featureGrants']),13)

    def test_cli_writes_only_new_outside_json(self):
        with self.assertRaises(SystemExit):
            main(['--out', str(ROOT / 'grant-audit.json')])
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'grant-audit.json'
            command = [sys.executable, '-B', '-m', 'strength.adventure.grant_audit', '--out', str(out)]
            subprocess.run(command, cwd=ROOT, check=True, capture_output=True, timeout=55)
            result = json.loads(out.read_bytes())
            self.assertEqual(result, self.report)
            repeat = subprocess.run(command, cwd=ROOT, capture_output=True, timeout=10)
            self.assertNotEqual(repeat.returncode, 0)
            self.assertEqual(json.loads(out.read_bytes()), result)


if __name__ == '__main__':
    unittest.main()
