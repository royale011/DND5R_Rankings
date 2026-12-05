"""Preserve the existing private trial without distributing its sources, measurements or reviews."""
from __future__ import annotations

import json
from collections import defaultdict
from statistics import mean
from pathlib import Path

from .scale import Calibration,DisplayBands
from .storage import NOTES,PRIVATE,ROOT,checksum,csv_rows,new_database


TRIAL=ROOT/'homebrews/.work-notes/2026-12-01-homebrew-strength-trial'
SCHEMA='''
CREATE TABLE origin(name TEXT PRIMARY KEY, sha256 TEXT NOT NULL) WITHOUT ROWID;
CREATE TABLE calibration(tier INTEGER PRIMARY KEY, net_center REAL NOT NULL, index_center REAL NOT NULL, slope REAL NOT NULL);
CREATE TABLE parent_stage(class_name TEXT NOT NULL,tier INTEGER NOT NULL,cap_start_score REAL NOT NULL,display_score REAL NOT NULL,
    PRIMARY KEY(class_name,tier)) WITHOUT ROWID;
CREATE TABLE subject(key TEXT PRIMARY KEY,class_name TEXT NOT NULL,label TEXT NOT NULL,scope TEXT NOT NULL,source_sha256 TEXT NOT NULL) WITHOUT ROWID;
CREATE TABLE stage(subject TEXT NOT NULL REFERENCES subject(key),tier INTEGER NOT NULL,mixed_pp REAL NOT NULL,bard_pp REAL NOT NULL,
    cap_start_score REAL NOT NULL,score REAL NOT NULL,raw_score REAL NOT NULL,base_mixed_pp REAL NOT NULL,base_bard_pp REAL NOT NULL,
    PRIMARY KEY(subject,tier)) WITHOUT ROWID;
CREATE TABLE delta(subject TEXT NOT NULL,tier INTEGER NOT NULL,task_group TEXT NOT NULL,mixed_pp REAL NOT NULL,bard_pp REAL NOT NULL,
    FOREIGN KEY(subject,tier) REFERENCES stage(subject,tier),PRIMARY KEY(subject,tier,task_group)) WITHOUT ROWID;
CREATE TABLE module_value(subject TEXT NOT NULL,tier INTEGER NOT NULL,task_group TEXT NOT NULL,
    mixed_seat_pp REAL NOT NULL,bard_seat_pp REAL NOT NULL,default_weight REAL NOT NULL,
    FOREIGN KEY(subject,tier) REFERENCES stage(subject,tier),PRIMARY KEY(subject,tier,task_group)) WITHOUT ROWID;
CREATE TABLE observation(id INTEGER PRIMARY KEY, source TEXT NOT NULL REFERENCES origin(name), subject TEXT NOT NULL,
    level INTEGER,tier INTEGER, context_json TEXT NOT NULL);
CREATE INDEX observed_case ON observation(subject,source,level,tier);
CREATE TABLE metric(id INTEGER PRIMARY KEY,name TEXT NOT NULL,layer TEXT NOT NULL,unit TEXT NOT NULL,
    UNIQUE(name,layer,unit));
CREATE TABLE value(observation INTEGER NOT NULL REFERENCES observation(id),metric INTEGER NOT NULL REFERENCES metric(id),value REAL NOT NULL,
    PRIMARY KEY(observation,metric)) WITHOUT ROWID;
CREATE TABLE condition_case(subject TEXT NOT NULL,level INTEGER NOT NULL,task TEXT NOT NULL,assumption TEXT NOT NULL,
    unit_as_printed TEXT NOT NULL,center REAL NOT NULL,alternative REAL NOT NULL,difference REAL NOT NULL,
    PRIMARY KEY(subject,level,task,assumption)) WITHOUT ROWID;
'''

# Columns not declared as measured values remain part of the explicit task or
# actor context. A scope, source, probability, actor statistic and score cannot
# become interchangeable simply because the source encoded them as numbers.
OUTCOMES={
    'alarm-levels.csv.gz':{'rate':'指定目标全部达成'},
    'civil-levels.csv.gz':{'rate':'整件达成'},
    'joint-levels.csv.gz':{'rate':'只计本人击破 只计无动作支援 两项同时完成'},
    'ward-levels.csv.gz':{'rate':'全员连续留岗 终场全员可行动 各人终场 主动作交付 后续解封达成 常规位未动用 综合任务达成 独立护持交付 护持全程四人 护持终场四人 护持主动作交付','hp':'临时生命与逐击拦截HP'},
    'days.csv.gz':{'pp':'甲净增pp 乙净增pp 平均净增pp 本职净增pp 第一岗位pp 第二岗位pp 同时完成pp'},
    'field-levels.csv.gz':{'rate':'本人甲 本人乙 替补甲 替补乙 诗人甲 诗人乙 本职甲 本职乙'},
    'field-tiers.csv':{'percent':'本人完成% 替补完成% 诗人完成% 本职完成%','pp':'混合净增pp 诗人队净增pp 加权贡献pp','weight':'权重'},
    'functional-levels.csv.gz':{'rate':'本人达成 替补达成 诗人达成 本职达成','rate_difference':'较本职差'},
    'damage-levels.csv.gz':{'hp_percent':'physical N own low high parent parentN parentOwn peak','hp_per_round':'rawPeak','probability':'kill','opportunity_frequency':'available'},
    'gates.csv.gz':{'pp':'原岗证据pp 现场证据pp 最佳复现pp','threshold_pp':'门槛pp 异场佐证门槛pp'},
}
LAYER={'pp':'seat_contrast','rate_difference':'seat_contrast','weight':'preference',
       'threshold_pp':'qualification','hp_percent':'outcome','percent':'outcome',
       'rate':'outcome','probability':'outcome','hp':'outcome','hp_per_round':'outcome','opportunity_frequency':'scenario'}


def parent_modules(parent_path):
    from .report import CORE
    fields={r['身份']:r['职业'] for r in csv_rows(parent_path) if r['身份'] in CORE}
    out=defaultdict(lambda:defaultdict(lambda:[0.,0.]))
    days=defaultdict(list)
    for r in csv_rows(parent_path.parent.parent/'trial/day-levels.csv.gz'):
        if r['身份'] in fields and r['用途']=='中心':
            team=('混合队','同阶诗人队').index(r['队伍'])
            days[fields[r['身份']],int(r['Tier']),team].append(float(r['席位净增pp']))
    for (cls,t,team),v in days.items():out[cls,t]['days'][team]=.5*mean(v)
    for r in csv_rows(parent_path.with_name('contributions.csv.gz')):
        if r['身份'] not in fields:continue
        dst=out[fields[r['身份']],int(r['Tier'])];damage=r['模块']=='伤害'
        for i,side in enumerate(('混合','诗人队')):
            retained=float(r['原模块保留率'])*float(r['五日版'+side+'贡献pp'])
            fresh=float(r['新场合'+side+'贡献pp'])
            dst['damage' if damage else 'control'][i]+=retained
            dst['damage' if damage else 'field'][i]+=fresh
    return out


def build(output_dir:Path=PRIVATE,source:Path=TRIAL):
    parent_path=NOTES.parent/'tier-adventure-days/field-trial/scores.csv'
    lock=json.loads((source/'source-lock.json').read_text('utf8'))
    if checksum(parent_path)!=lock['calibration']['scores.csv']:raise ValueError('private parent edition has changed')
    parents={(r['职业'],int(r['Tier'])):r for r in csv_rows(parent_path) if r['范围']=='底盘'}
    measured_parents=parent_modules(parent_path)
    curves={int(r['Tier']):Calibration(*(float(r[c]) for c in ('净增中心pp','档序中心','每pp斜率')))
            for r in csv_rows(parent_path.with_name('conversion.csv'))}
    bands=DisplayBands.existing();named=set();stage_rows=list(csv_rows(source/'scores.csv'))
    sums=defaultdict(lambda:[0.,0.]);metrics={};n=0
    with new_database(output_dir/'private.sqlite3',SCHEMA) as db:
        names=[*OUTCOMES,'scores.csv','components.csv','condition-cases.csv','aspects.csv','source-lock.json']
        db.executemany('INSERT INTO origin VALUES(?,?)',((name,checksum(source/name)) for name in names))
        db.executemany('INSERT INTO calibration VALUES(?,?,?,?)',((t,q.net_center,q.index_center,q.slope) for t,q in curves.items()))
        db.executemany('INSERT INTO parent_stage VALUES(?,?,?,?)',
                       ((cls,t,bands.archived_cap_start(row['资格上限']),float(row['综合定档分']))
                        for (cls,t),row in parents.items()))
        for r in stage_rows:
            k=r['key'];t=int(r['Tier']);key=k,t
            if k not in named:
                db.execute('INSERT INTO subject VALUES(?,?,?,?,?)',(k,r['职业'],r['子职'],r['范围'],lock['sources'][k]));named.add(k)
            parent=parents[r['职业'],t]; pair=[float(r[n]) for n in ('混合队pp','诗人队pp')]
            base=[float(parent[p+'队净增pp']) for p in ('混合','诗人')];cap=bands.archived_cap_start(r['上限'])
            raw,value=curves[t].archived_project(sum(pair)/2,cap)
            if curves[t].archived_presentation(value,cap)!=float(r['定档分']):raise ValueError(('private score mismatch',key))
            db.execute('INSERT INTO stage VALUES(?,?,?,?,?,?,?,?,?)',(k,t,*pair,cap,float(r['定档分']),raw,*base));sums[key]=base[:]
        delta=defaultdict(lambda:defaultdict(lambda:[0.,0.]))
        group_mapping={'整队冒险日':'days','伤害':'damage','分阶段岗位':'field','原十一项':'control','五轮守闸':'control','先攻和豁免':'control','验签和接力':'control'}
        for r in csv_rows(source/'components.csv'):
            k=r['key'];t=int(r['Tier']);a,b=(float(r[s+'较本职贡献差pp']) for s in ('混合','诗人队'))
            db.execute('INSERT INTO delta VALUES(?,?,?,?,?)',(k,t,r['分项组'],a,b));sums[k,t][0]+=a;sums[k,t][1]+=b
            group=delta[k,t][group_mapping[r['分项组']]];group[0]+=a;group[1]+=b
        from .contracts import GROUP_WEIGHTS
        for r in stage_rows:
            pair=sums[r['key'],int(r['Tier'])]
            if any(abs(v-float(r[c]))>1e-7 for v,c in zip(pair,('混合队pp','诗人队pp'))):raise ValueError(('private delta does not reconcile',r['key']))
            key=r['key'],int(r['Tier']);source_groups=measured_parents[r['职业'],key[1]];total=[0.,0.]
            for g,w in GROUP_WEIGHTS.items():
                values=[x+y for x,y in zip(source_groups[g],delta[key][g],strict=True)]
                db.execute('INSERT INTO module_value VALUES(?,?,?,?,?,?)',(*key,g,values[0]/w,values[1]/w,w))
                for i in (0,1):total[i]+=values[i]
            if max(abs(x-y) for x,y in zip(pair,total,strict=True))>1e-7:raise ValueError(('private four-module reconstruction',key,pair,total))
        def observe(filename,r,fields):
            nonlocal n
            n+=1;level=r.get('等级') or r.get('lv');t=r.get('Tier');who=r.get('key',r.get('身份',''))
            context={k:v for k,v in r.items() if k not in fields and k not in ('key','身份','等级','lv','Tier','档','本职档','低估计档','高估计档') and v!=''}
            db.execute('INSERT INTO observation VALUES(?,?,?,?,?,?)',(n,filename,who,int(level) if level else None,int(t) if t else None,json.dumps(context,ensure_ascii=False,separators=(',',':'))))
            values=[]
            for col,(layer,unit) in fields.items():
                if r[col]=='':continue
                key=(col,layer,unit)
                if key not in metrics:
                    metrics[key]=len(metrics)+1;db.execute('INSERT INTO metric VALUES(?,?,?,?)',(metrics[key],*key))
                values.append((n,metrics[key],float(r[col])))
            db.executemany('INSERT INTO value VALUES(?,?,?)',values)
        for filename,types in OUTCOMES.items():
            fields={col:(LAYER[unit],unit) for unit,names in types.items() for col in names.split()}
            for r in csv_rows(source/filename):observe(filename,r,fields)
        for r in csv_rows(source/'aspects.csv'):
            unit='hp_percent' if r['类型']=='DPR' else 'gap_filled_score'
            fields={n:('outcome',unit) for n in ('查档实值','本职实值','DPR低估计','DPR高估计')}
            fields['较本职差']=('seat_contrast',unit+'_difference')
            fields.update({k:('outcome','percent') for k in ('本人完成%','替补完成%')});fields['绝对净增pp']=('seat_contrast','pp')
            observe('aspects.csv',r,fields)
        for r in csv_rows(source/'condition-cases.csv'):
            units={'三轮长弓普通武器原始DPR':'hp_per_round','单项跨表法术':'probability','已能施展的法师表中指定法术':'probability'}
            db.execute('INSERT INTO condition_case VALUES(?,?,?,?,?,?,?,?)',(r['对象'],int(r['等级']),r['独立条件'],r['假设'],units[r['独立条件']],
                       *(float(r[n]) for n in ('中心读法或满池','另一读法或有准备','差值'))))
    return {'private_subjects':len(named),'private_tiers':len(stage_rows),'observations':n}
