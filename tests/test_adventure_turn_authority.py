"""Generate both addressed lanes from Cold; run live JS against their original IO."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from strength.adventure import obstacle_edition, party_battle_edition, turn_rules
from strength.adventure.live_pilot import HERE, ROOT, encode, materialize, sha, tree
from strength.function.cold_context import Cold


class TurnAuthority(unittest.TestCase):
    def test_source_own_turns(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            obstacle = obstacle_edition.build(work)
            picks = [f'{cls}:5:0:0:0:0' for cls in party_battle_edition.BASE]
            battle = party_battle_edition.build(work, picks)
            standalone = json.loads((obstacle / 'obstacle.json').read_bytes())
            installed = json.loads((battle / 'packet.json').read_bytes())
            original = work / 'raw'
            with Cold(work / 'raw-cold') as cold:
                materialize(cold, original)
            raw = tree(original)
            frozen = {}
            for child, parent_name, refs in ((obstacle, standalone['native'], standalone['ownTurns']),
                                             (battle, installed['partyEdition'], installed['ownTurns'])):
                parent = work / parent_name
                packet = json.loads((parent / 'packet.json').read_bytes())
                self.assertEqual(packet['legacyTree'], sha(encode(raw)))
                self.assertEqual(packet['originalNative'], raw[packet['nativePath']])
                for name, h in raw.items():
                    if name != packet['nativePath'] and not name.endswith('function-engine.json'):
                        self.assertEqual(sha((parent / name).read_bytes()), h, name)
                for d in (parent, child):
                    manifest = (d / 'manifest.json').read_bytes()
                    self.assertEqual(d.name, sha(manifest))
                    frozen[d] = dict(json.loads(manifest), **{'manifest.json': d.name})
                    self.assertEqual(tree(d), frozen[d])
                source = parent if child == obstacle else child
                for member in ('actor', 'healing'):
                    ref = refs[member]
                    self.assertEqual(sha((source / ref['path']).read_bytes()), ref['sha256'])
                actor_path = refs['actor']['path']
                self.assertIn(turn_rules.ROUND, (original / actor_path).read_bytes().splitlines())
                self.assertEqual(refs['actor']['methodSha256'], sha(turn_rules.ROUND))
                self.assertEqual(refs['healing']['sha256'], raw[refs['healing']['path']])
                for key, ref in refs['rules'].items():
                    data = (ROOT / ref['path']).read_bytes()
                    self.assertEqual(sha(data), ref['sha256'])
                    row = json.loads(data)
                    for part in ref['pointer'][1:].split('/'):
                        row = row[int(part)] if isinstance(row, list) else row[part]
                    self.assertEqual(sha(encode(row)), turn_rules.RULES[key][1])
                    self.assertEqual(ref['rowSha256'], turn_rules.RULES[key][1])
            incap = installed['incapacitationRule']
            ref = incap['sourceRef']
            data = (ROOT/ref['path']).read_bytes()
            self.assertEqual(sha(data), ref['sha256'])
            row = json.loads(data)
            for step in ref['pointer'][1:].split('/'):
                row = row[int(step)] if isinstance(row,list) else row[step]
            self.assertEqual(sha(encode(row)), incap['rowSha256'])
            self.assertEqual(standalone['ownTurns']['parent'], standalone['native'])
            session = standalone['derivedSession']
            self.assertEqual(session['originalSha256'], sha((HERE / 'session.mjs').read_bytes()))
            self.assertEqual(session['sha256'], sha((obstacle / session['path']).read_bytes()))
            self.assertNotEqual(session['originalSha256'], session['sha256'])
            js = ['node', 'tests/adventure_turn_authority.mjs', str(obstacle), str(battle)]
            subprocess.run(js, cwd=ROOT, check=True, timeout=60)
            for d, expected in frozen.items():
                self.assertEqual(tree(d), expected)
            # The binding must refuse a changed actor dependency, not just a
            # changed member of the immediate obstacle sibling.
            healing = work / standalone['native'] / standalone['ownTurns']['healing']['path']
            with healing.open('ab') as f:
                f.write(b'\n')
            subprocess.run([*js, '--tampered'], cwd=ROOT, check=True, timeout=60)


if __name__ == '__main__':
    unittest.main()
