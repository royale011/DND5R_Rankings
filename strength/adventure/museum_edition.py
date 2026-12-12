"""Build card 1C beside its addressed public native-party dependency.

python -m strength.adventure.museum_edition --work /tmp/museum
node <printed-directory>/museum.mjs --route swap --condition gala --seed 1
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import tempfile

from . import party_edition
from .live_pilot import ROOT, encode as canonical

HERE = Path(__file__).resolve().parent
PICK = 'Rogue:3:0:0:0:0'
BOOK = '5etools-src/data/adventure/adventure-kftgv.json'
FALL = '5etools-src/data/trapshazards.json'
CARD = 'docs/work-notes/tier-adventure-days/cards.md'
SCENE = 'docs/work-notes/tier-adventure-days/trial/scenes.mjs'


def digest(b):
    return hashlib.sha256(b).hexdigest()


def encode(x):
    return (json.dumps(x, sort_keys=True, separators=(',', ':')) + '\n').encode()


def sources():
    def section(path, start, stop, reviewed):
        text = (ROOT / path).read_bytes().replace(b'\r\n', b'\n')
        if text.count(start) != 1 or text.count(stop) != 1:
            raise ValueError('changed section boundaries: ' + path)
        row = text[text.index(start):text.index(stop)]
        if digest(row) != reviewed:
            raise ValueError('unreviewed section: ' + path)
        return dict(path=path, start=start.decode(), stop=stop.decode(), sha256=reviewed, text=row.decode())

    # Pin the whole reviewed public chapter. Also address the exact interaction
    # records within it: V9 glass is not a case around the V13 egg. Keep the
    # referee's source text and pointers out of personal observations/menus.
    prefix = '/adventureData/0/data/1'
    chapter = json.loads((ROOT / BOOK).read_bytes())['adventureData'][0]['data'][1]
    fall = json.loads((ROOT / FALL).read_bytes())['hazard'][22]
    refs = {}
    for path, pointer, row, expected in [
        (BOOK, prefix, chapter, 'd9024211cd9571204b12c6de230712b10e7a00d61f02eb9799865f1c5c9a0df1'),
        (FALL, '/hazard/22', fall, 'e6b1728f7cf8f4a24d5c3893d521383d8378562fa99b52ab62f9c960e8154bb1'),
    ]:
        if digest(canonical(row)) != expected:
            raise ValueError('unreviewed ' + path + '#' + pointer)
        refs[path] = dict(path=path, pointer=pointer, rowSha256=expected, sha256=digest((ROOT/path).read_bytes()))
    refs[FALL]['row'] = fall
    life_path = '5etools-src/data/book/book-xphb.json'
    life_book = json.loads((ROOT/life_path).read_bytes())
    life = {}
    for index, expected in [(4, '8a7a1eee41afe86104850aa5ca2da366b3b6ce86ff0135eadca6f954bda46896'),
                            (5, 'd3957ea1a1b1d84171911431d735e2284d91e4aba4c7222e18c03c652aeb74a6')]:
        pointer = '/bookData/0/data/1/entries/17/entries/9/entries/'+str(index)
        row = life_book['bookData'][0]['data'][1]['entries'][17]['entries'][9]['entries'][index]
        if digest(canonical(row)) != expected:
            raise ValueError('unreviewed death saves or stable recovery')
        life[row['id']] = dict(pointer=pointer, rowSha256=expected, row=row)
    refs[life_path] = dict(path=life_path, sha256=digest((ROOT/life_path).read_bytes()), interactions=life)
    wanted = {'018', '024', '027', '029', '033', '054', '057', '058', '066', '067', '068', '069', '074'}
    rules = {}

    def visit(row, pointer):
        if isinstance(row, dict):
            if row.get('id') in wanted:
                rules[row['id']] = dict(pointer=pointer, rowSha256=digest(canonical(row)), row=row)
            for key, child in row.items():
                visit(child, f'{pointer}/{key}')
        elif isinstance(row, list):
            for i, child in enumerate(row):
                visit(child, f'{pointer}/{i}')

    visit(chapter, prefix)
    if rules.keys() != wanted:
        raise ValueError('missing reviewed museum interaction')
    refs[BOOK]['interactions'] = rules
    refs[CARD] = section(CARD, b'### 1C', b'### 1D', '5af1af687ff7e2fc6b81c34d5d8908b315712118e9f1718a2d20538a639ac8fa')
    refs[SCENE] = section(SCENE, b'function museum(', b'function raid(', '97103d3aa7d3200afd6857afe02225b7baa6400411b319c389f94ec7b380f92a')
    refs[SCENE]['role'] = ('Documentary source for the historical alarm Stealth DC only. This is the checked-in '
                           'scene body, not the generated runtime. Neither its party checks nor its scores run here.')
    return refs


def build(work, picks=None):
    work = Path(work).resolve()
    picks = list(picks if picks is not None else [PICK] * 4)
    if len(picks) != 4 or not all(p.split(':')[0]=='Rogue' and 1<=int(p.split(':')[1])<=4 for p in picks):
        raise ValueError('1C regression edition requires four explicit Tier-1 Rogue selections')
    refs = sources()
    native = party_edition.build(work, list(dict.fromkeys(picks)))
    if digest((native / 'manifest.json').read_bytes()) != native.name:
        raise ValueError('invalid native dependency address')
    packet = json.loads((native/'packet.json').read_bytes())
    actor_code = (native/packet['nativePath']).read_bytes().replace(b'\r\n', b'\n')
    start = actor_code.index(b'  deathSave(d){')
    stop = actor_code.index(b'  can(', start)
    death_method = digest(actor_code[start:stop])
    if death_method != 'a82503b5ebdcb08c46f07b25e0efa4f861fa207310538c2e591192235a1fa19a':
        raise ValueError('unreviewed native death-save method')
    card = dict(card='1C', purpose='regression-scope', publishable=False, sources=refs,
                chaseGeometry=('Project corner layout: a guard in the departure zone sees the first exit. '
                               'Doors, turns and exhibit walls block sight into the following zone. If the target '
                               'has already left that zone when the guard arrives, no second heading is known. '
                               'Not a continuous open-corridor chase or a city-wide manhunt.'),
                native=native.name, nativeLife=dict(path=packet['nativePath'], method='Actor.deathSave', sha256=death_method), producer=digest(Path(__file__).read_bytes()),
                members=[dict(id=f'rogue-{i}', pick=p) for i, p in enumerate(picks, 1)])
    files = {n: (HERE / n).read_bytes() for n in ('museum.mjs', 'museum_script.mjs', 'session.mjs', 'objectives.mjs', 'card_contracts.mjs')}
    files['card.json'] = encode(card)
    manifest = encode({n: digest(b) for n, b in files.items()})
    dest = work / digest(manifest)
    files['manifest.json'] = manifest
    if not dest.exists():
        with tempfile.TemporaryDirectory(dir=work) as tmp:
            stage = Path(tmp) / 'card'
            stage.mkdir()
            for n, b in files.items():
                (stage / n).write_bytes(b)
            stage.rename(dest)
    if set(dest.iterdir()) != {dest / n for n in files} or any((dest / n).read_bytes() != b for n, b in files.items()):
        raise ValueError('damaged museum edition')
    return dest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--pick', action='append', help='repeat four times; default: four Rogue:3:0:0:0:0')
    args = parser.parse_args()
    print(build(args.work, args.pick))
