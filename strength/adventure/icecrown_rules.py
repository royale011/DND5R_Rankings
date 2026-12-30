"""Pinned public F2 inputs. Source membership does not implement an effect."""
import json
from .live_pilot import ROOT, sha, encode
from .module_loot_review import Sources, at


def pinned(path, digest):
    b = (ROOT/path).read_bytes()
    if sha(b) != digest:
        raise ValueError('changed 4A input: '+str(path))
    return b


def sources():
    index = json.loads(pinned('strength/adventure/icecrown_sources.json',
                              '83b794067c7b3906c08387b5737f3fbb396adea6b8bae1abc619e8e9b25c4888'))
    source = Sources(ROOT, index['sourceCommit'])
    files, refs, objects, monster_components = {}, {}, {}, {}
    for file, (digest, records) in index['documents'].items():
        path = '5etools-src/data/'+file
        doc = source.read(path)
        if source.document_hashes[path] != digest:
            raise ValueError('changed F2 document: '+file)
        files[file] = digest
        for key, ptr, h in records:
            v = at(doc,ptr)
            if key in refs or sha(encode(v)) != h:
                raise ValueError('changed F2 record: '+key)
            refs[key] = dict(ref=path+'#'+ptr,sha256=h)
            if key in ('dragon','lich','dream','freed','f2'):
                objects[key] = v
            if key in ('chain-lightning','counterspell','shield'):
                monster_components[v['name']] = v['components']
    comparison='docs/work-notes/adventure-policy-evidence/hostage-goal-validation-20261211.json'
    h='f6f697924f1548c95f2dcbbd86e95ccb67180aa31d5334d0bccbe4d0fb9aaaae'
    record=json.loads(pinned(comparison,h)); contract='strength/adventure/card_contracts.mjs'
    change,=[r for r in record['files'] if r['path']==contract]
    if (change['beforeSha256']!=index['projectFiles'][contract] or not record['comparison']['only4BRegionChanged'] or
        not record['comparison']['allWeightsIdentical'] or record['comparison']['unchangedOtherCards']!=19):
        raise ValueError('missing 4A contract continuity evidence')
    project = {**index['projectFiles'],contract:change['afterSha256'],comparison:h}
    for path, digest in project.items(): pinned(path,digest)
    return dict(sourceCommit=source.commit,project=project,files=files,refs=refs,objects=objects,
                monsterComponents=monster_components,map4=index['map4'],legacy=index['legacy'],
                weights={'dragon':45,'threat':45,'quest-item':10},rankEligible=False,score=None)
