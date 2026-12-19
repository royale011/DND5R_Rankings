"""Materialize the sanctuary rescue on the common native party clock."""
import argparse
import json
from pathlib import Path
import tempfile

from . import party_battle_edition, life_edition
from .live_pilot import ROOT, HERE, encode, sha

CARD = 'docs/work-notes/tier-adventure-days/cards.md'
BOOK = '5etools-src/data/adventure/adventure-hotdq.json'
DEFAULT = ['Rogue:1:0:0:0:0'] * 4


def build(work, picks=None):
    work = Path(work).resolve()
    picks = list(DEFAULT if picks is None else picks)
    if len(picks) != 4 or len({p.split(':')[1] for p in picks}) != 1 or not 1 <= int(picks[0].split(':')[1]) <= 4:
        raise ValueError('four actual same-level T1 selections required')
    native = life_edition.build(work, list(dict.fromkeys(picks)))
    packet = json.loads((native/'packet.json').read_bytes())
    scenes = (native/packet['dayPath']).with_name('scenes.mjs')
    old = party_battle_edition.reviewed(scenes, b'function raid(', b'function mountain(',
        '536533274b67104af30c142e5e7b7bf02634a39093990f1f00d9e2c3195fc999')
    card = party_battle_edition.reviewed(ROOT/CARD, b'### 1D', b'### 1E',
        'f558c264f98b869398a92eab797542d3049ab7fc452242022f20198fa8dbdd7f')
    pointer = '/adventureData/0/data/1/entries/8/entries/9'
    row = json.loads((ROOT/BOOK).read_bytes())
    for token in pointer.split('/')[1:]:
        row = row[int(token)] if isinstance(row, list) else row[token]
    if row['name'] != 'Sanctuary' or sha(encode(row)) != '0e7522f893d22caf62dfa0d7fbe4dfee12babbffb9cbe08f4ad2c5fda584ce61':
        raise ValueError('unreviewed sanctuary enemies, priest or rescue rules')
    files = {n:(HERE/n).read_bytes() for n in ('raid.mjs','raid_policy.mjs','objectives.mjs','card_contracts.mjs')}
    files['binding.json'] = encode(dict(native=native.name, picks=picks, producer=sha(Path(__file__).read_bytes()),
        sources={CARD:sha(card), BOOK+pointer:sha(encode(row)), scenes.relative_to(native).as_posix()+'#raid':sha(old)}))
    manifest = encode({n:sha(b) for n,b in files.items()})
    files['manifest.json'] = manifest
    out = work/sha(manifest)
    if not out.exists():
        with tempfile.TemporaryDirectory(dir=work) as tmp:
            stage = Path(tmp)/'task'; stage.mkdir()
            for n,b in files.items(): (stage/n).write_bytes(b)
            stage.rename(out)
    if set(out.iterdir()) != {out/n for n in files} or any((out/n).read_bytes()!=b for n,b in files.items()):
        raise ValueError('changed addressed sanctuary edition')
    return out


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--work',type=Path,required=True)
    cli.add_argument('--pick',action='append')
    args = cli.parse_args(); print(build(args.work,args.pick))
