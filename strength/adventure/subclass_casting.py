"""Authority-side joins for exact XPHB subclass subjects.

The projection is retained verbatim. The transaction view only binds lanes for
which the selected profile, actual printing and granting feature can be joined.
No feature effect, extra use, or new build choice is simulated here.
"""
from __future__ import annotations

import re

from .source_access import stamp
from . import subclass_grants

SUBJECTS = {
    'Wizard/Evoker/XPHB': ('Wizard', 'Evoker', 'Evoker'),
    'Cleric/Life Domain/XPHB': ('Cleric', 'Life Domain', 'Life'),
    'Warlock/Fiend Patron/XPHB': ('Warlock', 'Fiend Patron', 'Fiend'),
    'Rogue/Arcane Trickster/XPHB': ('Rogue', 'Arcane Trickster', 'Arcane Trickster'),
}


def subject(identity, registry=False):
    if registry and identity in subclass_grants.SUBJECTS:
        spec = subclass_grants.SUBJECTS[identity]
        return spec.cls, spec.name, spec.short
    return SUBJECTS.get(identity)


# Reviewed operative text, independent of projection and build labels.
RULES = {
    ('Wizard', 'Spellcasting'): '2f0350eda0026fba67824c6b06ffd45cec7872c00504a6534cd522ce2dbc400a',
    ('Wizard', 'Ritual Adept'): 'b7cf0306cf62e7e8a4fc5597e90fe17cb16ad0a71411c8e6137d913aa35eb4be',
    ('Wizard', 'Memorize Spell'): '7d0ba185c6b0bea5f6a099523193a37b24a1bdc46e70e60ca6304d3d803d8e60',
    ('Cleric', 'Spellcasting'): 'cbe89777eb3ca411a578204db8d8a2f734cab84c3862e05a6400b81e1f561028',
    ('Cleric', 'Life Domain Spells'): 'f89d7852c785d5d34f766a753bbd72fe86926cb9358adaedd59518414f104d17',
    ('Warlock', 'Pact Magic'): 'e0ec838d7b93a8273476dc83cc000d359ff01f25a9d4c5bdfe5748456dca09cb',
    ('Warlock', 'Fiend Spells'): '0c26e75692414eee8b573aeecc09c770db420305ec18641d53605aa6ec82e616',
    ('Warlock', 'Contact Patron'): '19a5a473be57a9c39ffc09954797030d2bff39b7b5629ef34db45897b782f29a',
    ('Warlock', 'Mystic Arcanum'): '3e98fc55abca8eefa4d7486a3ca8f9283d1e8fe82a3f9186ae9045ed08c15056',
    ('Rogue', 'Spellcasting'): 'b362131c5db33d8c6c9884cb09198a6374ff9942f2de86871537e844425c3a31',
    ('Sorcerer', 'Spellcasting'): 'c1563a096150bbda1252564e9c3d2918885c579c3852be783c325c1009b71cf7',
}
BOOK = '5etools-src/data/book/book-xphb.json'
RITUAL = '/bookData/0/data/7/entries/3/entries/1/entries/2/entries/1/items/1'


def _api():
    # Import lazily: the base party producer also imports this helper.
    from . import party_edition
    return party_edition


def _entries(node):
    if isinstance(node, dict):
        if node.get('type') == 'refSubclassFeature':
            yield node['subclassFeature']
        yield from _entries(node.get('entries', []))
    elif isinstance(node, list):
        for item in node:
            yield from _entries(item)


def ancestry(sel):
    api = _api()
    require = api.require
    cls, name, short = subject(sel['identity'], registry=True)
    a, p, lv = sel['access'], sel['profile'], sel['level']
    path = f'5etools-src/data/class/class-{cls.lower()}.json'
    d = api.document(path)[1]

    def unique(section, predicate):
        rows = [(i, r) for i, r in enumerate(d[section]) if predicate(r)]
        require(len(rows) == 1 and '_copy' not in rows[0][1], 'expected one direct XPHB '+section+' row')
        i, r = rows[0]
        return r, api.source_ref(path, f'/{section}/{i}', r)

    base, bref = unique('class', lambda r: (r['name'], r['source']) == (cls, 'XPHB'))
    sub, sref = unique('subclass', lambda r: (r['name'], r['source'], r['className'], r['classSource']) ==
                       (name, 'XPHB', cls, 'XPHB'))
    require(api.same(a.get('classRef'), bref) and api.same(a.get('subjectRef'), sref) and
            not any(k in a for k in ('mapping', 'subjectComposition', 'classComposition')) and
            all(a[k].get('visibility') == 'public' for k in ('classRef', 'subjectRef')) and
            base['edition'] == sub['edition'] == 'one' and sub['shortName'] == short,
            'projection is not the verified XPHB subclass of '+cls)
    # Keep the canonical manifest identities after matching actual source bytes.
    bref, sref = a['classRef'], a['subjectRef']
    if sel['identity'] in subclass_grants.SUBJECTS:
        subclass_grants.check_subject(sel['identity'], sref)
    markers = {int(row['classFeature'].split('|')[3]):row['classFeature'] for row in base['classFeatures']
               if isinstance(row, dict) and row.get('gainSubclassFeature') is True}
    acquired = min(markers)
    require(markers[acquired] == f'{cls} Subclass|{cls}|XPHB|{acquired}', 'missing XPHB subclass acquisition marker')
    marker, mref = unique('classFeature', lambda r: (r['name'], r['className'], r['classSource'], r['source'], r['level']) ==
                          (cls+' Subclass', cls, 'XPHB', 'XPHB', acquired))
    require(any(f'gain each of your subclass\'s features that are of your {cls} level or lower' in e
                for e in marker['entries'] if isinstance(e, str)), 'changed subclass acquisition rule')
    active = lv >= acquired
    require((p['cls'], p.get('short', '')) == (cls, short if active else ''), 'unmatched selected subclass profile')
    refs, visited = [], set()

    def visit(uid, parent, level=None):
        bits = uid.split('|')
        require(len(bits) in (6, 7) and bits[1:5] == [cls, 'XPHB', short, 'XPHB'] and
                (len(bits) == 6 or bits[-1] == 'XPHB') and bits[5].isdecimal(), 'foreign subclass feature UID')
        rank = int(bits[5])
        require((level is None and rank in markers or rank == level) and tuple(bits[:6]) not in visited,
                'invalid subclass feature level or cyclic/duplicate inheritance')
        visited.add(tuple(bits[:6]))
        r, ref = unique('subclassFeature', lambda x: (x['name'], x['className'], x['classSource'], x['subclassShortName'],
                         x['subclassSource'], x['level'], x['source']) == (bits[0], cls, 'XPHB', short, 'XPHB', rank, 'XPHB'))
        if rank <= lv:
            refs.append(dict(ref=ref, level=rank, parentRef=parent))
        for child in _entries(r['entries']):
            visit(child, ref, rank)

    for uid in sub['subclassFeatures']:
        visit(uid, sref)
    require((name, cls, 'XPHB', short, 'XPHB', str(acquired)) in visited, 'missing acquiring subclass feature')
    return dict(subjectRef=sref, baseRef=bref, acquiredAt=acquired, acquisitionRef=mref,
                active=active, activeSubclassLevel=lv if active else None, features=refs)


def compile_access(sel, idx, feature, inherited):
    api = _api()
    require, same, read = api.require, api.same, api.read_ref
    a, p, lv, sub = sel['access'], sel['profile'], sel['level'], sel['subclass']
    cls = p['cls']
    registry = sel['identity'] in subclass_grants.SUBJECTS

    def verified(ref, name):
        require(ref and stamp(read(ref)['entries']) == RULES[cls, name], 'changed operative XPHB text: '+name)
        return ref

    def owned(name):
        hits = [r['ref'] for r in sub['features'] if r['ref']['name'] == name]
        require(len(hits) == 1, 'missing selected subclass feature: '+name)
        return verified(hits[0], name)

    caster_ref = sub['baseRef']
    casting = None
    if cls != 'Rogue':
        casting = verified(inherited, 'Pact Magic' if cls == 'Warlock' else 'Spellcasting')
    elif sub['active']:
        casting = owned('Spellcasting')
        caster_ref = sub['subjectRef']
        require(read(caster_ref)['preparedSpellsChange'] == 'level', 'changed Arcane Trickster replacement timing')
    caster = read(caster_ref)

    extra = [sub['acquisitionRef'], *(r['ref'] for r in sub['features'])]

    def coordinate(path, pointer, name):
        r = api.source_ref(path, pointer, dict(name=name, source='XPHB'))
        read(r)
        extra.append(r)
        return r

    def caster_coordinate(suffix, name):
        return coordinate(caster_ref['path'], caster_ref['pointer']+suffix, name)

    slots_ref = limit_ref = cantrip_ref = None
    slots, limit, choice_cantrips = [], 0, 0
    progression = {'Wizard':'full', 'Cleric':'full', 'Warlock':'pact', 'Rogue':'1/3', 'Sorcerer':'full'}[cls] if casting else None
    ability = {'Wizard':'int', 'Cleric':'wis', 'Warlock':'cha', 'Rogue':'int', 'Sorcerer':'cha'}[cls] if casting else None
    if casting:
        require((caster['casterProgression'], caster['spellcastingAbility']) == (progression, ability), 'wrong casting progression/ability')
        if progression == 'pact':
            group = caster['classTableGroups'][0]
            row = group['rows'][lv-1]
            require(group['colLabels'][-2:] == ['Spell Slots', 'Slot Level'], 'changed Pact table')
            rank = row[-1] if isinstance(row[-1], int) else int(re.match(r'\d+', row[-1]).group())
            slots = [row[-2] if i == rank else 0 for i in range(1, 6)]
            suffix = f'/classTableGroups/0/rows/{lv-1}'
        else:
            typ = 'subclassTableGroups' if cls == 'Rogue' else 'classTableGroups'
            [(i, group)] = [(i, g) for i, g in enumerate(caster[typ]) if g.get('title') == 'Spell Slots per Spell Level']
            slots = group['rowsSpellProgression'][lv-1]
            suffix = f'/{typ}/{i}/rowsSpellProgression/{lv-1}'
        slots_ref = caster_coordinate(suffix, 'Spell slots')
        limit = caster['preparedSpellsProgression'][lv-1]
        choice_cantrips = caster['cantripProgression'][lv-1]
        limit_ref = caster_coordinate(f'/preparedSpellsProgression/{lv-1}', 'Prepared Spells')
        cantrip_ref = caster_coordinate(f'/cantripProgression/{lv-1}', 'Chosen Cantrips')
        stat = p['stat'][('str', 'dex', 'con', 'int', 'wis', 'cha').index(ability)]
        require(p['prime'] == stat and p['dc'] == 8 + p['pb'] + stat, 'selected build has wrong XPHB spellcasting ability')
    require(list(p['slots']) == slots, 'selected slot stock differs from operative XPHB table')
    sub['casting'] = dict(featureRef=casting, progression=progression, ability=ability, slotsRef=slots_ref,
                          preparationLimitRef=limit_ref, cantripChoiceLimit=choice_cantrips, cantripLimitRef=cantrip_ref)
    top = max((i for i, count in enumerate(slots, 1) if count), default=0)
    require(p['prepCapacity'] <= limit, 'reported selection exceeds printed preparation limit')
    selected = set(a['selectedBuild']['selected'])
    require(set(p['releasable']) == selected and len(selected) <= limit and selected <= set(p['known']),
            'different selected ordinary/learned positions')

    grants, bases, rules, gaps, evidence = [], {}, {}, [], {}
    ritual_ref = None

    def gap(reason, n, ref, witness=None):
        gaps.append(dict(reason=reason, resource=n, sourceRef=ref, grant=None, **(dict(evidence=witness) if witness else {})))

    def printing(n):
        native, pr = idx.get(n), a['prints'].get(n)
        if native and pr and same(pr['sourceRef'], native['ref']) and pr['rank'] == native['level'] and pr['source'] == 'XPHB':
            return native
        return None

    def grant(n, basis, ref, *, route='prepared', families=('slot', 'ritual'), acquisition='acquired', witness=None):
        nonlocal ritual_ref
        gid = api.packed([basis, route, n])
        api.require(gid not in bases, 'duplicate transaction grant: '+gid)
        g = dict(id=gid, resource=n, route=route, acquisition=acquisition, sourceRef=ref)
        if route == 'book-ritual':
            g['book'] = 'longBook'
        grants.append(g)
        bases[gid] = basis
        if families is not None:
            families = [r for r in families if r != 'ritual' or idx[n].get('meta', {}).get('ritual')]
            if 'ritual' in families and route == 'prepared':
                if not ritual_ref:
                    ritual_ref = coordinate(BOOK, RITUAL, 'Rituals')
                    text = read(ritual_ref)['entry']
                    require(all(x in text for x in ('10 minutes longer', "doesn't expend a spell slot", 'must have it prepared')),
                            'changed XPHB ordinary ritual rule')
                witness = dict(witness or {}, ritualRef=ritual_ref)
            rules[gid] = dict(basis=basis, families=families, ruleRef=ref, printRef=idx[n]['ref'])
        if witness:
            evidence[gid] = witness
        return gid

    def exact_member(n, owner):
        path = '5etools-src/data/spells/sources.json'
        rows = api.document(path)[1]['XPHB'].get(n, {}).get('class', [])
        hits = [i for i, r in enumerate(rows) if (r['name'], r['source']) == (owner, 'XPHB')]
        if len(hits) != 1:
            return None
        escaped = n.replace('~', '~0').replace('/', '~1')
        return coordinate(path, f'/XPHB/{escaped}/class/{hits[0]}', owner+' list membership')

    always, ordinary, fixed, book, learned, arc, cantrips = set(), set(), set(), set(), set(), set(), set()
    blocked_slots = set()
    projected = {}
    for g in a['planner']['grants']:
        key = (a['grantBasis'][g['id']], g['resource'])
        require(not registry or key not in projected, 'duplicate projected authorization')
        projected[key] = g

    def projected_grant(basis, n, route, acquisition, ref):
        g = projected.get((basis, n))
        return g and (g['route'], g['acquisition']) == (route, acquisition) and same(g['sourceRef'], ref)

    domain_rule = {'Cleric':'Life Domain Spells', 'Warlock':'Fiend Spells'}.get(cls)
    if registry:
        canon = {n.casefold():n for n in idx}
        require(len(canon) == len(idx), 'ambiguous spell name in XPHB')
        for entry in subclass_grants.compile_registry(sel['identity'], sub, lv):
            ref = entry.feature_ref
            n = canon.get(entry.key)
            witness = dict(unlockedAt=entry.level, castingRef=casting, subjectRef=sub['subjectRef'],
                           textRef=coordinate(ref['path'], entry.text_pointer, 'Granting rule text'),
                           uidRef=coordinate(ref['path'], entry.uid_pointer, 'Typed spell UID'))
            basis = entry.projected_basis
            route = 'prepared' if basis == 'always' else 'direct'
            joined = (n in p['known'] and projected_grant(basis, n, route, 'acquired', a['subjectRef']) and
                      (basis != 'always' or n in a['planner']['alwaysPrepared']) and printing(n) and
                      (idx[n]['level'] == 0 if entry.cantrip else 0 < idx[n]['level'] <= top))
            if entry.blocked:
                gap(entry.blocked, n, ref, witness)
                if ref['name'] == 'Spell Breaker' and n is not None:
                    blocked_slots.add(n)
            if not joined:
                gap('registry position lacks a joined selected history or exact printing', n, ref, witness)
                continue
            if entry.blocked:
                grant(n, 'subclass-unresolved', ref, acquisition='eligible', families=None, witness=witness)
            elif entry.cantrip:
                cantrips.add(n)
                grant(n, 'subclass-cantrip', ref, route='direct', families=('cantrip',), witness=witness)
            else:
                always.add(n)
                grant(n, 'subclass-always', ref, witness=witness)
    elif sub['active'] and domain_rule:
        ref = owned(domain_rule)
        [table] = [e for e in read(ref)['entries'] if isinstance(e, dict) and e.get('type') == 'table']
        [additional] = read(sub['subjectRef'])['additionalSpells']
        printed = {level:re.findall(r'\{@spell ([^|}]+)\|([^}]+)\}', spells) for level, spells in table['rows']}
        require({l:[f'{n}|{src}'.casefold() for n, src in spells] for l, spells in printed.items()} == additional['prepared'],
                'subclass spell table and additionalSpells disagree')
        for level, spells in printed.items():
            if int(level) > lv:
                continue
            for n, src in spells:
                if (projected_grant('always', n, 'prepared', 'acquired', a['subjectRef']) and n in p['known'] and
                        n in a['planner']['alwaysPrepared'] and src == 'XPHB' and printing(n) and 0 < idx[n]['level'] <= top):
                    always.add(n)
                    grant(n, 'subclass-always', ref, witness=dict(unlockedAt=int(level), castingRef=casting, subjectRef=sub['subjectRef']))
                else:
                    gap('always-prepared table row lacks a joined selection/printing', n, ref)

    if cls == 'Warlock' and lv >= 9 and 'Contact Other Plane' in p['known']:
        n = 'Contact Other Plane'
        ref = verified(feature('Contact Patron', 9), 'Contact Patron')
        if projected_grant('free-use', n, 'direct', 'acquired', a['subjectRef']) and printing(n) and top >= idx[n]['level']:
            always.add(n)
            grant(n, 'always', ref, witness=dict(castingRef=casting))
            gap('Contact Patron free use and automatic save are not implemented', n, ref)
        else:
            gap('Contact Patron position lacks a joined selection/printing', n, ref)

    for n, ref in a['inventory'].items():
        native = printing(n)
        if not native or not api.membership_rule(a, n, native, casting, None):
            continue
        rank = native['level']
        if not 0 <= rank <= top:
            continue
        if cls == 'Cleric' and rank:
            if not projected_grant('class-list', n, 'prepared', 'class-list', ref):
                continue
            # Keep list evidence for DI, but don't claim ordinary slot access
            # from the list when this spell is prepared only by the domain.
            paid = n in selected and (registry or n not in always)
            gid = grant(n, 'class-list', ref, families=('slot', 'ritual') if paid or n not in always else (),
                        acquisition='class-list', witness=a['membershipEvidence'][n])
            rules[gid]['ruleRef'] = casting
            if paid:
                ordinary.add(n)
                if n in always:
                    rules[gid]['ordinaryOnly'] = True
        else:
            grant(n, 'elective', ref, route='prepared' if rank else 'direct', families=None, acquisition='eligible')
        if cls in ('Warlock', 'Sorcerer') and n in selected and rank and n in a['learnedSlots']:
            # A paid overlap may lack a projected paid grant precisely because
            # the projection collapses always-prepared and paid preparation.
            if projected_grant('paid-selection', n, 'prepared', 'acquired', a['subjectRef']) or (registry and n in always):
                learned.add(n)
                if registry or n not in always:
                    fixed.add(n)
                    grant(n, 'paid-selection', casting, witness=a['membershipEvidence'][n])

    if cls == 'Wizard':
        # These are represented book positions, not eligible-list, free-use,
        # ritual-marker, or reconstructed Savant choices. No invisible ledger.
        if lv >= 5:
            verified(feature('Memorize Spell', 5), 'Memorize Spell')
        ritual = verified(feature('Ritual Adept', 1), 'Ritual Adept')
        fields = {k:set(p[k]) for k in ('releasable', 'longBook', 'shortBook')}
        for n in sorted(set().union(*fields.values())):
            native = printing(n)
            if native and 0 < native['level'] <= top and api.membership_rule(a, n, native, casting, None):
                book.add(n)
                witness = dict(a['membershipEvidence'][n], profileFields=[k for k, names in fields.items() if n in names])
                gid = grant(n, 'spellbook', casting, families=() if n in blocked_slots else ('slot', 'ritual'), witness=witness)
                if n in selected:
                    ordinary.add(n)
                if registry and n in always:
                    rules[gid]['ordinaryOnly'] = True
                if native.get('meta', {}).get('ritual'):
                    grant(n, 'wizard-ritual', ritual, route='book-ritual', families=('ritual',), witness=witness)
            else:
                gap('represented book position lacks reviewed Wizard printing/list evidence', n, casting)
        gap('only represented Wizard book positions; no inferred growth, Savant, Mastery or Signature choices', None, casting)
    elif cls == 'Rogue' and casting:
        # source_access does not project this list/learning lane. The printed
        # subclass Spellcasting rule, not the Wizard class feature, imports it.
        path = '5etools-src/data/class/class-wizard.json'
        [(i, wizard)] = [(i, r) for i, r in enumerate(api.document(path)[1]['class'])
                          if r['name'] == 'Wizard' and r['source'] == 'XPHB' and '_copy' not in r]
        require(wizard['edition'] == 'one', 'absent XPHB Wizard list owner')
        list_ref = coordinate(path, f'/class/{i}', 'Wizard')
        for n in sorted(selected):
            native = printing(n)
            member = native and exact_member(n, 'Wizard')
            if member and 0 < native['level'] <= top:
                learned.add(n)
                fixed.add(n)
                # General ritual rule uses prepared spells; no Ritual Adept / book.
                grant(n, 'paid-selection', casting, witness=dict(membershipRef=member, listOwner='Wizard|XPHB', listClassRef=list_ref))
        uid = read(sub['subjectRef'])['additionalSpells'][0]['known'][str(sub['acquiredAt'])]
        require(uid == ['mage hand|xphb#c'], 'changed fixed Arcane Trickster cantrip')
        if (projected_grant('always', 'Mage Hand', 'prepared', 'acquired', a['subjectRef']) and
                printing('Mage Hand') and idx['Mage Hand']['level'] == 0 and 'Mage Hand' in p['known']):
            cantrips.add('Mage Hand')
            grant('Mage Hand', 'class-cantrip', casting, route='direct', families=('cantrip',))
        else:
            gap('no selected XPHB Mage Hand for the fixed subclass cantrip', 'Mage Hand', casting)

    if cls == 'Warlock' and lv >= 11:
        arcanum = verified(feature('Mystic Arcanum', 11), 'Mystic Arcanum')
        used_ranks = set()
        for n in p['arcanum']:
            native = printing(n)
            rank = native['level'] if native else 0
            member = native and exact_member(n, cls)
            if member and n in a['planner']['profile']['arcanum'] and n in p['known'] and 6 <= rank <= 9 and lv >= 2*rank-1:
                require(rank not in used_ranks, 'more than one selected arcanum of a rank')
                used_ranks.add(rank)
                arc.add(n)
                grant(n, 'fixed-arcanum', arcanum, route='direct', families=('arcanum',), witness=dict(membershipRef=member))
            else:
                gap('arcanum lacks verified selected Warlock printing/rank', n, arcanum)

    for n in sorted(selected - ordinary - learned - (set() if registry else always)):
        gap('selected position lacks a transaction-qualified printing or applicable list', n, casting or sub['subjectRef'])
    if choice_cantrips:
        gap(f'no witnessed selection for {choice_cantrips} chosen cantrips; no replacements or defaults inferred', None, casting)
    profile = dict(cls=cls, level=lv, known=sorted(ordinary | fixed), releasable=sorted(ordinary), prepCapacity=len(ordinary),
                   longBook=sorted(book), shortBook=sorted(book) if lv >= 5 else [],
                   fullLongPreparation=cls == 'Cleric', arcanum=sorted(arc), formulaBook=None)
    overlap = always & (ordinary | fixed)
    if registry and overlap:
        profile['paidOverlap'] = sorted(overlap)
    occ = dict(rulePreparationLimit=limit, reportedLimit=p['prepCapacity'], namedInterchangeable=len(ordinary),
               paidLearned=len(selected) if cls in ('Warlock', 'Rogue', 'Sorcerer') else 0, selectedPositions=sorted(selected),
               confirmedVacancies=0, vacancyRuleRef=None, unrepresented=limit-len(selected))
    # Keep the original projection and its gaps intact for replay; don't report
    # resolved positions as failures in the *derived* transaction view.
    resolved = {'chosen': ordinary | learned, 'known': ordinary | fixed | arc | cantrips | always,
                'arcanum': arc, 'ritual': {g['resource'] for g in grants if g['route'] == 'book-ritual'}}
    unresolved = [g for g in a['gaps'] if g.get('resource') not in resolved.get(g['basis'], ()) and
                  not (book and g['basis'] == 'book' and g['reason'].startswith('no bound final paid spellbook'))]
    access = dict(a, planner=dict(profile=profile, grants=grants, alwaysPrepared=sorted(always)), grantBasis=bases, gaps=unresolved,
                  representedSpellbook=sorted(book), learnedSlots=sorted(learned), classCantrips=sorted(cantrips), occupancy=occ)
    sel.update(transactionAccess=access, subclassGrantEvidence=evidence, subclassSources=extra, subclassGaps=gaps)
    return access, rules
