"""Build the bounded Tockworth card beside the shared life edition.

python -m strength.adventure.machines_edition --work /tmp/machines
node <printed-directory>/machines.mjs
"""
import argparse
import json
from pathlib import Path
import tempfile

from . import life_edition, machines_charm_rules, party_battle_edition
from .live_pilot import ROOT, HERE, encode, sha
from .module_loot_review import at

DEFAULT = [f'{c}:5:0:0:0:0' for c in ('Rogue', 'Cleric', 'Wizard', 'Warlock')]
BOOK = '5etools-src/data/adventure/adventure-kftgv.json'
CARD = 'docs/work-notes/tier-adventure-days/cards.md'


def build(work, picks=None):
    work = Path(work).resolve()
    picks = list(DEFAULT if picks is None else picks)
    if len(picks) != 4:
        raise ValueError('four source selections required')
    native = life_edition.build(work, list(dict.fromkeys(picks)))
    packet = json.loads((native/'packet.json').read_bytes())
    scenes = (native/packet['dayPath']).with_name('scenes.mjs')
    machines = party_battle_edition.reviewed(scenes, b'function machines(', b'function lostCity(',
        'ed4daa13233559bd97a134f29d6c9b3b380726e010a9442b1cbd6d11cf770b1c')
    card = party_battle_edition.reviewed(ROOT/CARD, '### 2B'.encode(), '### 2C'.encode(),
        '6620e192b11fa10bb12459322b357452c41a1e1a32a2bc68d6c8c3a029b3fb3a')
    pointer = '/adventureData/0/data/5'
    chapter = at(json.loads((ROOT/BOOK).read_bytes()), pointer)
    if chapter['name'] != "Tockworth's Clockworks" or sha(encode(chapter)) != '5f3459e09f28d9dbe00c680ddcbe499d7f2ae4584efbc363f3fe5564a90cb968':
        raise ValueError('unreviewed workshop, adviser or switch rules')
    if sha((native/'manifest.json').read_bytes()) != native.name:
        raise ValueError('changed party dependency')
    crown = machines_charm_rules.evidence()
    files = {n: (HERE/n).read_bytes() for n in ('machines.mjs', 'machines_policy.mjs', 'machines_charm.mjs',
                                               'objectives.mjs', 'card_contracts.mjs')}
    files['crown.json'] = encode(crown)
    sources = {CARD: sha(card), BOOK+'#'+pointer: sha(encode(chapter)),
               scenes.relative_to(native).as_posix()+'#machines': sha(machines)}
    sources.update((s['ref'], s['sha256']) for s in crown['sources'].values())
    files['binding.json'] = encode(dict(native=native.name, picks=picks, producer=sha(Path(__file__).read_bytes()), sources=sources))
    manifest = encode({n: sha(b) for n,b in files.items()})
    files['manifest.json'] = manifest
    out = work/sha(manifest)
    if not out.exists():
        with tempfile.TemporaryDirectory(dir=work) as tmp:
            stage = Path(tmp)/'task'
            stage.mkdir()
            for n,b in files.items():
                (stage/n).write_bytes(b)
            stage.rename(out)
    if set(out.iterdir()) != {out/n for n in files} or any((out/n).read_bytes()!=b for n,b in files.items()):
        raise ValueError('damaged machines edition')
    return out


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--work', type=Path, required=True)
    cli.add_argument('--pick', action='append')
    args = cli.parse_args()
    print(build(args.work,args.pick))
