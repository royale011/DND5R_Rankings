"""Build the non-publishable 4C transport regression and its sibling dependency.

python -m strength.adventure.evacuation_edition --work /tmp/evac
node <printed-directory>/evacuation.mjs --forks outward-only --receiver open
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import tempfile

from . import party_edition, source_access
from .museum_edition import digest, encode

HERE = Path(__file__).resolve().parent


def default_pick():
    # Choose a represented alternative, not a synthesized spell loadout. Prefer
    # an occupied Plane Shift selection to needing a preparation window. Actual
    # access and every payment will still be checked by openParty/native IO.
    os.environ['DND5R_SOURCE_ONLY_ROSTER'] = '1'
    projection = source_access.build('Cleric', 20, window=0, stock=0, variant='same', paid=False)
    candidates = []
    for family, row in enumerate(projection['profiles']):
        for alt, a in enumerate(row['alternatives']):
            p = a['planner']
            if not p or not any(g['resource'] == 'Plane Shift' and a['grantBasis'][g['id']] == 'class-list' for g in p['grants']):
                continue
            known = 'Plane Shift' in p['profile']['known']
            candidates.append((not known, family, alt))
    if not candidates:
        raise ValueError('no represented Cleric20 Plane Shift list grant')
    _, family, alt = min(candidates)
    return f'Cleric:20:0:0:{family}:{alt}'


def build(work, pick=None):
    work = Path(work).resolve()
    pick = pick or default_pick()
    native = party_edition.build(work, [pick])
    if digest((native / 'manifest.json').read_bytes()) != native.name:
        raise ValueError('invalid party dependency')
    cls, level, *_ = pick.split(':')
    card = dict(card='4C', purpose='regression-scope', publishable=False,
                scope='distinct-person transport and reception only', demand=1000,
                member=dict(id='guide', pick=pick), native=native.name,
                interventionHistory=(dict(remainingLongRests=0, evidence='authored initial history: no outstanding intervention use')
                                     if cls == 'Cleric' and int(level) >= 10 else None),
                producer=digest(Path(__file__).read_bytes()))
    files = {n: (HERE / n).read_bytes() for n in ('evacuation.mjs', 'evacuation_policy.mjs', 'session.mjs', 'transport.mjs')}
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
        raise ValueError('damaged evacuation edition')
    return dest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--pick', help='one exact supported party_edition pick; default: source-selected Cleric20')
    args = parser.parse_args()
    print(build(args.work, args.pick))
