"""Price the two named sixth-level formulae with the option of saving either one for later."""
from contextlib import contextmanager,nullcontext
from functools import cache
import hashlib
import inspect
import json
import sqlite3
import zlib

from official_damage_barbs_inputs import SCRATCH,key_digest
from official_damage_barbs_run import write,Store
from official_damage_barbs_publish import load
from official_damage_barbs_full import funded_scopes
from extension_damage import code_stamp,ident
from extension_damage_kernel import WORK,Cache,Stream,program
from extension_damage_sources import subjects,cohort
from extension_damage_engine import portfolios,character_context,scopes
from dpr.resource_matrix import engine
from dpr.resource_matrix.model import targets
from dpr.resource_matrix.subclasses.measure import lane_keys

LANE='ranged_sustained'


def relevant(cls,level):return cls=='Apothecary' and level in (19,20)


def single_uses(original,s,lane,prior):
    """The already measured fixed one-use-per-rank reading, with either eligible spell."""
    single=original(s,lane,prior,shared=True)
    if not single:return []
    from extension_damage_branches import cast_from
    options=cast_from(s,lane,{'Disintegrate'},6)
    dis=max(options,key=lambda r:engine.rough(r,targets()[s.lv,lane]))
    alternative=[]
    for plan in single:
        rest=[e for e in plan.turns[0] if e.get('extFormulaFight')!=1]
        opening=[dict(e,extFormulaFight=1) for e in dis.turns[0]]
        alternative.append(plan.variant(name=plan.name+'／共享次数留给解离术',turns=[[*opening,*rest],*plan.turns[1:]]))
    return [*single,*alternative]


def unique(routes):
    found={}
    for r in routes:found.setdefault(repr(r),r)
    return list(found.values())


def menus(sheet):
    import extension_damage_diseases as diseases
    original=diseases.paired
    def one(s,lane,prior):return single_uses(original,s,lane,prior)
    def both(s,lane,prior):return [*original(s,lane,prior),*one(s,lane,prior)]
    try:
        primary=portfolios(sheet)
        diseases.paired=one;strict=portfolios(sheet)
        diseases.paired=both;joint=portfolios(sheet)
    finally:diseases.paired=original
    strategies=[primary[LANE],strict[LANE],joint[LANE]]
    merged=unique(r for menu in strategies for r in menu)
    # Item, copied-caster and ally choices are ranked within a candidate
    # menu. Preserve finished plans from each legal route as well as the
    # result of ranking the joined menu, so that an optional daily use cannot
    # remove a previously legal preparation.
    return {**primary,LANE:merged},strategies


@contextmanager
def complete_choices(strategies):
    source=engine.extend
    def extended(cls,lv,lane,raw,target):
        if lane!=LANE:return source(cls,lv,lane,raw,target)
        return unique(r for menu in [*strategies,raw] for r in source(cls,lv,lane,menu,target))
    engine.extend=extended
    try:yield
    finally:engine.extend=source


@cache
def edition():
    # The base and the paid action-generation definitions are independently
    # identified. Adding metadata or checking a different combat day cannot
    # silently change the actual two-encounter choice.
    return key_digest([code_stamp(),*(inspect.getsource(f) for f in (single_uses,unique,menus,complete_choices.__wrapped__))])


def directory(mode):return SCRATCH/('apothecary-named-'+edition()[:16]+'-'+mode)


def file_for(key,lv,mode):return directory(mode)/(key_digest(key)[:18]+f'-{lv}.json.gz')


def solve(lv,mode):
    from official_damage_barbs_extension import combined,context
    if lv not in (19,20) or mode not in ('baseline','scc','scc-shared'):raise ValueError((lv,mode))
    cls='Apothecary';folder=directory(mode);folder.mkdir(parents=True,exist_ok=True)
    expanded=mode.startswith('scc');physics=combined if expanded else program;script,sha=physics()
    if expanded:
        from official_damage_barbs_kernel_fast import selected
        script=selected(script,sha)
    stream=Stream(script)
    original=WORK/('dice-'+program()[1][:16])/(ident(cls)[:12]+f'-{lv}.sqlite3')
    if expanded:
        sampler=Store(cls,lv,stream,sha)
        if original.is_file():sampler.priors.append(sqlite3.connect(original.as_uri()+'?mode=ro',uri=True))
    else:sampler=Cache(original,[],stream)
    db=sqlite3.connect(folder/f'{lv}-fixed.sqlite3',timeout=90);db.execute('CREATE TABLE IF NOT EXISTS result(h TEXT PRIMARY KEY,v BLOB NOT NULL) WITHOUT ROWID')
    taken=computed=0
    try:
        for key,s in subjects().items():
            if s.cls!=cls:continue
            dest=file_for(key,lv,mode)
            if dest.is_file():continue
            parts=[];out={}
            for w,sheet in cohort(key,lv,0):
                if not {'Chain Lightning','Disintegrate'}<=sheet.formulas.keys():continue
                if sheet.person.mode!='压制':raise ValueError(('还有其他配置同时掌握两配方',key,lv,sheet.label))
                ps,strategies=menus(sheet);world=scopes(sheet)
                if mode=='scc-shared':ps={**ps,LANE:strategies[1]}
                sig=lane_keys(ps,world)[LANE]
                h=key_digest([edition(),sha,cls,lv,LANE,repr(sig),[key_digest(repr(v)) for v in strategies],mode])
                prev=db.execute('SELECT v FROM result WHERE h=?',(h,)).fetchone()
                if prev:v=json.loads(zlib.decompress(prev[0]))
                else:
                    prepared=funded_scopes(world,cls,lv,None,sheet.career) if expanded else world
                    with (context(sheet) if expanded else character_context(sheet)),(nullcontext() if mode=='scc-shared' else complete_choices(strategies)):
                        v=engine.solve_class_level(cls,lv,256,8192,engine.SEED,portfolios=ps,lanes=[LANE],party=True,simulation=sampler,deployments=prepared)[2][LANE]
                    with db:db.execute('INSERT INTO result VALUES (?,?)',(h,zlib.compress(json.dumps(v,ensure_ascii=False,separators=(',',':')).encode(),3)))
                    computed+=1
                out[h]=v;parts.append([sheet.label,w,h,sheet.source_digest]);taken+=1
            if not parts:raise ValueError(('没有本应取得的两个配方',key,lv))
            write(dest,dict(identity=key,level=lv,mode=mode,rules=edition(),physics=sha,lane=LANE,parts=parts,values=out))
    finally:db.close();sampler.close();stream.close()
    return mode,lv,taken,computed


def amend(record,mode,complete=False):
    """Replace only the fixed configurations that can actually pay for both formulae."""
    cls=record['cls'];lv=record['level'];key=record['identity'] if mode=='baseline' else record['who']
    if not relevant(cls,lv):return record
    source=file_for(key,lv,mode)
    if not source.is_file():
        if complete:raise ValueError(('需要高等配方的同菜单实测',key,lv,mode))
        return None
    corrected=load(source)
    if (corrected['identity'],corrected['level'],corrected['mode'],corrected['rules'],corrected['lane'])!=(key,lv,mode,edition(),LANE):raise ValueError(source)
    changes={label:(w,h,book) for label,w,h,book in corrected['parts']};seen=set();records=[];values={}
    for item in record['records']:
        if mode=='baseline':_,rel,label,w,lane,h,source_sha=item
        else:rel,label,w,lane,h=item;source_sha=None
        if lane==LANE and rel==0 and label in changes:
            weight,new,book=changes[label]
            if w!=weight or source_sha and source_sha!=book:raise ValueError(('配方固定卡或权重不吻合',key,lv,label))
            seen.add(label);h=new;v=corrected['values'][new]
        else:v=record['values'][h]
        records.append([key,rel,label,w,lane,h,source_sha] if mode=='baseline' else [rel,label,w,lane,h]);values[h]=v
    if seen!=set(changes):raise ValueError(('配方负责项不能归回原固定卡',key,lv,seen^set(changes)))
    return {**record,'records':records,'values':values,'optionalFormulaRules':edition()}


if __name__=='__main__':
    import argparse
    from extension_damage_audit_queue import launch
    p=argparse.ArgumentParser();p.add_argument('mode',choices=('baseline','scc','scc-shared'));p.add_argument('--levels',type=int,nargs='+',default=(19,20));a=p.parse_args()
    for lv in a.levels:print(launch(('Optional named Apothecary '+a.mode,lv,(),'')),flush=True)
