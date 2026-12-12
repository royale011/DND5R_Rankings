"""Build the opt-in guarded retreat beside an intact, addressed Sanctuary parent."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from . import raid_edition, raid_retreat_rules
from .live_pilot import HERE, encode, sha


def build(work, picks=None):
    parent = raid_edition.build(work, picks)
    original = json.loads((parent/'binding.json').read_bytes())
    evidence = raid_retreat_rules.verify()
    sanctuary = evidence['sanctuary']
    # The older parent uses the same pointer without a '#' separator.
    if original['sources'].get(sanctuary['ref'].replace('#', '', 1)) != sanctuary['sha256']:
        raise ValueError('guarded retreat needs the reviewed Sanctuary parent')
    native = parent.parent/original['native']
    packet = json.loads((native/'packet.json').read_bytes())
    binding = dict(parent=parent.name, native=native.name, healing=packet['ownTurns']['healing'],
                   producer=sha(Path(__file__).read_bytes()), evidence=evidence)
    files = {n: (HERE/n).read_bytes() for n in ('raid_retreat.mjs', 'raid_retreat_policy.mjs')}
    files['retreat.json'] = encode(binding)
    files['manifest.json'] = encode({n: sha(b) for n, b in files.items()})
    out = parent.parent/sha(files['manifest.json'])
    if not out.exists():
        with TemporaryDirectory(dir=parent.parent) as tmp:
            stage = Path(tmp)/'retreat'
            stage.mkdir()
            for n, b in files.items():
                (stage/n).write_bytes(b)
            stage.rename(out)
    if set(out.iterdir()) != {out/n for n in files} or any((out/n).read_bytes() != b for n, b in files.items()):
        raise ValueError('changed addressed guarded retreat')
    return out


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--pick', action='append')
    args = parser.parse_args()
    print(build(args.work, args.pick))
