"""Apply the one shared pool to the independent relay and five-round ward, then join."""
import json,inspect,subprocess,sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from functools import cache
from pathlib import Path
from types import SimpleNamespace
from arcane_order_surge import (HERE,TMP,KEY,ENGINE,GROW,PROD,WORK,CORE,TAGS,
                             base_files,alter,readobj,dump,digest,write,read)
from library import write_bytes
MOVES=("Teleport","Transport via Plants","Word of Recall","Dimension Door","Misty Step","Rescue","Longstrider","Expeditious Retreat","Haste","Wish")

def ward_engine():
    folder=WORK/"fixed-engine";folder.mkdir(exist_ok=True)
    f=folder/"ward_rolls.mjs";original=HERE.parent/"overall-score-trial/ward_rolls.mjs"
    f.write_bytes(original.read_bytes())
    alter(f,"arcanum:4,clockcap:8","arcanum:4,clockcap:8,lesserSurge:8")
    before='a.resource===b.resource||a.name.split("／")[0]===b.name.split("／")[0]||a.concentration&&b.concentration'
    after='a.resource===b.resource||a.name.split("／")[0]===b.name.split("／")[0]&&![a.resource,b.resource].includes("lesserSurge")||a.concentration&&b.concentration'
    alter(f,before,after)
    alter(f,'if(label.endsWith("／用位"))names.add','if(label.endsWith("／用位")||label.endsWith("／次级法术涌动"))names.add')
    return folder


def extended_relay(*,emit_source=True):
    import civil_trials as ct
    code=inspect.getsource(ct.relay)
    def patch(old,new):
        nonlocal code
        if code.count(old)!=1:raise ValueError(("relay entry changed",old))
        code=code.replace(old,new)
    patch("def relay(params,route):","def with_surge(params,route,legal,rank):")
    patch("def step(i,charges,highest,spare,free,boost,misty,tired=False):","def step(i,charges,highest,spare,free,boost,misty,tired=False,surge=False):")
    patch("def rest(c=charges,h=highest,l=spare,f=free,b=boost,m=misty):","def rest(c=charges,h=highest,l=spare,f=free,b=boost,m=misty,gift=surge):")
    patch("return 1+step(i+1,c,h,l,f,b,m)","return 1+step(i+1,c,h,l,f,b,m,False,gift)")
    patch("length+step(i+length,charges,h,l,free,normal,misty,True)","length+step(i+length,charges,h,l,free,normal,misty,True,surge)")
    patch("                    for h,l in ((0,spare),(highest,0)):","""                    if surge and 8 in legal and rank>=3 and max(distances[i:i+length])<=6*speed:
                        choices.append(length+step(i+length,charges,highest,spare,free,normal,misty,True,False))
                    for h,l in ((0,spare),(highest,0)):""")
    patch("            if highest>=need:choices.append(rest(h=0))","""            if surge:
                if local:
                    eligible=[4 for _ in (0,) if 3 in selected and 3 in legal and not tired]
                    if 5 in selected and 5 in legal and leg+120-added_cost>=required:eligible.append(5)
                    if 4 in selected and 4 in legal and leg+30-added_cost>=required:eligible.append(2)
                else:
                    eligible=[7 for _ in (0,) if 0 in selected and 0 in legal]
                    if trees and 1 in selected and 1 in legal:eligible.append(6)
                    if i==n-1 and 2 in selected and 2 in legal:eligible.append(6)
                if min(eligible,default=20)<=rank:choices.append(rest(gift=False))
            if highest>=need:choices.append(rest(h=0))""")
    patch("actual=[(normal,hi,low)]","actual=[(normal,hi,low,bool(legal))]")
    patch("                if low:actual.append((v,hi,0))","""                if idx in legal and rank>=1:actual.append((v,hi,low,False))
                if low:actual.append((v,hi,0,bool(legal)))""")
    patch("elif hi:actual.append((v,0,0))","elif hi:actual.append((v,0,0,bool(legal)))")
    patch("hi,low))\n        return max(step(0,3 if helm else 0,h,l,uses_wish,v,free_steps) for v,h,l in actual)/n",
          "hi,low,bool(legal)))\n        return max(step(0,3 if helm else 0,h,l,uses_wish,v,free_steps,False,available) for v,h,l,available in actual)/n")
    namespace=dict(vars(ct));exec(compile(code,"<dated relay with one Magus cast>","exec"),namespace)
    if emit_source:write_bytes(WORK/"fixed-engine/civil_relay.py",code.encode("utf8"))
    return namespace["with_surge"]


def legwork(mode,levels):
    import legacy_checks as lc
    import characters
    from casting_book import grant_rows
    from spell_growth_extras import special_grants
    from fractions import Fraction
    def eligible(c):
        return set(c.known)|{n for g,kind,n in grant_rows(KEY) if g<=c.lv and kind in ("always","free")}|set(special_grants(KEY,c.lv))
    lc.CORE=();lc.SHARES={};lc.paired_shelves=lambda s:(False,)
    originalField=lc.fieldpack
    sourceRelay=lc.relay;sourceSig=lc.transport_signature
    lc.LEG=WORK/"fixed-engine"
    bounded=mode=="upper"
    if bounded:
        rawSlot=characters.PublishedCard.slots.fget
        def optimistic(c):
            slots=list(rawSlot(c));top=max((i for i,x in enumerate(slots) if x),default=-1)
            if c.key==KEY and c.lv>=7 and top>=0:slots[top]+=1
            return tuple(slots)
        characters.PublishedCard.slots=property(optimistic)
    else:
        @cache
        def field(c):
            initial,gate,sig=originalField(c)
            if not isinstance(c,characters.PublishedCard) or c.key!=KEY or c.lv<7:return initial,gate,sig
            choices=eligible(c)
            extra=[]
            for row in initial:
                n=row[0].split("／")[0]
                if row[2]=="slot" and row[0].endswith("／用位") and n in choices:
                    extra.append((n+"／次级法术涌动",row[1],"lesserSurge",*row[3:]))
            full=tuple(sorted(set((*initial,*extra))))
            gate=list(lc.return_gate(c,full))
            if "Dispel Magic" in choices:
                for i in (4,5):
                    native=gate[i]
                    gate[i]=tuple(native[mask] if mask&8 else max(native[mask],native[mask&~1]) for mask in range(16))
            return full,tuple(gate),sig
        lc.fieldpack=field
        exact=extended_relay()
        def signature(c):
            b=sourceSig(c)
            if not isinstance(c,characters.PublishedCard) or c.key!=KEY or c.lv<7:return (b,(),0)
            return b,tuple(i for i,n in enumerate(MOVES) if n in eligible(c)),max((i+1 for i,n in enumerate(c.slots) if n),default=0)
        lc.transport_signature=signature
        @cache
        def relay(p,route):
            b,which,rank=p
            old=sourceRelay(b,route);disabled=exact(b,route,(),rank)
            assert abs(old-disabled)<1e-12,("disabled relay did not reproduce",b,route)
            revised=exact(b,route,which,rank) if which else old
            if revised+1e-10<old:raise ValueError(("lost the old route",route,old,revised))
            return revised
        lc.relay=relay
    for lv in levels:
        if lv<7:continue
        a=(lv,[KEY],WORK/"controlled"/mode)
        lc.runlevel(a)
        if not bounded:lc.guardlevel(a)


def legacy(a):
    ward_engine()
    jobs=[(mode,a.levels[j::3]) for mode in ("exact","upper") for j in range(3)]
    def call(args):
        mode,lv=args
        if not lv:return
        q=subprocess.run([sys.executable,"-B","-X","utf8",str(Path(__file__).resolve()),mode,*map(str,lv)],capture_output=True)
        if q.returncode:raise RuntimeError((mode,lv,q.stderr.decode("utf8",errors="replace")[-2400:]))
    with ThreadPoolExecutor(max_workers=min(6,a.jobs)) as ex:list(ex.map(call,jobs))


def merge(a):
    import model_scores as model
    joined=WORK/"joined";before=WORK/"before";sources=[];fixed=[];payments=[]
    for lv in range(1,21):
        base,tag=base_files(lv);name=f"level-{lv}.json.gz";orig=readobj(PROD/"legacy"/name)
        origK=readobj(base/"legacy"/name)[KEY]
        chosen=readobj(WORK/"controlled/exact/legacy"/name)[KEY] if lv>=7 else origK
        if lv>=7:
            optimistic=readobj(WORK/"controlled/upper/legacy-in"/name)["results"][KEY]
            for k in ("panel","alarm","joint","civil"):
                x,y,z=origK[k],chosen[k],optimistic[k]
                if k=="civil":
                    assert x[:2]==y[:2]==z[:2]
                    for i,(u,v) in enumerate(zip(x[2:],y[2:],strict=True)):fixed.append((lv,"连续运输",i,u,v,v-u))
                else:
                    def nums(row):
                        if isinstance(row,list):
                            for val in row:yield from nums(val)
                        else:yield row
                    d=max(abs(v-w) for v,w in zip(nums(y),nums(z),strict=True))
                    if d>1e-9:raise ValueError(("an optimistic slot changed a fixed task; inspect before claiming equality",lv,k,d))
                    if max(abs(v-w) for v,w in zip(nums(y),nums(x),strict=True))>1e-9:raise ValueError(("baseline mismatch",lv,k))
                    fixed.append((lv,k,"全项",0,0,d))
            for i,(old,new) in enumerate(zip(origK["ward"],chosen["ward"],strict=True)):
                for j in (0,1):fixed.append((lv,"守闸岗位" if not j else "守闸防护见证",i,old[j],new[j],new[j]-old[j]))
        bench={k:orig[k] for k in ("Ref",*CORE)}
        dump(joined/"legacy"/name,{**bench,KEY:chosen});dump(before/"legacy"/name,{**bench,KEY:origK})
        for lane in TAGS:
            signed=PROD/"batches/complete/standard"/lane/name
            prior=base/"batches"/tag/"standard"/lane/name
            used=WORK/"measured/standard"/lane/name if lv>=7 else prior
            template,raw=readobj(signed),readobj(used)
            col="rows" if lane.startswith("day") else "all" if lane.startswith("harm") else "data"
            def label(r):return r["key"] if isinstance(r,dict) else r[0]
            control=[r for r in template[col] if label(r) in ("Ref",*CORE)]
            if lv>=7:
                receipt=readobj(used.with_name(f"level-{lv}.receipt.json"))
                assert receipt["engine"]==digest(WORK/"engine-hashes.json") and receipt["input"]==digest(WORK/f"level-{lv}.json.gz")
                assert receipt["output"]==digest(used) and receipt["payments"]==digest(used.with_name(f"level-{lv}.casts.json"))
                # Same complete source sheets and path: the ordinary replacement
                # must remain byte-for-byte equal, without any patched identity.
                r0=[r for r in control if label(r)=="Ref"];r1=[r for r in raw[col] if label(r)=="Ref"]
                if r0!=r1:raise ValueError(("fixed Ref changed",lv,lane))
                observed=readobj(used.with_name(f"level-{lv}.casts.json"))
                for desc,n in observed.items():
                    phase,spell,rank,unit=desc.split("|")
                    payments.append((lv,lane,phase,spell,rank,unit,n))
            r=[t for t in raw[col] if label(t)==KEY];assert r
            dump(joined/"batches/full/standard"/lane/name,{**template,col:[*control,*r]})
            original_role=[t for t in readobj(prior)[col] if label(t)==KEY];assert original_role
            dump(before/"batches/full/standard"/lane/name,{**template,col:[*control,*original_role]})
            sources.append((lv,lane,str(used.relative_to(TMP)),digest(used),digest(signed)))
    write("arcane-order-surge-fixed.csv",["等级","控制题","位置","涌动前","涌动后","变化或宽松检验差"],fixed)
    write("arcane-order-surge-payments.csv",["等级","试验","阶段","实际施放","实际环位","原施放时机","实际支付次数"],payments)
    write("arcane-order-surge-receipts.csv",["等级","试验","本人原值路径","本人SHA256","十四参照SHA256"],sources)
    output=WORK/"preview"
    model.run(SimpleNamespace(input=joined,label="full",output=output,prior=False,partial=True,expanded_only=True,levels=list(range(1,21))))
    prior_output=WORK/"before-preview"
    model.run(SimpleNamespace(input=before,label="full",output=prior_output,prior=False,partial=True,expanded_only=True,levels=list(range(1,21))))
    for table in ("scores.csv","score-level-net.csv.gz","components.csv.gz","repeatability.csv","gate-evidence.csv.gz","damage-levels.csv.gz","functional-levels.csv.gz"):
        rows=[v for v in read(output/("preview-"+table)) if v["身份"]==KEY];assert rows
        headers=list(rows[0])
        write("arcane-order-surge-"+table,headers,([r[k] for k in headers] for r in rows))
    baseline={r["Tier"]:r for r in read(prior_output/"preview-scores.csv") if r["身份"]==KEY}
    parts=lambda d:{(r["Tier"],r["模块"]):float(r["中央贡献pp"]) for r in read(d/"preview-components.csv.gz") if r["身份"]==KEY and r["环境"]=="标准"}
    p,q=parts(prior_output),parts(output)
    differences=[]
    for new in read(HERE/"arcane-order-surge-scores.csv"):
        t=new["Tier"];old=baseline[t]
        row=[KEY,t,old["综合档"],old["综合定档分"],new["综合档"],new["综合定档分"],float(new["综合定档分"])-float(old["综合定档分"])]
        differences.append((*row,*(q[t,g]-p[t,g] for g in model.GROUPS)))
    write("arcane-order-surge-differences.csv",["身份","Tier","原档","合法成长未加涌动分","新档","含涌动分","定档分变化",*(g+"中央贡献变化pp" for g in model.GROUPS)],differences)
    print([(r["Tier"],r["综合档"],r["综合定档分"]) for r in read(HERE/"arcane-order-surge-scores.csv")],flush=True)


def check(a):
    subprocess.run(["node",str(HERE/"arcane_order_surge_checks.mjs")],check=True)
    ts=readobj(WORK/"payment-checks.json");assert all(r[3] for r in ts)
    write("arcane-order-surge-controls.csv",["控制","观察","应为","通过"],ts)
    nums=list(read(HERE/"arcane-order-surge-scores.csv"));assert len(nums)==4
    target={"Ref",*CORE,KEY};rows=[]
    for lv in range(1,21):
        name=f"level-{lv}.json.gz";root=WORK/"joined"
        assert set(readobj(root/"legacy"/name))==target
        for tag in TAGS:
            file=root/"batches/full/standard"/tag/name;data=readobj(file)
            col="rows" if tag.startswith("day") else "all" if tag.startswith("harm") else "data"
            keys={r["key"] if isinstance(r,dict) else r[0] for r in data[col]};assert keys==target
            rows.append((lv,tag,len(keys),len(data[col]),digest(file)))
    write("arcane-order-surge-merge-checks.csv",["等级","输出","身份数","行数","SHA256"],rows)
    print(len(ts),"payment controls, 20 legacy inputs, 100 merged event files and four tiers",flush=True)

if __name__=="__main__":legwork(sys.argv[1],list(map(int,sys.argv[2:])))
