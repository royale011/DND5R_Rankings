"""Whole initial Spellcasting/Pact Magic cantrip selections, not rest changes.

The public input is party_edition.build(..., cantrip_choices={pick: [UID, ...]}).
_derive only receives authority products: the current strict join or the result
of replaying Wizard growth on that join. No profile, witness, capacity, grant,
rule, or hash is accepted from choices. Only the native XPHB vocabulary is
reviewed here. Eligibility is intentionally broader than this acquisition lane.
"""
from copy import deepcopy

from strength.function.core import packed
from .access_evidence import pathref
from .card_evidence import AccessSources
from .source_access import stamp
from . import party_edition as party

EDITION = 'adventure-initial-class-cantrips-v1'
BASIS = 'class-cantrip'
# Reviewed Cantrips subsections, not recommendations parsed as grants. Level
# allowances come from the *selected* class row, corroborated by its table.
SECTIONS = {
    'Wizard': '2eb9ee0e553a0530f848c1b4977c4b858ab7c5d5c0edb2d281910cb88ad4c3c5',
    'Cleric': '7d35756ed055604b6f50c2add17d444088a064347e133d30ce05b8f9bdc44998',
    'Warlock': 'e83f0e2b82bc56d91457ff919b608488ce97b29d8d7e7aa2a9da0cea65da7630',
    'Artificer': 'fc2cf2c8850c2b629e52846236888391103738aa09144151f4cfa1bbd4c3b02c',
    'Druid': '8c4686a597d01acfb125b9a5077f72db144536c15fba9b5189f718fa26b0caa0',
    'Sorcerer': '17e80a294a4ebccacf44d5bd9539ab8511d47dbfe2cf69047e169b1a25f141d8',
    'Bard': '56857e883054d216e010e2634332435843d5bcb7570c5b413f7530daef5b6245',
}
require = party.require


def _rules(public, sel):
    cls, lv, a = sel['identity'], sel['level'], sel['access']
    require(cls in SECTIONS and 1 <= lv <= 20, 'no reviewed base class cantrip progression: '+cls)
    base, ref = public.class_entry(cls, party.CLASS_SOURCE[cls])
    require(a['classRef'] == ref == a['subjectRef'], 'cantrips require the selected base class')
    feature = public.class_feature(base, 'Pact Magic' if cls == 'Warlock' else 'Spellcasting', 1)
    require(feature, 'missing active level 1 cantrip feature')
    sections = [(i,j,s) for i,e in enumerate(party.read_ref(feature)['entries']) if isinstance(e,dict)
                for j,s in enumerate(e['entries']) if isinstance(s,dict) and s.get('name') == 'Cantrips']
    require(len(sections) == 1 and stamp(sections[0][2]) == SECTIONS[cls], 'review changed Cantrips section: '+cls)
    i,j,_ = sections[0]
    section = public.at(feature['path'], feature['pointer']+f'/entries/{i}/entries/{j}')[1]
    col = '{@filter cantrips|spells|level=0|class='+cls.lower()+'}'
    cells = [f'classTableGroups/{i}/rows/{lv-1}/{j}' for i,t in enumerate(base['classTableGroups'])
             for j,label in enumerate(t['colLabels']) if label.lower() == col]
    require(len(cells) == 1, 'ambiguous Cantrips table column')
    def at(suffix):
        return public.at(ref['path'], ref['pointer']+'/'+suffix)
    count, progression = at(f'cantripProgression/{lv-1}')
    table, cell = at(cells[0])
    require(type(count) is int and count > 0 and table == count, 'inconsistent Cantrips progression')
    return dict(classRef=ref, featureRef=feature, sectionRef=section, progressionRef=progression, tableRef=cell, capacity=count)


def _origins(public, sel, world, card):
    """Describe independent origins without treating them as class list evidence."""
    a,p = sel['access'],sel['profile']
    require(not a['sheetWitness'], 'cannot separate publication cantrip origin on this branch')
    # The paid Bard producer adds these two *independent* names to known. Keep
    # their old grants and permissions unmodified; do not qualify feat casting.
    origins = {}
    if p.get('paidFeat'):
        require(sel['identity']=='Bard' and sel['paid'] and p['paidFeat']=='Fey Pact',
                'cannot separate cantrips of unreviewed paid feat: '+p['paidFeat'])
        origins = {n: dict(paidFeat=p['paidFeat'], castingBound=False) for n in ('Guidance','Druidcraft')}
    legacy = {n for n in p['known'] if world['spells'][n]['level']==0}
    require(legacy == set(a['selectedBuild']['cantrips']) == set(origins),
            'cannot separate class/independent origin for legacy cantrips: '+', '.join(sorted(legacy | origins.keys())))
    # Different low-level Cards can collapse to the very same base alternative.
    # No unique feat history is needed if there is *no represented feat or
    # named position to attribute*. This is still a rebuild of the full table,
    # not an inference of vacancies from known.
    require(card or not (legacy or p.get('evocation') or p.get('paidFeat')),
            'cannot separate feat/cantrip origin without a bound base Card: '+sel['identity'])
    for g in a['planner']['grants']:
        if a['prints'][g['resource']]['rank']==0 and g['acquisition']!='eligible':
            require(g['resource'] in origins and a['grantBasis'][g['id']]=='selected-cantrip',
                    'unreviewed independent cantrip grant: '+g['resource'])
    if sel['identity'] == 'Artificer':
        # EFA p. 8 grants this exact printing at level 1 independently of
        # the Cantrips column. The historical mending flag is not the proof.
        base = party.read_ref(a['classRef'])
        ref = public.class_feature(base, "Tinker's Magic", 1)
        require(ref and party.read_ref(ref)['entries'][:1] == ['You know the {@spell Mending|XPHB} cantrip.'],
                "review changed EFA Tinker's Magic cantrip grant")
        origins['Mending'] = dict(uid='Mending|XPHB', featureRef=ref, castingBound=False)
    return origins


def _derive(pick, sel, inp, projection, choices):
    public = AccessSources()
    rules = _rules(public, sel)
    p,a = deepcopy((sel['profile'],sel['access']))
    require(isinstance(choices,list) and len(choices)==rules['capacity'],
            f"choose exactly {rules['capacity']} initial {sel['identity']} class cantrips")
    require(all(isinstance(uid,str) and uid.count('|')==1 for uid in choices), 'expected exact Name|Source UIDs')
    require(len(set(choices))==len(choices), 'duplicate class cantrip')
    growth = sel.get('sourcePacket')  # only the party producer can supply this
    card = growth['parent']['cardWitness'] if growth else a['cardWitness']
    origins = _origins(public, sel, inp['world'], card)
    journal, names = [], []
    for uid in sorted(choices):
        n,src = uid.split('|')
        pr,w = a['prints'].get(n),inp['world']['spells'].get(n)
        require(w and w['level']==0 and w['source']==src=='XPHB' and not w.get('permissionBooks'),
                'not an available XPHB class cantrip printing: '+uid)
        require(n in a['membershipEvidence'], 'no selected base class membership for '+uid)
        require(pr and pr['rank']==0 and pr['source']==src, 'no matching cantrip printing: '+uid)
        raw = party.read_ref(pr['sourceRef'])
        require((raw['name'],raw['source'],raw['level'])==(n,src,0) and not(raw.get('isReprinted') or raw.get('reprintedAs')),
                'unavailable cantrip: '+uid)
        feature = rules['featureRef']
        require(party.membership_rule(a,n,{'ref':pr['sourceRef']},feature,None)==feature,
                'no selected base class membership for '+uid)
        # Independent knowledge neither disqualifies nor funds this position.
        gid = packed([BASIS,'direct',n])
        a['planner']['grants'].append(dict(id=gid,resource=n,route='direct',acquisition='acquired',sourceRef=feature))
        a['grantBasis'][gid] = BASIS
        journal.append(dict(uid=uid, grantId=gid, membershipEvidence=a['membershipEvidence'][n]))
        names.append(n)
    # taskCantrip in the real Actor reads p.known. The preparation planner's
    # known/releasable/book lanes do NOT acquire or prepare these spells.
    p['known'] = sorted(set(p['known']) | set(names))
    for n in ('Guidance','Mending'):
        if n == 'Guidance' and sel['identity'] == 'Warlock' and p['taskPermissions']['guidance']:
            a['gaps'].append(dict(basis='legacy-task-permission', resource=n, classRef=a['classRef'],
                                  reason='unverified legacy Guidance task flag; not proof of Tome acquisition or a casting grant'))
            continue
        p['taskPermissions'][n.lower()] = n in names or n in origins
    a['selectedBuild']['cantrips'] = sorted(set(a['selectedBuild']['cantrips']) | set(names))
    a.update(classCantrips=names, profile_sha256=stamp(p), cardWitness=None)
    parent = {k:sel[k] for k in ('sourceId','inputSha256','pointer','projectionSha256','accessPointer','producerSha256','familyWeight')}
    parent.update(pick=pick, profileSha256=stamp(sel['profile']), accessSha256=stamp(sel['access']), cardWitness=card)
    if growth:
        parent.update(sourcePacket=growth, access=sel['access'])  # independently replayable intermediate child
    child = dict(edition=EDITION, phase='initial-build-before-briefing', parent=parent, producer=pathref(__file__,'_derive'),
                 rules=rules, journal=journal, independentOrigins=origins, familyWeight=sel['familyWeight'],
                 profile=p, acquisition_search_complete=False)
    h = stamp(child)
    a['input_sha256'] = h
    return (dict(sel, profile=p, access=a, sourcePacket=child, sourceId=f'{EDITION}:{h}#/profile', pointer='/profile',
                 accessPointer='', inputSha256=h, projectionSha256=stamp(a), producerSha256=child['producer']['sha256'],
                 parentProducers=projection['producers']), list(public.refs.values()))
