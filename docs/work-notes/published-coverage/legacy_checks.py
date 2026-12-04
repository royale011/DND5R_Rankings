"""Original independent tasks. Cache by functional inputs before calculating a second identical sheet."""
import argparse,sys,subprocess,json,itertools
from pathlib import Path
from collections import defaultdict,Counter
from concurrent.futures import ProcessPoolExecutor
from functools import cache,lru_cache
from statistics import mean
from dataclasses import replace
from prepare import *
from trial import PANEL,AXES
from interventions import moves,return_gate,FIELDS
from alarm import signature,initiative,saves,passive_signature
from civil_trials import seal_signature,verified_signature,transport_signature,relay
from mechanics import weapon_roll,ordinary_weapon
from joint_trials import finish
from missions import duties
from source_actions_audit import level_effects
LEG=HERE.parent/'overall-score-trial'
def cache_subclass():
    for n,v in list(vars(PublishedCard).items()):
        if isinstance(v,property):
            fn=cached_property(v.fget);fn.__set_name__(PublishedCard,n);setattr(PublishedCard,n,fn)
def counterfactual(key,lv,related):
    if key.endswith(' [已付款本职]'):
        cls=evidence_identity(key)
        for v,w in variants(cls,lv):
            for q,c in paid_options(Card(cls,lv,variant=v)):yield float(w)*q,c
    elif key in ('Ref',*CORE):
        for v,w in (variants(key,lv) if key!='Ref' else [('标准',1)]):yield float(w),Card(key,lv,variant=v)
    else:yield from cards(key,lv,related)
def signal(sig):
    results=[]
    for job in range(3):
        for spread in (False,True):
            for i,mode in enumerate((sig,sig,passive_signature(sig),passive_signature(sig,False))):
                results.append(initiative(mode,spread,bool(i)) if job==0 else saves(mode,spread,bool(i),job==2))
    return results
sig_scores=lru_cache(None)(signal)
def contributions():
    """All civic and panel weights refer to one independently paid task."""
    return AXES
def signature_panel(c):
    raw=c.extra if isinstance(c,PublishedCard) else ()
    # Different fixed choices may have identical armor, spells and generic
    # flags (e.g. Observant Mind vs another Psionic Discipline before level 17).
    paid_build=(c.key,c.mode,c.branch,c.invest,c.related) if isinstance(c,PublishedCard) else ()
    return (c.cls,c.lv,c.window,c.stock,c.variant,c.prime,c.ac,c.hp,c.speed,c.attacks,tuple(c.stat(a) for a in ATTR),
            tuple(c.save_mod(a) for a in ATTR),tuple(c.mod(k,s) for k,s in inputs.SKILLS.items()),c.known,
            tuple(sorted(c.gear)),tuple(c.slots),tuple(tuple(sorted(x)) for x in raw),
            tuple(sorted((k,tuple(v)) for k,v in c.rules.items())) if isinstance(c,PublishedCard) else (),
            paid_build,getattr(c,'paid',''))
@cache
def shots(c,near):
    if c.cls=='Ref':return 0.
    dist,n,_=weapon_roll(c,near)
    hp=(6,12,20,25)[c.t-1]
    candidates=[finish(dist,n,hp)]
    if isinstance(c,PublishedCard):
        from personal_attacks import cantrip_attacks
        candidates.extend(finish(pool,count,hp) for pool,count,_ in cantrip_attacks(c,near))
    else:
        fallback=ordinary_weapon(c.cls,c.lv,near,c.feat_at)
        if fallback:candidates.append(finish(fallback,1,hp))
    return max(candidates)
@cache
def fieldpack(c):
    add=moves(c);modal=tuple(add)
    if isinstance(c,PublishedCard):
        more=[]
        from valda_selective_scores import reconstruction_ward_move
        replacement=reconstruction_ward_move(c)
        if replacement:more.append(replacement)
        if c.permits_book_spell('Summer Winds'):
            mode=c.base_access('Summer Winds');options=[]
            if mode and c.rank>=2:options.append((c.rank,'slot','用位'))
            if c.intervention and c.cls=='Cleric':options.append((2,'intervention','干预'))
            if c.base_access('Wish') and c.rank==9:options.append((2,'slot','祈愿复制'))
            for rank,cost,how in options:
                # This gate records radial distances only; choose one guaranteed
                # in-cone ally. Actual two-dimensional crowds have a separate field.
                more.append(('Summer Winds／'+how,'heal',cost,'main',0,2*(rank-1),6,1,15,0,1,0,0))
        for e in c.effects:
            if e.get('condition') or e.get('on') or e['kind'] not in ('heal','temp','reduce') or e.get('target')=='self':continue
            if e.get('action') not in ('main','bonus','reaction'):continue
            from mechanisms import die
            qty,faces=die(str(e.get('amount','')))
            amt=e.get('amount',0);flat=amt if isinstance(amt,int) else att(c,amt.split('+')[-1],0) if '+' in str(amt) or qty==0 else 0
            if not qty and not flat:continue
            res=e.get('resource','') or 'feature:'+e['name']
            # A named daily pool, native slots or Channel Divinity are shared by every option.
            if res not in ('short','long','channel','pb') and not res.startswith('feature:'):continue
            uses=c.prof if res=='pb' else int(e.get('uses',1)) if str(e.get('uses',1)).isdigit() else 1
            price='channel' if res=='channel' else 'feature:'+e['name']
            more.append((e['name'],e['kind'],price,e['action'],flat,qty,faces,1,int(e.get('range',5)) if str(e.get('range',5)).isdigit() else 5,0,uses,0,0))
        if c.key=='Magus/Arcane Order/Magus2024' and c.lv>=7:
            from spell_growth_extras import special_grants
            eligible=set(c.known)|set(special_grants(c.key,c.lv))|{n for g,kind,n in grant_rows(c.key) if g<=c.lv and kind in ('always','free')}
            for row in (*add,*more):
                n=row[0].split('／')[0]
                if row[2]=='slot' and row[0].endswith('／用位') and n in eligible:
                    more.append((n+'／次级法术涌动',row[1],'lesserSurge',*row[3:]))
        modal=tuple(sorted(set((*add,*more))))
    gate=list(return_gate(c,modal))
    if isinstance(c,PublishedCard) and c.key=='Magus/Arcane Order/Magus2024' and c.lv>=7 and 'Dispel Magic' in eligible:
        for i in (4,5):
            native=gate[i]
            gate[i]=tuple(native[mask] if mask&8 else max(native[mask],native[mask&~1]) for mask in range(16))
    if isinstance(c,PublishedCard) and c.cls=='Apothecary' and c.lv>=11:
        from apothecary_formulas import formula_choices,formula_shelf
        chosen=formula_choices(c.lv,c.mode)
        gate.append((tuple(sorted(chosen)),tuple(sorted((n,rank) for n,rank in formula_shelf().items() if rank in chosen.values()))))
    return modal,tuple(gate),signature(c)
@lru_cache(None)
def seals(params):return (verified_signature(params,0),verified_signature(params,3))
def runlevel(args):
    lv,keys,out=args;sourcespell_to_engine();cache_subclass()
    families={};panels={};move_ids={};ward_shapes={};results={}
    want=targets_for(lv,keys)
    for k in ['Ref',*CORE,*(paid_baseline(cls) for cls in SHARES),*want]:
        if k in results:continue
        s=catalogue()[0].get(k)
        for related in paired_shelves(s) if s else (False,):
            name=k+(' [关联出版物]' if related else '')
            if s and (not s.base or s.group=='同书本职配对对照') and lv<3 and s.cls in CORE:
                inherited=paid_baseline(s.cls) if s.cls in SHARES else s.cls
                results[name]=results[inherited];families[name]=families[inherited];continue
            panel=[[0.]*4 for i in range(11)];signals=[0.]*24;civic=[0.]*6;joint=[[0.]*3 for _ in range(12)];wf=Counter()
            for w,base in counterfactual(k,lv,related):
                for window in WINDOWS:
                    c=replace(base,window=window);wt=w/len(WINDOWS)
                    modal,gate,sg=fieldpack(c)
                    if c.cls!='Ref':
                        hits=[shots(c,near) for near in (True,False)]
                    else:
                        from common import attack_chance,pb
                        from mechanics import dice
                        h=attack_chance((13,15,17,19)[c.t-1],2+c.prof);floor=(6,12,20,25)[c.t-1]
                        hits=[float((h-.05)*sum(p for x,p in dice(1,6,2) if x>=floor)+.05*sum(p for x,p in dice(2,6,2) if x>=floor))]*2
                    sig=sig_scores(sg)
                    opts=tuple(sorted(move_ids.setdefault(x,len(move_ids)) for x in modal))
                    shape=(c.t-1,c.ready,c.save_mod('con'),opts,gate)
                    wf[ward_shapes.setdefault(shape,len(ward_shapes))]+=wt
                    for i,x in enumerate(sig):signals[i]+=wt*x
                    for near in range(2):
                        for spread in range(2):
                            for kind in range(3):
                                i=(near*2+spread)*3+kind;support=sig[(kind*2+spread)*4+3]
                                for j,x in enumerate((hits[near],support,hits[near]*support)):joint[i][j]+=wt*x
                    for i,x in enumerate(seals(seal_signature(c))):civic[i]+=wt*x
                    for stock,p in zip(PRIMARY,weights(c.t)):
                        gc=replace(c,stock=stock);mass=wt*float(p);ts=transport_signature(gc)
                        for i in range(4):civic[2+i]+=mass*relay(ts,i)
                        signature_key=signature_panel(gc)
                        if signature_key not in panels:
                            from trial import adjust
                            sets=[]
                            for i,fn in enumerate(PANEL):
                                rr=fn(gc)
                                if isinstance(gc,PublishedCard):rr=adjust(gc,i,rr)
                                sets.append([float(v.p) for v in rr])
                            panels[signature_key]=sets
                        for i,row in enumerate(panels[signature_key]):
                            for j,x in enumerate(row):panel[i][j]+=mass*x
            results[name]=dict(panel=panel,alarm=signals,civil=civic,joint=joint);families[name]=wf
    ids=sorted(ward_shapes,key=ward_shapes.get)
    moves_table=[dict(zip(FIELDS,m)) for m in sorted(move_ids,key=move_ids.get)]
    req=dict(moves=moves_table,profiles=[dict(t=t,ready=r,con=c,options=o,gate=g) for t,r,c,o,g in ids],seed=831127,screen=128,confirm=2048)
    writezip(Path(out)/'legacy-in'/f'level-{lv}.json.gz',dict(req=req,results=results,families=families))
    print('L',lv,'independent duty sheets',len(panels),'5-round ward profiles',len(ids),flush=True)
def guardlevel(task):
    lv,_,out=task;out=Path(out);data=readzip(out/'legacy-in'/f'level-{lv}.json.gz');req=data['req'];profiles=req['profiles'];ward=[]
    for i in range(0,len(profiles),160):
        packet={**req,'profiles':profiles[i:i+160]}
        result=subprocess.run(['node',str(LEG/'ward_rolls.mjs')],input=json.dumps(packet,ensure_ascii=False).encode(),stdout=subprocess.PIPE,check=True)
        ward.extend(json.loads(result.stdout))
    if len(ward)!=len(profiles):raise ValueError('incomplete ward batch')
    for name,r in data['results'].items():
        r['ward']=[[sum(p*ward[int(i)][scene][field][j] for i,p in data['families'][name].items()) for field,j in [('values',7),('defense',0)]] for scene in range(16)]
    writezip(out/'legacy'/f'level-{lv}.json.gz',data['results'])
    print(f'L{lv} {len(profiles)} paid ward profiles, 16 schedules',flush=True)
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--keys',nargs='+');ap.add_argument('--levels',nargs='+',type=int,default=list(range(1,21)))
    ap.add_argument('--workers',type=int,default=4);ap.add_argument('--output',type=Path,default=TMP/'current');ap.add_argument('--ward',action='store_true')
    a=ap.parse_args();tasks=[(lv,a.keys,a.output) for lv in a.levels];fn=guardlevel if a.ward else runlevel
    if a.workers==1:
        for t in tasks:fn(t)
    else:
        with ProcessPoolExecutor(a.workers) as pool:list(pool.map(fn,tasks))
