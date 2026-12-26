"""Re-run two bounded native quest-team episodes, not adventure-day rankings."""
from __future__ import annotations

import argparse
from fractions import Fraction
import json
from pathlib import Path
import subprocess

from . import breach_edition, parley_edition
from .live_pilot import ROOT, sha
from .validation import digest, encode, verify_bundle

HERE = Path(__file__).resolve().parent
WORKER = HERE / 'day_evidence.mjs'
CARD_PATH = 'docs/work-notes/tier-adventure-days/cards.json'
CARD_SHA = 'cfcac7b6303d548721fbf113d8b6cb1acb270cee2ed8413bc35143107b35f565'
PRINT_PATH = 'docs/work-notes/tier-adventure-days/cards.md'
PRINT_SHA = '2ee810dc54c51d2399ade481a6b6ab59c3d666156f18c29c458325562f3c34f2'
# The original 3D and the 4B escort revision. A changed edition needs review, not
# a new hash taken from an arbitrary build that happened to run.
DAYS = {
    '3D': (breach_edition, '93ebf18d0f8bb04f7900d685b0660649b40e153b45ac775d17aecf3b5ca080e4',
           13, 161, '8941134c6ab53877959b618af3e8763ba89625bdff8c5ae35d34e55ad24209f6'),
    '4B': (parley_edition, 'c497f25ef6e62ae2198cd338b39754c3242c5d0cda46d05d248ba4463addd754',
           16, 198, 'ef4152cb463b547eef63a83f10260a3625386f4da9c5eea19e35f452899e223c'),
}
GOALS = {
    '3D': {'opener': '有效窗口内实际开启 D1 通路，护持、伤害、中断与耗时另记',
           'extraction': '四名原队员各自实际进入 D1 后回到且留在安全侧',
           'origin': '至少一名队员实际听到亚拉纳关于侵蚀源的证言',
           'seal': '最后一次全员返回后的后续轮，实际折布关闭同一条通路'},
    '4B': {'trade': '截止前由真正领袖或获完整有效授权者开放两处路障',
           'hostage': '截止前 Iri 和 Fen 都实际脱离牢房并抵达中立区',
           'truce': '双方实际维持约定范围内的停战，且次日实地检查安全'},
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def exact(x):
    return {'numerator': x.numerator, 'denominator': x.denominator}


def printed(day):
    _, _, index, line, fingerprint = DAYS[day]
    doc = (ROOT / CARD_PATH).read_bytes()
    print_doc = (ROOT / PRINT_PATH).read_bytes()
    require(sha(doc) == CARD_SHA and sha(print_doc) == PRINT_SHA, 'changed public card print')
    row = json.loads(doc)['cards'][index]
    require(digest(row) == fingerprint and str(row['tier']) + row['id'] == day, 'wrong card')
    combat = Fraction(row['combat_points'])
    civil = 100 - combat
    # Independent transcription of the divisions in combat_delivery and
    # civil_delivery, not derived from the native contract or result numbers.
    parts = ((combat/2, combat/2, civil/2, civil/2) if day == '3D'
             else (civil/4, civil/4, civil/2))
    revision = {'criteria':'3D-open-in-window-v2','criteriaSource':'strength/adventure/breach.md',
                'goal':GOALS['3D']['opener']} if day=='3D' else {}
    return dict(**revision,path=CARD_PATH, pointer=f'/cards/{index}', sha256=CARD_SHA,
                objectSha256=fingerprint, printPath=PRINT_PATH, printLine=line,
                printSha256=PRINT_SHA, row=row), dict(zip(GOALS[day], parts, strict=True))


def design(day):
    if day == '3D':
        cases = [dict(id=p, policy=p, world={'seed':2026}) for p in
                 ('protected-trip', 'without-screen', 'without-fold', 'conditional-C6')]
        return cases, [('without-screen','protected-trip','Fighter screen'),
                       ('without-fold','protected-trip','actual NPC folding')]
    base = dict(seed=417879, night='alarm', office='delegate', release='renege',
                border='outside', brief='lock', attitude='hostile', tradeTruce='keep', hostageTruce='keep')
    cases = []

    def add(id, visitor=None, horizon='end', **world):
        cases.append(dict(id=id, visitor=visitor, horizon=horizon, world={**base, **world}))

    for brief in ('lock', 'exchange'):
        for visitor in (None, 'Wizard', 'Rogue'):
            add(brief+'-'+(visitor or 'none'), visitor, brief=brief)
    add('warden-release', release='honor')
    for office in ('principal', 'claimant', 'revoked'):
        add('office-'+office, office=office)
    add('yard-hazard', border='incursion')
    add('withdrawal', hostageTruce='withdraw')
    add('quiet-night', night='quiet')
    add('before-inspection', 'Rogue', 'before-inspection')
    pairs = [(brief+'-none', brief+'-'+v, 'scheduled visitor')
             for brief in ('lock', 'exchange') for v in ('Wizard','Rogue')]
    pairs += [('lock-'+v, 'exchange-'+v, 'actual briefing') for v in ('none','Wizard','Rogue')]
    pairs += [('lock-none', x, axis) for x, axis in (
        ('warden-release','release performance'), ('office-principal','trade authority'),
        ('office-claimant','trade authority'), ('office-revoked','trade authority'),
        ('yard-hazard','observed in-scope hazard'), ('withdrawal','next-day withdrawal'),
        ('quiet-night','night alarm'))]
    return cases, [*pairs, ('before-inspection','lock-Rogue','observation horizon')]


def readings(e, subject, field, value=None):
    return [r for r in e.get('effects', ()) if r['kind'] == 'observed' and
            r['subject'] == subject and r['field'] == field and (value is None or r['value'] == value)]


def refs(events):
    return [e['id'] for e in events]


def check_trace(day, row):
    audit, case = row['audit'], row['case']
    require(audit and all(e['id'] == f'e{i}' for i, e in enumerate(audit, 1)) and
            all(a['at'] <= b['at'] for a,b in zip(audit, audit[1:])), 'unordered or duplicate audit')
    require(not any(e.get('modelError') for e in audit) and
            not row.get('assessment', {}).get('executionFaults'), 'native execution fault')
    starts = [e for e in audit if e['type'] == 'start']
    scope = {m['id'] for m in row['roster']}
    if day == '3D':
        scope |= {'Melecio', 'Dawn Mother'}
        require(all(e['actorId'] in scope or (e['actorId'],e['adapterId']) == ('orchard whistler','swipe')
                    for e in starts), 'untraced outside actor in breach')
    allowed = ({'listen','journey','ask-gift','give','screen','dance','fold','cross','step','restore-fragment'}
               if day == '3D' else {'consult','take-bond','long-rest','short-rest','walk','ask-terms',
                                   'offer-bond','urge','unlock','open-door'})
    # Every primary PC commitment (also the 3D host NPC seat actions) must
    # come from the exact limited interface used by the declared policy.
    seen = [c for c in row['calls'] if 'receipt' in c]
    actual = [e for e in starts if e['actorId'] in scope]
    require(len(seen) == len(actual), 'seat starts not exhaustive')
    for c, e in zip(seen, actual, strict=True):
        require(c['action']['adapterId'] in allowed and
                (c['at'],c['id'],c['action'],c['receipt']['key'],c['receipt']['due']) ==
                (e['at'],e['actorId'],e['declaration'],e['actionId'],e['due']), 'untraced or changed seat start')
    closed = not (day == '4B' and case['horizon'] == 'before-inspection')
    deadlines = [e for e in audit if e['type'] == 'deadline']
    horizon = (row['header']['deadline']['at'] if day == '3D' else
               row['times']['end'] if closed else row['times']['next-day']-1)
    require((len(deadlines) == 1 and deadlines[0]['at'] == horizon) if closed else not deadlines,
            'wrong native deadline')
    require(all(e['at'] <= horizon for e in audit) and
            all(o['now'] == horizon for o in row['observations'].values()), 'wrong observation horizon')
    committed = [e for e in audit if e['type'] in ('completion', 'world')]
    return committed, deadlines[0] if closed else None


def cloth_custody(cloth, events):
    """A loss of grip has a physical cause, but no voluntary action ticket."""
    history, dropped = [], []
    holder = 'Dawn Mother'
    for item in cloth:
        actor = item['actorId']
        require(item['itemId']=='worlds-cloth' and item['held'] is (item['holder'] is not None),
                'wrong cloth or grip')
        if item.get('automatic'):
            require('actionId' not in item and item['kind']=='drop' and actor==holder=='Melecio'
                    and not item['held'] and item['zone']=='home-side' and item['cause']=='ordinary-zero-hp',
                    'unbound loss of the cloth')
            hits = [e for e in events if e['at']==item['at'] and e['type']=='completion' and
                    e['adapterId']=='swipe' and e['actorId']=='orchard whistler' and
                    e['information'][0]['target']==actor and e['information'][0]['hit'] is True and
                    e['information'][0]['damage'] >= e['before'][actor]['state']['hp'] > 0 and
                    e['after'][actor]['state']['hp']==0 and e['after'][actor]['state']['incapacitated']]
            require(len(hits)==1, 'unwitnessed automatic drop')
            dropped.append(hits[0]['id'])
        else:
            matches = [e for e in events if e['type']=='completion' and
                       (e['actionId'],e['actorId'],e['at'])==(item.get('actionId'),actor,item['at'])]
            require(len(matches)==1, 'missing cloth action')
            e, = matches
            require((item['kind']=='give' and actor==holder and item['holder'] is not None and
                     e['declaration']==dict(adapterId='give',itemId='worlds-cloth',to=item['holder'])) or
                    (item['kind']=='drop' and actor==holder=='Melecio' and not item['held'] and
                     e['adapterId']=='dance' and readings(e,'rift','passage','opened')) or
                    (item['kind']=='take' and holder is None and actor==item['holder']=='Melecio' and
                     e['adapterId']=='fold' and readings(e,'rift','passage','sealed')), 'wrong cloth action')
            history.append(e['actionId'])
        holder = item['holder']
    return history, dropped


def verify_breach(row, events, deadline):
    party = [m['id'] for m in row['roster']]
    require(row['header']['groups']['danger-team'] == row['header']['groups']['party'] == party,
            'not the four enrolled danger-team members')
    origin_round = row['header']['times']['ritual-origin']
    deaths = {id: deadline['after'][id]['state']['dead'] for id in party}
    require(all(type(v) is bool for v in deaths.values()), 'missing survival snapshot')
    measures = dict(survived=sum(not v for v in deaths.values()), survivalDenominator=len(party),
                    survivalWitness=deadline['id'], dead=deaths)
    report = row['report']
    restored = [e for e in events if e['type'] == 'completion' and e['adapterId'] == 'restore-fragment' and
                e['actorId'] == 'Rogue' and readings(e,'returned-D5-fragment','restoration','rejoined-at-C6')]
    require(report['regionalCure'] == bool(restored), 'unwitnessed regional cure')
    measures.update(regionalCure=bool(restored), restorationWitnesses=refs(restored))
    if row['case']['policy'] == 'conditional-C6':
        require(report['objectives'] is None and not report['passages'][0]['openings'], 'P2 is not a trip')
        return None, measures
    require(not restored and not report['regionalCure'], 'trip cannot award a regional cure')
    # Three six-second actions must finish within six rounds of dusk.
    # The named exclusive cutoff is one tick after the last valid completion.
    require(row['header']['times']['opening-cutoff'] == origin_round + 37, 'changed opening window')
    opening = [e for e in events if readings(e,'rift','passage','opened')]
    fold = [e for e in events if readings(e,'rift','passage','sealed')]
    passage, = report['passages']
    require(passage['id'] == 'worlds-cloth' and len(opening) == passage['openings'] <= 1 and len(fold) <= 1,
            'unexpected traversal topology')
    cloth = [i for i in row['inventory'] if i['itemId'] == passage['id']]
    custody, drops = cloth_custody(cloth, events)
    if opening:
        o = opening[0]
        require(o['adapterId'] == 'dance' and o['actorId'] == 'Melecio' and o['channel'] == 'main' and
                o['declaration']['to'] == 'danger-side' and
                [(r['kind'],r['holder']) for r in cloth[:3]] ==
                [('give','Bard'),('give','Melecio'),('drop',None)] and cloth[2]['actionId'] == o['actionId'],
                'opening without the actual cloth')
    if fold:
        f = fold[0]
        require(opening and opening[0]['at'] < f['at'] < deadline['at'] and
                f['actorId'] == 'Melecio' and f['declaration'] == {'adapterId':'fold','itemId':'worlds-cloth'} and
                (cloth[-1]['kind'],cloth[-1]['holder'],cloth[-1]['actionId']) == ('take','Melecio',f['actionId']),
                'not an actual open-to-closed fold')
    require((passage['portal'] is not None) == bool(opening and not fold), 'mouth not in reported state')

    attacks = [e for e in events if e['adapterId'] == 'swipe']
    screens = [e for e in events if e['type']=='completion' and e['adapterId']=='screen']
    elapsed = opening[0]['at'] - origin_round if opening else None
    opened_in_window = elapsed is not None and 0 <= elapsed <= 36
    # This native scenario only covers the D1 cloth. User-approved protection
    # statistics are evidence of what happened, never additional prerequisites.
    protection = []
    for event in attacks:
        target = event['information'][0]['target']
        if target == 'Melecio':
            continue
        matching = [s for s in screens if s['actorId'] == target and s['at']==event['at']-3]
        require(target in party and len(matching)==1, 'no committed protection action')
        protection.append(dict(actor=target,guard=matching[0]['id'],strike=event['id'],at=event['at']))
    final_guards = []
    if opening:
        op_at = opening[0]['at']
        dances = [e for e in events if e['adapterId']=='dance' and op_at-18 < e['at'] <= op_at]
        require([e['at'] for e in dances] == [op_at-12, op_at-6, op_at] and
                all(e['elapsed']==6 and e['channel']=='main' and e['actorId']=='Melecio'
                    and e['type']=='completion' and e['declaration']['to']=='danger-side' for e in dances),
                'no three completed consecutive ritual rounds')
        final_guards = [r for r in protection if op_at-18 <= r['at'] < op_at]
    interruptions = [e for e in row['audit'] if e['type']=='interruption' and e['adapterId']=='dance']
    # Same 36-second observation window for every arm, including after opening.
    injury = sum(e['information'][0]['damage'] for e in attacks if origin_round <= e['at'] < origin_round+36
                 and e['information'][0]['target']=='Melecio')
    measures.update(openingSeconds=elapsed, actualProtection=protection, lastRiteProtection=final_guards,
                    screenCompletions=refs(screens), interruptionEvents=refs(interruptions), openerDamage=injury)
    crossings = {id:[] for id in party}
    for e in events:
        if e['adapterId'] == 'cross':
            require(e['declaration']['itemId'] == passage['id'] and opening and e['at'] >= opening[0]['at'],
                    'crossing without physical route')
            for c in e['changes']:
                if c['id'] in crossings:
                    require(c['id'] == e['actorId'], 'crossing attributed to a different actor')
                    crossings[c['id']].append((c['from'],c['at'],e))
    require(all([(a,b) for a,b,_ in xs] in
                ([],[('home-side','danger-side')],[('home-side','danger-side'),('danger-side','home-side')])
                for xs in crossings.values()), 'unexpected journey in this fixed itinerary')
    returned = {id:xs[-1][2] for id,xs in crossings.items() if len(xs) == 2 and
                report['positions'][id]['zone'] == 'home-side'}
    extracted = len(returned) == len(party)
    sealed = bool(fold) and extracted and ((fold[0]['at']-origin_round)//6 >
             max((e['at']-origin_round)//6 for e in returned.values()))
    heard = [e for e in events if readings(e,'investigation','identified','erosion-source')]
    require({e['actorId'] for e in heard} == {id for id,o in row['observations'].items() if
            any(f['subject'] == 'Yarana' and f['predicate'] == 'erosion-account' for f in o['facts'])},
            'testimony did not reach the listed seats')
    values = dict(opener=(opened_in_window, refs(opening)),
                  extraction=(extracted, refs([e for xs in crossings.values() for _,_,e in xs])),
                  origin=(bool(heard), refs(heard)), seal=(sealed, refs(fold)))
    measures.update(enteredD1=[id for id,xs in crossings.items() if xs], returnedD1=list(returned),
                    extractionDenominator=len(party), returns={id:e['id'] for id,e in returned.items()},
                    strikes=refs(attacks), truePhysicalClosure=bool(fold), portalOpenAtHorizon=passage['portal'] is not None,
                    custodyEvents=custody, automaticDrops=drops)
    return values, measures


def verify_parley(row, events, deadline):
    report, times = row['report'], row['times']
    notes = report['notes']
    authority = {}
    gates, eligible, unauthorized = [], [], []
    principals = ('trade-authority','hostage-authority')
    orders = {}
    arrivals, exits = {}, {}
    trade_at, hostage_at = times['trade-window'], times['hostage-window']
    captives = ('Iri','Fen')
    for e in events:
        who = e['actorId']
        for r in e.get('effects', ()):
            if r['kind'] != 'observed':
                continue
            if r['field'] == 'trade-authorization':
                authority[r['subject']] = (r['value'],who,e['id'])
            if r['field'] == 'orders' and r['subject'] in principals:
                orders[r['subject']] = (r['value'],who,e['id'])
        if e['adapterId'] == 'lift' and readings(e,'trade-road','access'):
            require(e['type'] == 'completion', 'road clearance not completed by a body')
            gates.append(e)
            match = authority.get(who, (None,None,None))
            if readings(e,'trade-road','access','agreed-scope'):
                require({g['declaration']['gate'] for g in gates} == {'east','west'}, 'not both roadblocks')
                authorized = who == principals[0] or match[:2] == ('agreed-scope-in-force',principals[0])
                if authorized and e['at'] < trade_at:
                    eligible.append(e)
                else:
                    unauthorized.append(e)
        for c in e.get('changes', ()):
            if c['id'] not in captives:
                continue
            require(e['type'] == 'completion' and e['adapterId'] == 'walk' and
                    e['declaration']['person'] == c['id'], 'captive not on an actor’s committed walk')
            if (c['from'],c['at']) == ('cell','yard'):
                require(c['id'] not in exits, 'duplicate cell exit')
                exits[c['id']] = e
            elif (c['from'],c['at']) == ('yard','refuge'):
                require(c['id'] in exits and c['id'] not in arrivals, 'no distinct preceding exit')
                arrivals[c['id']] = e
            else:
                raise ValueError('unbound captive route')
    require(all(report['positions'][id] == ('refuge' if id in arrivals else 'yard' if id in exits else 'cell')
                for id in captives), 'final captive position disagrees with receipts')
    release = [e for e in events if readings(e,'hostage','custody','released')]
    require(refs(release) == refs(list(arrivals.values())[-1:] if len(arrivals) == len(captives) else []),
            'release reading not backed by both actual arrivals')
    hostel = bool(release and release[0]['at'] < hostage_at)

    inspections = [e for e in events if e['adapterId'] == 'inspect' and e['type'] == 'completion']
    inspection_notes = [n for n in notes if n['kind'] == 'inspection']
    require(all(e['actorId'] == 'inspector' and e['at'] >= times['next-day'] for e in inspections) and
            [e['at'] for e in inspections] == [n['at'] for n in inspection_notes] and
            [n['sector'] for n in inspection_notes] == (['market','yard'] if deadline else []),
            'not a real two-sector next-day inspection')
    bilateral = all(orders.get(id, (None,None))[:2] == ('ceasefire-in-force',id) for id in principals)
    inspection = [e for e in events if readings(e,'protected-area','inspection') and e['adapterId'] != 'baseline']
    safe = bool(inspection and readings(inspection[-1],'protected-area','inspection','safe-agreed-scope'))
    require(safe == (bool(inspections) and all(n['clear'] for n in inspection_notes) and
                    not any(readings(e,'protected-area','inspection','danger-after-inspection') for e in inspection)),
            'inspection evidence disagrees with the observed security state')
    stand_down = [e for e in events if e['adapterId'] == 'stand-down' and e['type'] == 'completion']
    if safe and bilateral:
        require({e['actorId'] for e in stand_down} == {'river-watch','grove-watch'} and
                not any(e['adapterId'] == 'resume-watch' and e['type'] == 'completion' for e in events),
                'paper ceasefire without actual watch behavior')

    alarm = [e for e in events if e['type'] == 'world' and e['adapterId'] == 'alarm']
    locks = [e for e in events if e['type'] == 'completion' and e['adapterId'] == 'unlock']
    preparations = [c for c in row['calls'] if 'prepare' in c]
    for c in preparations:
        require(c['id'] == 'Wizard' and 'Knock' in c['prepare'] and any(e['actorId'] == 'Wizard' and
                e['adapterId'] == 'long-rest' and e['type'] == 'completion' and e['at'] == c['at'] for e in events),
                'unearned preparation window')
    paid_casts = []
    for e in locks:
        if e['declaration']['method'] != 'knock':
            continue
        payment = e.get('payment') or {}
        require(e['actorId'] == 'Wizard' and payment.get('paid') is True and payment['timing'] == 'start' and
                payment['claim']['spell'] == 'Knock' and payment['cost']['route'] == 'slot' and
                payment['cost']['slotRank'] == 2 and
                payment['cost']['printRef']['pointer'] == '/spell/203' and
                'Knock' in e['before']['Wizard']['state']['prepared'] and
                any(c['at'] < e['startedAt'] for c in preparations), 'unpaid or unprepared Knock')
        paid_casts.append(e)
    unlocked = False
    for e in locks:
        matches = [n for n in notes if n['kind']=='lock' and n.get('ticket')==e['actionId'] and
                   n['id']==e['actorId'] and n['at']==e['at'] and n['method']==e['declaration']['method']]
        require(len(matches)==1, 'missing lock attempt receipt')
        note, = matches
        if note.get('skipped'):
            require(note['check'] is None and not note['unlocked'] and
                    note['skipped']==('already-unlocked' if unlocked else 'blocked'), 'invented lock check')
            continue
        require(not unlocked, 'repeated opening of one lock')
        if note['method']=='tools':
            check = note['check']
            require(e['actorId']=='Rogue' and check and check['skill']=='Sleight of Hand' and
                    check['dc']==15 and check['passed']==note['unlocked'], 'missing Rogue lock check')
        else:
            require(note['method'] in ('key','knock') and note['check'] is None and note['unlocked'],
                    'missing key or spell effect')
        unlocked = note['unlocked']

    values = dict(trade=(bool(eligible), refs(gates)), hostage=(hostel, refs([*exits.values(),*arrivals.values()])),
                  truce=(bilateral and safe if deadline else None,
                         [v[2] for v in orders.values()] + refs([*stand_down,*inspections])))
    # At this specific cutoff the complete trace covers both earlier deadlines.
    # Failure there is observable, while the next-day inspection is still unknown.
    if deadline is None:
        require(row['observedThrough'] >= max(trade_at,hostage_at) and
                row['observedThrough'] < times['next-day'], 'unexpected partial horizon')
        require(all(row['observedThrough'] == seat['now'] for seat in row['observations'].values()),
                'early observation cannot settle outcomes')
    replies = [n for n in notes if n['kind'] == 'reply']
    return values, dict(willingness=replies, releaseOrderDeliveries=[n for n in notes if n['kind'] == 'delivery' and n['task'] == 'release'],
                        countermand=[n for n in notes if n['kind'] == 'countermand'],
                        actualExits={id:e['id'] for id,e in exits.items()}, arrivals={id:e['id'] for id,e in arrivals.items()},
                        captiveDenominator=len(captives), finalCaptivePositions={id:report['positions'][id] for id in captives},
                        releaseBy=release[0]['actorId'] if release else None, releaseWitnesses=refs(release),
                        releaseAt=release[0]['at'] if release else None, tradeDeadline=trade_at, hostageDeadline=hostage_at,
                        tradeBy=eligible[0]['actorId'] if eligible else None,
                        unauthorizedPhysicalOpening=refs(unauthorized), tradeReceipts=refs(eligible),
                        bilateralOrdersInForce=bilateral, orders=orders, inspection=inspection_notes,
                        inspectionsWitnesses=refs(inspections), scopeSectorsDenominator=2,
                        alarmWitnesses=refs(alarm), paidKnock=refs(paid_casts), lockWitnesses=refs(locks),
                        wizardActuallyPreparedKnock='Knock' in row['observations']['Wizard']['state']['prepared'])


def task_result(day, weights, row, evidence, deadline):
    if evidence is None:
        return None
    native = row['report']['objectives']
    require(native['id'] == day and native['ranking_eligible'] is False and not native['executionFaults'] and
            native['status'] == ('verified' if deadline else 'incomplete') and native['scorable'] == bool(deadline),
            'native contract status mismatch')
    events = {e['id']:e for e in row['audit']}
    parts, earned, known = {}, Fraction(0), Fraction(0)
    for id, n in zip(weights, native['parts'], strict=True):
        w, (v, witnesses) = weights[id], evidence[id]
        require(n['id'] == id and Fraction(*n['weight']) == w and all(wi in events for wi in witnesses),
                'wrong printed part or missing witnesses')
        require(type(v) is bool or v is None, 'not a local boolean objective')
        if deadline:
            require(n['value'] is v and not n['reasons'] and n['witness'] in events and
                    events[n['witness']]['type'] in ('world','completion','deadline'),
                    'independent committed evidence disagrees with native '+id)
        else:
            require(n['value'] is None and n['reasons'] == ['unfinished horizon'], 'unexpected native gap')
            if v is not None:
                require(id in ('trade','hostage') and (not v or witnesses) and
                        row['observedThrough'] >= row['times'][id+'-window'], 'unbound partial credit')
        if v is not None:
            known += w
            earned += int(v)*w
        parts[id] = dict(goal=GOALS[day][id], weightPercent=exact(w), value=v,
                         status='verified' if deadline else 'verified-closed-component' if v is not None else 'unobserved',
                         nativeWitness=n['witness'], eventWitnesses=witnesses, nativeReasons=n['reasons'],
                         horizonWitness=deadline['id'] if deadline else None)
    missing = 100-known
    if not missing:
        require(abs(native['value']-float(earned/100)) < 1e-12, 'native weighted value disagrees with exact check')
    else:
        require(native['value'] is None and day == '4B' and missing == weights['truce'],
                'no reviewed additive bound for those missing components')
    return dict(status='verified' if not missing else 'incomplete', rankEligible=False, parts=parts,
                exactValue=exact(earned/100) if not missing else None, nativeValue=native['value'],
                printedWeightDenominatorPercent=100, partDenominator=len(weights),
                verifiedPartCount=sum(p['value'] is not None for p in parts.values()),
                knownWeightPercent=exact(known), missingWeightPercent=exact(missing),
                conservativeInterval=[exact(earned/100),exact((earned+missing)/100)] if missing else None)


def adjudicate(plan, records):
    day = plan['day']
    cases, pairs = design(day)
    card, weights = printed(day)
    require(plan['cases'] == cases and plan['card'] == card and len(records) == len(cases)+1,
            'changed evidence design')
    contract = records[-1]['contract']
    require(contract['id'] == day and contract['criteriaRevision']['executionBound'] is False and
            contract['sourceRef'] == f"{PRINT_PATH}:L{card['printLine']}" and
            [(p['id'],Fraction(*p['weight'])) for p in contract['parts']] == list(weights.items()),
            'contract does not match printed weights and criteria')
    if day == '3D':
        require(contract['criteriaRevision']['id']==card['criteria'],'wrong opening criterion')
    rows, summaries = {}, {}
    for c, row in zip(cases,records[:-1],strict=True):
        require(c == row['case'] and row['report']['rankEligible'] is False, 'wrong row or ranking scope')
        require([(r['id'],r['level']) for r in row['roster']] ==
                [(s.split(':')[0],int(s.split(':')[1])) for s in plan['picks']], 'changed enrolled team')
        require([r['selection'] for r in row['roster']] == plan['selectionIds'], 'wrong source-selected actors')
        if rows and c.get('policy') != 'conditional-C6':
            require(row['roster'] == next(iter(rows.values()))['roster'], 'initial resources or choices changed')
        events, deadline = check_trace(day,row)
        evidence, measures = (verify_breach if day == '3D' else verify_parley)(row,events,deadline)
        task = task_result(day,weights,row,evidence,deadline)
        rows[c['id']] = row
        summaries[c['id']] = dict(taskResult=task, measures=measures, horizonClosed=bool(deadline),
                                  observedThrough=next(iter(row['observations'].values()))['now'],
                                  auditEvents=len(row['audit']), auditSha256=digest(row['audit']),
                                  interfaceCheck='matched native starts to policy seat receipts',
                                  world=c['world'], visitor=c.get('visitor'), policy=c.get('policy'))

    contrasts = []
    for a,b,axis in pairs:
        left,right = rows[a],rows[b]
        prefix = None
        if day == '4B':
            t = left['times']
            prefix = {'scheduled visitor':t['second']+300, 'actual briefing':6,
                      'release performance':t['second'], 'trade authority':t['dawn'],
                      'observed in-scope hazard':t['next-day']-60, 'next-day withdrawal':t['next-day'],
                      'night alarm':600, 'observation horizon':t['next-day']}[axis]
        elif axis == 'Fighter screen':
            prefix = left['header']['times']['ritual-origin']
        elif axis == 'actual NPC folding':
            prefix = min(c['at'] for c in left['calls'] if c.get('withheld'))
        if prefix is not None:
            for field in ('calls','audit'):
                require([e for e in left[field] if e['at'] < prefix] == [e for e in right[field] if e['at'] < prefix],
                        f'changed {field} before {axis}: {a} versus {b}')
        x,y = (summaries[id]['taskResult'] for id in (a,b))
        receipts = {}
        for id in weights:
            receipts[id] = [dict(value=p['value'], status=p['status'], nativeWitness=p['nativeWitness'],
                                 eventWitnesses=p['eventWitnesses']) for p in (x['parts'][id],y['parts'][id])]
        vx,vy = x['exactValue'],y['exactValue']
        delta = (exact(Fraction(vy['numerator'],vy['denominator'])-Fraction(vx['numerator'],vx['denominator']))
                 if vx is not None and vy is not None else None)
        contrasts.append(dict(left=a,right=b,axis=axis,prefixCheckedStrictlyBefore=prefix,
                              receipts=receipts,exactDeltaRightMinusLeft=delta))
    return dict(rankEligible=False, scope='local native task outcomes only', edition=plan['edition'],
                parent=plan['parent'], planSha256=digest(plan), card=card, contract=contract,
                cases=summaries, contrasts=contrasts)


def execute(work, day=None):
    work = Path(work).resolve()
    require(not work.is_relative_to(ROOT), 'use a new external --work directory')
    require(day is None or day in DAYS, 'unsupported day')
    work.mkdir(parents=True, exist_ok=False)
    results = {}
    for id in DAYS if day is None else (day,):
        builder, address, *_ = DAYS[id]
        folder = work / id
        folder.mkdir()
        bundle = builder.build(folder)
        files = verify_bundle(bundle, address)
        adv = bundle / 'adventure'
        bindingfile = 'breach-binding.json' if id == '3D' else 'parley-origin.json'
        binding = json.loads((adv / bindingfile).read_bytes())
        parent = folder / binding['parent']
        before = verify_bundle(parent, binding['parent'])
        packet = json.loads((bundle/'packet.json').read_bytes())
        card, _ = printed(id)
        # Existing builders already check file and object hashes against public
        # raw data. Keep their complete source pointers in the addressed bundle.
        rulefile = bindingfile if id == '3D' else 'parley-rules.json'
        source = json.loads((adv / rulefile).read_bytes())
        plan = dict(day=id, edition=bundle.name, parent=parent.name, picks=list(builder.PICKS),
                    rankEligible=False, card=card, cases=design(id)[0],
                    selectionIds=[packet['selections'][p]['sourceId'] for p in builder.PICKS],
                    sourceCommit=source.get('reviewedCommit',source.get('sourceCommit')),
                    rulesFile='adventure/'+rulefile, rulesFileSha256=files['adventure/'+rulefile],
                    program={p.name:sha(p.read_bytes()) for p in (WORKER,Path(__file__))})
        raw = encode(plan)
        (folder/'plan.json').write_bytes(raw)
        data = subprocess.check_output(['node','--v8-pool-size=1',str(WORKER),id,str(bundle)],
                                       cwd=ROOT,input=raw,timeout=90)
        require(verify_bundle(bundle,address) == files and verify_bundle(parent,parent.name) == before and
                all(sha(p.read_bytes()) == plan['program'][p.name] for p in (WORKER,Path(__file__))) and
                (folder/'plan.json').read_bytes() == raw, 'changed immutable input during run')
        result = adjudicate(plan,[json.loads(line) for line in data.splitlines()])
        (folder/'observations.jsonl').write_bytes(data)
        results[id] = dict(**result, observationsSha256=sha(data), parentsUnchanged=True)
    report = dict(rankEligible=False, scope='local only; no day/class regrading, qualification or aggregate', days=results)
    (work/'report.json').write_bytes(encode(report)+b'\n')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work',type=Path,required=True,help='new external directory')
    parser.add_argument('--day',choices=DAYS,help='omit to run both days')
    args = parser.parse_args()
    try:
        result = execute(args.work,args.day)
    except (ValueError, FileExistsError) as exc:
        parser.error(str(exc))
    print(json.dumps(dict(rankEligible=False, report=str(args.work.resolve()/'report.json'),
                          cases={day:len(row['cases']) for day,row in result['days'].items()}),ensure_ascii=False))


if __name__ == '__main__':
    main()
