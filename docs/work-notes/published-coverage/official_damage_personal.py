"""Project only N/own from the real final-sample decisions and full environment partition.

Each actual single-target candidate takes the same coarse screen as in the public
solver. Area candidates are all retained by definition. No item or ally can be
selected for these two views; eligible equal physical jobs still share a result.
"""
import argparse,csv,gzip,hashlib,itertools,json,math,os,sqlite3,sys
from collections import defaultdict
from pathlib import Path
from tempfile import NamedTemporaryFile
from official_damage import CACHE,ROOT,OPTIONAL_RULES_DICE,bounded_dice
sys.path.insert(0,str(ROOT))
from official_damage_export import save
from official_damage_atomic import replace
from dpr.resource_matrix.model import Access,Route,LANES,CN,CASES,slots,proficiency,primary,targets,tier
from dpr.resource_matrix.engine import extend,route_job,SEED
from dpr.resource_matrix.scoring import fits,order,VIEWS
from dpr.resource_matrix.attribution import measured
from dpr.resource_matrix.opportunity import alternatives,exchange,universal,independent_owner,requirement,action_costs,deployment
from dpr.resource_matrix.subclasses.actor_origins import mark_origins
from dpr.resource_matrix.subclasses.deployment import allowed,relevant_scopes
from dpr.resource_matrix.subclasses.catalog import catalog
from dpr.resource_matrix.subclasses.adoption import probabilities
from dpr.resource_matrix.subclasses import measure
from dpr.area_routing import optional_action_credit,with_free_area

def attach(lane,pairs,out):
    vs=[(measured(r,out[i]),i) for r,i in pairs if i in out]
    if lane.startswith("ranged"):
        fallback=next((v for v,_ in vs if v.route.name=="随身短弓"),vs[0][0])
        paired={(v.route.name.replace("［长投］","［近投］"),v.route.access,v.route.loadout,v.route.deploy):v
                for v,_ in vs if "［长投］" in v.route.name}
        for v,_ in vs:
            if v.route.reach<60:v.fallback=paired.get((v.route.name,v.route.access,v.route.loadout,v.route.deploy),fallback)
    return vs

def frontier(lane,pairs,sample,jobs):
    if lane.endswith("aoe"):return {i for r,i in pairs}
    coarse=dict(enumerate(sample(jobs,256,SEED)))
    pools=defaultdict(list);keep=set()
    for v,i in attach(lane,pairs,coarse):
        pools[v.route.access,v.route.deploy,universal(v.route),exchange(v.route)].append((v,i))
        if v.route.name in ("无有效路线","随身短弓"):keep.add(i)
    for group in pools.values():
        for distance in ((0,.35,1) if lane.startswith("ranged") else (0,)):
            ordered=sorted(group,key=lambda x:order(x[0],distance),reverse=True)
            best=ordered[0][0];keep.add(ordered[0][1])
            keep.update(i for v,i in ordered if best.score(distance)-v.score(distance)<=max(.025,3.5*(v.se+best.se)))
    if lane.startswith("ranged"):
        paired={(r.name.replace("［长投］","［近投］"),r.access,r.loadout,r.deploy):i for r,i in pairs if "［长投］" in r.name}
        keep.update(paired[key] for r,i in pairs if i in keep and "［近投］" in r.name
                    for key in [(r.name,r.access,r.loadout,r.deploy)] if key in paired)
    return keep

def credited(value,distance,lane,lv,cls,t,costs):
    if universal(value.route) or value.route.portable_area:return 0.
    if not lane.endswith("aoe"):return value.score(distance)
    def at(v,h):
        d,u=v.hp,v.unit_hp
        r=v.route if value.free_hp is not None or v.free_hp is not None else value.route
        cost=exchange(r)
        c=costs[h,(cost if cost in ("两击","三击") else cost=="单击")][0]*r.occupied
        if v.free_hp is not None:return optional_action_credit(d,u,v.free_hp,v.free_unit_hp,c,r.unit_opportunity)[0]
        if r.unit_opportunity is not None:
            own=max(0.,d-u);return own*deployment(own,c)+u*deployment(u,r.unit_opportunity)
        if cost in ("仆从动作","主仆各一动作"):
            hit=max(.05,min(.95,(21+proficiency(lv)+primary(lv)-t["ac"])/20))
            pet=hit*(3.5+max(slots("Artificer",lv)))+.05*3.5
            c=costs.get((h,"仆从"),(pet,""))[0]+(c if cost=="主仆各一动作" else 0)
        if cost=="命中后附赠":
            shot=costs[h,True][0];mark=3.5 if lv<20 else 5.5
            return d*deployment(max(0,d-shot),costs.get((h,"印记"),(mark*(1+int(lv>=5)),""))[0])
        q=deployment(d,c)
        if r.name.startswith("勇气额外攻击·一换酸液"):q=max(0,q-deployment(d,costs[h,False][0]))
        return d*q
    near=at(value,0)
    return near if not lane.startswith("ranged") else (1-distance)*near+distance*at(value.fallback or value,60)

def evaluate(cls,lv,lane,ports,scope,store,*,reduced=None):
    if reduced is None:
        from official_damage_personal_groups import checked_scorer
        reduced=not lane.endswith("aoe") and checked_scorer()
    t=targets()[lv,lane];idx=LANES.index(lane);dist=.35 if lane.startswith("ranged") else 0
    raw=mark_origins(cls,lv,lane,extend(cls,lv,lane,ports[lane],t))
    all_deploy={r.deploy for r in raw}|{""}
    if reduced and not lane.endswith("aoe"):
        from official_damage_personal_groups import groups
        raw=groups(raw,ranged=lane.startswith("ranged"))
    empty=Route("无有效路线",[[] for _ in range(3 if lane.endswith("sustained") else 1)],reach=5 if not dist else 120,
                ledger="已检索的候选在该情形没有可用伤害。",loadout="无")
    jobs=[];indices={};pairs=[];seen=set()
    def add(j):
        k=json.dumps(j,sort_keys=True,separators=(",",":"))
        if k not in indices:indices[k]=len(jobs);jobs.append(j)
        return indices[k]
    for r in (empty,*raw):
        i=add(route_job(cls,lv,lane,r,t))
        alias=r.name if "［长投］" in r.name or "［近投］" in r.name else ""
        sig=(i,r.access,r.reach,r.loadout,r.occupied,r.portable_area,r.deploy,r.unit_opportunity,alias)
        if sig not in seen:seen.add(sig);pairs.append((r,i))
    opp=[]
    if lane.endswith("aoe"):
        other=lane.replace("aoe","burst")
        menu=alternatives("Fighter" if cls=="EldritchKnight" else cls,lv,lane,[r for r in ports[other] if independent_owner(r)])
        if cls=="EldritchKnight":
            menu += [(r.variant(name=f"同目标{n}击",turns=[r.turns[0]*n]),key)
                     for r,one in menu if one is True for n,key in ((2,"两击"),(3,"三击"))]
        for r,k in menu:
            j=dict(target=dict(t,count=1),turns=r.turns,boon=lv>=19 and cls!="ValorTurret" and r.boon,salt=lv*23+idx)
            opp.append((r,k,add(j)))
    def sample(work,n,seed):return with_free_area(work,n,seed,store)
    keep=frontier(lane,pairs,sample,jobs)|{i for _,_,i in opp}
    chosen=[(r,i) for r,i in pairs if i in keep and fits(r.access,Access(spend=1))]
    needed=sorted({i for r,i in chosen}|{i for r,k,i in opp})
    high=dict(zip(needed,sample([jobs[i] for i in needed],8192,SEED^142173)))
    vals=attach(lane,chosen,high)
    # Use the FULL retained set to choose the partition: every weight and every
    # floating summand is identical to the full solver, even for an unaffordable
    # build whose tag subdivides purely extrinsic resource opportunities.
    opts={requirement(r) for r,_,_ in opp}
    # Deployment participates in grouping and deduplication. Every nonempty
    # deployment group has a retained leader, even when no personal view can
    # pay for it. Preserve every original floating summand in the environment.
    flags=all_deploy|opts if reduced else {r.deploy for r,i in pairs if i in keep}|opts
    shares=relevant_scopes(scope,flags,lane=lane)["base"]
    total=t["hp"]*t["count"];parts=defaultdict(list);ct={}
    for state,p in shares.items():
        if not p:continue
        key=frozenset(x for q in opts for x in q.split("+") if x)&state
        if key not in ct:ct[key]=action_costs(opp,high,key)
        for n in ("N","own"):
            vs=[v for v,_ in vals if allowed(v.route.deploy,state) and fits(v.route.access,VIEWS[n])]
            best=max(vs,key=lambda v:order(v,dist));raw_pct=100*best.score(dist)/total
            credited_hp=max(credited(v,dist,lane,lv,cls,t,ct[key]) for v in vs)
            parts[n,0].append(p*(credited_hp*100/total));parts[n,1].append(p*raw_pct)
    return [math.fsum(parts[n,i]) for i in (0,1) for n in ("N","own")]

def run_class(cls,lv,base,meta,subclasses=()):
    from dpr.resource_matrix.engine import native
    from dpr.resource_matrix.subclasses.deployment import preparation
    from official_damage_certify import source_roots,index_published,metrics,digest,personal_keys
    bounded_dice(cls);signature=CACHE/("signed-"+meta["rules"]+"-"+meta["dice"])
    work=CACHE/("personal-views-"+meta["rules"]+"-"+meta["dice"]);work.mkdir(parents=True,exist_ok=True)
    folders={k:CACHE/v for k,v in meta["folders"].items()}
    if (folders[cls]/f"{cls}-{lv}-all.json").exists():return
    group=("subset"+hashlib.sha256(json.dumps(sorted(subclasses)).encode()).hexdigest()[:12]
           if subclasses else "base" if base else "all")
    dest=work/f"{cls}-{lv}-{group}-views.json"
    entire=work/f"{cls}-{lv}-all-views.json"
    if subclasses and entire.exists() and json.loads(entire.read_text("utf8")).get("projected_complete"):return
    out={}
    if dest.exists():
        progress=json.loads(dest.read_text("utf8"))
        if progress.get("projected_complete"):return
        out=progress["rows"]
    fixed={};published=signature/f"{cls}-{lv}-{'base' if base else 'all'}.json"
    if published.is_file():
        doc=json.loads(published.read_text("utf8"));fixed={k:v for k,v in doc["rows"].items() if v[0][0] is not None or doc.get("method")==2}
    initial={l:native(cls,lv,l) for l in LANES}
    owners=[None] if base else [None,*[s for s in catalog() if s.cls==cls and s.name!="Eldritch Knight"]]
    if subclasses:
        owners=[s for s in owners if s and s.name in subclasses]
        if {s.name for s in owners}!=set(subclasses):raise ValueError(("子职未匹配",cls,subclasses))
    for part in work.glob(f"{cls}-{lv}-*-views.json"):
        if part!=dest:
            already=json.loads(part.read_text("utf8"))
            if already.get("method")==3:fixed.update(already["rows"])
    store=measure.JobCache(CACHE/("dice-"+meta["dice"])/f"{cls}-{lv}.sqlite3",
        [CACHE/("dice-"+v)/f"{cls}-{lv}.sqlite3" for v in OPTIONAL_RULES_DICE if v!=meta["dice"]])
    db=sqlite3.connect(work/f"personal-{cls}-{lv}.sqlite3",timeout=60)
    db.execute("CREATE TABLE IF NOT EXISTS terms(k BLOB PRIMARY KEY,v TEXT NOT NULL) WITHOUT ROWID")
    historical=CACHE/"historical-signed";pub=index_published()
    legacy=None
    for width in (("all","base") if base else ("all",)):
        p=historical/f"{cls}-{lv}-{width}-{pub.stem}-partition.sqlite3"
        if p.exists():
            legacy=sqlite3.connect(p.as_uri()+"?mode=ro",uri=True);break
    previous=[]
    for p in source_roots(cls,lv,folders):
        conn=sqlite3.connect(p.as_uri()+"?mode=ro",uri=True,timeout=15)
        if conn.execute("SELECT 1 FROM sqlite_master WHERE name='result'").fetchone():previous.append(conn)
        else:conn.close()
    def checkpoint(done=False):
        with NamedTemporaryFile(dir=work,delete=False,mode="w",encoding="utf8") as fp:
            json.dump(dict(method=3,projected_complete=done,rows=out),fp,ensure_ascii=False,separators=(",",":"));tmp=Path(fp.name)
        replace(tmp,dest)
    try:
        for spec in owners:
            who=cls if spec is None else spec.key;weights=probabilities(cls,lv,spec)
            missing=[l for l in LANES if who+"|"+l not in fixed and who+"|"+l not in out]
            if not missing:continue
            terms=defaultdict(list);proofs=defaultdict(list)
            for opt,w in weights.items():
                ports=measure.make_portfolios(cls,lv,spec,opt,initial);s=preparation(cls,lv,spec,opt)
                keys=measure.lane_keys(ports,s)
                personal=None
                for lane in missing:
                    h=hashlib.sha256(repr(keys[lane]).encode()).digest()
                    row=db.execute("SELECT v FROM terms WHERE k=?",(h,)).fetchone()
                    if row:v=json.loads(row[0])
                    else:
                        v=None
                        for conn in previous:
                            old=conn.execute("SELECT value FROM result WHERE key=?",(repr(keys[lane]),)).fetchone()
                            if old:v=metrics(json.loads(old[0]))[4:];break
                        if v is None and legacy:
                            old=legacy.execute("SELECT v FROM receipts WHERE k=?",(b'F'+h,)).fetchone()
                            if old:v=json.loads(old[0])[4:]
                            if v is None and lane.endswith("aoe"):
                                if personal is None:personal=personal_keys(ports,s,measure.lane_keys)
                                old=legacy.execute("SELECT v FROM receipts WHERE k=?",(b'P'+digest(personal[lane]),)).fetchone()
                                if old:v=json.loads(old[0])
                        if v is None:v=evaluate(cls,lv,lane,ports,s,store)
                        with db:db.execute("INSERT OR IGNORE INTO terms VALUES (?,?)",(h,json.dumps(v)))
                    terms[lane].append((w,v));proofs[lane].append((opt,w,h.hex()))
            for lane,vs in terms.items():
                result=[math.fsum(w*x[i] for w,x in vs) for i in range(4)]
                proof=hashlib.sha256(json.dumps(proofs[lane],separators=(",",":")).encode()).hexdigest()
                out[who+"|"+lane]=[[None]*4+result,len(vs),proof]
            checkpoint()
    finally:
        db.close();store.close()
        for conn in previous:conn.close()
        if legacy:legacy.close()
    if cls=="EldritchKnight":
        ek=next(s for s in catalog() if s.name=="Eldritch Knight")
        if probabilities(cls,lv,ek)==probabilities(cls,lv):
            for l in LANES:
                if (v:=out.get(cls+"|"+l)):out[ek.key+"|"+l]=v
    checkpoint(True)

def main():
    cli=argparse.ArgumentParser();cli.add_argument("--classes",nargs="+",default=list(CASES))
    cli.add_argument("--levels",nargs="+",type=int,default=list(range(1,21)));cli.add_argument("--all-subclasses",action="store_true")
    cli.add_argument("--both-passes",action="store_true",help="Finish every base class before projecting subclass increments.")
    cli.add_argument("--subclasses",nargs="+")
    args=cli.parse_args();meta=json.loads((CACHE/"active-run.json").read_text("utf8"))
    if args.subclasses and (len(args.classes)!=1 or args.both_passes or not args.all_subclasses):
        cli.error("具名子职分片需要单一测算底盘及 --all-subclasses")
    for base in ([True,False] if args.both_passes else [not args.all_subclasses]):
        for lv in args.levels:
            for c in args.classes:
                if base and args.both_passes and c in ("EldritchKnight","ValorTurret"):continue
                run_class(c,lv,base,meta,args.subclasses or ())
            print("两种个人资源实测","底盘" if base else "子职",lv,flush=True)
if __name__=="__main__":main()

