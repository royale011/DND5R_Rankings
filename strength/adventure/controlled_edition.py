"""Build and run the isolated controlled-task edition (no score publication)."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

from . import controlled_civil, controlled_rules, party_edition
from .live_pilot import HERE, ROOT, encode, sha, tree, write, refresh_runtime_manifests
from .module_loot_review import at
from .native_edition import once

EDITION = 'adventure-controlled-v2'
CLASSES = ('Wizard', 'Cleric', 'Warlock', 'Rogue')
LEVELS = (1, 7, 11, 17)
PROMPTS = 'strength/function/model/controlled-tasks.json'
PROJECT = {
    PROMPTS: '3c5c80d577f3402a578521d6b12f409d9a0fe95e1a7b4de6206917f0dc5a04b9',
    'docs/work-notes/base-class-trial/cards.py': '421083ac7037dcdd1dcb91a777c2de34bde322981226f25a640647c880ee846f',
    'docs/work-notes/base-class-trial/mechanics.py': 'd2e2b3ff01831e6a86fb68ce7c628d8ab2424c97ed80b0592303a9d271a0652a',
    'docs/work-notes/base-class-trial/combat.py': 'bc771a61f0b6f7747a63836222131881d56a75e864a466207d3c65ca8c900947',
    'docs/work-notes/base-class-trial/panels.py': '38494cefb39c7d2f9bab2f17b8bf694e002857450d84dfaea6435385ea7df56b',
    'docs/work-notes/published-coverage/official_paid_controls.py': 'a5f9d8e3fa0edd39c8e0a6b80269577e5c3d5ec3681e639404827da1fda37a4c',
    'docs/work-notes/overall-score-trial/ward_rolls.mjs': '80c01ed8c2ef68dcfc60202730f7bcc216f2ab78da82beefff808c35d20d3c2a',
}
WARD = 'acda8f6fa21737b7c33febb60e09da3f9f253113218364e5dca35313986924a0'


def verified(path, data, expected):
    if sha(data) != expected:
        raise ValueError(f'unreviewed controlled source: {path}')
    return data


def inputs():
    docs = {}
    for path, h in PROJECT.items():
        verified(path, (ROOT/path).read_bytes().replace(b'\r\n', b'\n'), h)
    prompts = json.loads((ROOT/PROMPTS).read_bytes())
    if len(prompts) != 11 or any(len(row) != 4 for row in prompts.values()):
        raise ValueError('unexpected controlled task dimensions')
    tasks = [dict(key=f'T{t}.control.{i}.{j}', tier=t, axis=i, branch=j, family=family, prompt=prompt,
                  source=f'{PROMPTS}#/{family}/{j}')
             for t in range(1, 5) for i, (family, prompts_) in enumerate(prompts.items())
             for j, prompt in enumerate(prompts_)]
    if len({x['key'] for x in tasks}) != 176:
        raise ValueError('unexpected controlled task keys')
    rules = {}
    pins = json.loads((HERE/'controlled_sources.json').read_bytes())
    pins.update(controlled_civil.PINS)
    pins.update({
        'Greater Restoration': ['spells/spells-xphb.json', '/spell/168', '8b8d7f05a04f92378b05515e07c7450a108046772ac124cb640fe7a498dfbb38'],
        'Lesser Restoration': ['spells/spells-xphb.json', '/spell/207', '51f4d8279f4cc3aae3b0680b1d6cbd5fed305ba43c0d8b154015044f078c9a47'],
        'Charmed': ['conditionsdiseases.json', '/condition/3', 'b42c3cdc430e391d10efbea52a50cc37818392102ebdd3df233419bff78858f7'],
        'Poisoned': ['conditionsdiseases.json', '/condition/21', 'f39b90c94b2bc133bec8ce415bcc24c20a8d66a5be916ca055aa506664615186'],
        'Initiative': ['book/book-xphb.json', '/bookData/0/data/1/entries/16/entries/2/entries/2', '588c2015e1bf5c5d8382020fbfe2b1c4c979931807f26e56e7c9175acc0b11e6'],
        'Invisibility': ['spells/spells-xphb.json', '/spell/200', 'cbc053545e4b8e50daaa74f66887601e5903594c39378a2a522e47f2d468bc43'],
        'Invisible': ['conditionsdiseases.json', '/condition/15', '606793214a58193493e801ee11386ca213b501099f2e2a8600d2d4a4553f290a'],
        'Dodge': ['actions.json', '/action/11', '8b0c3b292a50a688d348145d5b0c4a335161d13a987b27083ad462eaafef1cf6'],
        'Dropping to 0 Hit Points': ['book/book-xphb.json', '/bookData/0/data/1/entries/17/entries/9', 'cb728a1d79a4f986d12c2954d16ded420c421f558e6f3056a1b2257d0d210dcf'],
    })
    for name, (file, pointer, h) in pins.items():
        path = '5etools-src/data/'+file
        if path not in docs:
            data = (ROOT/path).read_bytes()
            docs[path] = json.loads(data), sha(data)
        doc, digest = docs[path]
        rule = at(doc, pointer)
        verified(f'{path}#{pointer}', encode(rule), h)
        rules[name] = dict(ref=f'{path}#{pointer}', sha256=h, documentSha256=digest, row=rule)
    return dict(project=PROJECT, rules=rules, tasks=tasks)


def party_loader(raw):
    # Authenticate the immutable packet/tree ONCE on importing this edition.
    # No caller-supplied edition, mutable Actor or prepared state is cached.
    verified('party loader', raw, '7eafdfbcc510104d2832a8ab0c1695e5f3081352bee2d0adca3a1a3d9312d152')
    raw = once(raw, b'export function openParty(', b'const E=loadEdition();\nexport const controlledAddress=E.address;\nexport function openParty(')
    return once(raw, b'const E=loadEdition(),{packet,index}=E;', b'const {packet,index}=E;')


def build(work, levels=LEVELS):
    work = Path(work).resolve()
    levels = tuple(levels)
    if work.is_relative_to(ROOT) or not levels or len(set(levels)) != len(levels) or any(not 1 <= x <= 17 for x in levels):
        raise ValueError('external workspace and distinct supported levels (1–17) required')
    evidence = inputs()
    picks = [f'{c}:{lv}:0:0:0:0' for lv in levels for c in CLASSES]
    # Standing cantrip choices, independent of questions and hidden states.
    cantrips = {p: (['Guidance|XPHB', 'Spare the Dying|XPHB', 'Sacred Flame|XPHB'] +
                    (['Light|XPHB'] if lv >= 4 else []) + (['Resistance|XPHB'] if lv >= 10 else []))
                for p in picks if p.startswith('Cleric:') for lv in [int(p.split(':')[1])]}
    base = party_edition.build(work, picks, cantrip_choices=cantrips)
    original = tree(base)
    if original.pop('manifest.json') != base.name or json.loads((base/'manifest.json').read_bytes()) != original:
        raise ValueError('unverified party ancestor')
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        dest = Path(tmp)/'controlled'
        shutil.copytree(base, dest)
        (dest/'manifest.json').unlink()
        adv = dest/'adventure'
        packet = json.loads((dest/'packet.json').read_bytes())
        from parity_controls import ward_engine
        generated = ward_engine(Path(tmp))/'ward_rolls.mjs'
        verified('generated ward_rolls.mjs', generated.read_bytes(), WARD)
        actor = dest/packet['nativePath']
        healing = actor.with_name('healing.mjs')
        payment = adv/'native_payments.mjs'
        inv, party = adv/'casting_inventory.mjs', adv/'party_source.mjs'
        changes = (*controlled_rules.transform(actor.read_bytes(), payment.read_bytes(), healing.read_bytes()),
                   controlled_civil.inventory(inv.read_bytes()), party_loader(party.read_bytes()))
        derived = {}
        for path, changed in zip((actor, payment, inv, party), changes, strict=True):
            rel = path.relative_to(dest).as_posix()
            path.write_bytes(changed)
            derived[rel] = dict(before=original[rel], after=sha(changed))
        write(actor.with_name('life_runtime.mjs'), (HERE/'life_runtime.mjs').read_bytes())
        write(adv/'controlled-trigger.mjs', controlled_rules.HOOK)
        runtime = controlled_civil.runtime((HERE/'controlled.mjs').read_bytes())
        runtime = once(runtime, b"import {loadEdition} from './native_source.mjs';", b"import {controlledAddress} from './party_source.mjs';")
        write(adv/'controlled.mjs', once(runtime, b'const edition=loadEdition().address;', b'const edition=controlledAddress;'))
        for f in ('controlled_civil.mjs', 'controlled_policy.mjs'):
            shutil.copyfile(HERE/f, adv/f)
        write(adv/'controlled-native.mjs', f"export {{healAmount, endTurn}} from '../{healing.relative_to(dest).as_posix()}';\n".encode())
        evidence.update(edition=EDITION, parent=base.name, levels=levels, picks=picks, derived=derived,
                        generatedWardSha256=WARD, originalColdTree=packet['legacyTree'],
                        producerSha256=sha(Path(__file__).read_bytes()), rankEligible=False)
        write(adv/'controlled.json', encode(evidence))
        refresh_runtime_manifests(dest)
        manifest = encode(tree(dest))
        out = work/sha(manifest)
        write(dest/'manifest.json', manifest)
        if tree(base) != {**original, 'manifest.json': base.name}:
            raise RuntimeError('changed party ancestor')
        if out.exists():
            if tree(out) != tree(dest):
                raise ValueError('damaged controlled edition')
        else:
            dest.rename(out)
        return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work', type=Path, required=True)
    p.add_argument('--levels', type=int, nargs='+', default=LEVELS)
    p.add_argument('--run', action='store_true', help='execute selected tasks; no score output')
    p.add_argument('--task', action='append', default=[])
    p.add_argument('--actor', choices=CLASSES, default='Wizard')
    p.add_argument('--mode', choices=('independent', 'joint'), default='independent')
    p.add_argument('--seed', type=int, default=1)
    p.add_argument('--variant', choices=('reference', 'structural'), default='reference')
    p.add_argument('--expedition-kit', action='store_true', help='conditional equipment experiment, not standard rewards')
    a = p.parse_args()
    out = build(a.work, a.levels)
    if not a.run:
        print(out)
    else:
        subprocess.run(['node', '--v8-pool-size=1', str(out/'adventure/controlled.mjs'),
                        json.dumps(dict(levels=a.levels, tasks=a.task, mode=a.mode, subject=a.actor, seed=a.seed,
                                        variant=a.variant, kit=a.expedition_kit))], check=True)


if __name__ == '__main__':
    main()
