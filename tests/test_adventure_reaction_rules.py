"""Run the reviewed generated combat functions on public source profiles/actions."""
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

from strength.adventure import battle_edition, inputs, reaction_rules
from strength.adventure.battle_edition import combat_steps
from strength.adventure.live_pilot import ROOT, encode, materialize, refresh_runtime_manifests, sha, tree, write
from strength.function.cold_context import Cold

EXPORTS = b'\nexport {hostileTurn, reaction};\n'


def printed(file, section, index, name, source, pin):
    path = '5etools-src/data/' + file
    data = (ROOT / path).read_bytes()
    row = json.loads(data)[section][index]
    if (row['name'], row['source'], sha(encode(row))) != (name, source, pin):
        raise ValueError(f'unreviewed probe source row: {name}|{source}')
    return row, dict(path=path, pointer=f'/{section}/{index}', name=name, source=source,
                     rowSha256=pin, sha256=sha(data))


def fixture():
    profiles = {}
    world = None
    for cls, level in [('Rogue', 4), ('Rogue', 5), ('Monk', 5), ('Barbarian', 5)]:
        d = inputs.produce(cls, level, window=0, stock=0, paid=False)
        assert world is None or world == d['world']
        world = d['world']
        raw = d['profiles'][0]['alternatives'][0]
        profiles[f'{cls}{level}'] = raw

    avarice, av_ref = printed('bestiary/bestiary-idrotf.json', 'monster', 5, 'Avarice', 'IDRotF',
                              'bc1ffcd5f34ce0c83dc977d77fa917dda151dd99a8b587a1dffd19bb4f6cbf34')
    guard, guard_ref = printed('bestiary/bestiary-mm.json', 'monster', 211, 'Guard', 'MM',
                               'cfdba3087eb46f902670ce855226554faaefd3bd3658c9a744ad413c5c5637a7')
    mage, mage_ref = printed('bestiary/bestiary-mm.json', 'monster', 259, 'Mage', 'MM',
                              'fcce8ac0fcc2adc6ab03dd41022b067a338ad69f88f4e4e6b2f9d8a5714837c3')
    fireball, fireball_ref = printed('spells/spells-phb.json', 'spell', 139, 'Fireball', 'PHB',
                                    '229112bf1fda25e401dec2c226ede9668f9db038f60db64f32498276aa5522d2')
    catapult, catapult_ref = printed('spells/spells-xge.json', 'spell', 5, 'Catapult', 'XGE',
                                    'a102cc9f1cba5a84ebedaf1f718ede72047c309dd8ad34f5060b47bd1b65b355')
    # Project only Avarice's printed Fire Bolt into the native monster table.
    # This is not a synthetic replacement for enemy(), hostileTurn() or Actor.hit().
    [attack] = [a for a in avarice['action'] if a['name'] == 'Fire Bolt (Cantrip)']
    [line] = attack['entries']
    hit, n, sides, kind = re.search(r'\{@atk rs\} \{@hit (\d+)\}.*\{@damage (\d+)d(\d+)\}\) (\w+) damage', line).groups()
    assert avarice['name'] not in world['monsters']
    world['monsters'][avarice['name']] = dict(
        name=avarice['name'], source=avarice['source'], type=avarice['type']['type'],
        hp=avarice['hp']['average'], ac=avarice['ac'][0], attack=attack['name'],
        hit=int(hit), dice=[[int(n), int(sides), 0]], swings=1, printedType=kind)

    # Guard and Mage remain the generated roster rows. Verify their source lanes.
    spear = guard['action'][0]['entries'][0]
    m = world['monsters']['Guard']
    assert (m['source'], m['attack'], m['swings']) == ('MM', 'Spear', 1)
    n, sides, flat = m['dice'][0]
    assert f"{{@hit {m['hit']}}}" in spear and f'{{@damage {n}d{sides} + {flat}}}) piercing damage' in spear
    assert world['monsters']['Mage']['source'] == mage['source']
    assert 'spell save {@dc 14}' in mage['spellcasting'][0]['headerEntries'][0]
    assert '{@spell fireball}' in mage['spellcasting'][0]['spells']['3']['spells']
    assert 'Dexterity saving throw' in fireball['entries'][0] and '{@damage 8d6}' in fireball['entries'][0]
    assert 'Dexterity saving throw' in catapult['entries'][0] and '{@damage 3d8} bludgeoning' in catapult['entries'][0]
    return dict(world=world, profiles=profiles, fixtureSources=[av_ref, guard_ref, mage_ref, fireball_ref, catapult_ref])


class NativeReactionRules(unittest.TestCase):
    def test_generated_original_and_derived(self):
        with tempfile.TemporaryDirectory() as work:
            work = Path(work)
            original = work/'original'
            with Cold(work/'cold') as cold:
                materialize(cold, original)
            frozen = tree(original)
            [combat] = original.rglob('combat.mjs')
            rel = combat.relative_to(original)
            source = combat.read_bytes()
            patched, evidence = reaction_rules.transform(source)
            self.assertEqual(evidence['originalCombatSha256'], frozen[rel.as_posix()])
            self.assertEqual(evidence['derivedCombatSha256'], sha(patched))
            self.assertNotEqual(patched, source)
            self.assertEqual(evidence['feature']['uid'], 'Uncanny Dodge|Rogue|XPHB|5')
            self.assertIs(evidence['visibility']['requiredValue'], True)
            self.assertIn('Execution gap', evidence['visibility']['whenUnknown'])
            for name, rule in evidence['rules'].items():
                ref = rule['sourceRef']
                data = (ROOT/ref['path']).read_bytes()
                section, index = ref['pointer'][1:].split('/')
                row = json.loads(data)[section][int(index)]
                self.assertEqual((row['name'], row['source']), (name, 'XPHB'))
                self.assertEqual((sha(data), sha(encode(row))), (ref['sha256'], rule['rowSha256']))
            for name, old, new in (
                ('natHit', b'face+bonus>=ac;', b'face+bonus>ac;'),
                ('partySave', b'parity.saveEdge(a,attribute,ctx)', b'parity.saveEdge(a,attribute,{})'),
                ('reaction', b"a.react&&physical&&p.cls==='Rogue'", b"a.react&&attack&&p.cls==='Rogue'"),
                ('hostileTurn', b'face===20,true,m.printedType', b'face===20,false,m.printedType'),
            ):
                self.assertEqual(source.count(old), 1)
                with self.subTest(body=name), self.assertRaisesRegex(ValueError, f'combat.{name} body'):
                    reaction_rules.transform(source.replace(old, new))
            with self.assertRaisesRegex(ValueError, 'combat.reaction references'):
                reaction_rules.transform(source + b'\nconst extra = () => reaction();\n')
            self.assertEqual(combat_steps(patched), reaction_rules.transform(combat_steps(source))[0])

            edition = battle_edition.build(work/'addressed', ['Rogue:5:0:0:0:0'])
            installed = json.loads((edition/'packet.json').read_bytes())
            manifest = json.loads((edition/'manifest.json').read_bytes())
            ref = installed['reactionRules']
            proof = json.loads((edition/ref).read_bytes())
            self.assertEqual(manifest[ref], sha((edition/ref).read_bytes()))
            self.assertEqual(proof['combatPath'], installed['combatPath'])
            self.assertEqual(proof['installedCombatSha256'], manifest[proof['combatPath']])
            self.assertEqual((edition/proof['combatPath']).read_bytes(), combat_steps(patched))
            self.assertEqual(proof['originalCombatSha256'], evidence['originalCombatSha256'])
            self.assertEqual(proof['derivedCombatSha256'], evidence['derivedCombatSha256'])

            packet = work/'source-input.json'
            write(packet, encode(fixture()))
            paths = []
            for name, module in [('original-probe', source), ('derived-probe', patched)]:
                root = work/name
                shutil.copytree(original, root)
                path = root/rel
                # Expose the actual bodies only on disposable sibling copies. Day
                # and Actor still resolve the very same modules used by combat.
                path.write_bytes(module + EXPORTS)
                refresh_runtime_manifests(root)
                [manifest] = root.rglob('function-engine.json')
                self.assertEqual(json.loads(manifest.read_bytes())[path.relative_to(manifest.parent).as_posix()],
                                 sha(module + EXPORTS))
                self.assertEqual({k: v for k, v in tree(root).items()
                                  if k != rel.as_posix() and not k.endswith('/function-engine.json')},
                                 {k: v for k, v in frozen.items()
                                  if k != rel.as_posix() and not k.endswith('/function-engine.json')})
                paths.append(str(path))
            subprocess.run(['node', 'tests/adventure_reaction_rules.mjs', str(packet), *paths], cwd=ROOT, check=True)
            subprocess.run(['node', 'tests/adventure_reaction_clock.mjs', str(edition)], cwd=ROOT, check=True)
            self.assertEqual(tree(original), frozen)
