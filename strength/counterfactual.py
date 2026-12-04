"""Plan one source-qualified joint intervention, then materialise only its changed score coordinates."""
from __future__ import annotations

from collections import Counter,defaultdict
from contextlib import closing
from pathlib import Path

from .changes import Scenario
from .contracts import ENVIRONMENTS,TEAMS,Term
from .edits import save_variant,separate_day_mix
from .runtime import edition_key
from .scoring import Replayed,Scores
from .storage import read_only


def _subjects(folder,requested):
    with closing(read_only(folder/'baseline.sqlite3')) as db:
        rows=[dict(r) for r in db.execute('SELECT * FROM subject')]
    if requested is not None:
        wanted=set(requested)
        if unknown:=wanted-{r['key'] for r in rows}:raise KeyError(('unknown measured identities',sorted(unknown)))
        return [r for r in rows if r['key'] in wanted]
    from .scope import public_keys
    allowed=public_keys(folder)
    return [r for r in rows if r['identity_key'] in allowed]


def _unit(r):return Term(r['term_id'],r['group'],float(r['raw_seat_pp']),float(r['default_weight']))


def _damage_plan(folder, request, records, gate_lanes, *, scoring_only=False):
    """Include the actual comparison parties, including those outside the requested report."""
    from .damage import planner
    from .damage import Reader
    direct = {(s['identity_key'], s['shelf']): s for s in records}
    references = {}
    with Reader(folder) as reader:
        for node in direct:
            dependencies = reader.score_dependencies(node[0], shelf=node[1], estimand='published')
            references[node] = {(d['identity'], d['shelf']) for d in dependencies if d.get('identity')}
            references[node].add(node)
    needed = set().union(*references.values()) if references else set()
    compared = {node for node,_,_ in gate_lanes}
    proposal = planner.plan(folder, request, identity=sorted({i for i, _ in needed|compared}), register=False)
    tasks = [task for task in proposal['tasks'] if
             (task['identity'], task['shelf']) in direct or
             (task.get('affects_personal', True) and
              ((task['identity'], task['shelf']) in needed or
               ((task['identity'], task['shelf']),task['level'],task['lane']) in gate_lanes))]
    full_tasks=len(tasks)
    if scoring_only:
        # A change confined to outside support can change a full-resource DPR
        # table without changing either personal budget or a qualification N.
        tasks=[task for task in tasks if task.get('affects_personal',True)]
    changes = defaultdict(set)
    for task in tasks:
        if task.get('affects_personal', True):
            changes[task['level']].add((task['identity'], task['shelf']))
    recipients = []
    for node, deps in references.items():
        record = direct[node]
        for lv, touched in changes.items():
            if lv <= record['level_limit'] and deps & touched:
                recipients.append([record['key'], node[0], node[1], lv])
    proposal['tasks'] = tasks
    proposal['affected'] = sorted({(t['identity'], t['shelf'], t['level']) for t in tasks})
    proposal['score_recipients'] = sorted(recipients)
    proposal['qualification_reference_lanes'] = len(gate_lanes)
    proposal['full_resource_only_tasks_deferred'] = full_tasks-len(tasks)
    return proposal


def plan(folder:Path, scenario:Scenario, *, identities=None, scoring_only=False):
    effective=separate_day_mix(scenario);request=effective.intervention()
    if not effective.resources and not effective.scenes:
        return {'status':'ready','route':'score_projection','new_dice':0,'new_task_measurements':0,
                'affected':[],'unresolved':[],'identity_scope':sorted(identities) if identities is not None else None}
    from .function import FunctionStore
    records=_subjects(folder,identities)
    func=[];inherited=0;unresolved=[];gate_lanes=set()
    with FunctionStore(folder) as f:
        for s in records:
            for lv in range(1,s['level_limit']+1):
                for env in ENVIRONMENTS:
                    for team in TEAMS:
                        result=f.plan(request,identity=s['key'],level=lv,environment=env,team=team)
                        for dep in result.get('qualification_damage_dependencies',()):
                            node=dep['identity'],dep['shelf']
                            gate_lanes.update((node,dep['level'],lane) for lane in dep['lanes'])
                        missing=result.get('required_inputs',[])
                        if missing:unresolved.extend({'coordinate':[s['key'],lv,env,team],'missing':m} for m in missing)
                        work=[a for a in result.get('affected',[]) if a.get('execution')!='reuse']
                        if work:
                            func.append({'coordinate':[s['key'],lv,env,team],
                                         'tasks':sorted({a['task_id'] for a in work}),
                                         'execution':dict(Counter(a.get('execution','execute_joint') for a in work))})
                        else:inherited+=1
    physical=_damage_plan(folder,request,records,gate_lanes,scoring_only=scoring_only)
    unresolved.extend(physical.get('unresolved',()))
    return {'status':'missing' if unresolved else 'ready','route':'joint_intervention','request':request,
            'identity_scope':sorted(identities) if identities is not None else None,'unresolved':unresolved,
            'damage':physical,'function':func,'function_contexts_reused':inherited,
            'affected':{'physical_cells':len(physical.get('tasks',[])),'physical_score_recipients':len(physical['score_recipients']),'functional_contexts':len(func)}}


def calculate(folder:Path,scenario:Scenario,out:Path,*,identities=None,scoring_only=False):
    scenario=separate_day_mix(scenario);edition=edition_key(folder)
    proposal=plan(folder,scenario,identities=identities,scoring_only=scoring_only)
    if proposal['unresolved']:raise ValueError(('unmeasured conditions in joint intervention',proposal['unresolved'][:12]))
    edited=Replayed();summary={k:proposal[k] for k in ('route','identity_scope','unresolved','affected')}
    summary['scoring_only']=scoring_only
    summary['full_resource_only_tasks_deferred']=proposal.get('damage',{}).get('full_resource_only_tasks_deferred',0)
    if proposal['route']=='score_projection':
        save_variant(out,edition,scenario,edited,summary);return summary
    from .damage.replay import replay as damage_replay
    from .damage import Reader
    from .function import FunctionStore
    request=scenario.intervention();matrix=Scores(folder)
    side=out.parent/(out.stem+'-evidence');side.mkdir(parents=True,exist_ok=True)
    if physical:=proposal['damage']['tasks']:
        receipt=damage_replay(folder,request,tasks=physical,variant_dir=side,local_only=True)
        summary['physical_execution']=receipt
        with Reader(folder,edition=proposal['damage']['edition'],variant_dir=side) as d:
            for key,natural,shelf,lv in proposal['damage']['score_recipients']:
                for env in ENVIRONMENTS:
                    for team in TEAMS:
                        rows=d.score_terms(natural,lv,env,team,shelf)
                        val=tuple(_unit(r) for r in rows)
                        prior=tuple(x for x in matrix.level_terms(key,lv,env,team) if x.group=='damage')
                        if sorted(val,key=lambda r:r.term_id)!=sorted(prior,key=lambda r:r.term_id):edited.terms[key,lv,env,team,'damage']=val
    with FunctionStore(folder) as functions:
        for item in proposal['function']:
            k,lv,env,team=item['coordinate'];coords={'identity':k,'level':lv,'environment':env,'team':team}
            result=functions.replay(request,**coords,
                                    damage_variant_dir=side if physical else None,
                                    damage_edition=proposal['damage']['edition'] if physical else None)
            if result.get('missing'):raise ValueError(('missing conditional replay',coords,result['missing']))
            rows=result.get('score_terms')
            if rows is None:rows=functions.score_terms(k,lv,env,team,rules=request)
            groups=defaultdict(list)
            for row in rows:groups[row['group']].append(_unit(row))
            if set(groups)!={'days','field','control'}:raise ValueError(('incomplete jointly replayed task terms',coords))
            prior=matrix.level_terms(k,lv,env,team)
            for g,v in groups.items():
                recorded=sorted((x for x in prior if x.group==g),key=lambda x:x.term_id)
                if sorted(v,key=lambda x:x.term_id)!=recorded:edited.terms[k,lv,env,team,g]=tuple(v)
            for gate in result.get('tier_gates',[]):
                gkey=k,int(gate['tier']),env;cap=float(gate['cap_start_score'])
                if gkey in edited.gates and edited.gates[gkey]!=cap:raise ValueError(('joint gate disagreement',gkey))
                edited.gates[gkey]=cap
            if result.get('gate_replay_required') and not result.get('tier_gates'):
                raise ValueError(('qualification still needs a joint measurement',coords))
    summary['changed_level_team_groups']=len(edited.terms);summary['changed_gates']=len(edited.gates)
    save_variant(out,edition,scenario,edited,summary)
    return summary
