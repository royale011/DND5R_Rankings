"""Materialize a separate, source-selected Actor IO edition. Run in a fresh process.

Example (the last four indices are window, stock, family, alternative):
python -m strength.adventure.native_edition --work /tmp/io --pick Cleric:17:0:0:0:0 --pick Cleric:10:0:0:0:0
"""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import shutil
import tempfile

from .live_pilot import ROOT, HERE, OLD, NEW, materialize, encode, sha, tree, write, refresh_runtime_manifests

EDITION = 'adventure-native-payments-v1'


def once(b, old, new):
    if b.count(old) != 1:
        raise ValueError('unreviewed native seam: ' + repr(old))
    return b.replace(old, new)


def isolate(b):
    b = once(b, OLD, NEW)
    # Keep native short-rest recovery, but never run the legacy Wizard loadout policy.
    b = once(b, b'this.window=2;this.prepared=planned(this.p,this.day,2,this.w);', b'this.window=2; /* preparation belongs to the completed-rest consumer */')
    if b.count(b'new Actor(p,w,day,3,policy)') != 1:
        raise ValueError('unreviewed native long rest')
    i, j = b.index(b'  can(n,min=0,options={})'), b.index(b'  pay(n,payment)')
    body = b[i:j]
    # Opt-in family selection, not a second implementation of slot/feature
    # balances. Keep permittedSpell, all common vetoes and the native tests
    # surrounding each return. Unknown earlier returns still win (IO reports
    # a gap). Unfiltered callers retain native precedence.
    for family, suffix in [('cantrip', '0'), ('mastery', 'def.level'), ('free', 'rank'), ('sccStaff', '1'),
                           ('arcanum', 'rank'), ('storage', '2'), ('web', '2'), ('cape', '4'), ('helm', '7'),
                           ('crystal', '5'), ('slot', 'i+1'), ('intervention', 'def.level'),
                           ('wishArcanum', 'def.level'), ('wish', 'def.level'), ('grand', 'def.level')]:
        ret = f"return ['{family}',{suffix}];".encode()
        body = once(body, ret, f"if(!options.adventureFamily||options.adventureFamily==='{family}')".encode() + ret)
    # A verified book and the ability to read it are independently checked by
    # IO. p.ritual alone is NOT that evidence. No book permission for slots.
    body = once(body, b'(p.ritual.has(n)||!missingCompanion', b'(options.adventureReadBook===true||p.ritual.has(n)||!missingCompanion')
    return b[:i] + body + b[j:]


def source_rows(path, section, keep):
    data = (ROOT / path).read_bytes()
    h = sha(data)
    for i, r in enumerate(json.loads(data)[section]):
        if r.get('source') != 'XPHB' or not keep(r):
            continue
        pointer = f'/{section}/{i}'
        ref = dict(path=path, pointer=pointer, sha256=h, sourceId=f'XPHB:{path}#{pointer}', visibility='public', name=r['name'])
        yield dict(ref=ref, **{k: r[k] for k in ('className', 'classSource', 'level', 'time', 'components', 'meta') if k in r})


def index():
    spells = list(source_rows('5etools-src/data/spells/spells-xphb.json', 'spell', lambda r: True))
    features = []
    for cls, names in [('Wizard', ['Spellcasting', 'Memorize Spell', 'Ritual Adept']),
                       ('Cleric', ['Spellcasting', 'Divine Intervention', 'Greater Divine Intervention']),
                       ('Warlock', ['Pact Magic', 'Mystic Arcanum'])]:
        features.extend(source_rows(f'5etools-src/data/class/class-{cls.lower()}.json', 'classFeature',
                                    lambda r: r.get('className') == cls and r.get('classSource') == 'XPHB' and r['name'] in names))
    return dict(spells=spells, features=features)


def build(work, picks, *, variant, paid):
    from strength.adventure.inputs import produce
    work = Path(work).resolve()
    if work == ROOT or work.is_relative_to(ROOT):
        raise ValueError('work must be outside the source tree')
    if not picks or len(set(picks)) != len(picks):
        raise ValueError('need distinct explicit selections')
    os.environ['DND5R_SOURCE_ONLY_ROSTER'] = '1'
    from strength.function.cold_context import Cold
    work.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        original, dest = Path(tmp)/'original', Path(tmp)/'edition'
        with Cold(Path(tmp)/'cold') as cold:
            materialize(cold, original)
        legacy = tree(original)
        shutil.copytree(original, dest)
        [kernel] = [p for p in dest.rglob('*.mjs') if OLD in p.read_bytes()]
        kernel.write_bytes(isolate(kernel.read_bytes()))
        adv = dest/'adventure'
        adv.mkdir()
        for filename in ('live_actor.mjs', 'capabilities.mjs', 'preparation.mjs', 'casting.mjs', 'rest.mjs',
                         'native_payments.mjs', 'native_source.mjs'):
            shutil.copyfile(HERE/filename, adv/filename)
        write(adv/'native.mjs', ('export {Actor,prepareProfiles,Dice} from ' + json.dumps(os.path.relpath(kernel, adv).replace(os.sep, '/')) + ';\n').encode())
        selections = {}
        for pick in picks:
            name, *indices = pick.split(':')
            level, window, stock, family, alt = map(int, indices)
            if min(family, alt) < 0:
                raise ValueError('negative source index')
            inp = produce(name, level, window=window, stock=stock, variant=variant, paid=paid)
            row = inp['profiles'][family]
            raw = row['alternatives'][alt]
            pointer = f'/profiles/{family}/alternatives/{alt}'
            source = sha(encode(inp))
            selections[pick] = dict(identity=name, level=level, window=window, stock=stock, family=family, alternative=alt,
                                    variant=variant, paid=paid, cohort=inp['cohort'], familyWeight=row['weight'],
                                    sourceId=f'{inp["input_edition"]}:{source}#{pointer}', inputSha256=source,
                                    producerSha256=inp['producer_sha256'], pointer=pointer, profile=raw, world=inp['world'])
        path = kernel.relative_to(dest).as_posix()
        write(dest/'packet.json', encode(dict(edition=EDITION, selections=selections, index=index(), nativePath=path,
                                            producerSha256=sha(Path(__file__).read_bytes()), originalNative=legacy[path],
                                            legacyTree=sha(encode(legacy)))))
        refresh_runtime_manifests(dest)
        manifest = encode(tree(dest))
        address = sha(manifest)
        write(dest/'manifest.json', manifest)
        if tree(original) != legacy:
            raise RuntimeError('modified legacy edition')
        out = work/address
        if out.exists():
            if tree(out) != tree(dest):
                raise ValueError('damaged edition or address collision')
        else:
            dest.rename(out)
        return out


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--pick', required=True, action='append', metavar='IDENTITY:LEVEL:WINDOW:STOCK:FAMILY:ALTERNATIVE')
    parser.add_argument('--variant', default='same', choices=['same', 'related', 'selective'])
    parser.add_argument('--paid', action='store_true')
    args = parser.parse_args()
    print(build(args.work, args.pick, variant=args.variant, paid=args.paid))
