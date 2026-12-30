"""Verify extra 4A source pins in addition to the F2 parent check."""
import json
from .icecrown_rules import pinned, sources as f2_sources
from .live_pilot import ROOT, encode, sha
from .module_loot_review import Sources, at


def sources():
    parent = f2_sources()
    index = json.loads(pinned('strength/adventure/icecrown_finish_sources.json',
                              'da046a80792844314e6881634486664950921ee907eb55740e0527c36654ecb0'))
    git = Sources(ROOT, parent['sourceCommit'])
    wanted = ('f1', 'f2', 'freed', 'f2-development', 'life-crystals', 'map', 'svalna',
              'abomination', 'lich', 'dragon', 'create-undead', 'chain-lightning', 'shield',
              'counterspell', 'zero-hp', 'one-slot', 'legendary-actions', 'turns',
              'clear-path', 'heal', 'mass-heal', 'evasion', 'monster-initiative')
    refs = {k: parent['refs'][k] for k in wanted}
    objects = {}
    for key in ('dragon', 'lich', 'svalna', 'abomination'):
        path, ptr = refs[key]['ref'].split('#')
        v = at(git.read(path), ptr)
        if sha(encode(v)) != refs[key]['sha256']:
            raise ValueError('changed inherited 4A record: '+key)
        objects[key] = v
    for file, (digest, records) in index.items():
        path = '5etools-src/data/'+file
        doc = git.read(path)
        if git.document_hashes[path] != digest:
            raise ValueError('changed 4A document: '+file)
        for key, ptr, h in records:
            v = at(doc, ptr)
            if key in refs or sha(encode(v)) != h:
                raise ValueError('changed 4A record: '+key)
            refs[key] = dict(ref=path+'#'+ptr, sha256=h)
            objects[key] = v
    return dict(sourceCommit=git.commit, refs=refs, objects=objects,
                map4=parent['map4'], contract=parent['project']['strength/adventure/card_contracts.mjs'],
                weights=parent['weights'], rankEligible=False, score=None)
