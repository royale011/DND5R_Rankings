"""Compile exact public objects; changed document bytes require another review."""
import json

from .live_pilot import HERE, encode, sha
from .party_edition import read_ref, require


def evidence():
    groups = json.loads((HERE / 'reseal_sources.json').read_bytes())
    rules = {}
    for file, (digest, source, prefix, pins) in groups.items():
        path = '5etools-src/data/' + file.split('#', 1)[0]
        for key, suffix in pins.items():
            pointer = prefix + str(suffix)
            ref = dict(path=path, pointer=pointer, sha256=digest, visibility='public',
                       sourceId=f'{source}:{path}#{pointer}')
            row = read_ref(ref)
            require(isinstance(row, dict) and key not in rules, 'invalid reseal pin: ' + key)
            ref['name'] = row.get('name', key)
            rules[key] = dict(ref=ref, objectSha256=sha(encode(row)), row=row)
    return rules
