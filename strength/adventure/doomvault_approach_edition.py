"""Cold 2E rooms 33–31 approach edition; materializes a child without editing its parent."""
import argparse
import json
from pathlib import Path
import tempfile

from . import doomvault_edition
from .doomvault_approach_rules import extra_sources, bind_approach, bind_live_objectives
from .live_pilot import HERE, ROOT, encode, sha, tree


def build(work):
    work = Path(work).resolve()
    if work.is_relative_to(ROOT):
        raise ValueError('work must be outside the source tree')
    parent = doomvault_edition.build(work)
    frozen = tree(parent)
    base = json.loads((parent/'doomvault.json').read_bytes())
    ancestors = {name: tree(work/name) for name in (base['native'], base['relocation'])}
    files = {name: (parent/name).read_bytes() for name in frozen if name != 'manifest.json'}
    files['doomvault.mjs'] = bind_approach(files['doomvault.mjs'])
    files['objectives.mjs'] = bind_live_objectives(files['objectives.mjs'])
    for name in ('doomvault_approach.mjs', 'doomvault_approach_policy.mjs'):
        files[name] = (HERE/name).read_bytes()
    files['doomvault.json'] = encode({**base,
        'parent': parent.name,
        'producer': sha(Path(__file__).read_bytes()),
        'approachBinding': sha((HERE/'doomvault_approach_rules.py').read_bytes()),
        'rules': {**base['rules'], **extra_sources()},
        'bounds': 'Full playable project 2E approach branch, not an exhaustive chapter or class assessment',
    })
    manifest = encode({name: sha(data) for name, data in sorted(files.items())})
    files['manifest.json'] = manifest
    out = work/sha(manifest)
    if not out.exists():
        with tempfile.TemporaryDirectory(dir=work) as tmp:
            stage = Path(tmp)/'child'
            stage.mkdir()
            for name, data in files.items():
                (stage/name).write_bytes(data)
            stage.rename(out)
    if tree(out) != {name: sha(data) for name, data in files.items()}:
        raise ValueError('changed 2E approach edition')
    if tree(parent) != frozen or any(tree(work/name) != before for name, before in ancestors.items()):
        raise ValueError('changed 2E ancestor')
    return out


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    print(build(parser.parse_args().work))
