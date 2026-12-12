"""Regression on the generated current Day and public source Fighter profiles."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from strength.adventure import inputs, skill_check_rules
from strength.adventure.live_pilot import ROOT, encode, materialize, refresh_runtime_manifests, sha, tree, write
from strength.function.cold_context import Cold


class NativeSkillCheckRules(unittest.TestCase):
    def test_current_and_derived_day_with_source_fighters(self):
        with tempfile.TemporaryDirectory() as work:
            work = Path(work)
            original, derived = work/'original', work/'derived'
            with Cold(work/'cold') as cold:
                materialize(cold, original)
            frozen = tree(original)
            [actions] = original.rglob('actions.mjs')
            rel = actions.relative_to(original)
            source = actions.read_bytes()
            transformed, evidence = skill_check_rules.transform(source)
            self.assertEqual(evidence['originalActionsSha256'], frozen[rel.as_posix()])
            self.assertEqual(evidence['derivedActionsSha256'], sha(transformed))
            self.assertNotEqual(source, transformed)
            for name, old, new in (
                ('check', b'total=honed(a,dc,total,d)', b'total=dc'),
                ('skillValue', b'if(a.wind)chance+=.16', b'if(a.wind)chance+=.06'),
            ):
                self.assertEqual(source.count(old), 1)
                with self.subTest(seam=name), self.assertRaisesRegex(ValueError, f'Day.{name} body'):
                    skill_check_rules.transform(source.replace(old, new))
            # No edits to the baseline or its addressed engine. The new files
            # belong only to the sibling, with its own inner manifest.
            shutil.copytree(original, derived)
            (derived/rel).write_bytes(transformed)
            write(derived/'skill-check-rules.json', encode(evidence))
            refresh_runtime_manifests(derived)
            for name in frozen:
                if name != rel.as_posix() and not name.endswith('/function-engine.json'):
                    self.assertEqual(sha((derived/name).read_bytes()), frozen[name], name)
            for root in (original, derived):
                manifest = next(root.rglob('function-engine.json'))
                self.assertEqual(json.loads(manifest.read_bytes())[actions.relative_to(
                    next(original.rglob('function-engine.json')).parent).as_posix()], sha((root/rel).read_bytes()))
            for name, level in [('Second Wind', 1), ('Tactical Mind', 2)]:
                feature = evidence['features'][name]
                ref = feature['sourceRef']
                document = (ROOT/ref['path']).read_bytes()
                row = json.loads(document)['classFeature'][int(ref['pointer'].rsplit('/', 1)[1])]
                self.assertEqual(sha(document), ref['sha256'])
                self.assertEqual(sha(encode(row['entries'])), feature['entriesSha256'])
                self.assertEqual((row['name'], row['source'], row['className'], row['classSource'], row['level']),
                                 (name, 'XPHB', 'Fighter', 'XPHB', level))

            first = inputs.produce('Fighter', 1)
            second = inputs.produce('Fighter', 2)
            paid = inputs.produce('Fighter', 11, paid=True)
            self.assertEqual(first['world'], second['world'])
            self.assertEqual(first['world'], paid['world'])
            picks = {p['level']: p['profiles'][0]['alternatives'][0] for p in (first, second, paid)}
            packet = work/'source-input.json'
            write(packet, encode(dict(world=first['world'], profiles=picks)))
            subprocess.run(['node', 'tests/adventure_skill_check_rules.mjs', str(packet),
                            str(original/rel), str(derived/rel)], cwd=ROOT, check=True)
            self.assertEqual(tree(original), frozen)
