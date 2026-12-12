"""Build a source-selected party edition in a fresh process, outside the repository.

python -m strength.adventure.party_edition --work /tmp/party --pick Wizard:17:0:0:0:0 --pick Cleric:17:0:0:0:0

Optional --growth-choices FILE: JSON object keyed by exact --pick strings. Each
value has ONLY growth (Wizard: ordered UID arrays; Bard: ordered
{bardLevel,add,replace} rows) and prepared (final ordinary spell names).
Both are independent initial choices, never live rest/history edits.
Optional --cantrip-choices FILE:
map an exact pick to its complete initial array of class cantrip Name|Source
UIDs. Both branches may apply to one pick. Unspecified picks stay fixed.
Optional --invocation-choices FILE supplies an explicit initial L1/L2 Warlock
invocation journal; absent entries retain unresolved historical positions.
Exact reviewed XPHB subclass identities use Class/Subclass/Source as the pick
prefix and currently use fixed represented builds only. --subclass-registry
admits the additional pinned subjects without changing the default cohort.
"""
from __future__ import annotations

import argparse
from functools import lru_cache
import json
import os
from pathlib import Path
import shutil
import tempfile

from strength.function.core import packed
from . import inputs, source_access, subclass_casting, subclass_grants, pact_tome
from .live_pilot import ROOT, HERE, OLD, materialize, encode, sha, tree, write, refresh_runtime_manifests
from .native_edition import isolate, once, source_rows

EDITION = 'adventure-party-transactions-v1'
MARTIAL = ('Fighter', 'Barbarian', 'Monk')
CLASS_SOURCE = dict.fromkeys(('Cleric', 'Wizard', 'Warlock', 'Rogue', 'Bard', 'Druid', 'Sorcerer', 'Paladin', 'Ranger', *MARTIAL), 'XPHB')
CLASS_SOURCE['Artificer'] = 'EFA'
REVIEWED = CLASS_SOURCE.keys()


def require(ok, message):
    if not ok:
        raise ValueError(message)


@lru_cache(None)
def document(path):
    file = (ROOT / path).resolve()
    require(file.is_relative_to((ROOT/'5etools-src/data').resolve()), 'not a reviewed public data path')
    data = file.read_bytes()
    return sha(data), json.loads(data)


def read_ref(ref):
    h, value = document(ref['path'])
    require(h == ref['sha256'], 'source changed: ' + ref['path'])
    require(ref['pointer'].startswith('/'), 'expected a JSON pointer')
    for token in ref['pointer'][1:].split('/'):
        key = token.replace('~1', '/').replace('~0', '~')
        value = value[int(key)] if isinstance(value, list) else value[key]
    return value


def same(a, b):
    # Only used for references supplied by the two authority-side producers.
    return bool(a and b and all(a[k] == b[k] for k in ('path', 'pointer', 'sha256')))


def source_ref(path, pointer, row):
    return dict(path=path, pointer=pointer, sha256=document(path)[0], visibility='public',
                sourceId=f'{row["source"]}:{path}#{pointer}', name=row['name'])


def feature_rows(cls):
    path = f'5etools-src/data/class/class-{cls.lower()}.json'
    for i, row in enumerate(document(path)[1]['classFeature']):
        if (row['source'], row['className'], row['classSource']) == (CLASS_SOURCE[cls], cls, CLASS_SOURCE[cls]):
            yield dict(ref=source_ref(path, f'/classFeature/{i}', row), className=cls,
                       classSource=row['classSource'], level=row['level'])


def tools_rule(feature):
    # EFA requires a focus in hand even for an otherwise V-only spell. The
    # other artisan's tool must be one with which this actor has proficiency.
    sections = [s for e in read_ref(feature)['entries'] if isinstance(e, dict) for s in e['entries']
                if isinstance(s, dict) and s.get('name') == 'Tools Required']
    [text] = sections[0]['entries'] if len(sections) == 1 else []
    require(all(s in text for s in ("{@item Thieves' Tools|XPHB}", "{@item Tinker's Tools|XPHB}",
                "{@item Artisan's Tools|XPHB} with which you have proficiency", 'focuses in hand', '{@i M} component')),
            'review changed EFA Tools Required')
    path = '5etools-src/data/items.json'
    [(i, group)] = [(i, r) for i, r in enumerate(document(path)[1]['itemGroup'])
                    if (r['name'], r['source']) == ("Artisan's Tools", 'XPHB')]
    return dict(ruleRef=feature, groupRef=source_ref(path, f'/itemGroup/{i}', group), artisanUids=group['items'])


def join(pick, inp, projection, *, subclass_registry=False):
    name, *indices = pick.split(':')
    lv, win, stock, family, alt = map(int, indices)
    registered = subclass_casting.subject(name, registry=subclass_registry)
    require((name in REVIEWED or registered) and min(map(int, indices)) >= 0, 'unreviewed identity or negative selection')
    for k, v in dict(identity=name, level=lv, window=win, stock=stock).items():
        require(inp[k] == projection[k] == v, 'wrong selected ' + k)
    for k in ('variant', 'paid', 'input_edition', 'cohort', 'producer_sha256', 'source_spell_count'):
        require(inp[k] == projection[k], 'different source inputs: ' + k)
    h = source_access.stamp(inp)
    require(projection['edition'] == source_access.EDITION and projection['input_sha256'] == h,
            'projection is not of this complete source input')
    row, other = inp['profiles'][family], projection['profiles'][family]
    p, a = row['alternatives'][alt], other['alternatives'][alt]
    require(a['family'] == family and a['alternative'] == alt and row['weight'] == other['weight'] and
            a['profile_sha256'] == source_access.stamp(p), 'different source alternative')
    # Source access already produces a real empty spell projection for these
    # base classes. A missing planner still means absent/unsupported evidence.
    require(a['planner'] is not None and (registered[0] if registered else name) == p['cls'] and lv == p['level'] and
            not (p.get('publication') or p.get('named') or (not registered and p.get('short'))),
            'unreviewed class, publication or build')
    ptr = f'/profiles/{family}/alternatives/{alt}'
    sel = dict(identity=name, level=lv, window=win, stock=stock, family=family, alternative=alt,
               variant=inp['variant'], paid=inp['paid'], cohort=inp['cohort'], familyWeight=row['weight'],
               producerSha256=inp['producer_sha256'], inputSha256=h, pointer=ptr,
               sourceId=f'{inp["input_edition"]}:{h}#{ptr}', profile=p, access=a,
               projectionSha256=source_access.stamp(projection), accessPointer=ptr)
    if registered:
        sel['subclass'] = subclass_casting.ancestry(sel)
        sel['accessSha256'] = source_access.stamp(a)
    return sel


def membership_rule(a, n, native, spellcasting, secrets):
    """Return the active feature admitting this *printing* on this list."""
    m = a['membershipEvidence'].get(n, {})
    ref = a['inventory'].get(n)
    if not (same(m.get('classRef'), a['classRef']) and same(m.get('spellRef'), native['ref']) and
            same(ref, m.get('membershipRef'))):
        return None
    pr = a['prints'][n]
    row = read_ref(ref)
    if m['rule'] == 'classSpells':
        if (ref['path'] == a['classRef']['path'] and ref['pointer'].startswith(a['classRef']['pointer']+'/classSpells/') and
                isinstance(row, str) and row.casefold() == f'{n}|{pr["source"]}'.casefold()):
            return spellcasting
        return None
    lane = {'exact':'class', 'selected-source-extension':'classVariant'}.get(m['rule'])
    if not lane:
        return None
    escaped = n.replace('~', '~0').replace('/', '~1')
    if (ref['path'] != '5etools-src/data/spells/sources.json' or
            not ref['pointer'].startswith(f'/{pr["source"]}/{escaped}/{lane}/') or
            (row['name'], row['source']) != (m['owner'], m['ownerSource']) or
            (lane == 'classVariant' and row.get('definedInSource') != pr['source'])):
        return None
    owner = read_ref(m['listClassRef'])
    if (owner['name'], owner['source']) != (row['name'], row['source']):
        return None
    if same(m['listClassRef'], a['classRef']):
        return spellcasting
    if secrets and row['source'] == 'XPHB' and row['name'] in ('Cleric', 'Druid', 'Wizard'):
        return secrets
    return None


def qualify_cantrip_window(sel, world, idx, feature, rules, direct):
    """Compile prospective bindings, outside the immutable acquisition packet."""
    from .cantrip_choices import BASIS, EDITION as initial_edition, SECTIONS
    child, a, cls = sel.get('sourcePacket', {}), sel['access'], sel['identity']
    if cls not in ('Wizard', 'Artificer') or child.get('edition') != initial_edition:
        return
    initial = child['rules']
    section = read_ref(initial['sectionRef'])
    sentence = ('Whenever you finish a {@variantrule Long Rest|XPHB}, you can replace one of your cantrips '
                f'from this feature with another {cls} cantrip of your choice.')
    require(same(feature, initial['featureRef']) and source_access.stamp(section) == SECTIONS[cls] and
            any(e.endswith(sentence) for e in section['entries']), 'review changed class cantrip replacement rule')
    selected = set(a['classCantrips'])
    require(len(selected) == len(child['journal']) == initial['capacity'] and
            {r['uid'] for r in child['journal']} == {n+'|XPHB' for n in selected}, 'incomplete initial class lane')
    options = []
    for n, native in idx.items():
        pr, definition = a['prints'].get(n), world['spells'].get(n)
        if not (native['level'] == 0 and pr and pr['rank'] == 0 and same(pr['sourceRef'], native['ref']) and
                definition and definition['level'] == 0 and definition['source'] == pr['source'] == 'XPHB' and
                not definition.get('permissionBooks') and membership_rule(a, n, native, feature, None) == feature):
            continue
        raw = read_ref(native['ref'])
        if raw.get('isReprinted') or raw.get('reprintedAs'):
            continue
        gid = packed([BASIS, 'direct', n])
        spec = dict(basis=BASIS, families=['cantrip'], ruleRef=feature, printRef=native['ref'])
        if n in selected:
            require(rules.get(gid) == spec, 'unbound initial class cantrip: '+n)
        else:
            direct.append(dict(id=gid, resource=n, route='direct', acquisition='eligible', sourceRef=initial['featureRef']))
            rules[gid] = spec
        options.append(dict(uid=n+'|XPHB', grantId=gid, membershipEvidence=a['membershipEvidence'][n]))
    require(selected <= {idx_name['uid'].split('|')[0] for idx_name in options}, 'initial selection outside reviewed pool')
    sel['cantripReplacement'] = dict(ruleRef=initial['sectionRef'], printingScope='XPHB', options=options)


# Hashes of the reviewed XPHB feature entries, not of the legacy simulations.
# In particular, Second Wind has no below-half-HP restriction from the old AI.
MARTIAL_RULES = {
    'Second Wind': '9328bf5879047dba4b93747c225c9b1bd1270c0ac63882c147babbf3d91b6d6c',
    'Rage': 'cdf18429f13c785713b517cf74732990072c7754053226ef9f7333e0155cb174',
    "Monk's Focus": '8d69236270cee9a627bfec6d48cae702fcaa99beaf29d38f8c8a87acecde5f07',
    'Action Surge': 'a97eaae96178105fdf999445c013166e0dae501cb7198a84233935bd32cf7521',
}


def nested_class_uids(entries):
    for e in entries:
        if isinstance(e, dict):
            if e.get('type') == 'refClassFeature':
                yield e['classFeature']
            yield from nested_class_uids(e.get('entries', ()))


def martial_selection(sel, base, owned, features, world):
    a, cls, lv = sel['access'], sel['identity'], sel['level']
    plan, p = a['planner'], sel['profile']
    require(a['status'] == 'projected' and not plan['grants'] and not plan['alwaysPrepared'] and
            not any(plan['profile'][k] for k in ('known', 'releasable', 'prepCapacity', 'longBook', 'shortBook',
                                                 'fullLongPreparation', 'arcanum', 'formulaBook')) and
            not any(p.get(k) for k in ('slots', 'known', 'arcanum', 'free', 'mastery', 'ritual', 'prepCapacity')),
            'expected a verified empty spell projection for this martial binding')
    all_rows = {'|'.join((r['ref']['name'], cls, 'XPHB', str(r['level']))):r for r in features if r['className'] == cls}
    acquisitions = {}
    listed = {v['classFeature'].removesuffix('|XPHB') for v in base['classFeatures']
              if isinstance(v, dict) and v.get('gainSubclassFeature')}
    def add(row, parent=None):
        ref, level = row['ref'], row['level']
        if ref['sourceId'] in acquisitions:
            return
        uid = '|'.join((ref['name'], cls, 'XPHB', str(level)))
        kind = 'subclass-choice-unbound' if uid in listed else 'class-feature' if parent else 'class-level'
        acquisitions[ref['sourceId']] = dict(kind=kind, level=level, parentRef=parent)
        for child in nested_class_uids(read_ref(ref)['entries']):
            child = child.removesuffix('|XPHB')
            r = all_rows.get(child)
            require(r and r['level'] <= lv, 'unbound nested XPHB class feature: '+child)
            add(r, ref)
    for row in owned:
        add(row)
    qualified = [r for r in features if r['ref']['sourceId'] in acquisitions]

    path = '5etools-src/data/variantrules.json'
    rest_refs = {r['ref']['name']:r['ref'] for r in source_rows(path, 'variantrule',
                  lambda r: r['name'] in ('Short Rest', 'Long Rest', 'Bonus Action', 'Temporary Hit Points'))}
    require(len(rest_refs) == 4, 'missing XPHB martial timing and rest rules')
    resources = []
    class_ref = a['classRef']
    for name, native, column, short, use in (
        ('Second Wind', 'wind', 'Second Wind', 1, dict(kind='self-heal', channel='bonus', dice=[1, 10], add='class-level')),
        ('Rage', 'rages', 'Rages', 1, dict(kind='unresolved', channel='bonus', condition='not wearing Heavy armor')),
        ("Monk's Focus", 'focus', 'Focus Points', 'all', dict(kind='unresolved', channel='depends-on-feature')),
        ('Action Surge', 'surge', None, 'all', dict(kind='unresolved', channel='own-turn', condition='extra non-Magic action, once per turn')),
    ):
        rows = sorted((r for r in qualified if r['ref']['name'] == name), key=lambda r:r['level'])
        if not rows:
            continue
        require(all(sha(encode(read_ref(r['ref'])['entries'])) == MARTIAL_RULES[name] for r in rows), 'review changed '+name)
        if column:
            [(i, j, g)] = [(i, j, g) for i, g in enumerate(base['classTableGroups'])
                            for j, label in enumerate(g['colLabels']) if label == column]
            maximum = int(g['rows'][lv-1][j])
            capacity_ref = source_ref(class_ref['path'], f"{class_ref['pointer']}/classTableGroups/{i}/rows/{lv-1}/{j}",
                                       dict(name=column, source='XPHB'))
            require(maximum == world['tables'][cls][lv-1][column], 'native class capacity differs from XPHB table: '+name)
        else:
            maximum = 2 if rows[-1]['level'] == 17 else 1
            capacity_ref = rows[-1]['ref']
        resources.append(dict(resource=name, counter=native, featureRef=rows[0]['ref'], acquiredAt=rows[0]['level'],
                              capacityRef=capacity_ref, maximum=maximum, use=use,
                              actionRef=rest_refs['Bonus Action'] if use['channel'] == 'bonus' else None,
                              recovery={'short':short, 'long':'all'},
                              recoveryRefs={kind:rest_refs[kind.title()+' Rest'] for kind in ('short', 'long')}))
    sel.update(classFeatures=[r['ref'] for r in qualified], martial=dict(resources=resources, acquisitions=acquisitions,
               ruleRefs=rest_refs), rules={}, direct=[], bindingGaps=[])


def qualify(sel, spells, features, world):
    a, cls, lv = sel['access'], sel['profile']['cls'], sel['level']
    base = read_ref(a['classRef'])
    src = CLASS_SOURCE[cls]
    if subclass_casting.subject(sel['identity'], registry=True):
        require(sel.get('subclass') == subclass_casting.ancestry(sel), 'unverified subclass ancestry')
        if sel['identity'] in subclass_grants.SUBJECTS:
            require(sel['accessSha256'] == source_access.stamp(a) and
                    a['profile_sha256'] == source_access.stamp(sel['profile']), 'changed joined registry selection')
    else:
        require(sel['identity'] == cls and same(a['classRef'], a['subjectRef']) and
                (base['name'], base['source']) == (cls, src), 'not the reviewed base class')
    uids = {v if isinstance(v, str) else v.get('classFeature') for v in base['classFeatures']}
    def active(r):
        if (r['className'], r['classSource']) != (cls, src) or not 1 <= r['level'] <= lv:
            return False
        uid = '|'.join([r['ref']['name'], cls, src, str(r['level'])])
        return uid in uids or uid+'|'+src in uids
    owned = [r for r in features if active(r)]
    if cls in MARTIAL:
        martial_selection(sel, base, owned, features, world)
        return
    def feature(n, level):
        hits = [r['ref'] for r in owned if r['ref']['name'] == n and r['level'] == level]
        return hits[0] if len(hits) == 1 else None
    spellcasting = feature('Pact Magic' if cls == 'Warlock' else 'Spellcasting', 1)
    secrets = feature('Magical Secrets', 10) if cls == 'Bard' else None
    if cls == 'Artificer':
        sel['toolsRequired'] = tools_rule(spellcasting)
    # These are unlocked prepared UIDs, not a search through feature prose
    # for any mention of a spell (examples and recommendations confer nothing).
    inherent = {('Druid', 'Speak with Animals'):('Druidic', 1), ('Warlock', 'Contact Other Plane'):('Contact Patron', 9),
                ('Ranger', "Hunter's Mark"):('Favored Enemy', 1), ('Paladin', 'Divine Smite'):("Paladin's Smite", 2)}
    prepared_uids = {uid.casefold() for row in base.get('additionalSpells', ()) for when, entries in row.get('prepared', {}).items()
                     if when.isdecimal() and int(when) <= lv and isinstance(entries, list) for uid in entries if isinstance(uid, str)}
    idx = {r['ref']['name']:r for r in spells}
    require(len(idx) == len(spells), 'ambiguous native XPHB print')
    rules, direct, missing = {}, [], []
    if sel.get('subclass'):
        a, rules = subclass_casting.compile_access(sel, idx, feature, spellcasting)
        missing.extend(sel.pop('subclassGaps'))
    plan = a['planner']
    selected = set(a['selectedBuild']['selected'])
    base_profile = plan['profile']
    if spellcasting:
        limit = base['preparedSpellsProgression'][lv-1]
        require(len(a['learnedSlots']) <= limit and base_profile['prepCapacity'] <= limit, 'selection exceeds printed preparation capacity')
    for g in plan['grants']:
        gid, n, ref = g['id'], g['resource'], g['sourceRef']
        if sel.get('subclass'):
            # Eligible list rows are not unresolved grants or purchases.
            continue
        basis, pr = a['grantBasis'][gid], a['prints'][n]
        native = idx.get(n)
        read_ref(ref)
        if not native or not same(pr['sourceRef'], native['ref']) or pr['rank'] != native['level']:
            missing.append(dict(grant=gid, sourceRef=ref, resource=n, reason='no reviewed native binding for selected spell printing'))
            continue
        payment = None
        families = ['slot', 'ritual']
        if basis == 'class-list' and same(ref, a['inventory'].get(n)) and g['acquisition'] == 'class-list':
            payment = membership_rule(a, n, native, spellcasting, None)
        elif (basis == 'class-cantrip' and n in a['classCantrips'] and native['level'] == 0 and
              (g['route'], g['acquisition']) == ('direct', 'acquired') and same(ref, spellcasting)):
            payment, families = membership_rule(a, n, native, spellcasting, None), ['cantrip']
        elif basis == 'paid-selection' and n in selected and n in a['learnedSlots'] and n in base_profile['known'] and same(ref, a['classRef']):
            payment = membership_rule(a, n, native, spellcasting, secrets)
        elif cls == 'Wizard' and basis == 'spellbook' and n in a['representedSpellbook'] and same(ref, spellcasting):
            payment = spellcasting
        elif cls == 'Wizard' and basis == 'wizard-ritual' and n in a['representedSpellbook'] and same(ref, feature('Ritual Adept', 1)):
            payment, families = feature('Ritual Adept', 1), ['ritual']
        elif basis == 'evocation-adept-always' and n in plan['alwaysPrepared']:
            e = a['featureEvidence'][gid]
            feat = read_ref(e['featRef'])
            # project() checked the actual unlocked prepared UID and Card.base_access mode.
            times=e.get('featAtAlternatives',[e['featAt']])
            if (feat['name'], feat['source']) == ('Evocation Adept', 'AU') and same(ref, e['featRef']) and same(e['classRef'], a['classRef']) and same(e['spellRef'], native['ref']) and times and all(type(t) is int and 4<=t<=lv for t in times) and spellcasting:
                payment = dict(ref, name=feat['name'])
        elif basis == 'always' and n in plan['alwaysPrepared']:
            if cls == 'Wizard' and n in a['representedSpellbook']:
                payment = next((f for f in (feature('Spell Mastery', 18), feature('Signature Spells', 20)) if same(ref, f)), None)
            elif (cls,n) in inherent and f'{n}|{pr["source"]}'.casefold() in prepared_uids:
                source = feature(*inherent[cls,n])
                if same(ref, source) or same(ref, a['classRef']):
                    payment = source
        elif cls == 'Wizard' and a.get('wizardHigh') and basis in ('wizard-mastery-always', 'wizard-signature-always'):
            kind = 'mastery' if basis == 'wizard-mastery-always' else 'signature'
            feature_ref = feature('Spell Mastery', 18) if kind == 'mastery' else feature('Signature Spells', 20)
            if n in plan['alwaysPrepared'] and n in a['representedSpellbook'] and same(ref, feature_ref) and any(c['resource']==n for c in a['wizardHigh']['choices'][kind]):
                payment = feature_ref
        elif cls == 'Wizard' and a.get('wizardHigh') and basis == 'signature-spells' and native['level'] == 3:
            source = feature('Signature Spells', 20)
            if same(ref, source) and n in a['representedSpellbook'] and n in plan['alwaysPrepared'] and any(c['resource']==n for c in a['wizardHigh']['choices']['signature']):
                payment, families = source, ['free']
        elif cls == 'Wizard' and basis == 'spell-mastery' and same(ref, feature('Spell Mastery', 18)) and n in plan['alwaysPrepared'] and n in a['representedSpellbook'] and native['level'] in (1, 2) and native['time'] == [dict(number=1, unit='action')]:
            payment, families = feature('Spell Mastery', 18), ['mastery']
        elif cls == 'Warlock' and basis == 'fixed-arcanum' and same(ref, a['classRef']) and n in base_profile['arcanum'] and 6 <= native['level'] <= 9 and lv >= 2*native['level']-1:
            payment, families = feature('Mystic Arcanum', 11), ['arcanum']
        if payment:
            rules[gid] = dict(basis=basis, families=families, ruleRef=payment, printRef=native['ref'])
        else:
            missing.append(dict(grant=gid, sourceRef=ref, resource=n, reason='no transaction binding: '+basis))

    def add(n, route, ref):
        gid = json.dumps(['party-feature', route, n], separators=(',', ':'))
        direct.append(dict(id=gid, resource=n, route='direct', acquisition='acquired', sourceRef=ref))
        rules[gid] = dict(basis=route, families=[route], ruleRef=ref, printRef=idx[n]['ref'])
    di, grand = feature('Divine Intervention', 10), feature('Greater Divine Intervention', 20)
    wish = idx['Wish']
    wish_ok = wish['level'] == 9 and wish['time'] == [dict(number=1, unit='action')] and wish['components'] == {'v':True}
    wish_routes = {route for g in plan['grants'] if g['resource'] == 'Wish' for route in rules.get(g['id'], {}).get('families', [])}
    for g in plan['grants']:
        rule = rules.get(g['id'])
        if cls == 'Cleric' and di and rule and rule['basis'] == 'class-list' and idx[g['resource']]['level'] <= 5:
            add(g['resource'], 'intervention', di)
    for n, r in idx.items():
        if r['level'] > 8 or not wish_ok:
            continue
        if di and grand:
            add(n, 'grand', grand)
        if 'slot' in wish_routes:
            add(n, 'wish', wish['ref'])
        if 'arcanum' in wish_routes:
            add(n, 'wishArcanum', wish['ref'])
    qualify_cantrip_window(sel, world, idx, spellcasting, rules, direct)
    sel.update(classFeatures=[r['ref'] for r in owned], rules=rules, direct=direct, bindingGaps=missing)


def _initial_growth(pick, inp, projection, original, choices):
    """Replay only on the joined parent. No caller-supplied grant, profile or hash."""
    if original['identity'] == 'Bard':
        from .bard_growth import select_base, EDITION as growth_edition
    else:
        from .wizard_growth import select_base, EDITION as growth_edition
    derive = select_base(inp, original['family'], original['alternative'])
    result = derive(**choices)
    child, a = result['sourcePacket'], result['access']
    parent = child['parent']
    require(parent['pick'] == pick and all(parent[k] == v for k, v in original.items() if k not in ('access', 'profile'))
            and parent['accessSha256'] == source_access.stamp(original['access'])
            and parent['profileSha256'] == source_access.stamp(original['profile']), 'growth parent differs from original join')
    h = source_access.stamp(child)
    require(child['edition'] == growth_edition and child['phase'] == 'initial-build-before-briefing' and
            h == result['sourcePacketSha256'] == a['input_sha256'] and result['accessSha256'] == source_access.stamp(a) and
            a['profile_sha256'] == source_access.stamp(child['profile']) and child['familyWeight'] == original['familyWeight'],
            'inconsistent derived initial build')
    # The child source packet points to /profile; its projection is a single
    # alternative at the root (empty JSON pointer), NOT at the parent pointer.
    selection = dict(original, sourceId=f'{growth_edition}:{h}#/profile', inputSha256=h, pointer='/profile',
                     accessPointer='', projectionSha256=result['accessSha256'], producerSha256=child['producer']['sha256'],
                     sourcePacket=child, parentProducers=projection['producers'], profile=child['profile'], access=a)
    return selection, result['sources']


def _subclass_payments(b, selections):
    """Derive the IO admission from joined, qualified selections, never requests."""
    admissions = {}
    for sel in selections.values():
        sub = sel.get('subclass')
        if sub is not None:
            admissions[sel['sourceId']] = dict(
                cls=sel['profile']['cls'], short=sel['profile']['short'], level=sel['level'],
                **{k:sub[k] for k in ('subjectRef', 'baseRef', 'acquisitionRef', 'acquiredAt', 'active')},
                castingSource=sub['casting']['featureRef'])
    # None of these four labels dispatch a feature in prepareProfiles,
    # Actor construction, can/pay or rest. The isolated long rest constructs
    # from the same p; no identity masking or subclass effect adapter is needed.
    b = once(b, b'/** qualified,', b'const subclassProfiles=new Map('+encode(list(admissions.items()))+b');\n\n/** qualified,')
    b = once(b, b'  const supported=!a.p.short', b'''  const subclass=subclassProfiles.get(profileRef);
  const matchesSubclass=()=>a.p.cls===subclass.cls && a.p.level===subclass.level && a.p.short===subclass.short &&
    (a.p.level>=subclass.acquiredAt)===subclass.active && !a.p.publication && !a.p.named;
  const supported=(subclass ? typeof qualified==='function' && matchesSubclass() : !a.p.short)''')
    b = once(b, b'  if(!supported)gap(', b'''  if(supported && subclass){
    for(const ref of [subclass.subjectRef,subclass.baseRef,subclass.acquisitionRef])catalog.verifySource(ref);
    if(subclass.castingSource)catalog.verifySource(subclass.castingSource);
  }
  const admitted=()=>supported && (!subclass || matchesSubclass());
  if(!admitted())gap(''')
    b = once(b, b'if(!supported)return', b'if(!admitted())return')
    b = once(b, b'if(!supported || r.actorId', b'if(!admitted() || r.actorId')
    return once(b, b'!same(rule.ruleRef,index.feature(s.cls,preparedSource(s.cls),1))',
                b'!same(rule.ruleRef,subclass?.castingSource??index.feature(s.cls,preparedSource(s.cls),1))')


def _registry_runtime(adv):
    """Opt-in seams on the materialized copy only; keep legacy/default semantics."""
    file = adv/'native_payments.mjs'
    b = once(file.read_bytes(), b'&& ready(s,g) && ordinary(s,g.resource)',
             b"&& ready(s,g) && (qualified?.(g)?.ordinaryOnly?s.ordinaryPrepared.includes(g.resource):ordinary(s,g.resource))")
    b = once(b, b"        }else if(rule?.basis!=='class-cantrip'", b'''        }else if(rule?.basis==='subclass-cantrip'){
          if(!subclass?.active || g.route!=='direct' || !a.p.known.has(spell) || !same(rule.ruleRef,g.sourceRef))continue;
          catalog.verifySource(rule.ruleRef);
        }else if(rule?.basis!=='class-cantrip' ''')
    file.write_bytes(b)
    file = adv/'preparation.mjs'
    b = once(file.read_bytes(), b'  const ordinaryPrepared = frozen(known.filter', b'''  // Only the authority-derived selected profile can identify paid overlaps.
  const overlap = new Set(stringList(p.paidOverlap ?? [], 'paid always-prepared overlap'));
  requireThat([...overlap].every(name => known.includes(name) && alwaysSet.has(name)), 'unwitnessed paid overlap');
  const separatePaid = name => !alwaysSet.has(name) || overlap.has(name);
  const ordinaryPrepared = frozen(known.filter''')
    require(b.count(b'&& !alwaysSet.has(name) && !arcanumSet.has(name)') == 2, 'changed preparation lanes')
    b = b.replace(b'&& !alwaysSet.has(name) && !arcanumSet.has(name)', b'&& separatePaid(name) && !arcanumSet.has(name)')
    b = once(b, b'classListPrepared: frozen([...ordinaryPrepared, ...fixedPrepared, ...always].filter',
             b'classListPrepared: distinct([...ordinaryPrepared, ...fixedPrepared, ...always].filter')
    file.write_bytes(b)


def build(work, picks, *, variant='same', paid=False, growth_choices=None, cantrip_choices=None, invocation_choices=None, rmi_choices=None, subclass_registry=False):
    work = Path(work).resolve()
    require(not work.is_relative_to(ROOT) and picks and len(set(picks)) == len(picks), 'need external work and distinct explicit picks')
    require(type(subclass_registry) is bool, 'subclass registry must be explicitly enabled')
    growth_choices = {} if growth_choices is None else growth_choices
    require(isinstance(growth_choices, dict) and growth_choices.keys() <= set(picks), 'growth choices must map exact selected picks')
    for pick, choice in growth_choices.items():
        parts = pick.split(':')
        expected = {'growth', 'prepared'}
        if parts[0] == 'Wizard' and int(parts[1]) >= 18:
            expected.add('mastery')
            if int(parts[1]) >= 20:
                expected.add('signature')
        require(isinstance(choice, dict) and choice.keys() == expected,
                'expected only growth and prepared' if len(expected)==2 else 'expected growth/prepared and exact level-appropriate Mastery/Signature choices')
    cantrip_choices = {} if cantrip_choices is None else cantrip_choices
    require(isinstance(cantrip_choices, dict) and cantrip_choices.keys() <= set(picks), 'cantrip choices must map exact selected picks')
    invocation_choices = {} if invocation_choices is None else invocation_choices
    require(isinstance(invocation_choices, dict) and invocation_choices.keys() <= set(picks), 'invocation choices must map exact selected picks')
    rmi_choices = {} if rmi_choices is None else rmi_choices
    require(isinstance(rmi_choices, dict) and rmi_choices.keys() <= set(picks), 'RMI choices must map exact selected picks')
    os.environ['DND5R_SOURCE_ONLY_ROSTER'] = '1'
    from strength.function.cold_context import Cold
    work.mkdir(parents=True, exist_ok=True)
    document.cache_clear()
    selections, sources, cache, world = {}, {}, {}, None
    spells = list(source_rows('5etools-src/data/spells/spells-xphb.json', 'spell', lambda r: True))
    features = [row for cls in sorted(REVIEWED) for row in feature_rows(cls)]
    for pick in picks:
        identity, level, win, stock, _, _ = pick.split(':')
        registered = subclass_casting.subject(identity, registry=subclass_registry)
        require(identity in REVIEWED or registered,
                'unreviewed subject (including legacy, private, mapped or publication): '+identity)
        if registered:
            require(pick not in growth_choices and pick not in cantrip_choices, 'subclass build edits are not supported')
        key = identity, int(level), int(win), int(stock)
        if key not in cache:
            opts = dict(window=key[2], stock=key[3], variant=variant, paid=paid)
            cache[key] = (inputs.produce(identity, key[1], **opts), source_access.build(identity, key[1], **opts))
        inp, access = cache[key]
        sel = join(pick, inp, access, subclass_registry=subclass_registry)
        branch_sources = []
        if pick in growth_choices:
            sel, branch_sources = _initial_growth(pick, inp, access, sel, growth_choices[pick])
        if pick in rmi_choices:
            from .rmi_source import derive
            require(pick not in growth_choices, 'different initial-growth lanes cannot rewrite each other')
            sel, refs = derive(pick, sel, rmi_choices[pick]);branch_sources.extend(refs)
        if pick in cantrip_choices:
            from .cantrip_choices import _derive
            sel, refs = _derive(pick, sel, inp, access, cantrip_choices[pick])
            branch_sources.extend(refs)
        qualify(sel, spells, features, inp['world'])
        if 'rmi' in sel:sel['rmi']['sourceId']=sel['sourceId']
        from .wizard_scribing import qualify as qualify_scribing
        branch_sources.extend(qualify_scribing(sel, spells, inp['world']))
        from .wizard_high_features import qualify as qualify_high
        branch_sources.extend(qualify_high(sel, spells, inp['world']))
        from .warlock_cunning import qualify as qualify_cunning
        branch_sources.extend(qualify_cunning(sel))
        tome_sources = pact_tome.qualify(pick, sel, spells, inp['world'], access['producers'], invocation_choices.get(pick))
        require(world is None or world == inp['world'], 'party selections require the same source world')
        world = inp['world']
        selections[pick] = sel
        # Only export the public manifest. Membership witnesses can be pointers
        # into generated lists; a sourceId is never parsed as a rule.
        extra = [sel['toolsRequired']['groupRef']] if 'toolsRequired' in sel else []
        extra.extend(tome_sources)
        extra.extend(sel.pop('subclassSources', ()))
        if 'martial' in sel:
            extra.extend(sel['martial']['ruleRefs'].values())
            extra.extend(r['capacityRef'] for r in sel['martial']['resources'])
        for ref in [*access['sources'], *branch_sources, *extra]:
            require(ref.get('visibility', 'public') == 'public', 'nonpublic source')
            read_ref(ref)
            ref = dict(ref, visibility='public')
            k = ref['sourceId'], ref['path'], ref['pointer']
            require(k not in sources or sources[k] == ref, 'inconsistent source alias')
            sources[k] = ref
    has_subclasses = any('subclass' in sel for sel in selections.values())
    has_registry = any(sel['identity'] in subclass_grants.SUBJECTS for sel in selections.values())
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        original, dest = Path(tmp)/'legacy', Path(tmp)/'party'
        with Cold(Path(tmp)/'cold') as cold:
            materialize(cold, original)
        legacy = tree(original)
        shutil.copytree(original, dest)
        [kernel] = [p for p in dest.rglob('*.mjs') if OLD in p.read_bytes()]
        kernel.write_bytes(isolate(kernel.read_bytes()))
        adv = dest/'adventure'
        adv.mkdir()
        for n in ('party_source', 'martial_resources', 'class_casting', 'cantrip_replacement', 'pact_tome', 'wizard_scribing', 'wizard_high_features', 'warlock_cunning', 'rmi', 'casting_inventory', 'native_source', 'native_payments', 'live_actor', 'casting', 'rest', 'capabilities', 'preparation', 'information'):
            shutil.copyfile(HERE/(n+'.mjs'), adv/(n+'.mjs'))
        # Derived battle editions create their own session.mjs exclusively.
        # Keep a separately named immutable host for transaction-only clients.
        shutil.copyfile(HERE/'session.mjs', adv/'session_core.mjs')
        if has_subclasses:
            io = adv/'native_payments.mjs'
            io.write_bytes(_subclass_payments(io.read_bytes(), selections))
        if has_registry:
            _registry_runtime(adv)
        write(adv/'native.mjs', ('export {Actor,Dice,prepareProfiles} from '+json.dumps(os.path.relpath(kernel, adv).replace(os.sep, '/'))+';\n').encode())
        path = kernel.relative_to(dest).as_posix()
        packet = dict(edition=EDITION, world=world, selections=selections, sources=list(sources.values()),
                      index=dict(spells=spells, features=features), producerSha256=sha(Path(__file__).read_bytes()),
                      nativePath=path, originalNative=legacy[path], legacyTree=sha(encode(legacy)))
        if has_subclasses:
            packet['subclassProducerSha256'] = sha(Path(subclass_casting.__file__).read_bytes())
        if has_registry:
            packet['subclassRegistrySha256'] = sha(Path(subclass_grants.__file__).read_bytes())
        # source_access.stamp uses producer key order. Keep the embedded child
        # packet and projection independently re-hashable after deserialization.
        write(dest/'packet.json', packed(packet).encode() if growth_choices or cantrip_choices or rmi_choices or has_subclasses else encode(packet))
        refresh_runtime_manifests(dest)
        manifest = encode(tree(dest))
        out = work/sha(manifest)
        write(dest/'manifest.json', manifest)
        require(tree(original) == legacy, 'changed legacy runtime')
        if out.exists():
            require(tree(out) == tree(dest), 'damaged party edition')
        else:
            dest.rename(out)
        return out


def growth_file(path):
    def unique(pairs):
        obj = dict(pairs)
        require(len(obj) == len(pairs), 'duplicate initial choices JSON key')
        return obj
    obj = json.loads(Path(path).read_text(encoding='utf8'), object_pairs_hook=unique)
    require(isinstance(obj, dict), 'initial choices must be a JSON object keyed by pick')
    return obj


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work', required=True, type=Path)
    p.add_argument('--pick', required=True, action='append')
    p.add_argument('--variant', default='same', choices=['same', 'related', 'selective'])
    p.add_argument('--paid', action='store_true')
    p.add_argument('--growth-choices', metavar='FILE', type=growth_file,
                   help='initial build JSON per exact pick: growth journal and prepared names; Wizard18+ also mastery UIDs, Wizard20 also signature UIDs')
    p.add_argument('--cantrip-choices', metavar='FILE', type=growth_file,
                   help='whole initial class selection: {"exact --pick": ["Name|Source", ...]}')
    p.add_argument('--invocation-choices', metavar='FILE', type=growth_file,
                   help='explicit initial invocation journal keyed by exact pick; unknown historical slots stay unresolved when omitted')
    p.add_argument('--rmi-choices', metavar='FILE', type=growth_file,help='explicit EFA6 initial plan history and initialItems:[] condition')
    p.add_argument('--subclass-registry', action='store_true', help='enable the additional verified XPHB subclass registry')
    args = p.parse_args()
    print(build(args.work, args.pick, variant=args.variant, paid=args.paid, growth_choices=args.growth_choices,
                cantrip_choices=args.cantrip_choices, invocation_choices=args.invocation_choices, rmi_choices=args.rmi_choices,
                subclass_registry=args.subclass_registry))
