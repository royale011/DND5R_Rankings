"""Opt-in addressed life edition; same selections and builder keywords as PartyBattle.

python -m strength.adventure.life_edition --work /tmp/life
"""
import argparse
import json
from pathlib import Path
import shutil
import tempfile

from . import life_rules, party_battle_edition as parent
from .live_pilot import HERE, encode, refresh_runtime_manifests, sha, tree, write
from .native_edition import once

EDITION = life_rules.EDITION


def build(work, picks, **options):
    work = Path(work).resolve()
    base = parent.build(work, picks, **options)
    frozen = tree(base)
    if frozen['manifest.json'] != base.name or json.loads((base/'manifest.json').read_bytes()) != {
            k: h for k, h in frozen.items() if k != 'manifest.json'}:
        raise ValueError('damaged PartyBattle parent')
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        dest = Path(tmp)/'edition'
        shutil.copytree(base, dest)
        (dest/'manifest.json').unlink()
        packet = json.loads((dest/'packet.json').read_bytes())
        if packet['edition'] != parent.EDITION:
            raise ValueError('PartyBattle edition required')
        rules = life_rules.evidence()
        changed = life_rules.install(dest, packet)
        helper = Path(packet['nativePath']).with_name('life_runtime.mjs')
        write(dest/helper, (HERE/helper.name).read_bytes())
        # Repin installed-module references, not the hashes of the historical
        # source inputs. The parent evidence itself stays at its old address.
        for key, refs in [('combatPath', [packet['reactionRules'], packet['damageSelection'], packet['combatHorizon']]),
                          ('nativePath', ['adventure/own-turn-binding.mjs'])]:
            hashes = changed[packet[key]]
            for ref in refs:
                p = dest/ref
                p.write_bytes(once(p.read_bytes(), hashes['before'].encode(), hashes['after'].encode()))
        packet['ownTurns']['actor']['sha256'] = changed[packet['nativePath']]['after']
        packet.update(edition=EDITION, partyBattleEdition=base.name, rankEligible=False,
                      lifeRules='adventure/life-binding.json')
        (dest/'packet.json').write_bytes(encode(packet))
        write(dest/packet['lifeRules'], encode(dict(**rules, edition=EDITION, parent=base.name,
              changedModules=changed, helper=helper.as_posix(), helperSha256=sha((dest/helper).read_bytes()),
              producers={p.name:sha(p.read_bytes()) for p in [Path(__file__), HERE/'life_rules.py', HERE/'life_rules.json']})))
        refresh_runtime_manifests(dest)
        manifest = encode(tree(dest))
        out = work/sha(manifest)
        write(dest/'manifest.json', manifest)
        if tree(base) != frozen:
            raise RuntimeError('changed PartyBattle parent')
        if out.exists():
            if tree(out) != tree(dest):
                raise ValueError('damaged addressed life edition')
        else:
            dest.rename(out)
    return out


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True)
    parser.add_argument('--pick', action='append')
    args = parser.parse_args()
    print(build(args.work, args.pick or [f'{c}:19:0:0:0:0' for c in parent.BASE]))
