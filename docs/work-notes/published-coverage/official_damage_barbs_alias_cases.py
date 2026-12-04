"""Replay an actual accepted card and compare each interchangeable physical ticket."""
import argparse
import sqlite3
from types import SimpleNamespace
from official_damage_barbs_inputs import OUT,SCRATCH,key_digest,save
from official_damage_barbs_publish import load
from official_damage_barbs_run import Store
from official_damage_barbs_kernel import Stream
from official_damage_barbs_full import funded_scopes
from official_damage_barbs_alias import normalize,SameDice
from dpr.resource_matrix import engine
from dpr.resource_matrix.model import LANES
from dpr.resource_matrix.subclasses import measure


EXAMPLES={
    'sorcerer':('Sorcerer',6,'ordinary',True,'ranged_aoe',False),
    'echo':('Fighter/Echo Knight/EGW',6,'ordinary',False,'close_aoe',False),
    'splicer':('Tamer/Splicer/HelianasGuidetoMonsterHunting',4,'作战|标准|0|printed|ordinary',False,'close_aoe',True),
    'psion':('base:Psion/XUA2025PsionUpdate',5,'杀伤|标准|0|printed|ordinary',False,'ranged_aoe',True)}


def actual(key,lv,card,paid,lane,extended,*,test_fast=False):
    if extended:
        from official_damage_barbs_extension import combined,revision,context
        from extension_damage_engine import portfolios,scopes
        from extension_damage_sources import cohort
        f=SCRATCH/('extension-full-'+revision()[:16])/(key_digest(key)[:18]+f'-{lv}.json.gz');doc=load(f)
        h=next(h for rel,opt,w,l,h in doc['records'] if (rel,opt,l)==(0,card,lane))
        sheet=next(s for _,s in cohort(key,lv,0) if s.label==card);cls=doc['cls']
        ports=portfolios(sheet);sc=funded_scopes(scopes(sheet),cls,lv,None,sheet.career);context0=context(sheet);script,physical=combined()
    else:
        from official_damage_barbs_full import revision
        from official_damage_barbs_kernel import program
        from official_damage_barbs_reserved import portfolio
        from official_damage_barbs_actions import patched
        from dpr.resource_matrix.subclasses.catalog import catalog
        from dpr.resource_matrix.subclasses.deployment import preparation
        from dpr.retained_support import REGISTRY,registered,witnesses
        f=SCRATCH/('full-'+revision()[:16])/(key_digest(key)[:18]+f'-{lv}.json.gz');doc=load(f)
        h=next(h for opt,on,w,j,l,h in doc['records'] if (opt,on,l)==(card,paid,lane))
        cls=doc['cls'];spec=next((s for s in catalog() if s.key==key),None)
        base={l:engine.native(cls,lv,l) for l in LANES};ports=portfolio(key,lv,measure.make_portfolios(cls,lv,spec,card,base))
        kept=registered(REGISTRY.stat().st_mtime_ns).get((cls,lv),{}) if REGISTRY.is_file() else {}
        for l in LANES:
            tags=kept.get((key,card,l));ports[l]=[*ports[l],*witnesses(cls,lv,l,ports[l],tags)] if tags else ports[l]
        sc=funded_scopes(preparation(cls,lv,spec,card),cls,lv,spec,card);context0=patched(cls,lv,paid,doc['payer'] if paid else '',True)
        script,physical=program()
    direct=Stream(script);store=Store(cls,lv,direct,physical);sample=store.numeric;cases={}
    # This replay deliberately keeps the original sampler for its baseline.
    store.stream=direct;store.alias_stream=None
    if extended:
        from extension_damage import WORK,ident
        from extension_damage_kernel import program as unexpanded
        ref=WORK/('dice-'+unexpanded()[1][:16])/(ident(cls)[:12]+f'-{lv}.sqlite3')
        if ref.is_file():store.priors.append(sqlite3.connect(ref.as_uri()+'?mode=ro',uri=True))
    def capture(jobs,n,seed):
        for j in jobs:
            z={**j,'turns':[[measure.dice_event(e) for e in tr] for tr in j['turns']]};other=normalize(z)
            if other is not z:cases.setdefault((n,seed),{})[key_digest(z)]=(key_digest(other),z,other)
        return sample(jobs,n,seed)
    store.numeric=capture;result=[];timings=[];fast=None
    if test_fast:
        from official_damage_barbs_kernel_fast import variant,cpu
        import hashlib
        path=variant(script,physical);fast_sha=hashlib.sha256(path.read_text('utf8').encode()).hexdigest();fast=Stream(path)
    try:
        with context0:
            outcome=engine.solve_class_level(cls,lv,256,8192,engine.SEED,portfolios=ports,lanes=[lane],party=True,simulation=store,deployments=sc)[2][lane]
        signature=key_digest(outcome)
        if outcome!=doc['values'][h]:raise ValueError(('原固定卡不能复原',key,lv,lane))
        for (n,seed),pairs in cases.items():
            groups={g:(o,v) for g,o,v in pairs.values()};pick=list(groups.values())[::max(1,len(groups)//120)][:120]
            separate=direct([j for pair in pick for j in pair],n,seed)
            assert all(separate[i]==separate[i+1] for i in range(0,len(separate),2))
            ordered=[o for _,o,_ in pairs.values()];raw=direct(ordered,n,seed);calls=[]
            def counted(jobs,samples,seed):calls.append(len(jobs));return direct(jobs,samples,seed)
            db=sqlite3.connect(':memory:');db.execute('CREATE TABLE dice(h BLOB PRIMARY KEY,v TEXT NOT NULL) WITHOUT ROWID')
            try:
                fake=SimpleNamespace(values={},db=db,priors=[db]);route=SameDice(fake,counted)
                actual=route(ordered,n,seed);count=sum(calls);assert actual==raw
                fake.values.clear();calls.clear();assert route(ordered,n,seed)==raw and not calls
            finally:db.close()
            result.append((key,lv,card,paid,lane,n,seed,len(ordered),len(groups),len(pick),count,key_digest(raw),key_digest(actual),signature,physical))
            if fast is not None:
                data=[pair[1] for pair in groups.values()]
                original_values={id(event):v for event,v in zip(ordered,raw)}
                expected_group_sha=key_digest([original_values[id(orig)] for orig,_ in groups.values()])
                # Warm both workers. Alternate order for equal Node CPU time treatment.
                for _ in range(3):
                    for worker in (direct,fast):worker(data,n,seed)
                for mode,worker in (('原',direct),('快',fast),('快',fast),('原',direct)):
                    t0=cpu(worker)
                    for _ in range(3):v=worker(data,n,seed)
                    elapsed=(cpu(worker)-t0)/3
                    if key_digest(v)!=expected_group_sha:raise ValueError(('缓存概率改变了实际物理结果',key,lv,n,mode))
                    timings.append((key,lv,card,paid,lane,physical,n,len(data),mode,elapsed,key_digest(v),fast_sha))
    finally:
        store.close();direct.close()
        if fast is not None:fast.close()
    name='official-barbs-dpr-dice-alias-routes-'+key_digest([key,lv,card,paid,lane])[:12]+'.csv'
    save(OUT/name,('身份','等级','固定卡','已准备银光','分项','样本','种子','发生规范化的不同原骰式','严格相同物理组','另作成对原顺序的组','无缓存时实际重投',
                   '原全部结果SHA256','归并全部结果SHA256','原完整配置含成本SHA256','骰核SHA256'),result)
    print(key,lv,card,[(r[5],r[7],r[10]) for r in result],flush=True)
    if timings:
        save(OUT/name.replace('alias-routes','save-cache'),('身份','等级','固定卡','实备','分项','骰核SHA256','样本','实际工作数','版本','Node CPU秒','完整结果SHA256','缓存内核SHA256'),timings)
        print('Node CPU秒',[(r[6],r[8],round(r[9],4)) for r in timings],flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('examples',nargs='+',choices=EXAMPLES);p.add_argument('--test-fast',action='store_true');args=p.parse_args()
    for item in args.examples:actual(*EXAMPLES[item],test_fast=args.test_fast)
