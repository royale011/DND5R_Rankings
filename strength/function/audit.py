"""Independent checks at the original aggregate and granular task coordinates."""
from collections import Counter,defaultdict
from pathlib import Path
from statistics import mean
import json
from .core import *
from .store import FunctionStore


def compare(directory,*,limit=None):
    details=[];whole=Counter();maximum=0.;groups=defaultdict(float)
    with FunctionStore(directory) as store:
        official={ (r["身份"],int(r["Tier"])):r for r in rows(PREVIEW/"official-functional.csv")}
        for (name,t),r in official.items():
            if limit is not None and name not in limit:continue
            for j,team in enumerate(("mixed","bard")):
                wanted={c:float(r[p+("混合","诗人")[j]+"贡献pp"]) for c,p in (("days","五日"),("field","十七岗位"),("control","控制题"))}
                daily=defaultdict(list)
                for lv in range(1,21):
                    if tier(lv)!=t:continue
                    raw=store._raw(0,name,lv,"standard",j,0)
                    for channel in wanted:
                        daily[channel].append(sum(x["raw_seat_pp"]*x["default_weight"] for x in raw.values() if x["group"]==channel))
                for channel,expected in wanted.items():
                    got=mean(daily[channel]);delta=abs(got-expected);maximum=max(maximum,delta)
                    if delta>2e-8:
                        groups["official/"+channel]=max(delta,groups["official/"+channel])
                        if len(details)<20:details.append([name,t,team,channel,got,expected])
                    whole["official"]+=1
        for t,db in store.shards.items():
            for z in db.execute("SELECT actor,lv,environment,team,module,contribution FROM reference_term ORDER BY actor,lv,environment,team,module"):
                a,lv,environment,j,g,w=z
                if a not in store._auditor_names:continue
                name=store._auditor_names[a]
                if limit is not None and name not in limit:continue
                reg,p=store._region(name,lv);p=p if environment else 0.
                alt=store._raw(1,name,lv,"standard",j,0)
                if p:other=store._raw(1,name,lv,reg,j,0)
                base=sum(v["raw_seat_pp"]*v["default_weight"] for v in alt.values() if v["module"]==g)
                if p:base+=p*(sum(v["raw_seat_pp"]*v["default_weight"] for v in other.values() if v["module"]==g)-base)
                delta=abs(base-w);maximum=max(maximum,delta)
                if delta>2e-8:
                    groups["expanded/"+g]=max(delta,groups["expanded/"+g])
                    if len(details)<30:details.append([name,lv,environment,j,g,base,w])
                whole["expanded"]+=1
    return {"comparisons":dict(whole),"maximum":maximum,"errors":dict(groups),"examples":details}
