"""Reconstruct the private corpus's per-task seat vectors from its own observed parties and offers."""
from __future__ import annotations

from collections import defaultdict
from contextlib import closing
import gzip
import json
import math
from pathlib import Path
import runpy
import sqlite3
from statistics import mean

from .basis import pack,unpack
from .contracts import GROUP_WEIGHTS,LEVELS,tier
from .function.core import AXES,AXIS_W,CASE_W,FIELDS,FIELD_W,sampled_seat,seat
from .private_archive import TRIAL
from .storage import NOTES,PRIVATE,csv_rows,new_database,read_only


SCHEMA='''
CREATE TABLE coordinate(tier INTEGER,slot INTEGER,term TEXT,task_group TEXT,label TEXT,default_weight REAL,unit TEXT,
    PRIMARY KEY(tier,slot),UNIQUE(tier,term)) WITHOUT ROWID;
CREATE TABLE points(subject TEXT,level INTEGER,team INTEGER,values_f64le BLOB NOT NULL,parent_f64le BLOB NOT NULL,
    PRIMARY KEY(subject,level,team)) WITHOUT ROWID;
'''


def build(folder=PRIVATE,source=TRIAL):
    from .damage.reference import decoded,make
    from .damage.store import CN
    from .storage import ROOT,atomic_bytes
    public_operand=ROOT/'tmp/strength-vectors/stage/damage-score-reference.json'
    operand=folder/'damage-score-reference.json'
    if not operand.is_file():
        if public_operand.is_file():atomic_bytes(operand,public_operand.read_bytes())
        else:make(folder,require_comparison=False)
    spending,windows,_,replacement=decoded(operand.read_text('utf8'))
    catalogue=runpy.run_path(str(source/'catalogue.py'))['CAT']
    field_trial=NOTES.parent/'tier-adventure-days/field-trial';legacy=NOTES.parent/'overall-score-trial'
    day_cards=json.loads((field_trial.parent/'cards.json').read_text('utf8'))['cards']
    day_id={r['name']:i for i,r in enumerate(day_cards)}
    points=defaultdict(dict);parents_measured=defaultdict(dict);layouts=defaultdict(dict)

    def put(key,lv,team,term,group,weight,value,label,parent):
        t=tier(lv);role=(key,lv,team)
        if term in points[role] or not math.isfinite(value):raise ValueError(('invalid private measurement',role,term))
        signature=(group,weight,label)
        if term in layouts[t] and layouts[t][term]!=signature:raise ValueError(('inconsistent task',term))
        layouts[t][term]=signature;points[role][term]=value;parents_measured[role][term]=parent

    parents={v['base'] for v in catalogue.values()}
    official_days={}
    for row in csv_rows(field_trial.parent/'trial/day-levels.csv.gz'):
        if row['身份'] in parents and row['用途']=='中心':
            team=('混合队','同阶诗人队').index(row['队伍'])
            official_days[row['身份'],int(row['等级']),row['任务'],team]=float(row['席位净增pp'])
    for row in csv_rows(source/'days.csv.gz'):
        k,lv,task,team=row['key'],int(row['等级']),row['任务'],int(row['队伍0混合1诗人'])
        val=official_days[catalogue[k]['base'],lv,task,team]+float(row['平均净增pp'])-float(row['本职净增pp'])
        put(k,lv,team,f'day.{day_id[task]}','days',.1,val,task,official_days[catalogue[k]['base'],lv,task,team])

    public_field={}
    for row in csv_rows(field_trial/'functional-fields.csv.gz'):
        if row['身份'] in parents and row['动作和专注另有占用']=='0':
            public_field[row['身份'],int(row['等级']),row['岗位'],int(row['现场0或1'])]=tuple(float(row[v]) for v in ('混合队归因pp','诗人队归因pp'))
    for row in csv_rows(source/'field-levels.csv.gz'):
        if row['锁主动作和专注']!='0':continue
        k,lv,n,site=row['key'],int(row['等级']),row['岗位'],int(row['现场']);parent=catalogue[k]['base'];ix=FIELDS.index(n)
        actor,ref,bard,base=(tuple(float(row[c+s]) for s in ('甲','乙')) for c in ('本人','替补','诗人','本职'))
        for team in (0,1):
            value=public_field[parent,lv,n,site][team]+sampled_seat(actor,ref,bard,team)-sampled_seat(base,ref,bard,team)
            put(k,lv,team,f'field.{ix}.{site}.t{tier(lv)}','field',FIELD_W[ix]/2,value,f'{n}（现场 {site+1}）',public_field[parent,lv,n,site][team])

    for row in csv_rows(source/'functional-levels.csv.gz'):
        k,lv,ax,case=row['key'],int(row['等级']),row['分项'],row['题目'];i=AXES.index(ax);j='ABCD'.index(case)
        x,b,h=(float(row[c]) for c in ('本人达成','替补达成','诗人达成'))
        for team in (0,1):put(k,lv,team,f'control.{i}.{j}','control',AXIS_W[i]*.5*CASE_W[j],seat(x,b,h,team),ax+' '+case,seat(float(row['本职达成']),b,h,team))

    # Re-read the original matched public and private control parties, including
    # the actual resource lock. Only the original unlocked/paid outcomes are scored.
    control_sets=(('ward-levels.csv.gz',('危险','站位','火力','保留主动作和专注'),'综合任务达成'),
                  ('alarm-levels.csv.gz',('任务','站位','保留主动作和专注'),'指定目标全部达成'),
                  ('civil-levels.csv.gz',('任务条件',),'整件达成'))
    for filename,context,result in control_sets:
        def load(p,accepted):
            out={}
            for row in csv_rows(p/filename):
                if row['身份'] in accepted:
                    out[row['身份'],int(row['等级']),tuple(row[c] for c in context)]=float(row[result])
            return out
        keep=parents|{'Ref','Bard'};old=load(legacy,keep);actual=load(source,keep|set(catalogue))
        def context_term(coords):
            if filename.startswith('ward'):
                hazard,pos,fire,lock=coords
                if lock!='0':return None
                ix=('箭阵','光耀').index(hazard)*4+('集中','分散').index(pos)*2+('齐射','集火').index(fire)
                return f'ward.{ix}',.02/8
            if filename.startswith('alarm'):
                task,pos,reserve=coords;ix=('先攻','豁免','指定一人豁免').index(task)
                if reserve not in ('0','2'):return None
                col=8*ix+4*('集中','分散').index(pos)+int(reserve)
                return f'alarm.{col}',(.01,.005,.005)[ix]*(.75 if reserve=='0' else .25)/2
            j=('普通验签','严格验签','明亮走廊','昏暗走廊','远地无树','远地配树').index(coords[0]);return f'civil.{j}',.005/(2 if j<2 else 4)
        for (k,lv,coords),x in actual.items():
            if k not in catalogue or (term:=context_term(coords)) is None:continue
            parent=catalogue[k]['base'];src=(lv,coords)
            for team in (0,1):
                def net(bank,name):return seat(bank[name,*src],bank['Ref',*src],bank['Bard',*src],team)
                value=net(old,parent)+net(actual,k)-net(actual,parent)
                put(k,lv,team,term[0],'control',term[1],value,'／'.join(coords),net(old,parent))

    public_damage=defaultdict(lambda:[0.,0.]);comparison=defaultdict(lambda:[0.,0.])
    for row in csv_rows(NOTES.parent/'dpr-class-matrix/official/profiles.csv.gz'):
        cls=row['身份']
        if cls not in parents|{'Bard'}:continue
        key=cls,int(row['等级']),CN[row['分项']];w=float(row['中央权重'])
        for i,n in enumerate(('N可归因%','own可归因%')):public_damage[key][i]+=w*float(row[n])/100
    for lv in range(1,21):
        with gzip.open(source/f'.cache/damage-public-{lv}.json.gz','rt',encoding='utf8') as inp:
            for cls,lane,_,w,_,views,_ in json.load(inp):
                if cls!='Bard':continue
                for i,n in enumerate(('N','own')):comparison[cls,lv,lane][i]+=w*views[n]/100
    for row in csv_rows(source/'damage-levels.csv.gz'):
        k,lv,lane=row['key'],int(row['lv']),row['lane'];t=tier(lv);cls=catalogue[k]['base'];b=replacement(lv,lane)
        cn=next(c for c,l in CN.items() if l==lane)
        for i,view in enumerate(('N','own')):
            x=float(row[view])/100;par=float(row[('parentN','parentOwn')[i]])/100
            h=comparison['Bard',lv,lane][i]
            for team in (0,1):
                val=seat(public_damage[cls,lv,lane][i],b,public_damage['Bard',lv,lane][i],team)+seat(x,b,h,team)-seat(par,b,h,team)
                weight=spending[cn[-2:]]
                anchor=seat(public_damage[cls,lv,lane][i],b,public_damage['Bard',lv,lane][i],team)
                put(k,lv,team,f'damage.common.{lane}.{view}','damage',.05/6*(weight if i else 1-weight),val,cn+' '+view,anchor)
                for j,(kind,paid,site) in enumerate(windows[t-1]):
                    if kind==cn and int(paid)==i:put(k,lv,team,f'damage.tier.{t}.{j}','damage',.05/8,val,site,anchor)

    seen=defaultdict(list)
    with new_database(folder/'private-basis.sqlite3',SCHEMA,page_size=16384) as db:
        orders={t:sorted(items) for t,items in layouts.items()}
        for t,keys in orders.items():
            for group,expected in GROUP_WEIGHTS.items():
                mass=math.fsum(layouts[t][k][1] for k in keys if layouts[t][k][0]==group)
                if abs(mass-expected)>1e-10:raise ValueError(('incomplete private task coverage',t,group,mass))
            db.executemany('INSERT INTO coordinate VALUES(?,?,?,?,?,?,?)',
                ((t,i,k,layouts[t][k][0],layouts[t][k][2],layouts[t][k][1],'seat_pp') for i,k in enumerate(keys)))
        for (k,lv,j),vals in points.items():
            t=tier(lv);keys=orders[t]
            if set(vals)!=set(keys):raise ValueError(('private action vector missing terms',k,lv,j,set(keys)-set(vals)))
            db.execute('INSERT INTO points VALUES(?,?,?,?,?)',(k,lv,j,pack(tuple(vals[name] for name in keys)),
                       pack(tuple(parents_measured[k,lv,j][name] for name in keys))))
            for group in GROUP_WEIGHTS:
                seen[k,t,j,group].append(math.fsum(vals[n]*layouts[t][n][1] for n in keys if layouts[t][n][0]==group))
        with closing(read_only(folder/'private.sqlite3')) as original:
            maximum=0.
            for r in original.execute('SELECT * FROM module_value'):
                k,t,g=r['subject'],r['tier'],r['task_group']
                for j,c in enumerate(('mixed_seat_pp','bard_seat_pp')):
                    diff=abs(mean(seen[k,t,j,g])-r[c]*r['default_weight']);maximum=max(maximum,diff)
                    if diff>1e-7:raise ValueError(('private term reconstruction',k,t,j,g,diff))
    return {'private_level_team_vectors':len(points),'score_coordinates_per_level':len(orders[1]),'largest_stage_group_pp_error':maximum}
