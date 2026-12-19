"""Actual level-17 source acquisition, native IO and post-payment PWK effects."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from strength.adventure import damage_selection, damage_power_word, party_battle_edition
from strength.adventure.live_pilot import ROOT, sha, tree

# A complete legal initial Wizard journal, committed before any briefing. No
# profile field, preparation, spell slot, Arcanum or Intervention is forged.
NAMES = [
    ['Mage Armor', 'Magic Missile', 'Shield', 'Detect Magic', 'Alarm', 'Sleep'],
    ['Feather Fall', 'Burning Hands'], ['Web', 'Misty Step'], ['Shatter', 'Invisibility'],
    ['Counterspell', 'Dispel Magic'], ['Fireball', 'Hypnotic Pattern'],
    ['Dimension Door', 'Arcane Eye'], ['Polymorph', 'Greater Invisibility'],
    ['Wall of Force', 'Teleportation Circle'], ['Synaptic Static', 'Cone of Cold'],
    ['Disintegrate', 'Chain Lightning'], ['Globe of Invulnerability', 'True Seeing'],
    ['Teleport', 'Forcecage'], ['Etherealness', 'Reverse Gravity'], ['Maze', 'Mind Blank'],
    ['Sunburst', 'Antimagic Field'], ['Power Word Kill', 'Meteor Swarm'],
]
PREPARED = [
    'Counterspell', 'Dimension Door', 'Disintegrate', 'Dispel Magic', 'Etherealness',
    'Feather Fall', 'Fireball', 'Hypnotic Pattern', 'Invisibility', 'Mage Armor', 'Magic Missile',
    'Maze', 'Mind Blank', 'Misty Step', 'Shield', 'Teleport', 'Teleportation Circle',
    'Wall of Force', 'Web', 'Power Word Kill', 'Meteor Swarm', 'Chain Lightning',
]
PICKS = [f'{c}:17:0:0:0:0' for c in ('Wizard', 'Cleric', 'Warlock', 'Rogue')]
GROWTH = {PICKS[0]: dict(growth=[[n+'|XPHB' for n in row] for row in NAMES], prepared=PREPARED)}


class PowerWordKill(unittest.TestCase):
    def test_source_party_and_post_payment_native_resolution(self):
        with tempfile.TemporaryDirectory() as work:
            out = party_battle_edition.build(work, PICKS, growth_choices=GROWTH)
            packet = json.loads((out/'packet.json').read_bytes())
            proof = json.loads((out/packet['damageSelection']).read_bytes())
            self.assertEqual(proof['producerSha256'], sha(Path(damage_selection.__file__).read_bytes()))
            for key in ('installedCombat', 'installedSession'):
                row = proof[key]
                self.assertEqual(row['sha256'], sha((out/row['path']).read_bytes()))
            self.assertEqual(proof['functions']['offense']['originalLfSha256'], damage_selection.SPANS['offense'][2])
            self.assertNotEqual(proof['session']['originalLfSha256'], proof['session']['derivedLfSha256'])
            catalog = json.loads((out/'adventure/damage-spells.json').read_bytes())
            self.assertEqual(catalog['powerWordKill'], damage_power_word.rules(packet))
            self.assertEqual(catalog['powerWordKill']['producerSha256'], sha(Path(damage_power_word.__file__).read_bytes()))
            horizon = json.loads((out/packet['combatHorizon']).read_bytes())
            for row in horizon['installedFiles'].values():
                self.assertEqual(row['sha256'], sha((out/row['path']).read_bytes()))
            before = tree(out)
            subprocess.run(['node', 'tests/adventure_power_word_kill.mjs', str(out)], cwd=ROOT, check=True, timeout=90)
            self.assertEqual(tree(out), before)
            manifest = (out/'manifest.json').read_bytes()
            self.assertEqual(out.name, sha(manifest))
            self.assertEqual(tree(out), {**json.loads(manifest), 'manifest.json':out.name})
