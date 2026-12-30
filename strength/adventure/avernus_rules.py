"""Verify exact public source bytes and the reviewed JSON objects; no VCS or network."""
import json

from .live_pilot import HERE, ROOT, encode, sha
from .module_loot_review import at
from .party_edition import require

CARD = 'docs/work-notes/tier-adventure-days/cards.json'
CARD_POINTER = '/cards/19/levels/0'
CARD_SHA256 = 'ec7002f44a5e90bfff96e1ef9c3bc7d1a2f1d5ce905ef4f00c2c3797f272e6a0'


def evidence():
    rules = {}
    public = ROOT / '5etools-src' / 'data'
    for group in json.loads((HERE / 'avernus_sources.json').read_bytes()):
        path = group['path']
        target = (ROOT / path).resolve()
        require(target.is_relative_to(public), 'source escapes public data: ' + path)
        raw = target.read_bytes()
        require(sha(raw) == group['sha256'], 'changed source document: ' + path)
        doc = json.loads(raw)
        for key, suffix, expected in group['rows']:
            pointer = group['prefix'] + suffix
            obj = at(doc, pointer)
            require(key not in rules and sha(encode(obj)) == expected, 'changed/duplicate source object: ' + key)
            rules[key] = dict(objectSha256=expected, ref=dict(path=path, pointer=pointer,
                sourceId=f'{obj.get("source", group["source"])}:{path}#{pointer}', visibility='public',
                sha256=group['sha256'], name=obj['name']),
                **({'rarity': obj['rarity']} if 'rarity' in obj else {}))
    card = at(json.loads((ROOT / CARD).read_bytes()), CARD_POINTER)
    require(sha(encode(card)) == CARD_SHA256, 'changed level 17 project card')
    return dict(rules=rules, projectCard=dict(path=CARD, pointer=CARD_POINTER, objectSha256=CARD_SHA256, row=card))
