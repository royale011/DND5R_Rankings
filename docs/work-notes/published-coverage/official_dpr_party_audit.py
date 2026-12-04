"""Prove unaffected party menus and reprice only those that displaced a previous support choice."""
from collections import Counter,defaultdict
from contextlib import contextmanager,nullcontext
from functools import cache
import argparse
import json
import sqlite3

from official_damage_barbs_inputs import SCRATCH,key_digest
from official_damage_barbs_publish import load
from official_damage_barbs_run import Store
from official_damage_barbs_kernel import program,Stream
from official_damage_barbs_full import funded_scopes,revision as official_rules
from official_damage_barbs_extension import combined,context as ext_context,revision as expanded_rules
from official_damage_barbs_actions import patched
from official_damage_barbs_reserved import portfolio
from official_damage_barbs_kernel_fast import selected,numeric_stream
from official_dpr_party_policies import choose,barbs,connection,insert,trace,mark_complete,marker_dir
from official_apothecary_dpr import LANE as FORM_LANE,amend,relevant,menus,complete_choices,file_for
from extension_damage_sources import subjects,book_cases,cohort
from extension_damage_engine import portfolios,scopes
from extension_damage import WORK,ident
from extension_damage_kernel import program as native_program
from dpr.resource_matrix import engine
from dpr.resource_matrix.model import LANES,targets,Route
from dpr.resource_matrix.opportunity import universal
from dpr.resource_matrix.subclasses import party_model,measure
from dpr.resource_matrix.subclasses.catalog import catalog
from dpr.resource_matrix.subclasses.deployment import preparation
from dpr.resource_matrix.subclasses.actor_origins import mark_origins
from dpr.retained_support import REGISTRY,registered,witnesses


class MissingDice(Exception):pass
class Scouted(Exception):pass


def no_dice(work,n,seed):raise MissingDice((len(work),n))


def candidate_groups(pairs,valued=False):
    groups=defaultdict(list)
    for x in pairs:
        r=x.route if valued else x
        if r.access.allies>=2 or r.access.special>=2 or universal(r) or r.portable_area:continue
        groups[r.access,r.reach>=60,r.occupied,r.deploy].append(x)
    return list(groups.values())


def check_one(cls,lv,lane,ports,world,store,before):
    t=targets()[lv,lane];old_extend=engine.extend;raw=old_extend(cls,lv,lane,ports[lane],t)
    blank=Route('无有效路线',[[] for _ in range(3 if lane.endswith('sustained') else 1)],reach=5 if lane.startswith('close') else 120,ledger='已检索的候选在该情形没有可用伤害。',loadout='无')
    groups=candidate_groups([blank,*mark_origins(cls,lv,lane,raw)])
    if not any(len({barbs(r) for r in sub})>1 for sub in groups):return [],None
    orig=party_model.PartyChoices.__init__;lost=[]
    def capture(self,ref,level,col,target,values,sampler,n,seed,credit,counter=None):
        if (ref,level,col)!=(cls,lv,lane):raise ValueError(('队伍图的身份或分项不同',cls,lv,lane,ref,level,col))
        for group in candidate_groups((v for v,_ in values),valued=True):choose(group,target,False,lost)
        raise Scouted
    def reused(c,l,k,menu,target):
        return raw if c==cls and l==lv and k==lane and menu is ports[lane] and target==t else old_extend(c,l,k,menu,target)
    engine.extend=reused
    try:
        args=(cls,lv,256,8192,engine.SEED)
        kwargs=dict(portfolios=ports,lanes=[lane],party=True,simulation=store,deployments=world)
        party_model.PartyChoices.__init__=capture
        try:engine.solve_class_level(*args,**kwargs)
        except Scouted:pass
        else:raise ValueError(('没有观测到原求解器的队友入围选择',cls,lv,lane))
        finally:party_model.PartyChoices.__init__=orig
        if not lost:return [],None
        with trace(True):after=engine.solve_class_level(*args,**kwargs)[2][lane]
        return lost,after
    finally:party_model.PartyChoices.__init__=orig;engine.extend=old_extend


def settle(kind,cls,lv,only=(),allow_new=False):
    from official_dpr_paladin_effects import certified
    from native_jobs.encoding import for_jobs
    from remote_cohorts.stable_choices import verified
    with for_jobs(),certified(cls),verified(cls,lv):return _settle(kind,cls,lv,only,allow_new)


def _settle(kind,cls,lv,only,allow_new):
    is_official=kind=='official';form=kind in ('formula-scc','formula-scc-shared')
    if not is_official and kind!='expanded' and not form:raise ValueError(kind)
    db=connection('expanded' if form else kind,cls,lv);done={a for a, in db.execute('SELECT h FROM decisions')};count=Counter()
    srcs={s.key:s for s in catalog()};ss=subjects()
    if is_official:
        from official_damage_barbs_baseline import class_level
        roster=list(class_level(cls,lv));folder=SCRATCH/('full-'+official_rules()[:16])
    else:
        roster=[k for k,s in ss.items() if s.cls==cls and s.limit>=lv];folder=SCRATCH/('extension-full-'+expanded_rules()[:16])
    roster=[k for k in roster if not only or k in only];script,phys=(program if is_official else combined)()
    stream=numeric_stream(selected(script,phys),phys,Stream) if allow_new else None;store=Store(cls,lv,stream if stream else no_dice,phys)
    if not is_official:
        native=WORK/('dice-'+native_program()[1][:16])/(ident(cls)[:12]+f'-{lv}.sqlite3')
        if native.is_file():store.priors.append(sqlite3.connect(native.as_uri()+'?mode=ro',uri=True))
    init={l:engine.native(cls,lv,l) for l in LANES} if is_official else {}
    try:
        for who in roster:
            if (marker_dir(kind)/(key_digest(who)[:18]+f'-{lv}.json.gz')).is_file():continue
            file=file_for(who,lv,kind.removeprefix('formula-')) if form else folder/(key_digest(who)[:18]+f'-{lv}.json.gz')
            if not file.is_file():continue
            doc=load(file);table=doc['values'];by=defaultdict(dict)
            if form:
                for card,w,h,_ in doc['parts']:
                    if h not in done:by[0,card,False][FORM_LANE]=h
            elif is_official:
                for opt,on,w,q,l,h in doc['records']:
                    if h not in done:by[0,opt,on][l]=h
            else:
                doc=amend(doc,'scc')
                if doc is None:continue
                table=doc['values']
                for b,card,w,l,h in doc['records']:
                    if h not in done:by[b,card,False][l]=h
            sheets={}
            for (book,code,on),lanes in by.items():
                wanted={l:h for l,h in lanes.items() if h not in done}
                if not wanted:continue
                if is_official:
                    spec=srcs.get(who);ps=portfolio(who,lv,measure.make_portfolios(cls,lv,spec,code,init))
                    kept=registered(REGISTRY.stat().st_mtime_ns).get((cls,lv),{}) if REGISTRY.is_file() else {}
                    for l in LANES:
                        tags=kept.get((who,code,l));ps[l]=[*ps[l],*witnesses(cls,lv,l,ps[l],tags)] if tags else ps[l]
                    world=funded_scopes(preparation(cls,lv,spec,code),cls,lv,spec,code);ctx=patched(cls,lv,on,doc['payer'] if on else '',True)
                    formula_ctx=nullcontext()
                else:
                    if book not in sheets:sheets[book]={s.label:s for _,s in cohort(who,lv,book)}
                    card=sheets[book][code];world=funded_scopes(scopes(card),cls,lv,None,card.career);ctx=ext_context(card)
                    named=relevant(cls,lv) and card.person.mode=='压制' and FORM_LANE in wanted
                    if named:
                        ps,strategies=menus(card)
                        if kind=='formula-scc-shared':ps={**ps,FORM_LANE:strategies[1]};formula_ctx=nullcontext()
                        else:formula_ctx=complete_choices(strategies)
                    else:ps=portfolios(card);formula_ctx=nullcontext()
                with ctx,formula_ctx:
                    for l,h in wanted.items():
                        if h in done:continue
                        try:lost,after=check_one(cls,lv,l,ps,world,store,table[h])
                        except MissingDice:count['need_missing_dice']+=1;continue
                        insert(db,h,lost,table[h],after);done.add(h);count['checked']+=1
                        if lost:count['retained']+=1
                        if after is not None and after!=table[h]:count['changed']+=1
            if mark_complete(doc,kind,db):count['signed_identities']+=1
    finally:
        db.close();store.close()
        if stream:stream.close()
    return kind,cls,lv,dict(count)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('kind',choices=('official','expanded','formula-scc','formula-scc-shared'))
    p.add_argument('cls');p.add_argument('level',type=int);p.add_argument('--ids',nargs='+');p.add_argument('--allow-new',action='store_true');a=p.parse_args()
    print(settle(a.kind,a.cls,a.level,a.ids or (),a.allow_new),flush=True)
