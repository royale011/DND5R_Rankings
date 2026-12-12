"""Build the 2C city/hearing as a child of the native memory edition."""
import argparse
from pathlib import Path
import tempfile

from . import memory_edition
from .memory_hearing_rules import sources
from .live_pilot import HERE, encode, sha, tree


def build(work):
    work = Path(work).resolve()
    pins = sources()
    parent = memory_edition.build(work)
    names = ('memory_hearing.mjs', 'memory_hearing_policy.mjs', 'objectives.mjs', 'card_contracts.mjs')
    files = {name: (HERE/name).read_bytes() for name in names}
    if sha(files['card_contracts.mjs']) != '8ef177b843319433c9ba6a93e0fb8f846a2d1c9c7f06d78562dbb0a401ad76d7':
        raise ValueError('unreviewed task contract')
    files['hearing.json'] = encode(dict(parent=parent.name, sources=pins, producer=sha(Path(__file__).read_bytes())))
    hashes = {name: sha(raw) for name, raw in files.items()}
    files['manifest.json'] = encode(hashes)
    address = sha(files['manifest.json'])
    dest = work/address
    if not dest.exists():
        with tempfile.TemporaryDirectory(dir=work) as temp:
            stage = Path(temp)/'hearing'
            stage.mkdir()
            for name, raw in files.items():
                (stage/name).write_bytes(raw)
            stage.rename(dest)
    if tree(dest) != {**hashes, 'manifest.json': address}:
        raise ValueError('changed memory hearing edition')
    return dest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    print(build(parser.parse_args().work))
