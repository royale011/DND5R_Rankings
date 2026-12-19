"""Actual source spell payments and persistent Faded Memories knowledge effects."""
import argparse
import json
from pathlib import Path
import tempfile

from . import party_edition
from .live_pilot import HERE, ROOT, encode, sha, tree
from .native_edition import once

BOOK = '5etools-src/data/adventure/adventure-jttrc.json'
PINS = {
 'fog': (BOOK, '/adventureData/0/data/6/entries/3/entries/2/entries/2/entries/2', '7f12d036698aa0aa4c6998f82cc06228bfd8afa523c85a4918378632347ddbf7'),
 'fog-interiors': (BOOK, '/adventureData/0/data/6/entries/4/entries/2', 'ef542dd235063f65175df465d15fb261da29f0e81ddbc77e2e3362880396a219'),
 'memory': (BOOK, '/adventureData/0/data/6/entries/3/entries/2/entries/2/entries/3', 'cb3da3fa2be516354ef8d180c6da6a5eefb72f416b43c3a25a1723a9bbb2ff71'),
 'magistrate': (BOOK, '/adventureData/0/data/6/entries/4/entries/6/entries/4/entries/0', 'abc2c4aab3586a4cb961d7500d7485d3d339ec070681a55b5d89ca6a1e929b15'),
 'Remove Curse': ('5etools-src/data/spells/spells-xphb.json','/spell/287','a2ac338d919af4128236e3ce01478ca4af46088eafeb534bb8d0c987763a43dc'),
 'Greater Restoration': ('5etools-src/data/spells/spells-xphb.json','/spell/168','8b8d7f05a04f92378b05515e07c7450a108046772ac124cb640fe7a498dfbb38'),
 'commoner': ('5etools-src/data/bestiary/bestiary-mm.json','/monster/86','e4e875a5bb8ce4a55b9ecf24a58513041846c1dd2cb9e4e6fc7dd74dc3486a96'),
 'Divine Intervention': ('5etools-src/data/class/class-cleric.json','/classFeature/39','81475432e6f87cfffaf98869c590aadaf01f4d8d12fd40c5d6b2a0e43f4a8c3d'),
}


def sources():
    out = {}
    for key, (path, pointer, expected) in PINS.items():
        data = (ROOT/path).read_bytes()
        row = json.loads(data)
        for step in pointer.split('/')[1:]:
            row = row[int(step)] if isinstance(row,list) else row[step]
        if sha(encode(row)) != expected:
            raise ValueError('unreviewed memory source: '+key)
        out[key] = dict(row=row, rowSha256=expected, ref=dict(path=path,pointer=pointer,sha256=sha(data),sourceId=path+'#'+pointer))
    return out


def build(work):
    work = Path(work).resolve()
    native = party_edition.build(work,[f'Cleric:{lv}:0:0:0:0' for lv in (6,9,10)])
    rules = sources()
    files = {'memory.mjs':(HERE/'memory.mjs').read_bytes(),
             'session.mjs':once((HERE/'session.mjs').read_bytes(), b'  get now() { return this.#now; }',
                               b"  get now() { return this.#now; }\n  permitsRest(id){this.#actor(id);return !this.#closed&&!this.#occupiedBy(id,'exclusive');}"),
             'memory.json':encode(dict(native=native.name,rules=rules,producer=sha(Path(__file__).read_bytes())))}
    hashes = {k:sha(v) for k,v in files.items()}
    files['manifest.json'] = encode(hashes)
    address = sha(files['manifest.json'])
    dest = work/address
    if not dest.exists():
        with tempfile.TemporaryDirectory(dir=work) as temp:
            stage = Path(temp)/'edition';stage.mkdir()
            for name,data in files.items(): (stage/name).write_bytes(data)
            stage.rename(dest)
    if tree(dest) != {**hashes,'manifest.json':address}:
        raise ValueError('changed memory edition')
    return dest


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--work',required=True,type=Path)
    print(build(p.parse_args().work))
