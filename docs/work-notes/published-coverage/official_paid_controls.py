"""Replay the independent 18% duties on each paid official source identity."""
from concurrent.futures import ProcessPoolExecutor,ThreadPoolExecutor
from collections import Counter,defaultdict
from dataclasses import replace
from functools import cache
import gzip,hashlib,json,os
from fractions import Fraction as F
from pathlib import Path
from official_func_controls import HERE,ROOT,source,ward,export
from official_paid_run import ROSTER,SUFFIX
from official_paid_choices import paid_card,TACTICAL,FEY
from official_func_run import CACHE
from actor import Subject,available_cards
from cards import Card
from trial import PANEL,AXES,affected
from specialty import case_axes
from assess import fixed_panel
from gear import PRIMARY,weights
from recon_cards import WINDOWS
from mechanics import check,chance,R
from common import tier
import civil_trials as civil
import joint_trials as joint
from alarm import signature,passive_signature

BASE_CAREERS=ward.career_cards
def careers(who,lv):
    k=who.removesuffix(SUFFIX)
    for w,cs in BASE_CAREERS(k,lv):
        yield w,tuple(paid_card(c) for c in cs) if who!=k else cs
@cache
def parent_pair(cls,lv,window,stock,variant):
    c=Card(cls,lv,window,stock,variant=variant);return c,paid_card(c)
@cache
def panel(c,axis):
    result=list(fixed_panel(c,axis) if isinstance(c,Subject) else PANEL[axis](c))
    paid=getattr(c,"paid","")
    if axis==3 and paid==TACTICAL and c.access("Dispel Magic"):
        rank=(1,3,5,7)[c.t-1]
        for i,r in ((1,rank),(2,min(9,rank+2))):
            if c.rank>=r:continue
            goal=10+r
            p=(sum(check(goal,c.prime+x+y) for x in range(1,7) for y in range(1,11))/60
               if c.cls=="Fighter" else sum(check(goal,c.prime+x) for x in range(1,7))/6)
            if p>result[i].p:result[i]=R(p,"解除魔法所需的属性检定，支付战术补骰")
    if axis==4 and paid==FEY and c.ready:
        # One touch before one ally's named skill test. Bardic Inspiration
        # remains a different bonus action and dice pool.
        from mechanics import DC
        g=chance(DC[c.t-1],2,guidance=True,die=c.bi)
        if g>result[3].p:result[3]=R(g,"已获得的神导术给一名值守者，与已给出的诗人激励共用")
    return tuple(float(v.p) for v in result)

def by_parent(job):
    cls,store=job;output=store/("checks-"+cls+".json.gz")
    if output.exists():return str(output)
    source.cache_properties_once()
    refs={};result=[];civil_rows=[];certs=[]
    for k in (k for k,v in ROSTER.items() if v==cls):
        for lv in range(1,21):
            t=tier(lv);delta=defaultdict(float);seal=[0.]*6;share=0.;joint_diff=False
            for weight,c in source.variants_of(k,lv):
                bought=paid_card(c)
                if bought is c:continue
                share+=weight
                active=affected(c)|case_axes(c) if isinstance(c,Subject) else set()
                for win in WINDOWS:
                    raw=replace(c,window=win)
                    variants=available_cards(raw) if isinstance(raw,Subject) else (raw,)
                    alt=tuple(paid_card(x) for x in variants)
                    if any(passive_signature(signature(x),False)!=passive_signature(signature(y),False) or
                           (x.stat("dex"),x.stat("str"),x.prime,x.attacks,x.feat_at)!=(y.stat("dex"),y.stat("str"),y.prime,y.attacks,y.feat_at)
                           for x,y in zip(variants,alt)):joint_diff=True
                    sig=[civil.seal_signature(v) for v in variants];sa=[civil.seal_signature(v) for v in alt]
                    for j,b in enumerate((0,3)):
                        seal[j]+=weight/4*(max(civil.verified_signature(v,b) for v in sa)-max(civil.verified_signature(v,b) for v in sig))
                    for stock,g in zip(PRIMARY,weights(t)):
                        ww=float(weight*g)/4
                        if not ww:continue
                        old=[replace(x,stock=stock) for x in variants];new=[replace(x,stock=stock) for x in alt]
                        rt=[civil.transport_signature(x) for x in old];nt=[civil.transport_signature(x) for x in new]
                        if rt!=nt:
                            for j in range(4):seal[2+j]+=ww*(max(civil.relay(x,j) for x in nt)-max(civil.relay(x,j) for x in rt))
                        for ax in range(11):
                            if ax not in active:
                                b0,b1=parent_pair(cls,lv,win,stock,c.variant)
                                normal,purchased=panel(b0,ax),panel(b1,ax)
                            else:
                                normal=list(map(max,zip(*(panel(x,ax) for x in old))))
                                purchased=list(map(max,zip(*(panel(x,ax) for x in new))))
                            for j in range(4):delta[ax,j]+=ww*(purchased[j]-normal[j])
            for ax,label in enumerate(AXES):
                for j,n in enumerate("ABCD"):result.append((k,lv,label,n,delta[ax,j]))
            for n,x in zip(("普通验签","严格验签","明亮走廊","昏暗走廊","远地无树","远地配树"),seal):civil_rows.append((k,lv,n,x))
            certs.append((k,lv,share,joint_diff))
        print("常规功能、验签和接力",k,flush=True)
    output.write_bytes(gzip.compress(json.dumps([result,civil_rows,certs],ensure_ascii=False,separators=(",",":")).encode(),mtime=0))
    return str(output)

def controlled_ward(dest):
    source.cache_properties_once()
    ward.SUBJECTS={k+SUFFIX:v for k,v in ROSTER.items()};ward.career_cards=careers
    inputs=dest/"paid-ward-inputs.json"
    if not inputs.exists():inputs.write_text(json.dumps(ward.inputs(),ensure_ascii=False,separators=(",",":")),"utf8")
    data=json.loads(inputs.read_bytes());ward.CACHE=dest
    # Reprice actual interventions on the paid cards. Every old choice must
    # keep its original source, timing and resource depletion.
    with ThreadPoolExecutor(2) as pool:
        table={}
        for d in pool.map(ward.physics,[(inputs,t,831127,128,2048) for t in range(4)]):table.update(d)
    ward.write=lambda file,headers,body:export(dest/file,headers,body)
    ward.publish(data,table,False)
    return [len(data["profiles"]),len(data["moves"])]

def run():
    from official_paid_run import CACHE
    record=json.loads((CACHE/"paid-official.json").read_text("utf8"));dest=CACHE/"paid-official"/record["revision"]/"controls"
    dest.mkdir(parents=True,exist_ok=True)
    with ProcessPoolExecutor(5) as pool:
        guarded=pool.submit(controlled_ward,dest)
        files=list(pool.map(by_parent,[(cls,dest) for cls in ("Fighter","Rogue","Ranger","Bard")]))
        ward_result=guarded.result()
    probes=[];civilian=[];certs=[]
    for n in files:
        a,b,c=json.loads(gzip.decompress(Path(n).read_bytes()));probes.extend(a);civilian.extend(b);certs.extend(c)
    export("official-paid-probes.csv.gz","身份 等级 功能 题目 付费端点减原卡".split(),probes)
    export("official-paid-civil.csv.gz","身份 等级 公务 付费端点减原卡".split(),civilian)
    export("official-paid-joint-checks.csv","身份 等级 适格份额 双岗输入改变".split(),certs)
    keys={k for k,lv,s,changed in certs if changed}
    # The original joint routine looks only at the normal attack and standing
    # no-action support. A different signature is measured rather than inferred.
    records=[]
    for k in sorted(keys):
        joint.career_cards=BASE_CAREERS;a=joint.one(k)
        joint.career_cards=careers;b=joint.one(k+SUFFIX)
        for x,y in zip(a,b):
            assert x[1:6]==y[1:6]
            records.append([k,*x[1:6],*(j-i for i,j in zip(x[6:],y[6:]))])
    export("official-paid-joint.csv.gz","身份 等级 Tier 位置 队形 任务 本人击破变化 被动支援变化 联合变化".split(),records)
    (dest/"run.json").write_text(json.dumps(dict(ward=ward_result,subjects=len(ROSTER),panel=len(probes),joint_retested=sorted(keys)),indent=2)+"\n","utf8")
if __name__=="__main__":run()
