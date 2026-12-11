"""Only the public rows used by the level-18 entry. Check committed blobs first."""
import json
from .live_pilot import ROOT, HERE, sha, encode
from .module_loot_review import Sources, at
from .party_edition import require

COMMIT = '59e39dfbedd660ddaa044eed05972fe52c1b1f0c'


def evidence():
    pins = json.loads((HERE/'outlook_sources.json').read_bytes())
    source = Sources(ROOT, COMMIT)
    rows = {}
    for group in pins:
        path = group['path']
        doc = source.read(path)
        require(source.document_hashes[path] == group['sha256'], 'review changed document: '+path)
        for key, suffix, expected in group['rows']:
            pointer = group['prefix'] + suffix
            obj = at(doc, pointer)
            require(sha(encode(obj)) == expected and obj.get('id', key) == key, 'review changed row: '+key)
            rows[key] = dict(objectSha256=expected, ref=dict(path=path, pointer=pointer,
                sourceId=f'{group["source"]}:{path}#{pointer}', visibility='public',
                sha256=group['sha256'], name=obj.get('name', obj.get('title', key))))
    path = 'docs/work-notes/tier-adventure-days/cards.json'
    card = at(json.loads((ROOT/path).read_bytes()), '/cards/19/levels/1')
    require(sha(encode(card)) == 'a4cda17135c0a098d3ce93ba19bdaa91c05420a93a7cc01171c550e0c3253d7c', 'review changed level 18 card')
    return dict(commit=COMMIT, rules=rows, projectCard=dict(path=path, pointer='/cards/19/levels/1', row=card))
