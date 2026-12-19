"""Build the bounded VEoR chapter 10 scene beside its immutable level-19 party."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile

from . import party_edition, reseal_rules
from .live_pilot import HERE, ROOT, encode, refresh_runtime_manifests, sha, tree, write

PICKS = tuple(f'{cls}:19:0:0:0:0' for cls in ('Fighter', 'Rogue', 'Cleric', 'Wizard'))
FILES = ('reseal.mjs', 'reseal_encounter.mjs', 'reseal_policy.mjs', 'objectives.mjs', 'card_contracts.mjs')


def build(work):
    work = Path(work).resolve()
    party_edition.require(not work.is_relative_to(ROOT), 'external work directory required')
    rules = reseal_rules.evidence()
    base = party_edition.build(work, PICKS)
    before = tree(base)
    with tempfile.TemporaryDirectory(dir=work) as scratch:
        dest = Path(scratch) / 'reseal'
        shutil.copytree(base, dest)
        (dest / 'manifest.json').unlink()
        adv = dest / 'adventure'
        packet_path = dest / 'packet.json'
        packet = json.loads(packet_path.read_bytes())
        refs = {row['sourceId']: row for row in packet['sources']}
        for rule in rules.values():
            ref = rule['ref']
            # A source already present in the parent can have extra producer metadata.
            previous = refs.setdefault(ref['sourceId'], ref)
            party_edition.require(party_edition.same(ref, previous), 'changed source alias')
        packet['sources'] = list(refs.values())
        packet_path.write_bytes(encode(packet))
        for name in FILES:
            shutil.copyfile(HERE / name, adv / name)
        write(adv / 'reseal-rules.json', encode(rules))
        write(adv / 'reseal-origin.json', encode(dict(parent=base.name, picks=PICKS, producers={
            name: sha((HERE / name).read_bytes()) for name in
            ('reseal_edition.py', 'reseal_rules.py', 'reseal_sources.json')})))
        refresh_runtime_manifests(dest)
        manifest = encode(tree(dest))
        out = work / sha(manifest)
        write(dest / 'manifest.json', manifest)
        if out.exists():
            party_edition.require(tree(out) == tree(dest), 'damaged reseal edition')
        else:
            dest.rename(out)
    party_edition.require(tree(base) == before, 'changed parent edition')
    return out


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    print(build(parser.parse_args().work))
