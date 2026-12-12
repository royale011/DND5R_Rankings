"""Pinned public rules and the separate project task definition for 4E20."""
import json

from .live_pilot import ROOT, HERE, encode, sha
from .module_loot_review import at
from .party_edition import require


def evidence():
    # The entire raw file is pinned; pointers select exact objects in that file.
    rows = {}
    for filename, source, checksum, prefix, pins in json.loads((HERE/'dismantle_sources.json').read_bytes()):
        path = '5etools-src/data/' + filename
        raw = (ROOT/path).read_bytes()
        require(sha(raw) == checksum, 'review changed source: '+path)
        document = json.loads(raw)
        for key, suffix in pins.items():
            pointer = prefix + suffix
            row = at(document, pointer)
            ref = dict(sourceId=f'{source}:{path}#{pointer}', path=path, pointer=pointer,
                       visibility='public', sha256=checksum, name=row.get('name', key))
            rows[key] = dict(ref=ref, objectSha256=sha(encode(row)), row=row)
    path = 'docs/work-notes/tier-adventure-days/cards.json'
    pointer = '/cards/19/levels/3'
    card = at(json.loads((ROOT/path).read_bytes()), pointer)
    require(sha(encode(card)) == '253c7d184f2767b033811e4c1d5a3b5b7b70c68e1bd7b285a9016c73609644cb',
            'review changed 4E20 card')
    return dict(rules=rows, projectCard=dict(path=path, pointer=pointer, row=card))
