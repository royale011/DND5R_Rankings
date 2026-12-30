"""An explicit initial growth history for one authenticated XPHB base Bard.

Each chronological row has exactly ``bardLevel``, ``add`` and ``replace``.
``add`` contains exact Name|Source UIDs for the printed capacity increase;
``replace`` is empty or [{"remove": oldUID, "add": newUID}].  It replaces one
previously owned ordinary position, never a feat/cantrip/always-prepared grant.
The complete ``prepared`` name list must equal the history's final choices.

This creates a separate pre-briefing initial build, not a live level-up API,
rest window, alternate Actor, history rewrite or a sampling distribution.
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

EDITION = 'adventure-initial-bard-growth-v1'
FEATURE_HASHES = {
    'Spellcasting': '6a50a4c40f5583998f68b20dd2d8f0a748fd9f7beb04b9ac4ddd32321319d74e',
    'Magical Secrets': '1c8e20655419010bd7ff40704aa4bd8691123ca48f32faaf09bfdd13fa3432e2',
    'Words of Creation': '9301c0809b6196c0e2f5379472287c85334672ef77a581f1ca6a732e4ba81634',
}
PREPARED = [4, 5, 6, 7, 9, 10, 11, 12, 14, 15, 16, 16, 17, 17, 18, 18, 19, 20, 21, 22]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def _projection(level, opts):
    # As for Wizard, authenticate independently of mutable caller caches.
    code = ('import json,sys; from strength.adventure.source_access import build; '
            'from strength.function.core import packed; '
            'print(packed(build("Bard",int(sys.argv[1]),**json.loads(sys.argv[2]))))')
    raw = subprocess.check_output([sys.executable, '-B', '-c', code, str(level), json.dumps(opts)],
        cwd=ROOT, env={**os.environ, 'DND5R_SOURCE_ONLY_ROSTER':'1', 'PYTHONHASHSEED':'0',
                      'PYTHONIOENCODING':'utf-8'})
    return json.loads(raw)


def _rules(access, profile, public):
    cls, ref = public.class_entry('Bard', 'XPHB')
    require(access['classRef'] == access['subjectRef'] == ref and access['cardWitness'],
            'not the authenticated base Bard Card')
    level = profile['level']
    features = {}
    for name, minimum in [('Spellcasting',1), ('Magical Secrets',10), ('Words of Creation',20)]:
        if level < minimum:
            continue
        f = public.class_feature(cls, name, level)
        require(f and stamp(public.at(f['path'],f['pointer'])[0]) == FEATURE_HASHES[name],
                'review changed Bard '+name+' rule')
        features[name] = f
    require(cls['preparedSpellsProgression'] == PREPARED and cls['preparedSpellsChange'] == 'level',
            'review changed Bard preparation progression/window')
    [(i,t)] = [(i,t) for i,t in enumerate(cls['classTableGroups']) if t.get('title') == 'Spell Slots per Spell Level']
    slots = t['rowsSpellProgression']
    require(t['colLabels'] == ['{@filter %d|spells|level=%d|class=bard}' % (r,r) for r in range(1,10)] and
            len(slots) == 20 and all(len(row)==9 and all(type(v) is int and v>=0 for v in row) for row in slots),
            'review changed Bard slot table')
    require(slots[level-1] == profile['slots'], 'profile does not have its actual class slots')
    limit = PREPARED[level-1]
    old = profile['releasable']
    require(type(profile['prepCapacity']) is int and profile['prepCapacity'] == limit == access['occupancy']['rulePreparationLimit'] and
            len(old) == len(set(old)) == limit and set(old) == set(access['learnedSlots']) == set(access['selectedBuild']['selected']),
            'unresolved original ordinary learning positions; not vacant slots')
    def field(suffix):return public.at(ref['path'],ref['pointer']+'/'+suffix)[1]
    return slots, limit, dict(features=features, classRef=ref,
        progressionRef=field('preparedSpellsProgression'), slotsRef=field(f'classTableGroups/{i}/rowsSpellProgression'),
        preparationRef=field(f'preparedSpellsProgression/{level-1}'),
        alwaysPreparedRef=public.always_prepared_rule())


def _choice(uid, level, slots, access, world):
    require(type(uid) is str and uid.count('|') == 1, 'expected exact canonical Name|Source')
    name, source = uid.split('|')
    printed, membership, spell = access['prints'].get(name), access['membershipEvidence'].get(name), world['spells'].get(name)
    require(printed and membership and spell and printed['source'] == source == spell['source'] and
            printed['rank'] == spell['level'] and not spell.get('permissionBooks') and
            membership['classRef'] == access['classRef'] and membership['spellRef'] == printed['sourceRef'] and
            membership['membershipRef'] == access['inventory'].get(name),
            'not an admitted source-qualified Bard printing: '+uid)
    raw = party_edition.read_ref(printed['sourceRef'])
    require(uid == raw['name']+'|'+raw['source'] and raw['level'] == printed['rank'] and
            not (raw.get('isReprinted') or raw.get('reprintedAs')), 'noncanonical/unavailable printing: '+uid)
    rank = printed['rank']
    require(type(rank) is int and 1 <= rank <= 9 and slots[level-1][rank-1] > 0,
            f'{uid}: not an eligible level1+ spell at Bard level {level}')
    owner = membership.get('owner')
    require(owner in (['Bard'] if level < 10 else ['Bard','Cleric','Druid','Wizard']),
            'Magical Secrets is not available for that acquisition event/list')
    # The qualified reference and raw owner, not a sourceId string or a user
    # claim, identify the list. Legacy-print cases keep their original proof.
    source_owner = party_edition.read_ref(membership['membershipRef'])
    require((source_owner.get('name'), source_owner.get('source')) == (owner,membership.get('ownerSource')) and
            membership['ownerSource'] in ['XPHB','PHB'], 'unbound list owner')
    return dict(uid=uid, name=name, rank=rank, membershipEvidence=membership,
                selectionRule='Spellcasting' if owner=='Bard' else 'Magical Secrets')


def _history(growth, level, slots, access, world):
    require(type(growth) is list and len(growth) == level, 'provide one chronological row for every Bard level')
    owned, journal = {}, []
    for offset, row in enumerate(growth):
        lv = offset+1
        require(type(row) is dict and row.keys() == {'bardLevel','add','replace'} and
                type(row['bardLevel']) is int and row['bardLevel'] == lv, 'wrong, skipped or extra Bard-level row')
        allowance = PREPARED[offset] - (PREPARED[offset-1] if offset else 0)
        require(type(row['add']) is list and len(row['add']) == allowance,
                f'Bard level {lv} requires exactly {allowance} new choices')
        require(type(row['replace']) is list and len(row['replace']) <= (1 if offset else 0),
                'at most one ordinary replacement per Bard level after initial acquisition')
        before = [s['uid'] for _,s in sorted(owned.items())]
        replacements = []
        for change in row['replace']:
            require(type(change) is dict and change.keys() == {'remove','add'} and type(change['remove']) is str,
                    'replacement needs only exact remove/add UIDs')
            previous = next((s for s in owned.values() if s['uid'] == change['remove']),None)
            require(previous is not None, 'outgoing spell is not a previously paid ordinary position')
            new = _choice(change['add'],lv,slots,access,world)
            require(new['name'] != previous['name'], 'replacement must be a different spell')
            del owned[previous['name']]
            replacements.append(dict(removed=previous, chosen=new))
        additions = [_choice(uid,lv,slots,access,world) for uid in row['add']]
        incoming = additions+[x['chosen'] for x in replacements]
        require(len({s['name'] for s in incoming}) == len(incoming) and not set(owned).intersection(s['name'] for s in incoming),
                'duplicate ordinary spell identity')
        owned.update((s['name'],s) for s in incoming)
        require(len(owned) == PREPARED[offset], 'history does not preserve actual ordinary positions')
        journal.append(dict(bardLevel=lv, newAllowance=allowance, replacementAllowance=1 if offset else 0,
            slots=slots[offset], before=before, added=additions, replaced=replacements,
            after=[s['uid'] for _,s in sorted(owned.items())]))
    return owned, journal


def _project(profile, access, ordinary, rules):
    p,a = deepcopy((profile,access))
    old = set(a['learnedSlots']);plan=a['planner'];old_known=set(p['known'])
    # Other grants and their prices/choices are preserved, even if unresolved.
    independent = {g['resource'] for g in plan['grants']
                   if a['grantBasis'][g['id']] != 'paid-selection' and g['acquisition']=='acquired'} & old_known
    known = (old_known-old) | independent | set(plan['alwaysPrepared']) | set(ordinary)
    p.update(known=sorted(known),releasable=sorted(ordinary))
    if 'Find Familiar' in old and 'Find Familiar' not in known:
        p['taskPermissions']['familiar']=False
    # Granting permission to cast is not an actually conjured familiar or any
    # other effect; adding a spell does not switch legacy task flags on.
    grants=[g for g in plan['grants'] if a['grantBasis'][g['id']]!='paid-selection']
    bases={g['id']:a['grantBasis'][g['id']] for g in grants}
    for name in sorted(ordinary):
        gid=packed(['paid-selection','prepared',name])
        grants.append(dict(id=gid,resource=name,route='prepared',acquisition='acquired',sourceRef=a['classRef']))
        bases[gid]='paid-selection'
    independent_fixed=[]
    if p['level']==20:
        # Preserve the actual base feature as a distinct source, not two free
        # ordinary acquisitions. Its transaction/effect remains a visible gap.
        ref=rules['features']['Words of Creation']
        for name in ['Power Word Heal','Power Word Kill']:
            require(name in old_known, 'original Bard20 lacks the expected Words of Creation declaration')
            gid=packed(['bard-words-of-creation','prepared',name])
            expected=dict(id=gid,resource=name,route='prepared',acquisition='acquired',sourceRef=ref)
            require([g for g in grants if g['id']==gid] == [expected] and bases.get(gid)=='bard-words-of-creation',
                    'missing or duplicate authenticated Words of Creation')
            independent_fixed.append(dict(resource=name,sourceRef=ref,alwaysPrepared=True,
                ordinaryPositionSpent=name in ordinary,payment='unbound',effect='unbound'))
            a['gaps'].append(dict(basis='bard-words-of-creation',resource=name,sourceRef=ref,
                reason='independent fixed preparation retained; transaction and double-target effect not connected in this slice'))
        plan['alwaysPrepared']=sorted(set(plan['alwaysPrepared'])|{'Power Word Heal','Power Word Kill'})
    plan['grants']=grants
    # In the existing runtime schema these learned choices are fixed during a
    # day. No rest-changeable ordinary lane or book is fabricated for Bard.
    plan['profile'].update(known=sorted((set(plan['profile']['known'])-old)|set(ordinary)),
        releasable=[],prepCapacity=0,fullLongPreparation=False)
    a.update(profile_sha256=stamp(p),grantBasis=bases,learnedSlots=sorted(ordinary),cardWitness=None)
    a['selectedBuild']['selected']=sorted(ordinary)
    a['occupancy'].update(unrepresented=0,confirmedVacancies=0,vacancyRuleRef=None)
    return p,a,independent_fixed


def select_base(packet, family, alternative):
    require(type(packet) is dict and packet.get('identity')=='Bard','requires an actual BASE Bard packet')
    packet=json.loads(packed(packet))
    level=packet.get('level')
    require(type(level) is int and 1<=level<=20,'Bard level must be an actual integer1..20')
    require(all(type(k) is int and k>=0 for k in [family,alternative]),'nonnegative exact selection indices required')
    opts={k:packet[k] for k in ['window','stock','variant','paid']}
    require(opts['variant']=='same' and opts['paid'] is False and all(type(opts[k]) is int and 0<=opts[k]<4 for k in ['window','stock']),
            'not an offered base Bard request')
    projection=_projection(level,opts)
    require(family<len(projection['profiles']) and alternative<len(projection['profiles'][family]['alternatives']), 'no such source alternative')
    pick=f"Bard:{level}:{opts['window']}:{opts['stock']}:{family}:{alternative}"
    sel=party_edition.join(pick,packet,projection);p,a=sel.pop('profile'),sel.pop('access')
    require(p['cls']=='Bard' and not p.get('short') and not p.get('publication') and not p.get('named'),
            'subclass or special source histories are not bound here')
    public=AccessSources();slots,limit,rules=_rules(a,p,public)
    sources={s['sourceId']:s for s in projection['sources']};sources.update(public.refs)
    parent=dict(**sel,pick=pick,inputEdition=packet['input_edition'],projectionEdition=projection['edition'],
        profileSha256=stamp(p),accessSha256=stamp(a),cardWitness=a['cardWitness'],
        projectionProducerSha256=projection['projection_sha256'],evidenceSha256=projection['evidence_sha256'],cardEvidenceSha256=projection['card_evidence_sha256'])
    producer=pathref(__file__,'select_base')

    def branch(*, growth, prepared):
        ordinary,journal=_history(growth,level,slots,a,packet['world'])
        require(type(prepared) is list and all(type(n) is str for n in prepared) and
                len(prepared)==len(set(prepared))==limit and set(prepared)==set(ordinary),
                'prepared must equal the complete final ordinary growth choices; no separate free reselection')
        profile,access,independent_fixed=_project(p,a,ordinary,rules)
        child=dict(edition=EDITION,phase='initial-build-before-briefing',parent=parent,producer=producer,
            familyWeight=sel['familyWeight'],profile=profile,rules=rules,journal=journal,ordinaryPrepared=sorted(ordinary),
            independentFixed=independent_fixed,acquisition_search_complete=False,
            bounds='Initial ordinary base-Bard history only; no live level-up/rest change, subclass/origin reselection, effect or rank claim. Independent original grants and gaps persist.')
        access['input_sha256']=stamp(child)
        return deepcopy(dict(edition=EDITION,sourcePacket=child,sourcePacketSha256=access['input_sha256'],
            access=access,accessSha256=stamp(access),sources=list(sources.values())))
    return branch
