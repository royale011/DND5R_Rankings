"""Actual SCC preparations at each official level, joined to the sealed physical damage edition."""
from collections import Counter,defaultdict
from functools import cache
from pathlib import Path
from tempfile import NamedTemporaryFile
import csv
import gzip
import hashlib
import io
import json
import math
import sys
from official_damage_atomic import replace
from official_damage_export import HERE,ROOT

OUT=ROOT/"tmp/published-coverage/parity/results"
SCRATCH=ROOT/"tmp/published-coverage/official-scc-dpr"
SPELL="Silvery Barbs"
OLD_DICE="0cd4cb57a7bde991"
OLD_RULES="52ca0263c602ca2e"

def rows(path):
    op=gzip.open if path.suffix==".gz" else open
    with op(path,"rt",encoding="utf-8-sig",newline="") as fp:yield from csv.DictReader(fp)

def save(path,header,iterator):
    path.parent.mkdir(exist_ok=True,parents=True)
    with NamedTemporaryFile(dir=path.parent,delete=False) as raw:
        temp=Path(raw.name);dest=gzip.GzipFile(fileobj=raw,mode="wb",filename="",mtime=0) if path.suffix==".gz" else raw
        wr=io.TextIOWrapper(dest,encoding="utf-8-sig",newline="")
        writer=csv.writer(wr,lineterminator="\n");writer.writerow(header);writer.writerows(iterator);wr.flush()
        sink=wr.detach()
        if dest is not raw:sink.close()
    replace(temp,path)

@cache
def original():
    from official_damage_barbs_parent import asset
    return {(r["身份"],int(r["等级"]),r["lane"]):r for r in rows(asset("dpr-levels.csv.gz"))}

@cache
def eligibility():
    records=defaultdict(dict)
    for r in rows(HERE/"official-barbs-dpr-eligibility.csv.gz"):
        who=r["身份"];lv=int(r["等级"]);window=int(r["准备窗口"])
        if r["装备档"]!="0" or float(r["已备下界"])!=float(r["已备上界"]):raise ValueError(("准备窗口无唯一份额",who,lv,window))
        if float(r["实际免槽上界"]) or float(r["具名物品上界"]):raise ValueError(("出现新的实际免槽或器物",who,lv,window))
        payers={}
        for name in ("Dissonant Whispers","Magic Missile","Feather Fall"):
            lo=float(r[name+"撤术恢复下界"]);hi=float(r[name+"撤术恢复上界"])
            if lo!=hi:raise ValueError((who,lv,window,name,lo,hi))
            if hi:payers[name]=hi
        known=float(r["已备下界"]);paid=sum(payers.values())
        if abs(paid-known)>1.e-12:raise ValueError(("存在需要另外归因的来源",r))
        records[who,lv][window]=(known,payers,r["输入SHA256"])
    if len(records)!=151*20 or any(v.keys()!={0,1,2,3} for v in records.values()):raise ValueError("151个身份四个准备窗口未齐")
    return records

def entry(who,lv):
    data=eligibility().get((who,lv))
    if data:
        weights={v[0] for v in data.values()};payers={tuple(v[1].items()) for v in data.values()}
        if len(weights)!=1 or len(payers)!=1:raise ValueError(("四个准备窗需分别计价",who,lv,data))
        return data[0]
    if who=="EldritchKnight":
        other=next(k for k,j in eligibility() if j==lv and k.startswith("Fighter/Eldritch Knight/"))
        p,payers,receipt=entry(other,lv)
        # The source rebuild evaluates this very chassis and fee for both keys.
        # Requiring prior damage results here would be circular in a cold run.
        import os
        if os.environ.get("DND5R_DPR_SHARED"):
            return p,payers,key_digest([receipt,other,"official fixed alias",lv])
        src=original()
        for lane in ("close_sustained","ranged_sustained","close_burst","ranged_burst","close_aoe","ranged_aoe"):
            for field in ("N可归因%","own可归因%","查档用未舍入%"):
                if src[who,lv,lane][field]!=src[other,lv,lane][field]:raise ValueError(("奥法骑士对照与同身份不同",lv,lane,field))
        return p,payers,key_digest([receipt,other,"official fixed alias",lv])
    if who=="ValorTurret":
        from dpr.resource_matrix.model import knows,spell_data
        import inspect
        if SPELL in spell_data() and knows(who,lv,SPELL):raise ValueError(("炮台新增真实选术",lv))
        return 0.,{},key_digest([who,lv,inspect.getsource(knows),"fixed bard/warlock picks; SCC not among them"])
    raise KeyError(who)

def key_digest(values):
    return hashlib.sha256(json.dumps(values,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()).hexdigest()

PERSONAL=("身份","等级","lane","N可归因%","own可归因%","N有效%","own有效%","旧N可归因%","旧own可归因%",
          "银光已备份额","替换法术","结论","证据SHA256")

def qualifies():
    base=original();entries=eligibility();ready=[];pending=[];counts=Counter()
    for (key,lv,lane),r in base.items():
        known,payers,proof=entry(key,lv);k=key,lv,lane
        if not known:
            old=[r[x] for x in ("N可归因%","own可归因%","N有效%","own有效%")]
            ready.append((*k,*old,*old[:2],0.,"","四窗未选本术，N及own禁用外部队友；自身拟像无可复制的本术",
                          key_digest([proof,k,old,r["规则指纹"],r["投骰指纹"]])))
            counts["identity-exact"]+=1
        else:pending.append((*k,known," | ".join(payers),proof))
    save(OUT/"official-barbs-dpr-personal-ready.csv.gz",PERSONAL,ready)
    save(SCRATCH/"named-paid-menu.csv.gz",("身份","等级","lane","已备份额","替换法术","窗口来源SHA256"),pending)
    print("无本人SCC逐格等价",len(ready),len(ready)*2,"个N/own数；待核本人事件",len(pending),flush=True)
    return ready,pending
if __name__=="__main__":qualifies()
