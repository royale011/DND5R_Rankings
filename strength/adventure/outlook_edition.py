"""Materialize the bounded post-theft branch beside, never over, its parent."""
import json
from pathlib import Path
import shutil
import tempfile
from . import party_edition, outlook_rules
from .live_pilot import HERE, ROOT, write, encode, sha, tree, refresh_runtime_manifests

PICKS = tuple(f'{name}:18:0:0:0:0' for name in ('Wizard','Bard','Sorcerer','Rogue'))
FILES = ('outlook.mjs','outlook_geometry.mjs','outlook_policy.mjs','objectives.mjs','card_contracts.mjs')


def build(work):
    work = Path(work).resolve()
    party_edition.require(not work.is_relative_to(ROOT), 'external work directory required')
    rules = outlook_rules.evidence()
    base = party_edition.build(work, PICKS)
    before = tree(base)
    with tempfile.TemporaryDirectory(dir=work) as scratch:
        dest = Path(scratch)/'outlook'
        shutil.copytree(base, dest)
        (dest/'manifest.json').unlink()
        adv = dest/'adventure'
        packet = json.loads((dest/'packet.json').read_bytes())
        refs = {r['sourceId']:r for r in packet['sources']}
        for row in rules['rules'].values():
            r = row['ref']
            party_edition.require(r['sourceId'] not in refs or refs[r['sourceId']]==r,'changed source alias')
            refs[r['sourceId']] = r
        packet['sources'] = list(refs.values())
        (dest/'packet.json').write_bytes(encode(packet))
        for name in FILES:
            shutil.copyfile(HERE/name, adv/name)
        write(adv/'outlook-rules.json', encode(rules))
        write(adv/'outlook-origin.json', encode(dict(parent=base.name, picks=PICKS,
            producers={name:sha((HERE/name).read_bytes()) for name in ('outlook_edition.py','outlook_rules.py','outlook_sources.json')})))
        refresh_runtime_manifests(dest)
        manifest = encode(tree(dest))
        out = work/sha(manifest)
        write(dest/'manifest.json', manifest)
        if out.exists():
            party_edition.require(tree(out)==tree(dest),'damaged outlook edition')
        else:
            dest.rename(out)
    party_edition.require(tree(base)==before,'changed parent edition')
    return out


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work',type=Path,required=True)
    print(build(p.parse_args().work))
