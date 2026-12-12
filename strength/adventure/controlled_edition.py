"""Build and run the isolated controlled-task edition (no score publication)."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

from . import controlled_rules, party_edition
from .live_pilot import HERE, ROOT, encode, sha, tree, write, refresh_runtime_manifests
from .module_loot_review import at

EDITION = 'adventure-controlled-v1'
CLASSES = ('Wizard', 'Cleric', 'Warlock', 'Rogue')
LEVELS = (1, 7, 11, 17)
PROMPTS = 'strength/function/model/controlled-tasks.json'
PROJECT = {
    PROMPTS: '3c5c80d577f3402a578521d6b12f409d9a0fe95e1a7b4de6206917f0dc5a04b9',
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
    pins.update({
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


def build(work, levels=LEVELS):
    work = Path(work).resolve()
    levels = tuple(levels)
    if work.is_relative_to(ROOT) or not levels or len(set(levels)) != len(levels) or any(not 1 <= x <= 17 for x in levels):
        raise ValueError('external workspace and distinct supported levels (1–17) required')
    evidence = inputs()
    picks = [f'{c}:{lv}:0:0:0:0' for lv in levels for c in CLASSES]
    # An ordinary standing preparation, one declared cantrip choice per exact
    # selection. Not rebuilt per branch; no prep window given by a task key.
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
        # Inspect/pin the generated historical trigger program, not an unrelated
        # similarly named checkout. It is evidence only, never used for outcomes.
        from parity_controls import ward_engine
        generated = ward_engine(Path(tmp))/'ward_rolls.mjs'
        verified('generated ward_rolls.mjs', generated.read_bytes(), WARD)
        actor = dest/packet['nativePath']
        healing = actor.with_name('healing.mjs')
        payment = adv/'native_payments.mjs'
        changes = controlled_rules.transform(actor.read_bytes(), payment.read_bytes(), healing.read_bytes())
        derived = {}
        for path, changed in zip((actor, payment), changes, strict=True):
            rel = path.relative_to(dest).as_posix()
            path.write_bytes(changed)
            derived[rel] = dict(before=original[rel], after=sha(changed))
        write(actor.with_name('life_runtime.mjs'), (HERE/'life_runtime.mjs').read_bytes())
        write(adv/'controlled-trigger.mjs', controlled_rules.HOOK)
        for f in ('controlled.mjs', 'controlled_policy.mjs'):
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
    a = p.parse_args()
    out = build(a.work, a.levels)
    if not a.run:
        print(out)
    else:
        subprocess.run(['node', '--v8-pool-size=1', str(out/'adventure/controlled.mjs'),
                        json.dumps(dict(levels=a.levels, tasks=a.task, mode=a.mode, subject=a.actor, seed=a.seed,
                                        variant=a.variant))], check=True)


if __name__ == '__main__':
    main()
