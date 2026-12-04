"""Independent controlled jobs, signed component joins, and the three-career comparison."""
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
from functools import cache
from pathlib import Path
from statistics import mean
import json,os,subprocess,sys
from valda_selective import (HERE,ROOT,TMP,CORE,KEY,FULL,SELECT,NEW,DROP,SAFE,NAMES,
                            WORK,ORIG,STAGES,readobj,dump,write,read,digest)


def ward_source():
    """Isolated valuation of the printed max HP cost, including repeated heals."""
    original=HERE.parent/"overall-score-trial/ward_rolls.mjs"
    s=original.read_text("utf8")
    mark="const gain=Math.min(maximum[j]-hp[j],heal);"
    assert s.count(mark)==1
    effect="""if(m.name.startsWith("Flawed Reconstruction／")){
              const rank=(m.dice-3)/2+1;
              maximum[j]=Math.max(1,maximum[j]-roll(rank,6,s,r,j,330+19*e,salt));
            }
            """
    s=s.replace(mark,effect+mark)
    d=WORK/"controlled-engine";d.mkdir(exist_ok=True)
    (d/"ward_rolls.mjs").write_text(s,"utf8")
    return d


def reconstruction_ward_move(card):
    """One real highest-remaining native slot in the five-round controlled task."""
    if NEW not in card.known and NEW not in card.sheet_data[1] and NEW not in card.sheet_data[2]:return None
    rank=max((i+1 for i,count in enumerate(card.slots) if count),default=0)
    if not rank:return None
    return (NEW+"／用位","heal","slot","main",0,3+2*(rank-1),6,1,5,0,1,0,0)


def legacy_worker(mode,levels):
    import characters,legacy_checks as lc
    from mechanics import R
    schedules=readobj(WORK/"schedules.json")
    orig=characters.loadout
    @cache
    def loadout(key,lv,form,variant,branch,prime,related,invest):
        result=orig(key,lv,form,variant,branch,prime,related,invest)
        if key==KEY:return (tuple(schedules[str(lv)][mode]["actual"]),*result[1:])
        return result
    characters.loadout=loadout
    # Reference controlled scores are imported from the signed run. This
    # worker only needs its one actual sheet and the ward simulator's Ref.
    lc.CORE=();lc.SHARES={}
    lc.paired_shelves=lambda s:(mode!="same",) if s else (False,)
    lc.LEG=WORK/"controlled-engine"
    originalPack=lc.fieldpack
    @cache
    def paidPack(c):
        base,gate,sg=originalPack(c)
        if not isinstance(c,characters.PublishedCard):return base,gate,sg
        add=reconstruction_ward_move(c)
        if not add:return base,gate,sg
        base=tuple(sorted(set((*base,add))))
        return base,tuple(lc.return_gate(c,base)),sg
    lc.fieldpack=paidPack
    originalWake=characters.PublishedCard.wake_option
    def paidWake(c,dist):
        if NEW in c.known and c.rank>0 and dist<=5:return R(1,"残缺重构／实际触及的0 HP同伴")
        return originalWake(c,dist)
    characters.PublishedCard.wake_option=paidWake
    dest=WORK/"controlled"/mode
    for lv in levels:
        if mode=="same" and lv!=13 or mode!="same" and lv<3:continue
        a=(lv,[KEY],dest)
        lc.runlevel(a);lc.guardlevel(a)


def legacy(args):
    ward_source()
    # Keep each isolated class import bound to one permanent, paid itinerary.
    # Parallel slices only share read-only rule sources and have disjoint levels.
    jobs=[(mode,list(args.levels)[i::2]) for mode in NAMES for i in range(2)]
    def call(job):
        mode,levels=job
        if not levels:return
        p=subprocess.run([sys.executable,"-B","-X","utf8",str(Path(__file__).resolve()),mode,*map(str,levels)],capture_output=True)
        if p.returncode:raise RuntimeError((mode,levels,p.stderr.decode("utf8",errors="replace")[-2500:]))
    with ThreadPoolExecutor(max_workers=min(6,args.jobs)) as pool:list(pool.map(call,jobs))


def baseline_key(mode):return FULL if mode=="full" else KEY
def save_join():
    """Join the isolated new actions with exact pre-existing event and control
    receipts. Each public raw record retains the native subject or the new key."""
    plans=readobj(WORK/"changes.json");dest=WORK/"joined"
    ledger=[]
    for lv in range(1,21):
        altered=set(plans[str(lv)]);name=f"level-{lv}.json.gz"
        controls=readobj(ORIG/"legacy"/name)
        result={k:controls[k] for k in ("Ref",*CORE)}
        for mode,k in NAMES.items():
            fresh=mode=="same" and lv==13 or mode!="same" and lv>=3
            restore=WORK/"controlled"/mode/"legacy"/name
            source=(KEY if mode=="same" else FULL) if fresh else baseline_key(mode)
            stored=readobj(restore) if fresh else controls
            result[k]=stored[source]
            ledger.append((lv,mode,"受控题及五轮守闸",str((restore if fresh else ORIG/"legacy"/name).relative_to(TMP)),source,digest(restore if fresh else ORIG/"legacy"/name),"实际复测" if fresh else "逐项相同的已签受控卡"))
        dump(dest/"legacy"/name,result)
        for tag in STAGES:
            origin=ORIG/"batches/complete/standard"/tag/name
            local=WORK/"batches/full/standard"/tag/name
            prior=readobj(origin);current=readobj(local) if altered else None
            col="rows" if tag.startswith("day") else "all" if tag.startswith("harm") else "data"
            def key(r):return r["key"] if isinstance(r,dict) else r[0]
            copied=[o for o in prior[col] if key(o) in ("Ref",*CORE)]
            for mode,k in NAMES.items():
                hot=mode in altered
                src=k if hot else baseline_key(mode)
                used=local if hot else origin
                rows=[r for r in (current if hot else prior)[col] if key(r)==src]
                assert rows,(lv,tag,mode,src)
                for row in rows:
                    copied.append({**row,"key":k} if isinstance(row,dict) else [k,*row[1:]])
                ledger.append((lv,mode,tag,str(used.relative_to(TMP)),src,digest(used),"实际复测" if hot else "相同属性、书架及法表的签定记录"))
            dump(dest/"batches/full/standard"/tag/name,{**{k:v for k,v in prior.items() if k!=col},col:copied})
    write("valda-selective-evidence.csv",["等级","配置","试验","实测输入目录","原始行键","SHA256","取用方法"],ledger)
    return dest


def score(args):
    import model_scores as model
    from dpr.resource_matrix.model import TIER_LEVELS,LANES,CN,tier
    from prepare import FIELD,TRIAL
    dest=save_join()
    # The isolated alias has the exact same source and class budget as the
    # normal Spellslinger. The isolated calculator hands the canonical key
    # to perlevel and supplies only the appropriate route's observations.
    from official_func_damage_inputs import load as signed
    source=model.source_dpr(levels=list(range(1,21)),core_only=True)
    usages=json.loads((TRIAL.parent/"cards.json").read_text("utf8"))["cards"]
    scale={int(r["Tier"]):tuple(float(r[c]) for c in ("净增中心pp","档序中心","每pp斜率")) for r in read(FIELD/"conversion.csv")}
    aggregate=defaultdict(list);receipts=[];axes=[];gate_rows=[];damage_rows=[];source_class=KEY.split("/")[0]
    for lv in range(1,21):
        t=tier(lv)
        original=readobj(dest/"legacy"/f"level-{lv}.json.gz")
        days,field=model.bunch(dest/"batches/full","standard",lv)
        hs=[model.harm_cases(dest/"batches/full",lv,source,r) for r in (None,0,1)]
        for mode,k in NAMES.items():
            def remap(data,canonical):
                return {**data,**{(canonical,*q[1:]):z for q,z in data.items() if q[0]==k}}
            who=baseline_key(mode)
            legacy={**original,who:original[k]}
            ds=[remap(v,who) for v in days];fo=remap(field,who);cs=[remap(h,who) for h in hs]
            raw=model.perlevel(who,lv,legacy,ds,fo,cs[0],usages)
            rs=[model.common_damage(who,lv,t,h) for h in cs[1:]];mid=list(map(mean,zip(*rs)))
            shifts=[[raw["offsets"][i][j]+rs[i][j]-mid[j] for j in (0,1)] for i in (0,1)]
            groups=raw["parts"];gates=raw["gates"]
            aggregate[mode,t].append((groups,gates,shifts))
            tails=[x for g in model.GROUPS for x in groups[g]]
            for env in ("标准","设定加权"):
                receipts.append((k,lv,t,env,0.,*(sum(tails[j::2]) for j in (0,1)),*tails))
            axes.extend((k,lv,t,model.AXES[i],v) for i,v in enumerate(raw["fields"]))
            gate_rows.extend((k,lv,t,*row) for row in raw["proof"])
            damage_rows.extend((k,lv,t,CN[lane],*(100*x for x in cs[0][who,lane])) for lane in LANES)
    summaries=[];components=[];repeats=[];career=defaultdict(list)
    for (mode,t),records in sorted(aggregate.items()):
        lo,hi=TIER_LEVELS[t-1];assert len(records)==hi-lo+1
        tags=Counter(tag for _,gg,_ in records for tag in gg)
        keep=sorted(n for n,k in tags.items() if k>len(records)/2);cap=model.base_cap(keep)
        parts={g:[mean(z[0][g][i] for z in records) for i in (0,1)] for g in model.GROUPS}
        pair=[sum(v[i] for v in parts.values()) for i in (0,1)];total=mean(pair)
        unbounded,score,rank=model.project(total,scale[t],cap)
        scores=[model.project(total+mean(mean(z[2][j]) for z in records),scale[t],cap)[1:] for j in (0,1)]
        k=NAMES[mode];summaries.append((k,t,score,rank,mode,len(records),total,*pair,cap,"、".join(keep),unbounded))
        for e in ("标准","设定加权"):
            components.extend((k,t,e,g,*v,mean(v)) for g,v in parts.items())
            repeats.append((k,t,e,score,rank,*scores[0],*scores[1],scores[0][1]!=scores[1][1]))
        career[mode].extend([(score,scores[0][0],scores[1][0])]*len(records))
    write("valda-selective-scores.csv",["身份","Tier","综合定档分","综合档","配置","本阶出版等级数","最终扩展净增pp","混合队净增pp","诗人队净增pp","资格上限","高档见证","未限资格分"],summaries)
    write("valda-selective-score-level-net.csv.gz",["身份","等级","Tier","环境","专属场景内份额","混合实测净增pp","诗人实测净增pp",*(g+sh+"pp" for g in model.GROUPS for sh in ("混合","诗人"))],receipts)
    write("valda-selective-components.csv.gz","身份 Tier 环境 模块 混合贡献pp 诗人贡献pp 中央贡献pp".split(),components)
    write("valda-selective-functional-levels.csv.gz","身份 等级 Tier 受控分项 实际达成比例".split(),axes)
    write("valda-selective-damage-levels.csv.gz","身份 等级 Tier 分项 N可归因% own可归因%".split(),damage_rows)
    write("valda-selective-gate-evidence.csv.gz","身份 等级 Tier 见证 现场直接pp 复现pp 门槛pp 辅证pp 同日前提 通过".split(),gate_rows)
    write("valda-selective-repeatability.csv","身份 Tier 环境 综合分 档 甲批分 甲批档 乙批分 乙批档 跨档".split(),repeats)
    ranks={k:tuple(map(mean,zip(*v))) for k,v in career.items()}
    write("valda-selective-careers.csv",["配置","身份","完整生涯20级加权均分","甲批生涯分","乙批生涯分","生涯择优"],[(k,NAMES[k],*r,k==max(ranks,key=lambda v:ranks[v][0])) for k,r in ranks.items()])
    print("scores",[(r[4],r[1],r[3],r[2]) for r in summaries],"careers",ranks,flush=True)


def check(args):
    from valda_selective import readobj
    plans=readobj(WORK/"schedules.json")
    for mode in NAMES:
        for lv in range(1,21):
            row=plans[str(lv)][mode]
            if lv>3:
                old=set(plans[str(lv-1)][mode]["actual"])
                assert len(old-set(row["actual"]))<=1
            if lv<3:assert not row["actual"]
            if lv>=3:assert (NEW in row["actual"])==(mode!="same")
        assert all(set(plans[str(l)][mode]["actual"])==set(plans[str(l)][mode]["desired"]) for l in range(1,21) if l!=13)
    scores=list(read(HERE/"valda-selective-scores.csv"));assert len(scores)==12
    net=list(read(HERE/"valda-selective-score-level-net.csv.gz"));assert len(net)==120
    for s in scores:
        lev=[r for r in net if r["身份"]==s["身份"] and r["环境"]=="标准" and r["Tier"]==s["Tier"]]
        assert abs(mean(mean([float(r[h]) for h in ("混合实测净增pp","诗人实测净增pp")]) for r in lev)-float(s["最终扩展净增pp"]))<1e-8
    print("60 legal level sheets, 12 tier scores, 120 per-level/environment net receipts, 3 separate careers",flush=True)


if __name__=="__main__":
    legacy_worker(sys.argv[1],list(map(int,sys.argv[2:])))
