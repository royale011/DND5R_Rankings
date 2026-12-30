"""只读核对三份原诗人成长记录；原生人物和付款由既有版本提供。"""
from __future__ import annotations

import argparse
from datetime import date
import json
import subprocess
import tempfile

from . import bard_growth, bard_selection, party_edition, preparation_study, turn_rules
from .live_pilot import HERE, ROOT, tree
from .module_loot_review import at, encoded, sha

EDITION = 'bard-trajectory-study-v1'
LEVELS = tuple(range(9, 21))
LIVE_LEVELS = (11, 14, 17)
HIGH_READER = 'Rogue:17:0:0:0:0'
CANDIDATES = 'strength/adventure/bard_selection/candidates.json'
CANDIDATES_SHA = 'fbed5101693d5d796097584f7ac09a4885dcf7dfda5b05c265796d36dd40cec8'
REGISTER = 'strength/adventure/bard_selection/source-evidence.json'
REGISTER_SHA = '7d7e19ef551b9b347d62171de5489b2672c142eaeb40006e7a2c156df2015f52'
SPELLS = '5etools-src/data/spells/spells-xphb.json'
# Additional comparison objects in the same pinned spell document. Not grants.
EXTRA = {
    'Aid': 1, "Bigby's Hand": 32, 'Bless': 35, 'Circle of Power': 50,
    'Cure Wounds': 86, 'Disintegrate': 101, 'Find Familiar': 135,
    'Globe of Invulnerability': 162, 'Greater Invisibility': 167,
    "Heroes' Feast": 183, 'Pass without Trace': 254, 'Telekinesis': 348, 'Web': 380,
}
COMPARE = (
    'Shield', 'Bless', 'Find Familiar', 'Cure Wounds', 'Aid', 'Misty Step',
    'Pass without Trace', 'Prayer of Healing', 'Web', 'Aura of Vitality',
    'Counterspell', 'Revivify', 'Greater Invisibility', 'Invisibility',
    "Bigby's Hand", 'Circle of Power', 'Greater Restoration', 'Synaptic Static',
    'Telekinesis', 'Wall of Force', 'Contingency', 'Disintegrate',
    'Globe of Invulnerability', 'Heal', "Heroes' Feast", 'Mass Suggestion',
    'Forcecage', 'Teleport', 'Mind Blank', 'Maze', 'Foresight', 'Mass Heal', 'Wish',
)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sources():
    """Check the existing register against local public bytes and exact objects."""
    raw = (ROOT/REGISTER).read_bytes()
    require(sha(raw) == REGISTER_SHA, 'unreviewed spell register')
    evidence = json.loads(raw)
    pins = dict(evidence['pins'])
    documents, objects = {}, {}
    for key, pin in pins.items():
        path = pin['path']
        require(path.startswith('5etools-src/data/') and (ROOT/path).resolve().is_relative_to(ROOT/'5etools-src/data'),
                f'not a public rule object: {path}')
        if path not in documents:
            data = (ROOT/path).read_bytes()
            documents[path] = (sha(data), json.loads(data))
        digest, doc = documents[path]
        objects[key] = at(doc, pin['pointer'])
        require(digest == pin['documentSha256'] and sha(encoded(objects[key])) == pin['objectSha256'],
                f'unreviewed source: {key}')
    digest, document = documents[SPELLS]
    for name, index in EXTRA.items():
        uid, pointer = name+'|XPHB', f'/spell/{index}'
        obj = at(document, pointer)
        require((obj['name'], obj['source']) == (name, 'XPHB'), f'incorrect spell pointer: {name}')
        pins[uid] = dict(path=SPELLS, pointer=pointer, documentSha256=digest, objectSha256=sha(encoded(obj)))
        objects[uid] = obj
    for uid, meta in evidence['spells'].items():
        obj = objects[meta['sourceRef']]
        require(uid == obj['name']+'|'+obj['source'] and all(obj[k] == meta[k] for k in
                ('level', 'school', 'time', 'components', 'duration')) and
                obj.get('meta', {}).get('ritual', False) == meta['ritual'], f'unreviewed spell metadata: {uid}')
    release = {book: date.fromisoformat(objects[meta['sourceRef']]['published'])
               for book, meta in evidence['publications'].items()}
    require(all(objects[m['sourceRef']]['id'] == b and release[b].isoformat() == m['generalRelease']
                for b, m in evidence['publications'].items()), 'unreviewed release metadata')
    return pins, objects, release, dict(path=REGISTER, sha256=REGISTER_SHA,
                                       registeredSourceCommit=evidence['sourceCommit'])


def verify_print(uid, ref, pins):
    pin = pins[uid]
    require((ref['path'], ref['pointer']) == (pin['path'], pin['pointer']) and
            sha(encoded(party_edition.read_ref(ref))) == pin['objectSha256'], f'projection differs from register: {uid}')


def spell_pick(choice, pins, books):
    uid = choice['uid']
    membership = choice['membershipEvidence']
    verify_print(uid, membership['spellRef'], pins)
    require(uid.split('|')[1] in books, 'printing not admitted')
    return dict(uid=uid, rank=choice['rank'], owner=membership['owner'], membershipRef=membership['membershipRef'],
                selectionRule=choice['selectionRule'])


def alternatives(level, entry, access, world, slots, pins, books):
    """One change at the indicated event, not a counterfactual future build."""
    after = set(entry['after'])
    changes = entry['replaced']
    outgoing = changes[0]['removed']['uid'] if changes else None
    lanes = {}
    if entry['added']:
        lanes['new'] = dict(displaces=entry['added'][0]['uid'], options=[])
    if outgoing:
        lanes['replacement'] = dict(displaces=changes[0]['chosen']['uid'], relinquishes=outgoing, keepInstead=outgoing, options=[])
    else:
        lanes['replacement'] = dict(displaces=None, relinquishesOneOf=entry['before'], options=[])
    owned_elsewhere = set(access['planner']['alwaysPrepared'])
    unavailable = {}
    for name in COMPARE:
        uid = name+'|XPHB'
        try:
            choice = bard_growth._choice(uid, level, slots, access, world)
        except ValueError as exc:
            unavailable[uid] = str(exc)
            continue
        item = spell_pick(choice, pins, books)
        item['alreadyAlwaysPrepared'] = name in owned_elsewhere
        if uid not in after and uid != outgoing:
            for lane in lanes.values():
                lane['options'].append(item)
    return dict(lanes=lanes, rejectedByProjection=unavailable)


def independent(sel, pins, books):
    access = sel['access']
    feat_ids, word_ids = set(), set()
    for gid, evidence in access['featureEvidence'].items():
        basis = access['grantBasis'][gid]
        if basis == 'evocation-adept-always':
            verify_print('source-evocation-adept', evidence['featRef'], pins)
            require(evidence['featAt'] == 8 and evidence['featAtAlternatives'] == [8], 'wrong paid feat level')
            feat_ids.add(gid)
        elif basis == 'bard-words-of-creation':
            verify_print('words-of-creation', evidence['featureRef'], pins)
            require(evidence['unlockedAt'] == 20 and sel['level'] == 20, 'premature Words of Creation')
            word_ids.add(gid)
        else:
            raise ValueError('unreviewed independent feature')
    require(bool(feat_ids) == ('AU' in books), 'wrong independent feat branch')
    require(len(word_ids) == (2 if sel['level'] == 20 else 0), 'incomplete Words of Creation')
    grants, cantrips = [], []
    for grant in access['planner']['grants']:
        if grant['acquisition'] != 'acquired':
            continue
        name = grant['resource']
        basis = access['grantBasis'][grant['id']]
        if basis in ('evocation-adept-always', 'bard-words-of-creation'):
            require(grant['id'] in feat_ids | word_ids, 'missing feature evidence')
        if basis == 'paid-selection':
            continue
        printed = access['prints'][name]
        item = dict(uid=name+'|'+printed['source'], rank=printed['rank'], basis=basis,
                    sourceRef=grant['sourceRef'], printRef=printed['sourceRef'])
        if not printed['rank']:
            cantrips.append(item)
        else:
            verify_print(item['uid'], item['printRef'], pins)
            item.update(alwaysPrepared=name in access['planner']['alwaysPrepared'],
                        alsoOrdinary=name in access['learnedSlots'],
                        paymentFamilies=sel['rules'].get(grant['id'], {}).get('families', []))
            grants.append(item)
    require({r['uid'].split('|')[0] for r in grants if r['alwaysPrepared']} == set(access['planner']['alwaysPrepared']),
            'missing independent preparation record')
    return grants, cantrips


def level_row(sel, previous, world, pins, books):
    child, access = sel['sourcePacket'], sel['access']
    level = sel['level']
    entry = child['journal'][-1]
    require(child['phase'] == 'initial-build-before-briefing' and len(child['journal']) == level and
            child['journal'][:-1] == previous['sourcePacket']['journal'], 'different or retroactively edited growth prefix')
    require(child['familyWeight'] == sel['familyWeight'], 'original weight changed')
    for key, ref in [('bard-class', child['rules']['classRef']),
                     *((name.casefold().replace(' ', '-'), ref) for name, ref in child['rules']['features'].items())]:
        verify_print(key, ref, pins)
    added = [spell_pick(x, pins, books) for x in entry['added']]
    replaced = [dict(removed=spell_pick(x['removed'], pins, books), chosen=spell_pick(x['chosen'], pins, books))
                for x in entry['replaced']]
    # Retention preserves the original acquisition level and list of entry.
    choices = {}
    for event in child['journal']:
        for change in event['replaced']:
            del choices[change['removed']['uid']]
        for choice in [*event['added'], *(r['chosen'] for r in event['replaced'])]:
            choices[choice['uid']] = dict(spell_pick(choice, pins, books), acquiredAt=event['bardLevel'])
    grants, cantrips = independent(sel, pins, books)
    previous_grants, _ = independent(previous, pins, books)
    old, new = ({r['uid'] for r in entries} for entries in (previous_grants, grants))
    before = set(entry['before'])
    return dict(level=level, pick=child['parent']['pick'], selection=sel['sourceId'], parent=child['parent'],
                projectionSha256=sel['projectionSha256'], ruleRefs=child['rules'],
                originalFamilyWeight=sel['familyWeight'], statModifiers=sel['profile']['stat'],
                slots=entry['slots'], newAllowance=entry['newAllowance'], replacementAllowance=entry['replacementAllowance'],
                retained=sorted(before & choices.keys()), added=added, replaced=replaced,
                removed=sorted(before - choices.keys()), ordinary=[choices[u] for u in sorted(choices)],
                offListLowOrdinary=sorted(u for u, c in choices.items() if c['selectionRule']=='Magical Secrets' and c['rank']<=3),
                independent=grants, independentAdded=sorted(new-old), independentRemoved=sorted(old-new), cantrips=cantrips,
                wordsOfCreation=child['independentFixed'],
                alternatives=alternatives(level, entry, access, world, [e['slots'] for e in child['journal']], pins, books))


def native_reading(out, level, pick, refs):
    parent_study = level == 11
    runner = 'preparation_study.mjs' if parent_study else 'bard_study.mjs'
    config = dict(pick=pick, reader=HIGH_READER if level==17 else preparation_study.READER, healing=refs['healing']['path'])
    if parent_study:
        config['cases'] = ['respite-targeted', 'relay-interrupted']
    result = subprocess.check_output(['node', '--v8-pool-size=1', str(HERE/runner), str(out)],
                                     input=json.dumps(config), text=True, timeout=120)
    return json.loads(result)


def study(work, *, allowed_books, as_of=bard_selection.AS_OF, live=True, only=None):
    """Freeze all requested existing records before opening any local scene."""
    raw = (ROOT/CANDIDATES).read_bytes()
    require(sha(raw) == CANDIDATES_SHA, 'different joint candidate records')
    indexed = list(enumerate(json.loads(raw)['candidates']))
    if only is not None:
        require(only in {row['id'] for _, row in indexed}, 'not a fixed growth record')
        indexed = [(i, row) for i, row in indexed if row['id']==only]
    pins, _, release, register = sources()
    require(type(allowed_books) in (list, tuple, set, frozenset) and all(type(b) is str for b in allowed_books),
            'declare the permitted books explicitly')
    when = date.fromisoformat(as_of)
    for _, candidate in indexed:
        books = set(candidate['requiredBooks'])
        require(books <= set(allowed_books) and all(when >= release[b] for b in books),
                f"unavailable books for {candidate['id']}; no authenticated early access")
    frozen = []
    for index, candidate in indexed:
        identity, books = candidate['id'], candidate['requiredBooks']
        # Actual level 8 distinguishes already-owned feat spells from the new
        # grant that unlocks at 9. It is not an additional trajectory.
        levels = (8, *LEVELS)
        picks = [bard_selection.exact_pick(identity, level) for level in levels]
        choices = {pick: bard_selection.request(identity, level) for pick, level in zip(picks, levels, strict=True)}
        readers = [preparation_study.READER, HIGH_READER] if live else []
        out = party_edition.build(work, [*picks, *readers], growth_choices=choices)
        packet = json.loads((out/'packet.json').read_bytes())
        previous, *selections = (packet['selections'][pick] for pick in picks)
        grants_at8, _ = independent(previous, pins, books)
        rows = []
        for sel in selections:
            rows.append(level_row(sel, previous, packet['world'], pins, books))
            previous = sel
        frozen.append((out, packet['nativePath'], dict(id=identity, condition=candidate['condition'], conditionExecutionBound=False,
                            candidatePointer=f'/candidates/{index}', requiredBooks=books, independentAt8=grants_at8,
                            nativeEdition=out.name, levels=rows)))
    routes = []
    for out, native_path, route in frozen:
        if live:
            before = tree(out)
            refs = turn_rules.evidence(out, native_path)
            route['live'] = {r['level']: native_reading(out, r['level'], r['pick'], refs)
                             for r in route['levels'] if r['level'] in LIVE_LEVELS}
            route['nativeTurnEvidence'] = refs
            require(tree(out) == before, 'native ancestor was modified')
        routes.append(route)
    live_pins = preparation_study.rules() if live else None
    if live_pins:
        rules = live_pins['XPHB rules']
        pointer = '/variantrule/220'
        document = preparation_study.document(preparation_study.DATA/'variantrules.json', rules['sha256'])
        require(at(document, pointer)['name'] == 'Teleportation', 'wrong teleportation rule')
        rules['pointers']['Teleportation'] = pointer
    return dict(edition=EDITION, candidateFile=CANDIDATES, candidateSha256=CANDIDATES_SHA, verifiedRegister=register,
                asOf=as_of, allowedBooks=sorted(set(allowed_books)), rankingEligible=False, populationWeights=None,
                sourcePins=pins, liveRulePins=live_pins,
                program={p: sha((HERE/p).read_bytes()) for p in ('bard_study.py', 'bard_study.mjs',
                         'preparation_study.mjs', 'preparation_services.mjs')}, routes=routes)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--book', action='append', required=True)
    parser.add_argument('--as-of', default=bard_selection.AS_OF)
    parser.add_argument('--candidate', help='仅重跑指定的原记录；默认核对三条')
    parser.add_argument('--trajectory-only', action='store_true')
    options = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='bard-trajectory-') as work:
        report = study(work, allowed_books=options.book, as_of=options.as_of, live=not options.trajectory_only,
                       only=options.candidate)
    print(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2))
