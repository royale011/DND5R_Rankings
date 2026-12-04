"""Isolated observer hooks, parallel execution and the unweighted A−G seat bridge."""
from collections import defaultdict
import hashlib, json, shutil, subprocess
from concurrent.futures import ThreadPoolExecutor
from statistics import mean

from library import HERE,TMP,read,write
from setting_damage import ENGINE, SEEDS, RUNNER, WORK, obj


def observer():
    before=TMP/"engines"/ENGINE
    paths=sorted(f for f in before.rglob("*") if f.is_file())
    manifest={f.relative_to(before).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest() for f in paths if f.suffix in (".mjs",".json") and f.name!="dependencies.json"}
    signed=json.loads((before/"dependencies.json").read_text("utf8")) if (before/"dependencies.json").exists() else manifest
    assert hashlib.sha256(json.dumps(signed,sort_keys=True).encode()).hexdigest()[:18]==ENGINE
    assert all(hashlib.sha256((before/f).read_bytes()).hexdigest()==h for f,h in signed.items())
    after=WORK/"runtime"
    shutil.copytree(before,after,dirs_exist_ok=True)
    combat=after/"tier-adventure-days/trial/combat.mjs"
    code=combat.read_text("utf8")
    inserts=[
        ("for(const [index] of order){","for(const [index] of order){\n      o.phase?.(day,index,r,foes);"),
        ("if(alive[0].board)near=index===o.rod?", "if(o.position)near=o.position(day,index,r,alive,near);\n      if(alive[0].board)near=index===o.rod?"),
        ("if(day.party[i].bodies.length)bodyTurns(day,i,foes,o.reach,r);","if(day.party[i].bodies.length){o.bodyOwner?.(i);bodyTurns(day,i,foes,o.reach,r);}"),
        ("if(day.publicParty){day.currentAttacker=e;incomingAttack", "if(day.publicParty){day.windowDefender?.(i);day.currentAttacker=e;incomingAttack"),
        ("const living=day.choices(ids);if(!living.length)return;", "const living=day.choices(opt.windowReachable?opt.windowReachable(day,e,ids,round):ids);if(!living.length)return;"),
        ("return m.immune.includes(type)?0:m.resist.includes(type)?.5:1;", "return (m.immune.includes(type)?0:m.resist.includes(type)?.5:1)*(m.windowVulnerable?.includes(type)?2:1);"),
        ("if(rule[9]!==undefined&&rule[9]<(near?5:60))continue;", "if(rule[9]!==undefined&&rule[9]<(a.windowTargetGap??(near?5:60)))continue;"),
    ]
    for k,v in inserts:
        assert code.count(k)==1,k
        code=code.replace(k,v)
    combat.write_text(code,"utf8")
    return signed


def run(args):
    observer()
    log=WORK/"samples";log.mkdir(exist_ok=True)
    def one(lv):
        target=log/f"level-{lv}.json.gz"
        if target.exists():
            r=obj(target)
            if (r["n"],r["seeds"],r["runner"],r.get("stamp"))==(args.samples,list(SEEDS),hashlib.sha256(RUNNER.read_bytes()).hexdigest(),stamp(lv)):
                return
        subprocess.run(["node",str(RUNNER),str(lv),str(args.samples),*(str(s) for s in SEEDS)],check=True)
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:list(pool.map(one,args.levels))

def stamp(lv):
    return [hashlib.sha256(f.read_bytes()).hexdigest() for f in (WORK/"panels.json",WORK/"roster.json",WORK/f"cards-{lv}.json.gz",WORK/"runtime/tier-adventure-days/trial/combat.mjs")]


def aggregate(levels, resolve=None):
    raw=[];bridge=[];tierbins=defaultdict(list)
    roster=obj(WORK/"roster.json")
    for lv in sorted(levels):
        b=obj(WORK/"samples"/f"level-{lv}.json.gz")
        assert list(SEEDS)==b["seeds"] and b["lv"]==lv
        assert b["runner"]==hashlib.sha256(RUNNER.read_bytes()).hexdigest() and b["stamp"]==stamp(lv)
        if resolve is not None:
            b=resolve(lv,b)
        for env, observations in b["regions"].items():
            expected=set(roster[f"{lv}/{env}"])
            assert expected==set(observations)
            for k in sorted(observations):
                for w in range(8):
                    # each value is [HP progress %, reviewed self, reviewed
                    # deployments, other actors, unassigned off-turn, expenditure,
                    # absolute damage, number of turns actually elapsed].
                    pred=observations[k][w];repl=observations["Ref"][w]
                    vals={}
                    for rep,seed in enumerate(SEEDS):
                        for mode,label in enumerate(("G","A")):
                            for shell,sname in enumerate(("混合","诗人")):
                                obs=pred[rep][mode][shell];ctrl=repl[rep][mode][shell]
                                scores=100*(obs[0]-ctrl[0])
                                vals[rep,mode,shell]=scores
                                assert abs(obs[6]-sum(obs[1:5]))<1e-6,(lv,env,k,obs)
                                raw.append((k,lv,env,w,"甲乙"[rep],seed,label,sname,b["n"],*obs,*ctrl[:5],scores))
                    center=[mean(vals[r,m,s] for r in (0,1)) for m in (0,1) for s in (0,1)]
                    diffs=[vals[r,1,s]-vals[r,0,s] for r in (0,1) for s in (0,1)]
                    assert all(abs(mean(diffs[s::2])-(center[2+s]-center[s]))<1e-8 for s in (0,1))
                    bridge.append((k,lv,env,w,*center,*diffs,"、".join(roster[f"{lv}/{env}"][k])))
                    tierbins[k,env,1+sum(lv>=x for x in (5,11,17))].append((center[2]-center[0],center[3]-center[1]))
    return raw,bridge,tierbins


def export(args):
    assert sorted(args.levels)==list(range(1,21))
    raw,br,bins=aggregate(args.levels)
    write("setting-damage-seat-bridge.csv.gz",["身份","等级","环境","窗口","通用混合净增pp","通用诗人净增pp","设定混合净增pp","设定诗人净增pp","甲混合差pp","甲诗人差pp","乙混合差pp","乙诗人差pp","纳入原因"],br)
    write("setting-damage-raw.csv.gz",["身份","等级","环境","窗口","确认","种子","版本","队伍","样本","全队进度0至1","本人实扣HP","本人部署实扣HP","队友实扣HP","回合外未归人HP","本席位资源消费计数","合计实扣HP","实战经历轮数","替补全队进度0至1","替补本人实扣HP","替补部署实扣HP","替补队友实扣HP","替补回合外未归人HP","本场席位差pp"],raw)
    write("setting-damage-tier-diagnostic.csv",["身份","环境","Tier","等级窗口数","局部混合差pp","局部诗人差pp"],[(k,e,t,len(rr),*(map(mean,zip(*rr)))) for (k,e,t),rr in sorted(bins.items())])
    p={(r["人物"],int(r["等级"]),r["环境"]):float(r["场景内采用率"]) for r in read(HERE/"setting-shares.csv.gz")}
    changes=defaultdict(lambda:[0.,0.,0.,0.])
    tier_length=(0,4,6,6,4)
    for k,lv,env,w,gm,gb,am,ab,m0,b0,m1,b1,role in br:
        if "受评" not in role:continue
        t=1+sum(lv>=x for x in (5,11,17))
        rawkey=k.removesuffix(" [关联出版物]")
        factor=.05*p[rawkey,lv,env]/(8*tier_length[t])
        rs=changes[k,env,t]
        for i,delta in enumerate((am-gm,ab-gb,(m0+b0)/2,(m1+b1)/2)):rs[i]+=factor*delta
    write("setting-damage-weighted-deltas.csv",["受评身份","环境","Tier","本项引起的混合队净增变化pp","本项引起的诗人队净增变化pp","双队中央变化pp","甲中央变化pp","乙中央变化pp"],
          [(k,e,t,x,y,(x+y)/2,a,b) for (k,e,t),(x,y,a,b) in sorted(changes.items())])
    from setting_damage_priors import export as priors
    ns={obj(WORK/"samples"/f"level-{lv}.json.gz")["n"] for lv in args.levels}
    assert len(ns)==1
    priors(ns.pop())
    inputs=[]
    groups=["production","shelves","book-amendments"]
    if (HERE/"setting-damage-growth-inputs.csv").exists():
        if any(True for _ in read(HERE/"setting-damage-growth-inputs.csv")):groups.append("spell-growth")
    for group in groups:
        w=TMP/group/"world.json.gz";digest=hashlib.sha256(w.read_bytes()).hexdigest()
        assert digest=="7b71e50d573fb4e432894ded3e9c28aa643cca763a59272942b4ecae8e7016f6"
        inputs.append(("世界表",group,digest))
    for filename in ("panels.json","roster.json","runtime/tier-adventure-days/trial/combat.mjs"):
        inputs.append(("布置与执行",filename,hashlib.sha256((WORK/filename).read_bytes()).hexdigest()))
    for lv in args.levels:
        f=WORK/"samples"/f"level-{lv}.json.gz"
        inputs.append(("双批逐级结果",str(lv),hashlib.sha256(f.read_bytes()).hexdigest()))
    inputs.append(("执行脚本",RUNNER.name,hashlib.sha256(RUNNER.read_bytes()).hexdigest()))
    inputs.append(("原签定引擎","30份依赖",ENGINE))
    write("setting-damage-execution-signatures.csv",["性质","输入或结果","SHA256或签名"],inputs)
    print(len(br),"window seats",len(raw),"paired party receipts",flush=True)


def check(args, observation=None):
    raw,br,bins=observation if observation is not None else aggregate(args.levels)
    cells=obj(WORK/"roster.json");panels=obj(WORK/"panels.json")
    checks=[]
    def confirm(label,ok,note):
        if not ok:raise ValueError((label,note))
        checks.append((label,"通过",note))
    pairs=[(w["local"],w["generic"],w) for d in panels.values() for w in d]
    confirm("同窗口逐只CR与总数",all(a["cr"]==g["cr"] and w["count"] in (1,3) for a,g,w in pairs),len(pairs))
    confirm("通用及设定来源、豁免、印本移动与触及",all(m.get("source") and len(m["save"])==6 and m["windowSpeed"]>=0 and m["windowReach"]>=0 for a,g,w in pairs for m in (a,g)),2*len(pairs))
    confirm("每个环境阶段八个不重号的窗口",all([w["w"] for w in deck]==list(range(8)) for deck in panels.values()),len(panels))
    exact0=all(all(abs(x)<1e-9 for x in r[4:12]) for r in br if r[0]=="Ref")
    confirm("普通替补换自身，在两队/两批/两环境逐窗均为零",exact0,sum(r[0]=="Ref" for r in br))
    confirm("未出现中土11级或以上数据",all(r[1]<=10 for r in br if r[2]=="middleEarth"),sum(r[2]=="middleEarth" for r in br))
    confirm("实扣HP等于本人、部署、队友和可单列的回合外合计",all(abs(r[15]-sum(r[10:14]))<1e-6 for r in raw),len(raw))
    confirm("完整两队与两环境均有两批配对",len(raw)==8*len(br),len(raw))
    confirm("实际换人差与自身和替补原值相等",all(abs(r[-1]-100*(r[9]-r[17]))<1e-8 for r in raw),len(raw))
    confirm("同种子甲乙A-G中心与均值相等",all(abs((r[8+i]+r[10+i])/2-r[6+i]+r[4+i])<1e-8 for r in br for i in (0,1)),len(br))
    confirm("全部单场进度在零至一",all(0<=r[9]<=1.0000001 for r in raw),len(raw))
    confirm("关键外部物品与成对书架分别存在",any(r[0].startswith("base:@shelf/") for r in br) and any(r[0].endswith("[关联出版物]") for r in br),sum(r[0].startswith("base:@shelf/") for r in br))
    active={(r["人物"],int(r["等级"]),r["环境"]) for r in read(HERE/"setting-shares.csv.gz") if float(r["场景内采用率"])>0 and int(r["等级"]) in args.levels}
    measured={(r[0],r[1],r[2]) for r in br}
    confirm("逐一覆盖原份额表非零身份等级",active<=measured,len(active))
    ns={obj(WORK/"samples"/f"level-{lv}.json.gz")["n"] for lv in args.levels}
    confirm("独立确认样本数一致",len(ns)==1,repr(sorted(ns)))
    confirm("驯兽师实际产生部署伤害",any(r[0].startswith("base:Tamer/") and r[11]>0 for r in raw),sum(r[0].startswith("base:Tamer/") and r[11]>0 for r in raw))
    confirm("存在两个不同方向的局部实测席位变化",any(r[6]>r[4]+.05 for r in br) and any(r[6]<r[4]-.05 for r in br),len(br))
    if set(args.levels)==set(range(1,21)):
        write("setting-damage-verification.csv",["检查","状态","数量或取值"],checks)
    print(len(checks),"checks",len(br),"bridges",len(raw),"receipts",len(bins),"tier comparisons",flush=True)
