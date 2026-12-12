"""Build/run the opt-in, unranked initiative and saving throw field child."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from . import field_edition, fieldorder_rules
from .live_pilot import HERE, ROOT, encode, sha, tree

LEVELS = (3, 7, 11, 17)
CLASSES = {'keeper': 'Cleric', 'runner': 'Barbarian', 'reader': 'Rogue', 'watch': 'Bard', 'rival': 'Fighter'}
PICKS = {level: {role: f'{cls}:{level}:0:0:0:0' for role, cls in CLASSES.items()} for level in LEVELS}


def build(work):
    work = Path(work).resolve()
    if work.is_relative_to(ROOT):
        raise ValueError('external work directory required')
    evidence = fieldorder_rules.evidence()
    parent = field_edition.build(work, tuple(p for group in PICKS.values() for p in group.values()))
    field_edition.verify(parent)
    field = json.loads((parent/'adventure/field.json').read_bytes())
    if field['edition'] != 'solo-field-v2' or field['project'] != evidence['project']:
        raise ValueError('unexpected field parent/editorial inputs')
    additions = {name: (HERE/name).read_bytes() for name in ('fieldorder.mjs', 'fieldorder_policy.mjs')}
    additions['fieldorder.json'] = encode(dict(edition='fieldorder-v1', parent=parent.name, picks=PICKS,
        rankEligible=False, producer=sha(Path(__file__).read_bytes()), evidence=evidence))
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        stage = Path(tmp)/'fieldorder'
        shutil.copytree(parent, stage)
        for name, raw in additions.items():
            with (stage/'adventure'/name).open('xb') as dest:
                dest.write(raw)
        (stage/'manifest.json').unlink()
        manifest = encode(tree(stage))
        (stage/'manifest.json').write_bytes(manifest)
        out = work/sha(manifest)
        if not out.exists():
            stage.rename(out)
        field_edition.verify(out)
        field_edition.verify(parent)
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, help='external scratch directory')
    parser.add_argument('--seed', type=int, default=2024, help='unsigned 32-bit seed (default: 2024)')
    parser.add_argument('--json', action='store_true', help='include referee traces')
    args = parser.parse_args()
    if not 0 <= args.seed <= 0xffffffff:
        parser.error('--seed must be an unsigned 32-bit integer')
    path = build(args.work)
    subprocess.run(['node', '--v8-pool-size=1', str(path/'adventure/fieldorder.mjs'),
                    str(args.seed), *(['--json'] if args.json else [])], check=True,
                   env={**os.environ, 'UV_THREADPOOL_SIZE': '1'})


if __name__ == '__main__':
    main()
