"""Promote only single-state class/level workers across the repaired full-only closure."""
from collections import defaultdict
import json
from official_damage_barbs_inputs import HERE,SCRATCH,OUT,original,entry,key_digest,save
from official_damage_barbs_kernel import program
from official_damage_barbs_full import revision
from official_damage_barbs_publish import load
from official_damage_barbs_run import write

def run():
    where=OUT/"official-barbs-dpr-order-proof.json"
    if not where.exists():raise ValueError("等待两种准备次序、两张不同构筑的完整投影复演")
    proof=json.loads(where.read_text("utf8"));old=proof["oldFull"];current=revision();physical=program()[1]
    assert proof["unpaidCommonForBothTestedCards"] and proof["dice"]==physical
    target=SCRATCH/("full-"+current[:16]);target.mkdir(exist_ok=True,parents=True)
    allowed=original();subjects={k for k,_,_ in allowed};groups=defaultdict(set)
    for k,lv,_ in allowed:
        c="EldritchKnight" if k.startswith("Fighter/Eldritch Knight/") else k.split("/")[0]
        groups[c,lv].add(k)
    promoted=checked=0;receipts=[]
    for p in sorted((SCRATCH/("full-"+old[:16])).glob("*.json.gz")):
        d=load(p);c=d["cls"];lv=d["level"];k=d["who"];group=groups[c,lv]
        if k not in subjects or not group or any(entry(s,lv)[0] for s in group):continue
        if d["rules"]!=old or d["dice"]!=physical or d["paidFraction"] or any(r[1] for r in d["records"]):raise ValueError(("不合格旧支线",p))
        destination=target/p.name
        def terms(doc):
            return {(o,on,lane):(w,f,doc["values"][h]) for o,on,w,f,lane,h in doc["records"]}
        if destination.is_file():
            other=load(destination)
            if terms(d)!=terms(other):raise ValueError(("旧未备与新独立实测不等",k,lv))
            checked+=1;reason="完整新旧投影逐字段相等"
        else:
            original_hashes={h:key_digest(v) for h,v in d["values"].items()}
            d.update(rules=current,previousRules=old,sameOnlyPreparation=True,proof=key_digest([sorted(group),original_hashes,proof]))
            write(destination,d);promoted+=1;reason="该整个职业等级仅可能构造未备SCC入参；未变更物理记录"
        receipts.append((k,lv,c,len(group),len(d["records"]),reason,old,current,physical))
    from official_damage_barbs_reserved import applicable
    newer="f03f09a5a76a502c5e3e52f81dc11440bb5c08cbb86e1bbc09c30820738b8af3"
    for p in sorted((SCRATCH/("full-"+newer[:16])).glob("*.json.gz")):
        d=load(p);k=d["who"];lv=d["level"]
        if d["rules"]!=newer or d["dice"]!=physical or applicable(k,lv):continue
        other=target/p.name
        if other.exists():
            v=load(other)
            old_map={(a,b,l):(w,q,d["values"][h]) for a,b,w,q,l,h in d["records"]}
            new_map={(a,b,l):(w,q,v["values"][h]) for a,b,w,q,l,h in v["records"]}
            if old_map!=new_map:raise ValueError(("反应争用以外的现行卡不同",k,lv))
            checked+=1;reason="具名反应修订后的完整新旧数值逐字段相等"
        else:
            d.update(rules=current,previousRules=newer,sameNamedReactions=True)
            write(other,d);promoted+=1;reason="本身份本级不可能取得两种已增补的反应占用"
        receipts.append((k,lv,d["cls"],len(groups[d["cls"],lv]),len(d["records"]),reason,newer,current,physical))
    save(OUT/"official-barbs-dpr-unpaid-reuse.csv.gz",("身份","等级","测算底盘","同批身份数","固定卡分项数","依据","原全机会版本","当前全机会版本","投骰版本"),receipts)
    print("已独立相等／无其他发生条件转签",checked,promoted,flush=True)
    return checked,promoted
if __name__=="__main__":run()
