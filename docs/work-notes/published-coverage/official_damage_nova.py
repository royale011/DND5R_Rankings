"""Trace Holy Nova in paid and normal damage projections, including long preparations."""
import csv
import gzip
from collections import Counter
from pathlib import Path
from official_damage_export import HISTORY,save
from dpr.resource_matrix.model import CLASSES,budget,knows,read,slots
from dpr.published_sources import drops
TOKENS=("Holy Nova","神圣新星")
def mentions(text):return any(k in text for k in TOKENS)
def main():
    def named(x):
        if isinstance(x,dict):return any(named(v) for v in x.values())
        if isinstance(x,list):return any(named(v) for v in x)
        return isinstance(x,str) and "holy nova" in x.casefold()
    grants=[]
    for book in ("items.json","items-base.json","magicvariants.json","feats.json","optionalfeatures.json","rewards.json"):
        for rows in read(book).values():
            if isinstance(rows,list):grants.extend((book,r.get("name")) for r in rows if isinstance(r,dict) and named(r))
    for k in ("item","magicvariant","feat","reward"):
        grants.extend(("Drops",r["name"]) for r in drops().get(k,()) if named(r))
    if grants:raise ValueError(("需检查新增具名新星授予",grants))
    access=[]
    for cls in CLASSES:
        for lv in range(1,21):
            permitted=knows(cls,lv,"Holy Nova");paid=max(slots(cls,lv),default=0)>=4
            active=permitted and paid
            repeat=permitted and max(budget(cls,lv,True),default=0)>=4
            if active and cls not in ("Bard","Cleric"):raise ValueError(("新的本职新星来源",cls,lv))
            access.append((cls,lv,permitted,paid,active,repeat,"专项原样本配对" if active else "当前 N/own 菜单未收录此候选"))
    save("dpr-nova-access.csv",("无子职身份","等级","已开放的职业法表","具四环及以上实际位","单场own可尝试","两战普通N可尝试","撤去单项时的处理"),access)
    output=[];seen=Counter()
    for filename in ("profiles.csv.gz","deployment-profiles.csv.gz"):
        with gzip.open(HISTORY/filename,"rt",encoding="utf-8-sig",newline="") as f:
            for r in csv.DictReader(f):
                key=r["身份"]
                if key.split("/")[0] not in ("Cleric","Bard","Sorcerer","Wizard","Warlock"):continue
                # Include copied spells, Magical Secrets and school-granted access.
                for scope in ("N","own"):
                    if scope+"路线" not in r:continue
                    seen[filename,scope]+=1
                    route=r[scope+"路线"]
                    if mentions(route):
                        output.append((filename,key,r["等级"],r["分项"],r.get("固定配置",r.get("配置","")),
                            r.get("部署条件",""),scope,route,r.get(scope+"可归因%","")))
    save("dpr-nova-winners.csv",("档案","身份","等级","分项","固定配置","部署条件","机会","所选路线","可归因%"),output)
    print("扫描的实名路线",dict(seen),"含神圣新星",len(output),Counter((q[2],q[3],q[6]) for q in output),flush=True)
if __name__=="__main__":main()

