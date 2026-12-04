"""Reprice the two sixth-level formulae under the alternate one-use-per-rank reading."""
import argparse
import csv
import gzip
import json
import hashlib
import math
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from extension_damage_sources import HERE,ROOT,subjects
from official_damage_export import save

def projection(lv):
    import extension_damage as work
    import extension_damage_diseases as disease
    original=disease.paired;school=work.cohort;lanes=work.LANES
    family=tuple(k for k,s in subjects().items() if s.cls=="Apothecary")
    stamp=hashlib.sha256((work.code_stamp()+"/shared-sixth-budget-both-names").encode()).hexdigest()
    try:
        def either(s,lane,prior):
            single=original(s,lane,prior,shared=True)
            if not single:return []
            from extension_damage_branches import cast_from
            from dpr.resource_matrix import engine
            from dpr.resource_matrix.model import targets
            options=cast_from(s,lane,{"Disintegrate"},6)
            dis=max(options,key=lambda r:engine.rough(r,targets()[lv,lane]))
            alternate=[]
            for plan in single:
                base=[e for e in plan.turns[0] if e.get("extFormulaFight")!=1]
                tick=[dict(e,extFormulaFight=1) for e in dis.turns[0]]
                alternate.append(plan.variant(name=plan.name+"／共享次数留给解离术",
                        turns=[[*tick,*base],*plan.turns[1:]]))
            return single+alternate
        disease.paired=either
        work.cohort=lambda key,level,rel:[(w,s) for w,s in school(key,level,rel) if s.person.mode=="压制"]
        work.LANES=("ranged_sustained",)
        print(work.run(("Apothecary",lv,family,stamp)),flush=True)
    finally:disease.paired=original;work.cohort=school;work.LANES=lanes
    return stamp

def final_opportunities(key,lv,counter,require):
    from official_apothecary_dpr import file_for,amend
    from official_damage_barbs_inputs import SCRATCH,key_digest
    from official_damage_barbs_extension import revision
    from official_damage_barbs_publish import load
    from official_dpr_party_policies import observed,apply
    paths=[file_for(key,lv,m) for m in ('scc','scc-shared')]
    physical=SCRATCH/('extension-full-'+revision()[:16])/(key_digest(key)[:18]+f'-{lv}.json.gz')
    if not all(p.is_file() for p in paths):
        if require:raise ValueError(('六环配方最终同预算对照未齐',key,lv))
        return ('','',''),{}
    high,alt=map(load,paths)
    raw=set(high['values'])|set(alt['values']);proof=observed('expanded','Apothecary',lv,raw)
    if require and set(proof)!=raw:raise ValueError((key,lv,'配方两读的原队伍候选未齐'))
    def data(doc,h):return proof[h][2] if set(proof)==raw and proof[h][2] is not None else doc['values'][h]
    choices={l:(w,data(high,h)) for l,w,h,_ in high['parts']};strict={l:(w,data(alt,h)) for l,w,h,_ in alt['parts']}
    if choices.keys()!=strict.keys():raise ValueError((key,lv,'具名与同环固定卡不同'))
    shift=[];terms={}
    for card,(w,v) in choices.items():
        share,s=strict[card]
        if share!=w:raise ValueError((key,lv,card,'两读配置份额不同'))
        old=counter[key,lv,card]
        if not all(math.isclose(s[mode]['attributed'],x,rel_tol=0,abs_tol=2.e-9) for mode,x in zip(('N','own'),old[1:3])):
            raise ValueError((key,lv,card,'恒定的个人投影在加入外援时变化'))
        shift.append(w*(s['base']-v['base']))
        terms[card]=(v['base'],s['base'])
    delta=math.fsum(shift)
    if delta>2e-9:raise ValueError((key,lv,'较严同环预算在完整机会下反而提升',delta))
    if not physical.is_file():
        if require:raise ValueError((key,lv,'完整SCC配置未齐'))
        return ('','',delta),terms
    subject=amend(load(physical),'scc',complete=True)
    if set(proof)==raw:subject=apply(subject,'expanded',require)
    named=[];reduced=[]
    for book,card,w,lane,h in subject['records']:
        if book or lane!='ranged_sustained':continue
        value=subject['values'][h]['base'];named.append(w*value)
        reduced.append(w*(strict[card][1]['base'] if card in strict else value))
    a,b=map(math.fsum,(named,reduced))
    if not math.isclose(b-a,delta,rel_tol=0,abs_tol=2e-12):raise ValueError((key,lv,'完整机会不能复原逐卡差'))
    return (a,b,delta),terms


def publish(require_scc=False):
    from extension_damage import code_stamp,WORK,revision,ident
    from extension_damage_publish import accepted_folders
    from official_apothecary_dpr import amend
    from official_damage_barbs_publish import load
    # These signed editions differ only in the published Warlord, Gunslinger
    # and Mutant inputs. Their Apothecary menus and numeric semantics coincide.
    revisions=(code_stamp(),"74fea0595001c02b8b101387153391d93fdb9a61f6a4681dcb201373c829bd2b",
               "6f62aa0224ca5c75ff82139ff6d59fb9ab3427153e3d634ec60df5a0e0d8bf73",
               "1fdcdbc24b5eb77e3c1ec6b8d62abc8e043ec43e5b3b9fc8d5586345efd25ed6",
               "f7b4f62d5f97ae51b4e612f2bc59a95e3167bcccd2ca76532c8264357bef523a")
    counter={}
    for edition in dict.fromkeys(revisions):
        stamp=hashlib.sha256((edition+"/shared-sixth-budget-both-names").encode()).hexdigest()
        directory=WORK/("rows-"+stamp[:16])
        for f in directory.glob("*-subject.json.gz"):
            with gzip.open(f,"rt",encoding="utf8") as stream:d=json.load(stream)
            if d["revision"]!=stamp:raise ValueError(("药剂师对照输入",f))
            for k,rel,label,w,lane,h,_ in d["records"]:
                assert rel==0 and "压制" in label and lane=="ranged_sustained"
                v=d["values"][h];idx=k,d["level"],label
                actual=(w,v["N"]["attributed"],v["own"]["attributed"],v["base"])
                if idx in counter and counter[idx]!=actual:raise ValueError(("药剂师不同版本对照不一致",idx))
                counter[idx]=actual
    normal={};folders=accepted_folders(revision())
    for key,who in subjects().items():
        if who.cls!='Apothecary':continue
        for lv in (19,20):
            name=ident(key)[:16]+f'-{lv}-subject.json.gz'
            path=next(f/name for f,allowed,_ in folders if (not allowed or allowed(who.cls,key,lv)) and (f/name).is_file())
            d=amend(load(path),'baseline',complete=True)
            for _,book,label,w,lane,h,_ in d['records']:
                if book or lane!='ranged_sustained':continue
                v=d['values'][h];normal[key,lv,label]=(w,v['N']['attributed'],v['own']['attributed'],v['base'])
    if require_scc:
        with gzip.open(HERE/'extension-damage-ready-profiles.csv.gz','rt',encoding='utf-8-sig',newline='') as fp:
            published={(r['身份'],int(r['等级']),r['固定配置']):tuple(float(r[c]) for c in ('份额','N可归因%','own可归因%','查档用未舍入%'))
                       for r in csv.DictReader(fp) if 'Apothecary' in r['身份'] and r['书架']=='原书' and r['lane']=='ranged_sustained' and r['等级'] in ('19','20')}
        if published!=normal:raise ValueError('具名中央配方与正式固定配置原数不符')
    assert set(counter)=={k for k in normal if "压制" in k[2]}
    result=[];terms=[]
    for key,lv in sorted({k[:2] for k in normal}):
        base=[(k,v) for k,v in normal.items() if k[:2]==(key,lv)];alternate=[counter.get(k,v) for k,v in base]
        points=[math.fsum(v[0]*v[i] for _,v in base) for i in (1,2,3)];test=[math.fsum(v[0]*v[i] for v in alternate) for i in (1,2,3)]
        if any(b-a>2e-9 for a,b in zip(points,test)):
            raise ValueError(('收紧选择后获得更高整格，需逐机会核对入围',key,lv,points,test))
        final,paid=final_opportunities(key,lv,counter,require_scc)
        result.append((key,lv,"ranged_sustained",*points,*test,*(b-a for a,b in zip(points,test)),*final))
        for k,v in base:
            if k not in counter:continue
            reduced=counter[k];assert v[0]==reduced[0]
            terms.append((key,lv,k[2],v[0],*v[1:],*reduced[1:],*paid.get(k[2],('',''))))
    assert len(result)==14
    save("extension-damage-formula-budget.csv",("身份","等级","lane","具名N%","具名own%","具名全资源（未加入银光支援与法杖）%","同环共享N%","同环共享own%","同环共享全资源（未加入银光支援与法杖）%",
         "N差pp","own差pp","同条件全资源差pp","含银光支援和法杖的具名全资源%","含银光支援和法杖的共享全资源%","含银光支援和法杖的共享差pp"),result)
    save('extension-damage-formula-choice-profiles.csv.gz',('身份','等级','固定配置','实际份额','具名N%','具名own%','具名全部机会（银光增补前）%',
         '共享N%','共享own%','共享全部机会（银光增补前）%','具名全部机会（含银光）%','共享全部机会（含银光）%'),terms)
    print("同环共享敏感性",len(result))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--publish",action="store_true");p.add_argument("--levels",nargs="+",type=int,default=(19,20))
    args=p.parse_args()
    if args.publish:publish()
    else:
        from extension_damage_audit_queue import launch
        for lv in args.levels:launch(("Apothecary alternate formula budget",lv,(),""))
