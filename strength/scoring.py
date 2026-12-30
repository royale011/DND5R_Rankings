"""Evaluate cached marginal task deliveries under a policy and select one environment per career."""
from __future__ import annotations

import math
from collections import defaultdict
from contextlib import closing
from dataclasses import dataclass,field
from pathlib import Path

from .basis import unpack
from .contracts import ENVIRONMENTS,GROUP_WEIGHTS,TEAMS,Term,tier
from .policy import Policy
from .scale import Calibration
from .storage import read_only


@dataclass(frozen=True)
class Subject:
    id: int
    key: str
    identity_key: str
    class_name: str
    en: str
    zh: str
    source: str
    shelf: str
    category: str
    kind: str
    level_limit: int


@dataclass(frozen=True)
class Endpoint:
    environment: str
    party_pp: tuple[float,float]
    net_pp: float
    straight: float
    continuous: float
    displayed_score: float
    cap_start: float
    contributions: dict[str,float]


@dataclass(frozen=True)
class Result:
    subject: Subject
    tier: int
    levels: int
    primary: Endpoint
    alternate: Endpoint


@dataclass
class Replayed:
    # For each changed level and team, replace the complete affected domain's
    # term set. A shared action or an alternative route is therefore counted once.
    terms: dict[tuple[str,int,str,str,str],tuple[Term,...]] = field(default_factory=dict)
    gates: dict[tuple[str,int,str],float] = field(default_factory=dict)


class Scores:
    def __init__(self, folder: Path, basis_name='score-basis.sqlite3', *, baseline_name='baseline.sqlite3', include_keys=None):
        self.folder=folder
        self.roster_path=folder/baseline_name
        with closing(read_only(self.roster_path)) as db:
            self.subjects={r['id']:Subject(**dict(r)) for r in db.execute('SELECT * FROM subject')}
            if include_keys is not None:
                self.subjects={i:s for i,s in self.subjects.items() if s.key in include_keys}
                if {s.key for s in self.subjects.values()} != set(include_keys):
                    raise ValueError('Published route missing from signed score bank')
            self.coverage={(r['subject'],r['tier']):r['levels'] for r in db.execute('SELECT * FROM tier') if r['subject'] in self.subjects}
            self.curves={r['tier']:Calibration(r['net_center'],r['index_center'],r['slope']) for r in db.execute('SELECT * FROM calibration')}
        self.by_key={s.key:s for s in self.subjects.values()}
        self.path=folder/basis_name
        with closing(read_only(self.path)) as db:
            layouts=defaultdict(list)
            for r in db.execute('SELECT * FROM coordinate ORDER BY layout,slot'):
                layouts[r['layout']].append((r['term_id'],r['group_id'],r['default_weight']))
            self.layouts={k:tuple(v) for k,v in layouts.items()}
            self.rows=[(r['subject'],r['tier'],r['environment'],r['team'],r['layout'],unpack(r['values_f64le']))
                       for r in db.execute('SELECT * FROM tier_basis ORDER BY subject,tier,environment,team,layout')
                       if include_keys is None or r['subject'] in self.subjects]
            self.gates={(r['subject'],r['tier'],r['environment']):r['cap_start_score'] for r in db.execute('SELECT * FROM gate')
                        if include_keys is None or r['subject'] in self.subjects}
        self.names_by_tier=defaultdict(set)
        for t,l in {(r[1],r[4]) for r in self.rows}:
            self.names_by_tier[t].update(k for k,_,_ in self.layouts[l])
        self.groups=tuple(GROUP_WEIGHTS)
        self.group_pos={g:i for i,g in enumerate(self.groups)}
        self.slots={l:{name:(i,self.group_pos[group],weight) for i,(name,group,weight) in enumerate(terms)}
                    for l,terms in self.layouts.items()}
        base=defaultdict(lambda:[0.]*len(self.groups));self.tier_vectors=defaultdict(list)
        for sid,t,e,j,l,values in self.rows:
            buckets=base[sid,t,e,j]
            self.tier_vectors[sid,t,e,j].append((l,values))
            for (_,g,w),value in zip(self.layouts[l],values,strict=True):
                buckets[self.group_pos[g]]+=value*w
        self.base_points={k:tuple(v) for k,v in base.items()}

    def _policy_weights(self, policy, extra_names=()):
        names=set().union(*self.names_by_tier.values())|set(extra_names)
        if unknown:=set(policy.terms)-names:raise ValueError(('unmeasured scoring terms',sorted(unknown)))
        for t,terms in policy.tier_terms.items():
            if unknown:=set(terms)-self.names_by_tier[t]-set(extra_names):
                raise ValueError(('unmeasured tier scoring terms',t,sorted(unknown)))
        return {(t,l):policy.weights(t,layout) for t in self.curves for l,layout in self.layouts.items()}

    def level_terms(self, subject_key:str, level:int, environment:str, team:str) -> tuple[Term,...]:
        sid=self.by_key[subject_key].id
        with closing(read_only(self.path)) as db:
            row=db.execute('SELECT layout,values_f64le FROM level_basis WHERE subject=? AND level=? AND environment=? AND team=?',
                           (sid,level,ENVIRONMENTS.index(environment),TEAMS.index(team))).fetchone()
        if row is None:raise KeyError((subject_key,level,environment,team))
        return tuple(Term(k,g,v,w) for (k,g,w),v in zip(self.layouts[row[0]],unpack(row[1]),strict=True))

    def repeated_days(self, replayed, subject_key, level, environment, team, measurements):
        """Replace a complete, reviewed A/B day domain. Retain all existing weights."""
        from .adventure.repeated_scoring import day_terms

        slot = (subject_key, level, environment, team)
        key = (*slot, "days")
        if key in replayed.terms:
            raise ValueError('days already supplied for this scoring coordinate')
        template = tuple(t for t in self.level_terms(*slot) if t.group == "days")
        terms = day_terms(slot, template, measurements)
        replayed.terms[key] = terms
        return terms

    def task_contributions(self, subject_key, stage, environment, policy, replayed=None):
        """Explain the same projection using its saved tier rows and only the changed level vectors."""
        sid=self.by_key[subject_key].id;e=ENVIRONMENTS.index(environment);out=defaultdict(list)
        for j,part in enumerate(policy.teams):
            for layout,values in self.tier_vectors[sid,stage,e,j]:
                dims=self.layouts[layout];weights=policy.weights(stage,dims)
                for (key,_,_),value,w in zip(dims,values,weights,strict=True):out[key].append(part*w*value)
        if replayed is not None:
            for (key,lv,env,team,g),revised in replayed.terms.items():
                if key!=subject_key or tier(lv)!=stage or env!=environment:continue
                part=policy.teams[TEAMS.index(team)]/self.coverage[sid,stage]
                before=tuple(r for r in self.level_terms(key,lv,env,team) if r.group==g)
                for sign,rows in ((-1,before),(1,revised)):
                    dims=tuple((r.term_id,r.group,r.default_weight) for r in rows)
                    for r,w in zip(rows,policy.weights(stage,dims),strict=True):out[r.term_id].append(sign*part*w*r.raw_seat_pp)
        return {k:math.fsum(v) for k,v in out.items()}

    def evaluate(self, policy:Policy | None=None, replayed:Replayed | None=None, *, group_kernel=None) -> dict[tuple[str,int],Result]:
        policy=policy or Policy();replayed=replayed or Replayed()
        extra={term.term_id for terms in replayed.terms.values() for term in terms}
        groups=self.groups
        weights=self._policy_weights(policy,extra)
        ratios={t:tuple((policy.groups|policy.tier_groups.get(t,{})).get(g,GROUP_WEIGHTS[g])/GROUP_WEIGHTS[g]
                        for g in groups) for t in self.curves}
        points=(group_kernel(ratios) if group_kernel is not None else
                {k:[a*b for a,b in zip(values,ratios[k[1]],strict=True)] for k,values in self.base_points.items()})
        if policy.terms or any(policy.tier_terms.values()):
            # Changing one task weight touches only that task's coordinate.
            # Crossed levels with different layouts remain separate until this sum.
            adjustments={}
            for t in self.curves:
                changed=policy.terms|policy.tier_terms.get(t,{})
                for layout,slots in self.slots.items():
                    adjustments[t,layout]=[(i,g,weights[t,layout][i]-w*ratios[t][g])
                        for name in changed if name in slots for i,g,w in (slots[name],)]
            for sid,t,e,j,l,values in self.rows:
                for i,g,diff in adjustments[t,l]:points[sid,t,e,j][g]+=values[i]*diff
        for (key,lv,env,team,group),new in replayed.terms.items():
            sid=self.by_key[key].id;t=tier(lv);old=self.level_terms(key,lv,env,team)
            old=tuple(term for term in old if term.group==group)
            if not old or any(term.group!=group for term in new) or len({term.term_id for term in new})!=len(new):
                raise ValueError(('invalid replacement',key,lv,group))
            def weighted(terms):
                layout=tuple((v.term_id,v.group,v.default_weight) for v in terms)
                return math.fsum(v.raw_seat_pp*w for v,w in zip(terms,policy.weights(t,layout),strict=True))
            points[sid,t,ENVIRONMENTS.index(env),TEAMS.index(team)][groups.index(group)]+=(weighted(new)-weighted(old))/self.coverage[sid,t]
        by_subject=defaultdict(dict)
        for sid,t,e in sorted({(sid,t,e) for sid,t,e,_ in points}):
            k=self.subjects[sid].key;env=ENVIRONMENTS[e]
            sides=[points[sid,t,e,i] for i in range(2)]
            party=tuple(math.fsum(s) for s in sides)
            net=math.fsum(w*x for w,x in zip(policy.teams,party,strict=True))
            totals={g:math.fsum(policy.teams[i]*sides[i][n] for i in (0,1)) for n,g in enumerate(groups)}
            cap=replayed.gates.get((k,t,env),self.gates[sid,t,e]);curve=self.curves[t]
            raw,value=curve.project(net)
            by_subject[sid][t,e]=Endpoint(env,party,net,raw,value,curve.presentation_value(value),cap,totals)
        out={}
        for sid,ends in by_subject.items():
            stages=sorted({t for t,e in ends});count=sum(self.coverage[sid,t] for t in stages)
            # The applicable number of published levels sets the career share.
            # Compare the continuous values before formatting either score.
            means=[math.fsum(ends[t,e].continuous*self.coverage[sid,t] for t in stages)/count for e in (0,1)]
            chosen=int(means[1]>means[0]+1e-10)
            subject=self.subjects[sid]
            for t in stages:out[subject.key,t]=Result(subject,t,self.coverage[sid,t],ends[t,chosen],ends[t,1-chosen])
        return out

    def audit_prior(self, results, *, changed=frozenset(), selected=None, tolerance=1e-7):
        errors=[];matched=0;really_changed=set()
        # This audit is explicitly against the historical compressed witness.
        old_totals=defaultdict(lambda:[0.,0.])
        old_levels=defaultdict(int)
        for (name,t),record in results.items():
            old_levels[name]+=record.levels
            for end in (record.primary,record.alternate):
                idx=ENVIRONMENTS.index(end.environment)
                old_totals[name][idx]+=record.levels*self.curves[t].archived_project(end.net_pp,end.cap_start)[1]
        with closing(read_only(self.folder/'baseline.sqlite3')) as db:
            query='SELECT s.key,w.*,t.original_environment FROM witness w JOIN subject s ON s.id=w.subject JOIN tier t ON t.subject=w.subject AND t.tier=w.tier'
            for r in db.execute(query):
                key=r['key'],r['tier'];row=results.get(key)
                if selected is not None and key[0] not in selected:continue
                if row is None:
                    errors.append(('missing',*key));continue
                val=row.primary if row.primary.environment==r['environment'] else row.alternate
                delta=max(abs(val.party_pp[i]-r[c]) for i,c in enumerate(('mixed_net_pp','bard_net_pp')))
                prior_curve=self.curves[r['tier']]
                prior_x=prior_curve.archived_project(val.net_pp,val.cap_start)[1]
                means=[v/old_levels[key[0]] for v in old_totals[key[0]]]
                historical_env=ENVIRONMENTS[int(means[1]>means[0]+1e-10)]
                if delta>tolerance or prior_curve.archived_presentation(prior_x,val.cap_start)!=r['published_score'] or historical_env!=r['original_environment']:
                    if key in changed:really_changed.add(key)
                    else:errors.append((*key,r['environment'],delta,val.displayed_score,r['published_score']))
                else:matched+=1
        if errors:raise ValueError(('unexplained changes against prior measurements',len(errors),errors[:12]))
        return {'unchanged_environment_scores':matched,'explained_changed_tiers':len(really_changed)}
