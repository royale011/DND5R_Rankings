"""Evaluate measured private task coordinates without opening the public ranking publication."""
from __future__ import annotations

from collections import defaultdict
from contextlib import closing
from pathlib import Path
import math

from .basis import unpack
from .contracts import tier
from .edits import separate_day_mix
from .report import table
from .scale import Calibration
from .percentiles import displayed_position
from .storage import read_only


def numeric(folder,scenario,*,original=False):
    from .private_edition import selected
    basis_file,limits_file,_=selected(folder,original=original)
    scenario=separate_day_mix(scenario)
    policy=scenario.policy
    if scenario.resources or scenario.scenes:
        from .private_replay import resolve
        adjustments,cap_updates=resolve(folder,scenario,basis_file=basis_file,limits_file=limits_file)
    else:adjustments={};cap_updates={}
    totals=defaultdict(lambda:[[],[]]);valid=set();results=[]
    with closing(read_only(basis_file)) as db:
        dims=defaultdict(list)
        for r in db.execute('SELECT * FROM coordinate ORDER BY tier,slot'):
            dims[r['tier']].append((r['term'],r['task_group'],r['default_weight']));valid.add(r['term'])
        for t,items in dims.items():
            if unseen:=set(policy.tier_terms.get(t,{}))-{k for k,_,_ in items}:raise ValueError(('unmeasured private tier terms',t,sorted(unseen)))
        if unseen:=set(policy.terms)-valid:raise ValueError(('unmeasured private terms',sorted(unseen)))
        weights={t:policy.weights(t,d) for t,d in dims.items()}
        for r in db.execute('SELECT * FROM points ORDER BY subject,level,team'):
            k,lv,j=r['subject'],r['level'],r['team'];t=tier(lv)
            vec=adjustments.get((k,lv,j),unpack(r['values_f64le']))
            totals[k,t][j].append(math.fsum(x*w for x,w in zip(vec,weights[t],strict=True)))
    with closing(read_only(folder/'private.sqlite3')) as db:
        curves={r['tier']:Calibration(r['net_center'],r['index_center'],r['slope']) for r in db.execute('SELECT * FROM calibration')}
        with closing(read_only(limits_file)) as limits:
            caps={(r['subject'],r['tier']):r['cap_start_score'] for r in limits.execute('SELECT subject,tier,cap_start_score FROM stage')}
        for r in db.execute('SELECT s.*,p.label,p.scope,p.class_name FROM stage s JOIN subject p ON p.key=s.subject ORDER BY s.subject,s.tier'):
            k,t=r['subject'],r['tier'];pair=tuple(math.fsum(v)/len(v) for v in totals[k,t]);net=math.fsum(w*v for w,v in zip(policy.teams,pair,strict=True))
            curve=curves[t];cap=cap_updates.get((k,t),caps[k,t])
            project=getattr(curve,'archived_project',curve.project) if original else curve.project
            presentation=getattr(curve,'archived_presentation',curve.presentation_value) if original else curve.presentation_value
            raw,continuous=project(net,cap)
            results.append({'key':k,'tier':t,'label':r['label'],'scope':r['scope'],'class_name':r['class_name'],
                            'teams':pair,'net_pp':net,'straight':raw,'continuous':continuous,'score':presentation(continuous,cap)})
    return results


def evaluate(folder,scenario,*,mode='current'):
    rows=numeric(folder,scenario);by={(r['key'],r['tier']):r for r in rows}
    from .bands import label as band_label
    from .private_repeatability import reviews as private_pairs
    from .changes import Scenario
    paired=private_pairs(folder) if scenario==Scenario.from_dict({}) else {}
    def label(r):return f"{band_label(r['tier'],r['continuous'],paired.get((r['key'],r['tier'])),provisional=True)} · {r['score']:.3f} · {displayed_position(r['tier'],r['continuous'])}" if mode=='current' else f"{r['score']:.3f}"
    text=['# 自家作品的私有评测','']
    for scope,title in (('现行','现行作品'),('历史','历史稿对照')):
        keys=sorted({r['key'] for r in rows if r['scope']==scope},key=lambda k:(by[k,1]['class_name'],by[k,1]['label']))
        text+=['## '+title,'',*table(('作品','本职','T1','T2','T3','T4'),
                   ((by[k,1]['label'],by[k,1]['class_name'],*(label(by[k,t]) for t in range(1,5))) for k in keys)),'']
    return '\n'.join(text)+'\n'
