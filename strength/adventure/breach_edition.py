"""Build an independent, unranked 3D scene on the four selected level-14 Actors."""
from pathlib import Path
import json
import shutil
import tempfile

from . import party_edition, breach_rules, turn_rules
from .live_pilot import ROOT, HERE, encode, sha, tree, write, refresh_runtime_manifests

PICKS = tuple(f'{c}:14:0:0:0:0' for c in ('Wizard', 'Fighter', 'Bard', 'Rogue'))
FILES = ('breach.mjs', 'breach_geometry.mjs', 'breach_policy.mjs', 'objectives.mjs', 'card_contracts.mjs', 'breach_contract.mjs')
# Same four initial profiles and payments. Magical Secrets no longer adds
# foreign cantrips to the Bard's list of potential spells.
PARENT = 'adcb0fce0d2a50f905120dfc716fd87379ccaf50befc2176dbfd6aced589ca1a'


def build(work):
    work = Path(work).resolve()
    party_edition.require(not work.is_relative_to(ROOT), 'use an external build directory')
    evidence = breach_rules.evidence()
    base = party_edition.build(work, PICKS)
    party_edition.require(base.name == PARENT, 'review changed source-selected party')
    before = tree(base)
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        dest = Path(tmp) / 'breach'
        shutil.copytree(base, dest)
        (dest / 'manifest.json').unlink()
        adv = dest / 'adventure'
        packet = json.loads((dest / 'packet.json').read_bytes())
        refs = {r['sourceId']: r for r in packet['sources']}
        for row in evidence['rules'].values():
            ref = row['ref']
            party_edition.require(refs.setdefault(ref['sourceId'], ref) == ref, 'source alias conflict')
        packet['sources'] = list(refs.values())
        (dest / 'packet.json').write_bytes(encode(packet))
        turns = turn_rules.install_battle(dest, adv, packet['nativePath'])
        write(adv / 'session.mjs', turn_rules.session((adv / 'session_core.mjs').read_bytes(), standalone=True))
        for name in FILES:
            shutil.copyfile(HERE / name, adv / name)
        write(adv / 'breach-binding.json', encode(dict(**evidence, edition='3D-silver-tapir-v2',
            criteria='3D-open-in-window-v2', parent=base.name, picks=PICKS, turns=turns,
            producers={p: sha((HERE / p).read_bytes()) for p in ('breach_edition.py', 'breach_rules.py', 'breach_sources.json')},
            rankingEligible=False)))
        refresh_runtime_manifests(dest)
        manifest = encode(tree(dest))
        out = work / sha(manifest)
        write(dest / 'manifest.json', manifest)
        if out.exists():
            party_edition.require(tree(out) == tree(dest), 'damaged addressed edition')
        else:
            dest.rename(out)
    party_edition.require(tree(base) == before, 'parent changed')
    return out


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True)
    print(build(parser.parse_args().work))
