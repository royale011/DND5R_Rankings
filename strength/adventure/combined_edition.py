"""Materialize the non-scoring joint obstacle/relocation route beside one battle edition.

Run `python -m strength.adventure.combined_edition --work /tmp/joint`.
The sibling installs the same source adapters on the party-battle Session;
its synthetic public integration scene is not an official adventure benchmark.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import tempfile

from . import obstacle_edition, party_battle_edition, relocation_edition
from .live_pilot import HERE, encode, sha, tree

LEVEL = 13
PICKS = tuple(f'{cls}:{LEVEL}:0:0:0:0' for cls in party_battle_edition.BASE)


def build(work):
    work = Path(work).resolve()
    prints = obstacle_edition.rules()
    rules = relocation_edition.sources()
    book = relocation_edition.BOOK_CHOICES[:LEVEL]
    # Full level-by-level book, selected once, before any scene. Deliberately
    # begin without Passwall prepared; level 13 has seventeen preparations.
    choices = dict(growth=[[n + '|XPHB' for n in row] for row in book],
                   prepared=[n for row in book for n in row][:16] + ['Teleport'])
    native = party_battle_edition.build(work, PICKS, growth_choices={PICKS[0]: choices})
    parent = (native/'manifest.json').read_bytes()
    if sha(parent) != native.name:
        raise ValueError('invalid joint route parent')
    files = {n: (HERE/n).read_bytes() for n in ('obstacles.mjs', 'obstacle_policy.mjs',
                                                'relocation.mjs', 'combined_route.mjs', 'combined_policy.mjs')}
    files['session.mjs'] = f'export {{AdventureSession}} from "../{native.name}/adventure/session.mjs";\n'.encode()
    files['obstacle.json'] = encode(dict(native=native.name, picks=PICKS, prints=prints))
    files['relocation.json'] = encode(dict(edition='source-relocation-v1', rankEligible=False, picks=PICKS,
                                          native=native.name, rules=rules))
    files['combined.json'] = encode(dict(edition='source-combined-route-v1', rankEligible=False, picks=PICKS,
                                        native=native.name, producerSha256=sha(Path(__file__).read_bytes())))
    hashes = {n: sha(b) for n, b in files.items()}
    files['manifest.json'] = encode(hashes)
    address = sha(files['manifest.json'])
    out = work/address
    if not out.exists():
        with tempfile.TemporaryDirectory(dir=work) as tmp:
            stage = Path(tmp)/'edition'
            stage.mkdir()
            for n, data in files.items():
                (stage/n).write_bytes(data)
            stage.rename(out)
    if tree(out) != dict(hashes, **{'manifest.json': address}):
        raise ValueError('damaged combined edition')
    if (native/'manifest.json').read_bytes() != parent:
        raise ValueError('changed joint route parent')
    return out


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    print(build(parser.parse_args().work))
