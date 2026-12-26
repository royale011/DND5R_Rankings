"""Cold source party, full overlay provenance and real horizon-independent payment."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from strength.adventure import combat_horizon, party_battle_edition
from strength.adventure.live_pilot import ROOT, sha, tree

PICKS = [f'{c}:13:0:0:0:0' for c in party_battle_edition.BASE]


class SourceCombatHorizon(unittest.TestCase):
    def test_cold_overlay_and_actual_current_turn_payments(self):
        with tempfile.TemporaryDirectory() as work:
            out = party_battle_edition.build(work, PICKS)
            packet = json.loads((out/'packet.json').read_bytes())
            parent = out.parent/packet['partyEdition']
            frozen = tree(parent)
            proof = json.loads((out/packet['combatHorizon']).read_bytes())
            self.assertEqual(packet['combatHorizon'], combat_horizon.EVIDENCE)
            self.assertEqual(proof['edition'], combat_horizon.EDITION)
            self.assertEqual(proof['producerSha256'], sha(Path(combat_horizon.__file__).read_bytes()))
            self.assertEqual(proof['policy']['sha256'], sha(proof['policy']['text'].encode('utf-8')))
            self.assertEqual(proof['policy']['sha256'], sha((ROOT/proof['policy']['path']).read_bytes()))
            self.assertIn('not complete P1', ' '.join(proof['remaining']))

            trial = (parent/packet['nativePath']).parent
            originals = {name: (trial/name if name == 'combat.mjs' else trial.parent.parent/'published-coverage'/name).read_bytes()
                         for name in combat_horizon.MODULES}
            changed, rebuilt = combat_horizon.transform(originals)
            self.assertEqual(proof['modules'], rebuilt['modules'])
            for name, original in originals.items():
                row = proof['modules'][name]
                self.assertEqual(row['originalSha256'], sha(original))
                self.assertEqual(row['reviewedLfSha256'], combat_horizon.MODULES[name])
                self.assertEqual(row['derivedSha256'], sha(changed[name]))
                installed = proof['installedFiles'][name]
                self.assertEqual(installed['sha256'], sha((out/installed['path']).read_bytes()))
                self.assertNotIn(b'parityRounds', changed[name])
                for function, (start, end, expected) in combat_horizon.BODIES[name].items():
                    self.assertEqual(row['functions'][function]['originalLfSha256'], expected)
                    self.assertEqual(row['functions'][function]['derivedLfSha256'],
                                     sha(combat_horizon._span(changed[name], start, end)))
                # All non-reviewed functions and module-level mechanics survive
                # exactly (after the same LF normalization used by the builder).
                old, new = original.replace(b'\r\n', b'\n'), changed[name]
                for function, (start, end, _) in combat_horizon.BODIES[name].items():
                    marker = ('reviewed-policy-span:' + function + '\n').encode()
                    old = old.replace(combat_horizon._span(old, start, end), marker)
                    new = new.replace(combat_horizon._span(new, start, end), marker)
                self.assertEqual(old, new, name)

            combat = changed['combat.mjs']
            self.assertIn(b'for(let r=1;r<=o.rounds;r++){', combat, 'actual observation stopping loop retained')
            self.assertNotIn(b'r===o.rounds', combat)
            self.assertNotIn(b'o.rounds>=3', combat)
            self.assertIn(b'urgent:o.urgent', combat)
            self.assertIn(b'defender.save[statIndex[stat]]', combat, 'hidden-statistics problem is explicitly not solved')
            self.assertIn(b'Math.min(enemy.hp,', combat)
            # No duration/recovery mechanics were replaced with undefined.
            self.assertIn(b'st.deepUntil=ownerTurns(a)+100', changed['parity_pugilist.mjs'])
            self.assertIn(b'st.faithUntil=ownerTurns(a)+10', changed['parity_pugilist.mjs'])
            self.assertIn(b'st[k].until<=now(day)', changed['parity_other_actions.mjs'])
            self.assertIn(b'!a.pay(\'Shapechange\',charge)', changed['parity_shapes.mjs'])
            for module in out.rglob('*.mjs'):
                self.assertNotIn(b'parityRounds', module.read_bytes(),
                                 'unreviewed horizon cache consumer: ' + module.relative_to(out).as_posix())

            for name in originals:
                broken = dict(originals)
                broken[name] += b'\n// unreviewed consumer\n'
                with self.subTest(module=name), self.assertRaisesRegex(ValueError, 'unreviewed horizon module'):
                    combat_horizon.transform(broken)
            with self.assertRaisesRegex(ValueError, 'module set required'):
                combat_horizon.transform({'combat.mjs': originals['combat.mjs']})
            with self.assertRaisesRegex(ValueError, 'unreviewed horizon module'):
                combat_horizon.transform(changed)

            for directory in (out, parent):
                manifest = (directory/'manifest.json').read_bytes()
                self.assertEqual(sha(manifest), directory.name)
                self.assertEqual(tree(directory), {**json.loads(manifest), 'manifest.json': directory.name})
                [inner] = directory.rglob('function-engine.json')
                for rel, digest in json.loads(inner.read_bytes()).items():
                    self.assertEqual(sha((inner.parent/rel).read_bytes()), digest)
            subprocess.run(['node', 'tests/adventure_combat_horizon.mjs', str(out)], cwd=ROOT, check=True, timeout=60)
            self.assertEqual(tree(parent), frozen, 'frozen parent is never patched')


if __name__ == '__main__':
    unittest.main()
