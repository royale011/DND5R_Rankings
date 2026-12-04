"""Locate the exact confirmation differences after the ongoing-area correction."""
from collections import defaultdict
from statistics import mean
from official_func_run import CACHE
from official_func_controls import HERE,export
from shared import rows
from official_func_nova_ablation import read
from official_policy_apply import completed as old_root,index as prior_index,alternatives
from official_guardians_apply import ready,lookup,cells
from common import tier
def run():
    root=ready();assert root
    info,modes=lookup(root);old=old_root();choices,eligible=prior_index(old)
    base=CACHE/"revisions"/info["primary"];nobase=CACHE/"nova-ablation"/info["primary"]
    daily=[];groups=defaultdict(list);controls=0
    for l in range(1,21):
        keys=info["subjects"][str(l)]
        if not keys:continue
        for batch in ("measured","repeat"):
            normal={(r["key"],r["day"],r["shell"]):r for r in read(base/batch/f"level-{l}.json.gz")["rows"]}
            stripped={(r["key"],r["day"],r["shell"]):r for r in read(nobase/batch/f"level-{l}.json.gz")["rows"]}
            for mode in ("original","reserve","off"):
                updated=cells(root,mode,batch,l)
                previous=normal if mode=="original" else stripped if mode=="off" else alternatives(old,mode,batch,l)
                for ix,r in updated.items():
                    if ix[0] in ("Ref","Bard") and ix in previous:
                        q=previous[ix]
                        assert r["means"][:13]==q["means"][:13] and r["policy"]==q["policy"],("未获卫士的阴性对照",mode,batch,l,ix)
                        controls+=1
            for k in keys:
                before=choices[k+"|"+str(tier(l))] if k in eligible[str(l)] else "original"
                after=modes[k+"|"+str(l)]
                former=normal if before=="original" else alternatives(old,before,batch,l)
                if before=="off" and not former:former=stripped
                current=cells(root,after,batch,l)
                for (who,d,s),r in current.items():
                    if who!=k:continue
                    q=former[k,d,s]
                    # Every known fixed comparison card was explicitly checked.
                    diff=100*(r["means"][0]-q["means"][0])
                    daily.append([k,l,tier(l),d,s,batch,before,after,q["policy"],r["policy"],diff,r["means"][15]])
                    if d<20:groups[k,tier(l)].append((l,d,s,batch,diff,r["means"][15]))
    tiers=[]
    for (k,t),v in sorted(groups.items()):
        n=(4,6,6,4)[t-1]*5*2*2
        delta=.5*sum(x[-2] for x in v)/n
        tiers.append([k,t,delta,sum(r[-1] for r in v)/n,sum(x[-2]!=0 for x in v),len(v)])
    export("official-guardians-cells.csv.gz","身份 等级 Tier 冒险日 队伍 批次 旧施法方案 现施法方案 旧岗位 现岗位 本席完成差pp 同一回合新星与卫士的平均次数".split(),daily)
    export("official-guardians-changes.csv","身份 Tier 改正后五日对全评贡献差pp 每日已证同回合次数 交付有变化的单元 受检单元".split(),tiers)
    updates={(r["身份"],r["Tier"]):r for r in rows(HERE/"official-guardians-policy.csv")}
    main=list(rows(HERE/"official-nova-policy-choices.csv"))
    for r in main:
        result=updates.get((r["身份"],r["Tier"]))
        if result:
            for name,src in (("预演选定策略","修正后策略"),("原打法相对撤术预演甲pp","原打法甲对照pp"),
                             ("原打法相对撤术预演乙pp","原打法乙对照pp"),("保留资源相对撤术预演甲pp","保留资源甲对照pp"),
                             ("保留资源相对撤术预演乙pp","保留资源乙对照pp")):r[name]=result[src]
    columns=list(main[0]);export("official-nova-policy-choices.csv",columns,([r[n] for n in columns] for r in main))
    print("卫士修正",len(tiers),"个有来源的阶段；替补和固定诗人同局逐项一致",controls,flush=True)
if __name__=="__main__":run()
