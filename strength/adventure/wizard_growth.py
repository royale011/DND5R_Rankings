"""Initial build choices for one *actual* XPHB base Wizard (levels 1..17).

    packet = inputs.produce('Wizard', 9)
    branch = select_base(packet, family=0, alternative=0)
    result = branch(growth=levels, prepared=names)

`levels` is an array in Wizard-level order, each entry an array of exact
`Name|Source` UIDs. `names` is the complete initial ordinary preparation, not
including always-prepared spells. No briefing, Actor, rest or inventory input.
The returned `sourcePacket` describes just this alternative; its world is the
unchanged world of the hash-bound parent. `access` is a source_access-style
single-alternative proposal, NOT a projection by the old Card witness.

Party integration contract: join the ORIGINAL packet/projection/pick normally.
At initial selection only, replay this producer on that parent with the UIDs
in journal order and the ordinary preparation, verifying parent and both child
digests with source_access.stamp (preserve JSON key order). Give the child its
own selection identity; bind its profile, access and sources together, then
qualify native prints/payment as usual. Never substitute either child at a
parent pointer, union two alternatives, or use a rest to edit the journal.
"""
from __future__ import annotations

from copy import deepcopy
import json
import os
import subprocess
import sys

from strength.function.core import packed
from . import party_edition, source_access
from .access_evidence import ROOT, pathref
from .card_evidence import AccessSources
from .source_access import stamp

EDITION = 'adventure-initial-wizard-growth-v1'
# Reviewed public feature objects. Fail closed if the prose underpinning the
# machine-readable level tables, book ritual or short-rest rule changes.
FEATURE_HASHES = {
    'Spellcasting': 'a94e2ad0ef9d9e9eef36c0ce3a5e47b2cf172eb2c3e27086fedaf2d35a35093b',
    'Ritual Adept': '63cd48613f4873e388465ef09038315f36c022471e3b8e0364e6f0bed95b48e2',
    'Memorize Spell': '8f33b9ade924e4f3f336e18e97667da81b68f6ca95ec0c9b1aa2af2db9d201c5',
}
BOOK_BASES = {'spellbook', 'wizard-ritual'}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def _projection(level, opts):
    # inputs.produce returns some nested values from mutable process-wide
    # caches (including spell times). Regenerating in the caller's interpreter
    # would not authenticate edits to those values. Serialize in stamp order,
    # not the sorted-key order of the source_access CLI file export.
    code = ('import json,sys; from strength.adventure.source_access import build; '
            'from strength.function.core import packed; '
            'print(packed(build("Wizard", int(sys.argv[1]), **json.loads(sys.argv[2]))))')
    data = subprocess.check_output([sys.executable, '-B', '-c', code, str(level), json.dumps(opts)],
                                   cwd=ROOT, env={**os.environ, 'DND5R_SOURCE_ONLY_ROSTER': '1',
                                                  'PYTHONHASHSEED': '0', 'PYTHONIOENCODING': 'utf-8'})
    return json.loads(data)


def _rules(a, p, public):
    cls, ref = public.class_entry('Wizard', 'XPHB')
    require(a['classRef'] == a['subjectRef'] == ref and a['cardWitness'], 'not a bound base Wizard Card')
    features = a['classFeatures']
    for name, expected in FEATURE_HASHES.items():
        if name == 'Memorize Spell' and p['level'] < 5:
            continue
        feature = public.class_feature(cls, name, p['level'])
        require(feature and feature == features.get(name) and
                stamp(public.at(feature['path'], feature['pointer'])[0]) == expected,
                f'review changed Wizard {name} rule')

    count = cls['spellsKnownProgressionFixed']
    require(count == [6] + [2]*19 and cls['spellsKnownProgressionFixedAllowLowerLevel'] is True,
            'review Wizard growth progression')
    [(i, table)] = [(i, t) for i, t in enumerate(cls['classTableGroups']) if t.get('title') == 'Spell Slots per Spell Level']
    require(table['colLabels'] == ['{@filter %d|spells|level=%d|class=Wizard}' % (r, r) for r in range(1, 10)],
            'review Wizard slot rank columns')
    slots = table['rowsSpellProgression']
    lv = p['level']
    require(len(slots) == 20 and all(len(row) == 9 and all(type(n) is int and n >= 0 for n in row) for row in slots)
            and slots[lv-1] == p['slots'], 'Card slots differ from Wizard Features table')
    limit = cls['preparedSpellsProgression'][lv-1]
    require(limit == a['occupancy']['rulePreparationLimit'] == p['prepCapacity'] and
            a['occupancy']['unrepresented'] == 0, 'unresolved preparation capacity')

    def field(suffix):
        return public.at(ref['path'], ref['pointer'] + '/' + suffix)[1]

    rules = dict(features=features, growthRef=field('spellsKnownProgressionFixed'),
                 slotsRef=field(f'classTableGroups/{i}/rowsSpellProgression'),
                 preparationRef=field(f'preparedSpellsProgression/{lv-1}'))
    if a['planner']['alwaysPrepared']:
        rules['alwaysPreparedRef'] = public.always_prepared_rule()
    return count, slots, limit, rules


def _acquire(growth, level, counts, slots, access, world):
    require(isinstance(growth, (list, tuple)) and len(growth) == level,
            'provide a chronological row for every Wizard level')
    book, rituals, journal = set(), set(), []
    for i, choices in enumerate(growth):
        require(isinstance(choices, (list, tuple)) and len(choices) == counts[i],
                f'Wizard level {i+1} requires exactly {counts[i]} choices')
        spells = []
        for uid in choices:
            require(isinstance(uid, str) and uid.count('|') == 1, 'expected Name|Source')
            name, source = uid.split('|')
            require(name not in book, 'duplicate book acquisition: ' + name)
            pr = access['prints'].get(name)
            m = access['membershipEvidence'].get(name)
            w = world['spells'].get(name)
            require(m and pr and w and pr['source'] == source == w['source'] and
                    pr['rank'] == w['level'] and not w.get('permissionBooks') and
                    m['classRef'] == access['classRef'] and m['spellRef'] == pr['sourceRef'] and
                    m['membershipRef'] == access['inventory'].get(name),
                    'not an available, source-qualified Wizard printing: ' + uid)
            rank = pr['rank']
            require(1 <= rank <= 9 and slots[i][rank-1] > 0, f'{uid}: no such slot at Wizard level {i+1}')
            raw = party_edition.read_ref(pr['sourceRef'])
            require((raw['name'], raw['source'], raw['level']) == (name, source, rank) and
                    not (raw.get('isReprinted') or raw.get('reprintedAs')), 'unavailable printing: ' + uid)
            book.add(name)
            if raw.get('meta', {}).get('ritual'):
                rituals.add(name)
            spells.append(dict(uid=uid, rank=rank, membershipEvidence=m))
        journal.append(dict(wizardLevel=i+1, basis='starting-book' if i == 0 else 'level-up',
                            slots=slots[i], allowance=counts[i], spells=spells))
    return book, rituals, journal


def _preparations(prepared, book, always, limit):
    require(isinstance(prepared, (list, tuple)) and all(isinstance(n, str) for n in prepared),
            'expected ordinary prepared spell names')
    names = set(prepared)
    require(len(names) == len(prepared), 'duplicate ordinary preparation')
    require(names <= book, 'ordinary preparation must be acquired in this book')
    require(not names & always, 'always-prepared spells are not ordinary occupations')
    require(len(names) == limit, f'choose exactly {limit} ordinary preparations')
    return names


def _project(p, a, book, rituals, ordinary, window):
    """Replace only the book-dependent lanes; preserve independent grant IDs and evidence."""
    p, a = deepcopy(p), deepcopy(a)
    plan = a['planner']
    always = set(plan['alwaysPrepared'])
    known = (set(p['known']) - set(p['releasable'])) | always | ordinary
    short = 'Memorize Spell' in a['classFeatures']
    # Legacy raw profile menus represent *changes* relative to active names;
    # the strict planner's book fields below represent all owned positions.
    menu = sorted(book - known)
    p.update(known=sorted(known), releasable=sorted(ordinary), ritual=sorted(rituals),
             longBook=menu, shortBook=menu if short else [], flex=menu if window == 3 or short and window == 2 else [])
    # Of task_permissions.action_permissions' inputs, only leveled spells
    # changed. A pre-positioned familiar is not independent of Find Familiar.
    p['taskPermissions']['familiar'] = 'Find Familiar' in (known | rituals)

    bases = a['grantBasis']
    grants = [g for g in plan['grants'] if bases[g['id']] not in BOOK_BASES]
    bases = {g['id']: bases[g['id']] for g in grants}
    for group, basis, route, feature in ((book, 'spellbook', 'prepared', 'Spellcasting'),
                                         (rituals, 'wizard-ritual', 'book-ritual', 'Ritual Adept')):
        for name in sorted(group):
            gid = packed([basis, route, name])
            grant = dict(id=gid, resource=name, route=route, acquisition='acquired', sourceRef=a['classFeatures'][feature])
            if route == 'book-ritual':
                grant['book'] = 'longBook'
            grants.append(grant)
            bases[gid] = basis
    plan['grants'] = grants
    plan['profile'].update(known=sorted(ordinary), releasable=sorted(ordinary), prepCapacity=len(ordinary),
                           longBook=sorted(book), shortBook=sorted(book) if short else [])
    a.update(profile_sha256=stamp(p), grantBasis=bases, representedSpellbook=sorted(book), cardWitness=None)
    a['occupancy'].update(namedInterchangeable=len(ordinary), confirmedVacancies=0, vacancyRuleRef=None, unrepresented=0)
    a['selectedBuild'].update(selected=sorted(ordinary), ritual=sorted(rituals))
    return p, a


def select_base(packet, family, alternative):
    """Authenticate and snapshot one parent; reuse the returned producer for independent initial builds."""
    require(isinstance(packet, dict) and packet.get('identity') == 'Wizard', 'requires the actual BASE Wizard packet')
    packet = json.loads(packed(packet))  # detach the world, selected profile and every nested choice
    level = packet.get('level')
    require(type(level) is int and 1 <= level <= 17, 'only levels 1..17; Mastery/Signature choices are unsupported')
    require(all(type(k) is int and k >= 0 for k in (family, alternative)), 'expected nonnegative selection indices')
    opts = {k: packet[k] for k in ('window', 'stock', 'variant', 'paid')}
    require(opts['variant'] == 'same' and opts['paid'] is False and
            all(type(opts[k]) is int and 0 <= opts[k] < 4 for k in ('window', 'stock')), 'not an offered base Wizard request')
    projection = _projection(level, opts)
    rows = projection['profiles']
    require(family < len(rows) and alternative < len(rows[family]['alternatives']), 'no such source alternative')
    pick = f"Wizard:{level}:{opts['window']}:{opts['stock']}:{family}:{alternative}"
    sel = party_edition.join(pick, packet, projection)
    p, a = sel.pop('profile'), sel.pop('access')
    require(all(g['basis'] == 'class-list' for g in a['gaps']) and not a['learnedSlots'] and
            set(a['grantBasis'].values()) <= BOOK_BASES | {'elective', 'evocation-adept-always', 'selected-cantrip'},
            'unreviewed or unresolved base Card grant')
    public = AccessSources()
    counts, slots, limit, rules = _rules(a, p, public)
    sources = {r['sourceId']: r for r in projection['sources']}
    sources.update(public.refs)
    parent = dict(**sel, pick=pick, inputEdition=packet['input_edition'], projectionEdition=projection['edition'],
                  profileSha256=stamp(p), accessSha256=stamp(a), cardWitness=a['cardWitness'],
                  projectionProducerSha256=projection['projection_sha256'], evidenceSha256=projection['evidence_sha256'],
                  cardEvidenceSha256=projection['card_evidence_sha256'])
    producer = pathref(__file__, 'select_base')

    def branch(*, growth, prepared):
        book, rituals, journal = _acquire(growth, level, counts, slots, a, packet['world'])
        ordinary = _preparations(prepared, book, set(a['planner']['alwaysPrepared']), limit)
        profile, access = _project(p, a, book, rituals, ordinary, opts['window'])
        child = dict(edition=EDITION, phase='initial-build-before-briefing', parent=parent, producer=producer,
                     familyWeight=sel['familyWeight'], profile=profile, rules=rules, journal=journal,
                     ordinaryPrepared=sorted(ordinary), acquisition_search_complete=False,
                     scribing=dict(status='unsupported', ruleRef=rules['features']['Spellcasting'],
                                   requires='found accessible level 1+ Wizard spell of preparable rank, 2 hours and 50 GP per spell level'))
        access['input_sha256'] = stamp(child)
        return deepcopy(dict(edition=EDITION, sourcePacket=child, sourcePacketSha256=access['input_sha256'],
                             access=access, accessSha256=stamp(access), sources=list(sources.values())))

    return branch
