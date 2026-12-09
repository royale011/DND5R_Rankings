"""Build card 1C + its native party dependency outside the checkout.

python -m strength.adventure.museum_edition --work /tmp/museum
node <printed-directory>/museum.mjs --condition diverted --seed 924

Keep the two addressed directories together. The task edition commits to the
party edition's manifest hash; do not add files to the native edition.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import tempfile

from . import party_edition

HERE = Path(__file__).resolve().parent
PICK = 'Rogue:3:0:0:0:0'


def digest(b):
    return hashlib.sha256(b).hexdigest()


def encode(x):
    return (json.dumps(x, sort_keys=True, separators=(',', ':')) + '\n').encode()


def build(work, picks=None):
    work = Path(work).resolve()
    picks = list(picks if picks is not None else [PICK] * 4)
    if len(picks) != 4 or not all(p.split(':')[0]=='Rogue' and 1<=int(p.split(':')[1])<=4 for p in picks):
        raise ValueError('1C regression edition requires four explicit Tier-1 Rogue selections')
    # A selection is not an actor. Compile each selected source once.
    native = party_edition.build(work, list(dict.fromkeys(picks)))
    if digest((native / 'manifest.json').read_bytes()) != native.name:
        raise ValueError('invalid native dependency address')
    card = dict(card='1C', purpose='regression-scope', publishable=False,
                native=native.name, producer=digest(Path(__file__).read_bytes()),
                members=[dict(id=f'rogue-{i}', pick=p) for i, p in enumerate(picks, 1)])
    files = {n: (HERE / n).read_bytes() for n in ('museum.mjs', 'museum_script.mjs', 'session.mjs')}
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
