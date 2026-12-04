"""Translate independent-day mixtures to weights and store joint, source-qualified replacements."""
from __future__ import annotations

import json
import math
from contextlib import closing
from dataclasses import replace
from pathlib import Path

from .changes import Scenario
from .contracts import Term
from .policy import nonnegative
from .scoring import Replayed
from .storage import new_database,read_only


def separate_day_mix(scenario:Scenario) -> Scenario:
    """Mixing already measured complete days does not alter any character's actions within a day."""
    preserved=[];updates={t:values.copy() for t,values in scenario.policy.tier_terms.items()}
    for change in scenario.scenes:
        if change.op!='mix' or change.id!='adventure-days':
            preserved.append(change);continue
        params=change.parameters
        if set(params)!={'shares'} or not isinstance(params['shares'],dict):
            raise ValueError('An adventure-days mix needs shares grouped by tier')
        for key,values in params['shares'].items():
            stage=int(str(key).removeprefix('T'))
            if stage not in range(1,5):raise ValueError(('invalid day tier',key))
            if not isinstance(values,list) or len(values)!=5:raise ValueError('Supply a share for each of the five complete adventure days')
            shares=list(map(nonnegative,values));mass=math.fsum(shares)
            if mass<=0:raise ValueError('At least one complete day needs positive mass')
            old=scenario.policy.groups|scenario.policy.tier_groups.get(stage,{})
            group_weight=old.get('days',.5);row=updates.setdefault(stage,{})
            for pos,w in enumerate(shares):
                term=f'day.{5*(stage-1)+pos}'
                if term in row or term in scenario.policy.terms:
                    raise ValueError(('a day was assigned both a frequency and a direct scoring weight',term))
                row[term]=group_weight*w/mass
    return replace(scenario,policy=replace(scenario.policy,tier_terms=updates),scenes=tuple(preserved))


SCHEMA='''
CREATE TABLE meta(key TEXT PRIMARY KEY,value TEXT NOT NULL) WITHOUT ROWID;
CREATE TABLE replacement(subject TEXT,level INTEGER,environment TEXT,team TEXT,task_group TEXT,
    PRIMARY KEY(subject,level,environment,team,task_group)) WITHOUT ROWID;
CREATE TABLE term(subject TEXT,level INTEGER,environment TEXT,team TEXT,task_group TEXT,term_id TEXT,raw_seat_pp REAL NOT NULL,default_weight REAL NOT NULL,
    PRIMARY KEY(subject,level,environment,team,task_group,term_id),
    FOREIGN KEY(subject,level,environment,team,task_group) REFERENCES replacement) WITHOUT ROWID;
CREATE TABLE gate(subject TEXT,tier INTEGER,environment TEXT,cap_start_score REAL NOT NULL,
    PRIMARY KEY(subject,tier,environment)) WITHOUT ROWID;
'''


def save_variant(path:Path,edition,scenario,replayed:Replayed,receipt):
    if receipt.get('unresolved'):raise ValueError('Incomplete interventions cannot be saved as verified scores')
    with new_database(path,SCHEMA) as db:
        for k,v in {'edition':edition,'intervention':scenario.intervention(),'key':scenario.key(edition),'receipt':receipt}.items():
            db.execute('INSERT INTO meta VALUES(?,?)',(k,json.dumps(v,sort_keys=True,ensure_ascii=False,allow_nan=False)))
        for key,terms in replayed.terms.items():
            db.execute('INSERT INTO replacement VALUES(?,?,?,?,?)',key)
            db.executemany('INSERT INTO term VALUES(?,?,?,?,?,?,?,?)',
                           ((*key,t.term_id,t.raw_seat_pp,t.default_weight) for t in terms))
        db.executemany('INSERT INTO gate VALUES(?,?,?,?)',((*key,value) for key,value in replayed.gates.items()))


def load_variant(path:Path,edition,scenario):
    with closing(read_only(path)) as db:
        meta={r['key']:json.loads(r['value']) for r in db.execute('SELECT * FROM meta')}
        if meta['edition']!=edition or meta['key']!=scenario.key(edition) or meta['receipt'].get('unresolved'):
            raise ValueError('The saved intervention does not match this numeric edition')
        groups={tuple(r):[] for r in db.execute('SELECT * FROM replacement')}
        for r in db.execute('SELECT * FROM term ORDER BY subject,level,environment,team,task_group,term_id'):
            k=tuple(r)[:5];groups[k].append(Term(r['term_id'],r['task_group'],r['raw_seat_pp'],r['default_weight']))
        gates={(r['subject'],r['tier'],r['environment']):r['cap_start_score'] for r in db.execute('SELECT * FROM gate')}
        return Replayed({k:tuple(v) for k,v in groups.items()},gates),meta['receipt']
