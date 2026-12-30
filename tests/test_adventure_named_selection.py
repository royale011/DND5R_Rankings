import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from strength.adventure import named_selection as named
from strength.adventure.roster_review import Snapshot, current_authorities
from strength.damage.store import digest

TURRET = 'build:勇气吟游诗人 ／ 魔契师：咒唤微元素炮台'
PLATFORM = 'build:战士 ／ 奇械师：魔法装备武器平台'


class NamedSelectionTests(unittest.TestCase):
    def test_cli_covers_published_careers_and_keeps_witnesses_separate(self):
        with TemporaryDirectory(dir='/tmp') as td:
            out = Path(td) / 'selection.json'
            command = [sys.executable, '-B', '-m', 'strength.adventure.named_selection', '--out', str(out)]
            subprocess.run(command, check=True, cwd=named.ROOT, capture_output=True)
            first = out.read_bytes()
            self.assertNotEqual(subprocess.run(command, cwd=named.ROOT, capture_output=True).returncode, 0)
            self.assertEqual(out.read_bytes(), first)
        report = json.loads(first)
        self.assertEqual(report['summary'], dict(identities=9, trajectories=10, level_cards=200))
        self.assertFalse(report['ranking_eligible'])
        witness = current_authorities(Snapshot())[3]
        self.assertEqual({i['identity'] for i in report['identities']}, set(witness))
        for i in report['identities']:
            variants = witness[i['identity']]
            self.assertEqual({t['variant'] for t in i['trajectories']}, set(variants))
            for t in i['trajectories']:
                self.assertEqual([l['level'] for l in t['levels']], list(range(1, 21)))
                self.assertEqual(t['levels'][0]['card_sha256'], variants[t['variant']]['card_proof'])
                self.assertEqual(sum(t['final_class_levels'].values()), 20)
                self.assertTrue(all(l['progression_line'] > 0 for l in t['levels']))

    def test_turret_variant_delays_paid_spell_and_keeps_shared_slots_distinct(self):
        result = named.selection(TURRET, 12)
        rows = {row['variant']: row for row in result['variants']}
        default = rows['default']
        fighter = rows['Fighter2_turret']
        self.assertEqual(default['typed_build']['levels'], {'Warlock': 2, 'Bard': 10})
        self.assertEqual(fighter['typed_build']['levels'], {'Fighter': 1, 'Warlock': 2, 'Bard': 9})
        spell = 'Conjure Minor Elementals'
        self.assertIn(spell, default['typed_build']['spells']['prepared']['Bard'])
        self.assertNotIn(spell, fighter['opening_runtime']['profile']['known'])
        self.assertEqual(default['opening_runtime']['profile']['spell_owners'][spell], 'Bard')
        self.assertEqual(default['opening_runtime']['named_counters']['namedPact'], 2)
        cost = default['typed_build']['action_economy']['CME']
        self.assertEqual((cost['actual_slot_needed'], cost['max_target_distance_ft']), (4, 15))
        self.assertTrue(cost['uses_concentration'])
        self.assertFalse(cost['warlock_slots_payable'])
        self.assertEqual(default['spell_prints'][spell]['rules']['time'], [{'number': 1, 'unit': 'action'}])
        self.assertEqual(result['authorization'], dict(status='unimplemented', native_party_admitted=False))

    def test_artificer_platform_locks_paid_gear_and_does_not_pick_storage_spell(self):
        row, = named.selection(PLATFORM, 20)['variants']
        card = row['typed_build']
        self.assertEqual(row['card_sha256'], digest(card))
        self.assertEqual(card['levels'], {'Artificer': 18, 'Fighter': 2})
        self.assertIn('Repeating Shot (hand crossbow)', card['locked_equipment'])
        self.assertIn('Amulet of Health', card['locked_equipment'])
        self.assertEqual((card['occupied_attunements'], card['attunement_capacity']), (4, 6))
        self.assertEqual(card['action_economy']['repeating_shot']['attunements'], 1)
        self.assertEqual(card['resource_pools']['action_surge']['cannot_take'], 'Magic')
        storage = card['resource_pools']['spell_storing_item']
        self.assertTrue(storage['one_preselected_base_spell'])
        self.assertEqual(storage['count'], 1)
        self.assertFalse(storage['fast_hands_only_on_actual_magic_item'])
        opening = row['opening_runtime']
        self.assertEqual(opening['named_counters']['storage'], 10)
        self.assertEqual(opening['named_counters']['surge'], 1)
        self.assertEqual(opening['named_counters']['namedHitDice'], [8] * 18 + [10] * 2)
        self.assertIn('Haste', opening['profile']['ordinary_prepared'])
        self.assertTrue(row['spell_prints']['Haste']['rules']['duration'][0]['concentration'])

    def test_rejects_bad_coordinates_and_output_paths(self):
        for key, lv in [('Wizard', 12), (TURRET, 0), (TURRET, 21), (TURRET, True)]:
            with self.subTest(key=key, lv=lv), self.assertRaises(ValueError):
                named.selection(key, lv)
        with self.assertRaises(KeyError):
            named.selection('build:战士 1 ／ 法师 X：护甲法师', 12)
        with self.assertRaises(KeyError):
            named.selection('build:unpublished', 12)
        with self.assertRaises(ValueError):
            named._outside(named.ROOT / 'new-output.json')
        with TemporaryDirectory(dir='/tmp') as td:
            link = Path(td) / 'linked'
            link.symlink_to(named.ROOT)
            with self.assertRaises(ValueError):
                named._outside(link / 'new-output.json')

    def test_pins_reject_tampered_registry_manuscript_and_print(self):
        class BadDocument(Snapshot):
            def __init__(self, predicate):
                super().__init__()
                self.predicate = predicate

            def document(self, path):
                sha, doc = super().document(path)
                return ('0' * 64 if self.predicate(path) else sha), doc

        with self.assertRaisesRegex(ValueError, 'public fingerprint'):
            named._authority(BadDocument(lambda p: p == named.ROSTER))
        with self.assertRaisesRegex(ValueError, 'manuscript fingerprint'):
            named._authority(BadDocument(lambda p: p.startswith(named.MANUSCRIPTS) and p.endswith('.md')))
        snap = Snapshot()
        file_hash = snap.file_hash
        with patch.object(snap, 'file_hash', side_effect=lambda p: '0' * 64 if p.name == 'class-bard.json' else file_hash(p)):
            with self.assertRaisesRegex(ValueError, 'print corpus fingerprint'):
                named._prints(snap)


if __name__ == '__main__':
    unittest.main()
