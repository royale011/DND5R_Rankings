"""Refresh the prior score bank from signed current measurements and their actual comparison dependencies."""
from __future__ import annotations

from collections import defaultdict
from contextlib import closing
import json
import os
from pathlib import Path
import shutil
import sqlite3
import tempfile

from . import basis
from .contracts import ENVIRONMENTS, tier
from .release import hydrate
from .scope import public_keys
from .scoring import Scores
from .storage import PUBLIC, checksum, read_only, write_json


def update(folder: Path, *, history='migration-2026-12-01', releases=PUBLIC):
    from .damage import Reader,published_edition
    from .damage.store import digest
    from .aspect_tables import functional_view
    if (folder / 'release.json').exists():
        raise ValueError('Use an unpublished staging directory for a new numeric edition')
    completed = json.loads((folder / 'function-current-verification.json').read_text('utf8'))
    if completed.get('complete') is not True:
        raise ValueError('Current function evidence and qualifications must be complete')
    aspects=functional_view(folder)
    previous = hydrate(releases, ('baseline.sqlite3','score-basis.sqlite3'),version=history)
    if checksum(previous / 'baseline.sqlite3') != checksum(folder / 'baseline.sqlite3'):
        raise ValueError('Roster or calibration differs from the selected historical comparison')
    old = Scores(previous)
    allowed = public_keys(folder)
    subjects = {s.key: s for s in old.subjects.values() if s.identity_key in allowed}
    edition = digest(('strength-damage/v1','v2.41.4',{'resources':[],'scenes':[]}))
    career_proof=folder/'damage-class-ready.json'
    career=json.loads(career_proof.read_text('utf8'))
    view=career.get('tier_views',{})
    if published_edition(folder,'classes')!=edition:
        raise ValueError('The complete class and subclass damage evidence is required')
    from .function.damage_gates import verified_qualification
    joint=verified_qualification(folder,rebind=True)
    if not joint or joint.get('complete') is not True or joint.get('damage_edition')!=edition:
        raise ValueError('Qualify the current stage after promoting the signed DPR and functional editions')
    linked={key:joint[key] for key in ('damage_edition','damage_db_sha256','function_current_sha256','gate_db_sha256')}
    altered = defaultdict(set)
    coverage = defaultdict(lambda: [0,0])
    with closing(read_only(folder / 'damage.sqlite3')) as db:
        sql = '''SELECT i.identity,i.shelf,c.level,c.lane,p.n,p.own,v.n AS new_n,v.own AS new_own
                 FROM identity i JOIN cell c ON c.who=i.id JOIN personal p ON p.cell=c.id
                 LEFT JOIN current_cell v ON v.cell=c.id AND v.edition=?'''
        for row in db.execute(sql,(edition,)):
            node = row['identity'], row['shelf']
            coverage[node][0] += 1
            if row['new_n'] is None or row['new_own'] is None:
                continue
            coverage[node][1] += 1
            if any(float(row[k])!=row['new_'+k] for k in ('n','own')):
                altered[node].add(row['level'])
        for s in subjects.values():
            wanted, measured = coverage[s.identity_key,s.shelf]
            if wanted != 6*s.level_limit or measured != wanted:
                raise ValueError(('Missing physical coordinates for the declared roster',s.key,wanted,measured))

    physical = set()
    with Reader(folder) as reader:
        for key,s in subjects.items():
            for dep in reader.score_dependencies(s.identity_key,shelf=s.shelf,estimand='published'):
                for lv in altered.get((dep['identity'],dep['shelf']),()):
                    if lv<=s.level_limit:
                        physical.update((key,tier(lv),env) for env in ENVIRONMENTS)
    functional = {(r['identity'],tier(r['level']),env) for r in completed['changes'] for env in r['environments']
                  if r['identity'] in subjects}
    # Two changed task coordinates can cancel at the present weights. Keep every
    # signed new observation so later task mixes also see the correct answers.
    with closing(read_only(folder/'function-current.sqlite3')) as db:
        for who,lv in db.execute('SELECT who,lv FROM accepted'):
            if who in subjects:
                functional.update((who,tier(lv),env) for env in ENVIRONMENTS)
    gates_by_key={}
    for name in ('function-current.sqlite3','function-damage-gates.sqlite3'):
        with closing(read_only(folder/name)) as db:
            for r in db.execute('SELECT * FROM gate_tier'):
                if r['who'] in subjects:
                    gates_by_key[r['who'],r['tier'],r['environment']]=dict(r)
    gates=list(gates_by_key.values())
    gate_changes = set()
    with tempfile.NamedTemporaryFile(dir=folder,prefix='.current-basis-',suffix='.sqlite3',delete=False) as handle:
        candidate = Path(handle.name)
    try:
        shutil.copyfile(previous / 'score-basis.sqlite3',candidate)
        receipts = {}
        for domain, affected in (('damage',physical),('function',functional)):
            if affected:
                receipts[domain]=basis.refresh(folder,affected,domains=(domain,),destination=candidate,current=True)
        with closing(sqlite3.connect(candidate)) as db:
            for g in gates:
                key,t,env = g['who'],g['tier'],g['environment']
                cap = float(g['cap_start_score'])
                source = json.loads(g['record'])
                if not source or not 0<=cap<70:
                    raise ValueError(('Missing numerical qualification evidence',key,t,env))
                coord=old.by_key[key].id,t,ENVIRONMENTS.index(env)
                if old.gates[coord]!=cap:gate_changes.add((key,t,env))
                cur=db.execute('UPDATE gate SET cap_start_score=?,evidence=? WHERE subject=? AND tier=? AND environment=?',
                               (cap,g['record'],*coord))
                if cur.rowcount!=1:raise ValueError(('Unmatched qualification coordinate',key,t,env))
            db.commit()
            if db.execute('PRAGMA quick_check').fetchone()[0]!='ok':
                raise ValueError('Incomplete projection database')
        new=Scores(folder,candidate.name)
        previous_scores=old.evaluate()
        scores=new.evaluate()
        direct=physical|functional|gate_changes
        differences=[]
        switches=set()
        for coord,r in scores.items():
            prev=previous_scores[coord]
            if r.primary.environment!=prev.primary.environment:switches.add(coord[0])
            for end in (r.primary,r.alternate):
                other=prev.primary if prev.primary.environment==end.environment else prev.alternate
                delta=[a-b for a,b in zip(end.party_pp,other.party_pp,strict=True)]
                changed=end.cap_start!=other.cap_start or end.displayed_score!=other.displayed_score or any(abs(d)>1e-8 for d in delta)
                if changed:
                    if (*coord,end.environment) not in direct:
                        raise ValueError(('Score changed outside the measured dependency set',coord,end.environment))
                    differences.append({'subject':coord[0],'tier':coord[1],'environment':end.environment,'team_delta_pp':delta,
                                        'before':other.displayed_score,'after':end.displayed_score,
                                        'previous_cap':other.cap_start,'current_cap':end.cap_start})
        receipt={'complete':True,'prior':history,'prior_matrix_sha256':checksum(previous/'score-basis.sqlite3'),
                 'matrix_sha256':checksum(candidate),'physical_edition':edition,'scope_sha256':checksum(folder/'public-scope.csv'),
                 'function_sha256':linked['function_current_sha256'],'career_ready_sha256':checksum(career_proof),
                 'functional_stage_view_sha256':aspects['sha256'],
                 'career_damage_tiers_sha256':view['sha256'],'qualification':linked,'domains':receipts,
                 'numeric_gate_receipts':len(gates),'gate_changes':len(gate_changes),'changed_environment_scores':differences,
                 'whole_career_environment_switches':sorted(switches),'all_compared_environments':2*len(scores)}
        parent_folder=folder.parent/'core-parents-v2.41.4'
        if (parent_folder/'core-ready.json').is_file():
            early=Scores(parent_folder)
            maximum=0.;comparisons=0
            for k,person in early.by_key.items():
                for lv in range(1,person.level_limit+1):
                    for env in ENVIRONMENTS:
                        for team in ('mixed','bard'):
                            basis0=early.level_terms(k,lv,env,team)
                            basis1=new.level_terms(k,lv,env,team)
                            if [(r.term_id,r.group,r.default_weight) for r in basis0]!=[(r.term_id,r.group,r.default_weight) for r in basis1]:
                                raise ValueError(('Published base task definition changed',k,lv,env,team))
                            maximum=max(maximum,max(abs(x.raw_seat_pp-y.raw_seat_pp) for x,y in zip(basis0,basis1,strict=True)))
                            comparisons+=len(basis0)
            for coord,previously in early.evaluate().items():
                completed=scores[coord]
                for x,y in ((previously.primary,completed.primary),(previously.alternate,completed.alternate)):
                    if (x.environment,x.cap_start,x.displayed_score)!=(y.environment,y.cap_start,y.displayed_score):
                        raise ValueError(('Published core endpoint changed and requires reconciliation',coord,x,y))
            if maximum>1e-8:raise ValueError(('Published core observations changed',maximum))
            receipt['independently_published_parents']={'stage_scores':52,'task_values':comparisons,'maximum_difference_pp':maximum,
                                                        'early_matrix_sha256':checksum(early.path)}
        os.replace(candidate,folder/'score-basis.sqlite3')
        write_json(folder/'score-update.json',receipt)
        return receipt
    finally:
        candidate.unlink(missing_ok=True)
