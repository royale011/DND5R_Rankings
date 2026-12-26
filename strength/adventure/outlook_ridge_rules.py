"""Check exact chapter, rules and project card sources before importing the route."""
import json
from .live_pilot import HERE, ROOT, encode, sha
from .module_loot_review import Sources, at
from .outlook_rules import COMMIT
from .party_edition import require

PROJECT_FILES = {
    'strength/adventure/card_contracts.mjs': '8ef177b843319433c9ba6a93e0fb8f846a2d1c9c7f06d78562dbb0a401ad76d7',
    'docs/work-notes/tier-adventure-days/cards.md': '2ee810dc54c51d2399ade481a6b6ab59c3d666156f18c29c458325562f3c34f2',
}


def evidence():
    source = Sources(ROOT, COMMIT)
    rules = {}
    for group in json.loads((HERE / 'outlook_ridge_sources.json').read_bytes()):
        path = group['path']
        doc = source.read(path)
        require(source.document_hashes[path] == group['sha256'], 'review changed document: ' + path)
        for key, suffix, digest in group['rows']:
            pointer = group['prefix'] + suffix
            obj = at(doc, pointer)
            require(key not in rules and sha(encode(obj)) == digest, 'review changed row: ' + key)
            ref = dict(path=path, pointer=pointer, sourceId=f'{group["source"]}:{path}#{pointer}',
                       visibility='public', sha256=group['sha256'], name=obj.get('name', key))
            rules[key] = dict(ref=ref, objectSha256=digest)
            if group['prefix'] == '/monster/':
                rules[key]['stats'] = dict(name=obj['name'], hp=obj['hp']['average'], ac=obj['ac'][0]['ac'],
                    speed=obj['speed'], dex=obj['dex'], passive=obj['passive'], senses=obj['senses'])
    for path, digest in PROJECT_FILES.items():
        require(sha((ROOT / path).read_bytes()) == digest, 'review changed contract: ' + path)
    return dict(commit=COMMIT, rules=rules, projectFiles=PROJECT_FILES)
