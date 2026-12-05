"""Read and project the private archive in its own scope and calibration."""
from __future__ import annotations

from collections import defaultdict
from contextlib import closing
from pathlib import Path
import math

from .contracts import GROUP_WEIGHTS,TEAMS
from .policy import Policy
from .report import table
from .scale import Calibration
from .storage import NOTES,PRIVATE,csv_rows,read_only


def rankings(folder:Path=PRIVATE,policy:Policy|None=None,*,mode='current'):
    p=policy or Policy()
    if p.terms or any(p.tier_terms.values()):raise ValueError('This private edition has four group-level paired policies. Individual tasks require the private level replay.')
    curves={int(r['Tier']):Calibration(*(float(r[n]) for n in ('净增中心pp','档序中心','每pp斜率')))
            for r in csv_rows(NOTES.parent/'tier-adventure-days/field-trial/conversion.csv')}
    groups=defaultdict(dict);data={}
    with closing(read_only(folder/'private.sqlite3')) as db:
        for r in db.execute('SELECT * FROM module_value'):
            groups[r['subject'],r['tier']][r['task_group']]=r['mixed_seat_pp'],r['bard_seat_pp']
        for r in db.execute('SELECT s.*,v.label,v.scope,v.class_name FROM stage s JOIN subject v ON v.key=s.subject'):
            k,t=r['subject'],r['tier'];w=GROUP_WEIGHTS|p.groups|p.tier_groups.get(t,{})
            pair=tuple(math.fsum(w[g]*v[j] for g,v in groups[k,t].items()) for j in range(2))
            q=math.fsum(a*b for a,b in zip(p.teams,pair,strict=True));cap=r['cap_start_score'];curve=curves[t]
            _,value=getattr(curve,'archived_project',curve.project)(q,cap)
            v=getattr(curve,'archived_presentation',curve.presentation_value)(value,cap)
            if p==Policy() and v!=r['score']:raise ValueError(('private migration mismatch',k,t))
            data[k,t]=(r['label'],r['scope'],r['class_name'],f'{v:.3f}')
    lines=['# 自家私设的历史四阶段强度评测','','本入口读取迁移前的压缩计分归档，不将其分数套用当前线性尺度的档位或P。已有逐级基表的现行私有查询使用当前换算。','']
    for scope in ('现行','历史'):
        keys=sorted({k for (k,t),r in data.items() if r[1]==scope},key=lambda k:(data[k,1][2],data[k,1][0],k))
        lines+=['## '+('现行作品' if scope=='现行' else '历史稿对照'),'',
                *table(('作品','本职','T1','T2','T3','T4'),((data[k,1][0],data[k,1][2],*(data[k,t][3] for t in range(1,5))) for k in keys)),'']
    return '\n'.join(lines)+'\n'
