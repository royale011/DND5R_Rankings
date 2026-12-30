"""Build a separate 4E level-17 edition on the unchanged Party runtime."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile

from . import avernus_rules, party_edition
from .live_pilot import HERE, ROOT, encode, refresh_runtime_manifests, sha, tree, write

PICKS = ('Bard:17:0:0:0:0', 'Rogue:17:0:0:0:0')
RUNTIME = ('avernus.mjs', 'avernus_policy.mjs', 'card_contracts.mjs', 'objectives.mjs')


def build(work):
    work = Path(work).resolve()
    party_edition.require(not work.is_relative_to(ROOT), 'external work directory required')
    evidence = avernus_rules.evidence()
    parent = party_edition.build(work, PICKS)
    before = tree(parent)
    with tempfile.TemporaryDirectory(dir=work) as scratch:
        dest = Path(scratch) / 'avernus'
        shutil.copytree(parent, dest)
        (dest / 'manifest.json').unlink()
        adv = dest / 'adventure'
        packet_path = dest / 'packet.json'
        packet = json.loads(packet_path.read_bytes())
        existing = {r['sourceId']: r for r in packet['sources']}
        for row in evidence['rules'].values():
            ref = row['ref']
            party_edition.require(existing.get(ref['sourceId'], ref) == ref, 'changed source alias')
            existing[ref['sourceId']] = ref
        packet['sources'] = list(existing.values())
        packet_path.write_bytes(encode(packet))
        for name in RUNTIME:
            shutil.copyfile(HERE / name, adv / name)
        write(adv / 'avernus-rules.json', encode(evidence))
        write(adv / 'avernus-origin.json', encode(dict(parent=parent.name, picks=PICKS,
            producers={name: sha((HERE / name).read_bytes()) for name in
                       ('avernus_edition.py', 'avernus_rules.py', 'avernus_sources.json')})))
        refresh_runtime_manifests(dest)
        manifest = encode(tree(dest))
        out = work / sha(manifest)
        write(dest / 'manifest.json', manifest)
        if out.exists():
            party_edition.require(tree(out) == tree(dest), 'damaged Avernus edition')
        else:
            dest.rename(out)
    party_edition.require(tree(parent) == before, 'changed Party parent')
    return out


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    print(build(parser.parse_args().work))
