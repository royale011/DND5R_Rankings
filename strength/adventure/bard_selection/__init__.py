"""Conditional candidate histories; native bard_growth remains the authority.

This module neither selects a population probability nor changes a live Actor.
The optional Cold builder delegates the exact initial history to party_edition.
"""
from copy import deepcopy
from datetime import date
import json
import hashlib
from pathlib import Path

from .. import bard_growth, inputs, party_edition, source_access
from ..module_loot_review import Sources, at, encoded

HERE = Path(__file__).resolve().parent
AS_OF = '2026-12-11'


class CandidateGap(ValueError):
    """A candidate condition is not authenticated; no runtime permission."""


def catalogue():
    return json.loads((HERE / 'candidates.json').read_text())


def candidate(identity):
    rows = [r for r in catalogue()['candidates'] if r['id'] == identity]
    if len(rows) != 1:
        raise ValueError('unknown conditional candidate')
    return deepcopy(rows[0])


def request(identity, level):
    if type(level) is not int or not 1 <= level <= 20:
        raise ValueError('actual integer Bard level1..20 required')
    growth = candidate(identity)['growth'][:level]
    names = set()
    for row in growth:
        for change in row['replace']:
            if change['remove'] not in names:
                raise ValueError('candidate replaces an unowned ordinary selection')
            names.remove(change['remove'])
            names.add(change['add'])
        names.update(row['add'])
    return {'growth': growth, 'prepared': sorted(uid.split('|')[0] for uid in names)}


def exact_pick(identity, level):
    request(identity, level)  # reject bool/out-of-range before choosing a family
    row = candidate(identity)
    family = 2 if row['family'] == 'evocation-adept-at8' and level >= 8 else 0
    return f'Bard:{level}:0:0:{family}:0'


def verify_sources():
    evidence = json.loads((HERE / 'source-evidence.json').read_text())
    sources = Sources(party_edition.ROOT, evidence['sourceCommit'])
    actual = {}
    for identity, pin in evidence['pins'].items():
        document = sources.read(pin['path'])
        actual[identity] = at(document, pin['pointer'])
        if sources.document_hashes[pin['path']] != pin['documentSha256'] or hashlib.sha256(
                encoded(actual[identity])).hexdigest() != pin['objectSha256']:
            raise CandidateGap('candidate source pin changed; reread before compiling')
    for book, meta in evidence['publications'].items():
        raw = actual[meta['sourceRef']]
        if (raw['id'], raw['name'], raw['published']) != (book, meta['name'], meta['generalRelease']):
            raise CandidateGap('publication metadata differs from its actual source')
    for uid, meta in evidence['spells'].items():
        raw = actual[meta['sourceRef']]
        if raw['name']+'|'+raw['source'] != uid or any(raw[k] != meta[k] for k in
                ('level', 'school', 'time', 'components', 'duration')) or raw.get('meta', {}).get('ritual', False) != meta['ritual']:
            raise CandidateGap('candidate spell metadata differs from its actual printing')
    return evidence


def _conditions(row, allowed_books, as_of):
    if type(allowed_books) not in (list, tuple, set, frozenset) or any(type(x) is not str for x in allowed_books):
        raise CandidateGap('explicit admitted book set required; publication is not table authorization')
    if not set(row['requiredBooks']) <= set(allowed_books):
        raise CandidateGap('this candidate requires explicitly admitted books: ' + ', '.join(row['requiredBooks']))
    try:
        when = date.fromisoformat(as_of)
    except (TypeError, ValueError):
        raise ValueError('explicit ISO evaluation date required') from None
    # This slice models current, post-general-release initial builds. An earlier
    # legitimate acquisition is not declared illegal; it needs its own evidence.
    sources = verify_sources()
    release = {book: date.fromisoformat(value['generalRelease']) for book, value in sources['publications'].items()}
    if any(when < release[book] for book in row['requiredBooks']):
        raise CandidateGap('earlier source access is not authenticated by this candidate slice')


def verified_feat_grants(access, level):
    """Authenticate this base Bard's original feat separately from the capstone."""
    feats, words = [], set()
    assigned = {g['id']: g for g in access['planner']['grants'] if g['acquisition']=='acquired'}
    for gid, evidence in access['featureEvidence'].items():
        basis = access['grantBasis'].get(gid)
        grant = assigned.get(gid)
        if not grant:
            raise CandidateGap('evidence without an original grant')
        if basis=='evocation-adept-always':
            feats.append(evidence)
        elif basis=='bard-words-of-creation':
            if (level!=20 or evidence.get('unlockedAt')!=20 or
                    evidence.get('featureRef')!=grant['sourceRef'] or
                    party_edition.read_ref(grant['sourceRef']).get('name')!='Words of Creation' or
                    grant['resource'] in words):
                raise CandidateGap('invalid Words of Creation evidence')
            words.add(grant['resource'])
        else:
            raise CandidateGap('unreviewed independent original grant')
    if words!=({'Power Word Heal','Power Word Kill'} if level==20 else set()):
        raise CandidateGap('missing Words of Creation grant')
    if any(access['grantBasis'][gid] in ('evocation-adept-always','bard-words-of-creation')
           and gid not in access['featureEvidence'] for gid in assigned):
        raise CandidateGap('missing independent original evidence')
    return feats


def certify(identity, level=20, *, allowed_books, as_of=AS_OF):
    row = candidate(identity)
    _conditions(row, allowed_books, as_of)
    pick = exact_pick(identity, level)
    family = int(pick.split(':')[4])
    packet, access = inputs.produce('Bard', level), source_access.build('Bard', level)
    original = party_edition.join(pick, packet, access)
    evidence = verified_feat_grants(original['access'],level)
    if row['family'] == 'evocation-adept-at8' and level >= 8:
        if not evidence or any(e.get('featAt') != 8 or e.get('featAtAlternatives') != [8] or
                               party_edition.read_ref(e['featRef']).get('source') != 'AU' for e in evidence):
            raise CandidateGap('original source no longer proves this exact paid featAt=8 branch')
    elif evidence:
        raise CandidateGap('this candidate has not reviewed a changed independent original grant')
    result = bard_growth.select_base(packet, family, 0)(**request(identity, level))
    return {'candidate': identity, 'pick': pick, 'asOf': as_of,
            'allowedBooks': sorted(set(allowed_books)), 'original': original, 'result': result,
            'condition': row['condition'], 'conditionsExecutionBound': False,
            'populationProbability': None, 'rankingEligible': False,
            'scope': 'Authenticated initial ordinary history; existing grants/costs preserved, not live level-up or target effects.'}


def build(work, identity, levels=(10, 20), *, allowed_books, as_of=AS_OF):
    """Build the existing real source Actor branch; never replace its IO."""
    if not isinstance(levels, (list, tuple)) or not levels or len(set(levels)) != len(levels):
        raise ValueError('distinct explicit levels required')
    rows = [certify(identity, level, allowed_books=allowed_books, as_of=as_of) for level in levels]
    picks = [r['pick'] for r in rows]
    return party_edition.build(work, picks,
        growth_choices={pick: request(identity, level) for pick, level in zip(picks, levels, strict=True)})


def comparison():
    """Choice timing/counts, not utility values, effects or population weights."""
    evidence = verify_sources()
    reports = []
    for row in catalogue()['candidates']:
        certified = certify(row['id'],20,allowed_books=row['requiredBooks'])
        child = certified['result']['sourcePacket']
        first, levels = {}, []
        for entry in child['journal']:
            for uid in entry['after']:
                first.setdefault(uid,entry['bardLevel'])
            levels.append({'bardLevel':entry['bardLevel'], 'ordinaryCount':len(entry['after']),
                'newAllowance':entry['newAllowance'], 'replacementAllowance':entry['replacementAllowance'],
                'added':[{'uid':x['uid'],'rank':x['rank'],'selectionRule':x['selectionRule']} for x in entry['added']],
                'replaced':[{'removed':x['removed']['uid'],'chosen':x['chosen']['uid'],'rank':x['chosen']['rank'],
                             'selectionRule':x['chosen']['selectionRule']} for x in entry['replaced']],
                'ordinaryPrepared':entry['after']})
        fixed = {'Power Word Heal|XPHB':20,'Power Word Kill|XPHB':20}
        if row['family']=='evocation-adept-at8':
            # All five actual original grants come from the same proved featAt8.
            # Their first availability still waits for the printed slot level.
            access=certified['original']['access']
            for grant in access['planner']['grants']:
                if access['grantBasis'][grant['id']]!='evocation-adept-always' or grant['acquisition']!='acquired':
                    continue
                uid=grant['resource']+'|XPHB';rank=evidence['spells'][uid]['level']
                fixed[uid]=next(e['bardLevel'] for e in child['journal'] if e['bardLevel']>=8 and e['slots'][rank-1]>0)
        reports.append({'id':row['id'],'label':row['label'],'condition':row['condition'],
            'conditionExecutionBound':False,'pickAt20':certified['pick'],'admittedBooks':row['requiredBooks'],
            'originalProfileSha256':child['parent']['profileSha256'],
            'sourcePacketSha256':certified['result']['sourcePacketSha256'],
            'originalStatModifiers':certified['original']['profile']['stat'],
            'originalFamilyWeightPreserved':child['familyWeight'],'populationWeightUsed':None,
            'firstOrdinarySelection':first,'firstIndependentGrant':fixed,'levels':levels,
            'level20FixedSourceTransaction':child['independentFixed']})
    comparisons = {}
    for spell in ['Prayer of Healing','Shield','Counterspell','Wall of Force','Mass Suggestion','Forcecage','Contingency','Revivify','Maze']:
        uid=spell+'|XPHB';comparisons[uid]={}
        for row in reports:
            ordinary=row['firstOrdinarySelection'].get(uid);independent=row['firstIndependentGrant'].get(uid)
            comparisons[uid][row['id']]={'ordinary':ordinary,'independent':independent,
                'firstAvailableByChoice':min(n for n in (ordinary,independent) if n is not None) if ordinary is not None or independent is not None else None}
    return {'schema':1,'asOf':AS_OF,'scope':'Conditional acquisition timing and ordinary opportunity budgets only',
            'probabilityModel':None,'rankingEligible':False,'spellEffectsExecuted':False,
            'sourceCommit':evidence['sourceCommit'],'routes':reports,'timingComparisons':comparisons,
            'unknown':['Teammate availability/cooperation is a declared planning condition, not an executed communication/party effect.',
                       'Unrecorded backgrounds, origins, subclass grants, actual live level-up and full spell effects remain outside this slice.',
                       'Words of Creation is independently prepared but its feature-specific payment/double-target effect remains a gap.']}
