"""Validate the source-qualified population and neutral numeric controls before scoring."""
from __future__ import annotations

import argparse
import csv
from collections import Counter,defaultdict
from fractions import Fraction
import hashlib
import json
from pathlib import Path

from ..storage import read_only,write_json

def first_save(dc,modifier):
    """One visible target's first saving throw, one choice from one channel pool."""
    pairs=[(d20,die) for d20 in range(1,21) for die in range(1,7)]
    before=sum(d20+modifier<dc for d20,die in pairs)
    converted=sum(d20+modifier>=dc and d20+modifier-die<dc for d20,die in pairs)
    rescuable=sum(0<=d20+modifier-dc<6 for d20,die in pairs)
    return {"dc":dc,"modifier":modifier,"ordinary_fail":str(Fraction(before,len(pairs))),
            "failure_after_channel":str(Fraction(before+converted,len(pairs))),
            "scope_for_a_successful_change":str(Fraction(rescuable,len(pairs))),
            "converted_if_originally_successful":str(Fraction(converted,len(pairs)-before)) if before<len(pairs) else None}

def audit(directory):
    root=Path(directory)
    with (root/'public-scope.csv').open(encoding='utf-8-sig',newline='') as rows:
        scope={r['identity']:int(r['level_limit']) for r in csv.DictReader(rows) if r['status']=='included'}
    check=json.loads((root/'public-scope-ready.json').read_bytes())
    if hashlib.sha256((root/'public-scope.csv').read_bytes()).hexdigest()!=check['authoritative']['scope']:raise ValueError('publication boundary does not match its receipt')
    opened=[]
    try:
        for fn in ('baseline.sqlite3','score-basis.sqlite3','resource-index.sqlite3','damage.sqlite3','function.sqlite3'):
            opened.append(read_only(root/fn))
        baseline,basis,resources,damage,functions=opened
        subjects={r['id']:dict(r) for r in baseline.execute('SELECT * FROM subject') if r['identity_key'] in scope}
        for db,query in ((resources,'SELECT identity FROM career'),(damage,'SELECT DISTINCT identity FROM identity'),(functions,'SELECT name FROM actor')):
            if absent:=scope.keys()-{r[0] for r in db.execute(query)}:raise ValueError(('missing domain identity',sorted(absent)))
        if scope.keys()!={s['identity_key'] for s in subjects.values()}:raise ValueError('incomplete scoring identity')
        per_tier=Counter()
        for cap in scope.values():
            for n in ([1,2] if cap<=10 else [1,2,3,4]):per_tier[n]+=1
        by={(i,t):levels for i,t,levels in baseline.execute('SELECT subject,tier,levels FROM tier') if i in subjects}
        for i,s in subjects.items():
            cap=scope[s['identity_key']]
            level_count=Counter(1+(lv>=5)+(lv>=11)+(lv>=17) for lv in range(1,cap+1))
            if s['level_limit']!=cap or {t:n for (k,t),n in by.items() if k==i}!=level_count:raise ValueError(('wrong tier coverage',s['key']))
        observed=defaultdict(set)
        for i,lv,e,team in basis.execute('SELECT subject,level,environment,team FROM level_basis'):
            if i in subjects:observed[i].add((lv,e,team))
        for i,s in subjects.items():
            expected={(lv,e,team) for lv in range(1,s['level_limit']+1) for e in (0,1) for team in (0,1)}
            if observed[i]!=expected:raise ValueError(('wrong paired scoring inputs',s['key'],len(observed[i]),len(expected)))
        gate='Wizard/Theurgy/Arcana Domain/AU'
        special=dict((r['name'],r['level']) for r in resources.execute("""SELECT r.name,g.level FROM feature_gate g JOIN resource r
                       ON r.id=g.resource_id WHERE g.identity=? AND r.name IN ('Modify Magic','Fortifying Spell','Tenacious Spell','Student of Arcana')""",(gate,)))
        if special!={'Modify Magic':3,'Fortifying Spell':3,'Tenacious Spell':3,'Student of Arcana':6}:raise ValueError(('Theurgy domain options',special))
        common=resources.execute("""SELECT payment FROM budget WHERE id LIKE 'channel-payment:%Modify%20Magic%'""").fetchall()
        if len(common)!=1 or json.loads(common[0][0])['uses']!=1:raise ValueError('channel alternatives do not share a single cost')
        neutral=first_save(13,2)
        if neutral['ordinary_fail']!='1/2' or neutral['failure_after_channel']!='27/40' or neutral['converted_if_originally_successful']!='7/20':raise ValueError(neutral)
        # Ordinary ability checks/saves use the arithmetic result even for 1/20.
        if first_save(20,-2)['ordinary_fail']!='1' or first_save(5,4)['ordinary_fail']!='0':raise ValueError("natural 1/20 incorrectly forced for ordinary saves")
        params={'count_identities':len(scope),'by_cap':dict(Counter(scope.values())),'legal_identity_levels':sum(scope.values()),
                'legal_identity_six_lanes':6*sum(scope.values()),'legal_identity_tiers':sum(per_tier.values()),'subjects_by_tier':dict(per_tier),
                'separate_source_seats':len(subjects),'paired_level_seat_values':sum(map(len,observed.values())),
                'scope_sha256':check['authoritative']['scope'],'Theurgy_Arcana_levels':special,'channel_pool_uses':1,'first_save':neutral,
                'fortifying_mean_temporary_hp':{str(l):str(9+l) for l in (3,4,5)},
                'status':'immutable roster and rules controls only; final numeric worker receipts belong to the domain-specific manifests'}
        write_json(root/'resource-numeric-scope.json',params)
        return params
    finally:
        for db in opened:db.close()

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('directory',type=Path)
    print(json.dumps(audit(parser.parse_args().directory),ensure_ascii=False))
