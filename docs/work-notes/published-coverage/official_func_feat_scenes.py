"""Paired 20-level adventuring-day and field tests for paid Drops feat alternatives."""
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
import gzip,json,os,subprocess
from statistics import mean
from official_func_controls import HERE,source,export
from official_func_run import CACHE,snapshot
from official_func_summary import FIELDS,rank,levels
from cards import ATTR,STATS,MAIN
from common import tier
from gear import PRIMARY
from recon_cards import WINDOWS
from official_func_nova_ablation import read,save

CLASSES=("Fighter","Rogue","Ranger")
ALTS={**{k+"/Tactical Combatant":k for k in CLASSES},"Bard/Charlatan":"Bard","Bard/Fey Pact":"Bard"}
MATCHES={**{k+"/Tactical Combatant":k for k in CLASSES},"Bard/Fey Pact":"Bard/Charlatan"}

def adjusted_stats(c):
    init,steps=STATS[c.cls];points=list(init)
    for l,indices in steps.items():
        if l>c.lv:continue
        changed=(ATTR.index("dex"),) if l==4 else (ATTR.index(MAIN[c.cls]),) if c.feat_at==l else indices
        for i in changed:points[i]=min(24 if l==20 else 20,points[i]+1)
    return [(v-10)//2 for v in points]

def tested(c,key):
    p=source.profile(c);lv=c.lv
    if key.endswith("Tactical Combatant"):
        if lv<4 or c.feat_at==4:return p
        new=adjusted_stats(c);d=[b-a for a,b in zip(p["stat"],new)]
        assert d[1]==0
        p["hp"]+=lv*d[2];p["stat"]=new;p["save"]=[q+x for q,x in zip(p["save"],d)]
        for i,(sk,attr) in enumerate(source.SKILLS.items()):p["skills"][i]+=d[ATTR.index(attr)]
        prime=d[ATTR.index(MAIN[c.cls])];p["prime"]+=prime;p["dc"]+=prime
        p["paidFeat"]="Tactical Combatant"
    else:
        fey=key.endswith("Fey Pact")
        trained={"Arcana","Persuasion","Perception","Investigation","Deception","Nature"} if fey else {
            "Deception","Sleight","Perception","Investigation","Persuasion","Stealth","Insight","Survival"}
        expert=({"Persuasion","Perception"} if lv>=2 else set())|({"Investigation","Deception" if fey else "Stealth"} if lv>=9 else set())
        for i,(sk,attr) in enumerate(source.SKILLS.items()):
            if sk=="Tools":continue
            pr=c.prof*(1+(sk in expert)) if sk in trained else c.prof//2 if lv>=2 else 0
            p["skills"][i]=c.stat(attr)+pr
        p["trained"]=sorted(trained);p["paidFeat"]="Fey Pact" if fey else "Skilled"
        if fey:p["known"]=list(dict.fromkeys([*p["known"],"Guidance","Druidcraft"]))
    return p

def inputs(lv,dest):
    data=read(CACHE/f"level-{lv}.json.gz")
    data["families"]={k:data["families"][k] for k in ["Ref","Bard",*CLASSES]}
    indices=sorted({i for win in data["families"].values() for stocks in win for cs in stocks for group,w in cs for i in group})
    remap={j:i for i,j in enumerate(indices)}
    data["profiles"]=[data["profiles"][j] for j in indices]
    for win in data["families"].values():
        for stocks in win:
            for cs in stocks:
                for r in cs:r[0]=[remap[v] for v in r[0]]
    lookup={json.dumps(p,sort_keys=True,ensure_ascii=False):i for i,p in enumerate(data["profiles"])}
    for key,cls in ALTS.items():
        windows=[]
        for window in WINDOWS:
            stocks=[]
            for stock in PRIMARY:
                counts=Counter()
                for weight,c in source.variants_of(cls,lv):
                    p=tested(replace(c,window=window,stock=stock),key)
                    token=json.dumps(p,sort_keys=True,ensure_ascii=False)
                    if token not in lookup:lookup[token]=len(data["profiles"]);data["profiles"].append(p)
                    counts[lookup[token]]+=weight
                assert abs(sum(counts.values())-1)<1.e-8
                stocks.append([[[i],v] for i,v in counts.items()])
            windows.append(stocks)
        data["families"][key]=windows
    save(dest/f"level-{lv}.json.gz",data)

def report(dest):
    allrows=[];tiers=[]
    for lv in range(1,21):
        t=tier(lv);by_day=defaultdict(list);by_jobs=defaultdict(list)
        for b in ("measured","repeat"):
            doc=read(dest/b/f"level-{lv}.json.gz")
            for r in doc["rows"]:
                if r["day"]<20:by_day[r["key"],r["shell"]].append(100*r["gain"])
        f=read(dest/"field"/f"level-{lv}.json.gz")
        grid={(k,i,c):(a,b) for k,_,i,c,hold,pol,a,b in f["data"] if not hold}
        for (k,i,c),v in grid.items():
            x=[rank.comparison(v,grid["Ref",i,c],grid["Bard",i,c],rep) for rep in (0,1)]
            for shell in (0,1):by_jobs[k,shell,i].append(mean(row[shell] for row in x))
        for new,base in MATCHES.items():
            days=[.5*(mean(by_day[new,s])-mean(by_day[base,s])) for s in (0,1)]
            field=[sum(w*(mean(by_jobs[new,s,i])-mean(by_jobs[base,s,i])) for i,(_,w) in enumerate(FIELDS)) for s in (0,1)]
            allrows.append([new,base,lv,t,*days,*field,mean(days)+mean(field)])
    for new,base in MATCHES.items():
        for t in (1,2,3,4):
            stack=[r for r in allrows if r[0]==new and r[3]==t]
            tiers.append([new,base,t,*[mean(r[i] for r in stack) for i in range(4,9)]])
    tail="五日混合贡献差pp 五日诗人贡献差pp 岗位混合贡献差pp 岗位诗人贡献差pp 两队合计已测百分之七十二差pp"
    export("official-drops-feat-levels.csv",("替换卡 付费对照卡 等级 Tier "+tail).split(),allrows)
    export("official-drops-feat-tiers.csv",("替换卡 付费对照卡 Tier "+tail).split(),tiers)

def run():
    rev,snap=snapshot();engine=snap/"tier-adventure-days"
    dest=CACHE/"paid-feats"/rev;dest.mkdir(exist_ok=True,parents=True)
    (CACHE/"paid-feats.json").write_text(json.dumps(dict(revision=rev),indent=2)+"\n","utf8")
    save(dest/"world.json.gz",read(CACHE/"world.json.gz"));source.cache_properties_once()
    for lv in range(1,21):
        if not (dest/f"level-{lv}.json.gz").exists():inputs(lv,dest)
    env={**os.environ,"DND5R_TRIAL_CACHE":str(dest)}
    def one(l):
        for group,folder,args in (("trial","measured",["run=measured","seed=870251","train=290117","screen=160"]),
          ("trial","repeat",["run=repeat","seed=1208749","train=290117","screen=160","policies=measured"]),
          ("field-trial","field",["folder=field","screen=128"])):
            if not (dest/folder/f"level-{l}.json.gz").is_file():
                subprocess.run(["node",str(engine/group/"roll.mjs"),f"levels={l}","n=2048",*args],env=env,check=True)
    with ThreadPoolExecutor(3) as pool:list(pool.map(one,range(1,21)))
    report(dest)
if __name__=="__main__":run()
