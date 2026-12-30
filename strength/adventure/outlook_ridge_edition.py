"""Build an isolated 4E level-18 continuation of the Outlook edition."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile

from . import outlook_edition, outlook_ridge_rules
from .live_pilot import HERE, ROOT, encode, refresh_runtime_manifests, sha, tree, write
from .party_edition import require


FILES = ('outlook_ridge.mjs', 'outlook_ridge_policy.mjs')


def build(work):
    work = Path(work).resolve()
    require(not work.is_relative_to(ROOT), 'external work directory required')
    evidence = outlook_ridge_rules.evidence()
    parent = outlook_edition.build(work)
    before = tree(parent)
    with tempfile.TemporaryDirectory(dir=work) as scratch:
        dest = Path(scratch) / 'ridge'
        shutil.copytree(parent, dest)
        (dest / 'manifest.json').unlink()
        adv = dest / 'adventure'
        for name in FILES:
            shutil.copyfile(HERE / name, adv / name)
        packet = json.loads((dest / 'packet.json').read_bytes())
        refs = {r['sourceId']: r for r in packet['sources']}
        for row in evidence['rules'].values():
            ref = row['ref']
            require(refs.get(ref['sourceId'], ref) == ref, 'changed source alias')
            refs[ref['sourceId']] = ref
        packet['sources'] = list(refs.values())
        (dest / 'packet.json').write_bytes(encode(packet))
        write(adv / 'outlook-ridge-rules.json', encode(evidence))
        write(adv / 'outlook-ridge-origin.json', encode(dict(parent=parent.name, producers={
            name: sha((HERE / name).read_bytes()) for name in (
                'outlook_ridge_edition.py', 'outlook_ridge_rules.py', 'outlook_ridge_sources.json')})))
        refresh_runtime_manifests(dest)
        manifest = encode(tree(dest))
        out = work / sha(manifest)
        write(dest / 'manifest.json', manifest)
        if out.exists():
            require(tree(out) == tree(dest), 'damaged ridge edition')
        else:
            dest.rename(out)
    require(tree(parent) == before, 'changed Outlook edition')
    return out


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    print(build(parser.parse_args().work))
