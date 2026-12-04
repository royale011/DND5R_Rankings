"""Re-evaluate real paid SCC cards, reusing the parent edition only at identical physical inputs."""
import argparse
from concurrent.futures import ProcessPoolExecutor,as_completed
from contextlib import contextmanager
import gzip
import hashlib
import json
import math
from pathlib import Path
import sqlite3
from tempfile import NamedTemporaryFile
import zlib
from official_damage_barbs_inputs import ROOT,HERE,SCRATCH,OUT,OLD_RULES,OLD_DICE,entry,key_digest,original
from official_damage_barbs_kernel import program,Stream
from official_damage_barbs_actions import options,patched
from official_damage_atomic import replace
from official_damage import CACHE
from dpr.resource_matrix import engine
from dpr.resource_matrix.model import Access,LANES
from dpr.resource_matrix.scoring import fits
from dpr.resource_matrix.subclasses import measure
from dpr.resource_matrix.subclasses.adoption import probabilities
from dpr.resource_matrix.subclasses.catalog import catalog
from dpr.resource_matrix.subclasses.deployment import preparation
from official_damage_personal import evaluate

FUNDING="official-scc-personal-2:fixed-payer-and-preexisting-personal-opportunities"
def stamp():
    names=("official_damage_barbs_actions.py","official_damage_barbs_kernel.py","official_damage_personal.py",
           "official_damage_personal_groups.py","dpr-run.json")
    from official_damage_barbs_parent import asset
    chunks=[(asset(n) if n=='dpr-run.json' else HERE/n).read_bytes() for n in names]
    # priced_solver is called only under ally=True. Preserve the existing
    # personal signatures across the correction to its full-view globals.
    marker=b'    imports="    from dpr.area_routing import optional_action_credit, with_free_area"'
    if marker in chunks[0]:
        start=chunks[0].index(marker);end=chunks[0].index(b'    return ns["solve_class_level"]',start)
        eol=b"\r\n" if b"\r\n" in chunks[0][start:end] else b"\n"
        original=eol.join((b'    ns={**original.__globals__,"_scc_cost_scope":cost_scope}',
                          b'    exec(compile(source,"<matched SCC opportunity prices>","exec"),ns)',b''))
        chunks[0]=chunks[0][:start]+original+chunks[0][end:]
    data=FUNDING.encode()+b"\0"+b"\0".join(chunks)
    return hashlib.sha256(data).hexdigest()

class Store(measure.JobCache):
    def __init__(self,cls,lv,stream,sha):
        path=SCRATCH/("dice-"+sha[:16]);path.mkdir(exist_ok=True,parents=True)
        self.db=sqlite3.connect(path/f"{cls}-{lv}.sqlite3",timeout=120)
        self.db.execute("CREATE TABLE IF NOT EXISTS dice(h BLOB PRIMARY KEY,v TEXT NOT NULL) WITHOUT ROWID")
        self.priors=[self.db];self.values={};self.stream=stream;self.pre_guard=[];self.alias_stream=None
        from official_damage_barbs_cache_audit import reader
        cross_class=reader(sha,lv)
        if cross_class is not None:self.priors.append(cross_class)
        donor=CACHE/("dice-"+OLD_DICE)/f"{cls}-{lv}.sqlite3"
        if donor.is_file():self.priors.append(sqlite3.connect(donor.as_uri()+"?mode=ro",uri=True,timeout=90))
        current=SCRATCH/("kernel-"+sha[:16])
        if (current/"simulate.mjs").exists():
            script=(current/"simulate.mjs").read_text("utf8")
            guard="dmg[t]+prior[t]>=hp ||\n         "
            if script.count(guard)==1:
                preimage=script.replace(guard,"")
                for prior in SCRATCH.glob("kernel-*"):
                    path=SCRATCH/("dice-"+prior.name[7:])/f"{cls}-{lv}.sqlite3"
                    if prior==current or not path.is_file() or not (prior/"simulate.mjs").is_file():continue
                    if (prior/"simulate.mjs").read_text("utf8")!=preimage:continue
                    if any(not (prior/n).is_file() or (prior/n).read_bytes()!=(current/n).read_bytes() for n in ("martial.mjs","dunamancy.mjs")):continue
                    self.pre_guard.append(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True,timeout=90))
        from official_damage_barbs_alias import SameDice,approved
        if approved(sha):self.stream=self.alias_stream=SameDice(self,stream)
    @staticmethod
    def untouched_hp(job):
        seen=set();count=job["target"]["count"]
        for tr in job["turns"]:
            for e in tr:
                t=e.get("target",0)
                targets=set(range(t,min(count,t+e.get("targets",1))))
                if e.get("sccBurn"):return False
                if e.get("scc"):
                    if e["kind"]!="save" or e.get("dunamancy") or e.get("pactWarpStart") or seen&targets:return False
                # Conservative: even a setup event may reduce HP in a compound
                # action unless it is a plain single-target save/auto packet.
                if e["kind"] in ("save","auto") and not e.get("dunamancy") and not e.get("link"):seen|=targets
                else:seen.update(range(count))
        return True
    def numeric(self,jobs,n,seed):
        prior=measure.node;measure.node=self.stream
        try:
            if not self.pre_guard:return super().numeric(jobs,n,seed)
            groups={True:[],False:[]};result=[None]*len(jobs);regular=self.priors
            for i,j in enumerate(jobs):groups[self.untouched_hp(j)].append((i,j))
            for safe,parts in groups.items():
                if not parts:continue
                self.priors=regular+(self.pre_guard if safe else [])
                try:vals=super().numeric([j for _,j in parts],n,seed)
                finally:self.priors=regular
                for (i,_),v in zip(parts,vals):result[i]=v
            return result
        finally:
            measure.node=prior
            if len(self.values)>100000:self.values.clear()
    def close(self):
        if self.alias_stream is not None:self.alias_stream.close()
        for c in self.priors+self.pre_guard:c.close()

def archived(cls,lv):
    from official_damage_barbs_baseline import class_level
    sealed=class_level(cls,lv)
    if sealed is not None:return sealed
    active=json.loads((CACHE/"active-run.json").read_text("utf8"))
    if (active["rules"],active["dice"])!=(OLD_RULES,OLD_DICE):raise ValueError("数字母版不是指定发布版")
    from official_damage_retention import current_raw,changes,combine
    raw,_=current_raw(cls,lv,CACHE/active["folders"][cls])
    if raw is None:raise ValueError(("正式逐卡源不存在",cls,lv))
    return combine(raw,changes(cls,lv,active))

def write(path,data):
    path.parent.mkdir(exist_ok=True,parents=True)
    with NamedTemporaryFile(dir=path.parent,delete=False) as f:
        with gzip.GzipFile(fileobj=f,filename="",mode="wb",mtime=0) as g:g.write(json.dumps(data,ensure_ascii=False,separators=(",",":")).encode())
        temp=Path(f.name)
    replace(temp,path)

def personal_sample(cls,lv,only=()):
    revision=stamp();folder=SCRATCH/("personal-"+revision[:16]);folder.mkdir(parents=True,exist_ok=True)
    path,physical=program();stream=Stream(path);store=Store(cls,lv,stream,physical)
    targets=original();baseline=archived(cls,lv);specs={s.key:s for s in catalog()}
    people=[s for s in baseline if s.split("/")[0]==cls and not only or s in only]
    initial={lane:engine.native(cls,lv,lane) for lane in LANES};cache={};stats=[0,0,0]
    db=sqlite3.connect(folder/f"{cls}-{lv}-decision.sqlite3",timeout=120)
    db.execute("CREATE TABLE IF NOT EXISTS costs(k TEXT PRIMARY KEY, v TEXT NOT NULL) WITHOUT ROWID")
    try:
        for key in people:
            if (key,lv,LANES[0]) not in targets:continue
            share,payers,eligibility=entry(key,lv)
            if not share:continue
            dest=folder/(key_digest(key)[:18]+f"-{lv}.json.gz")
            from official_damage_barbs_reserved import applicable,portfolio,receipt
            marker=receipt() if applicable(key,lv) else ""
            if dest.exists():
                if not marker:continue
                import gzip
                with gzip.open(dest,"rt",encoding="utf8") as f:
                    if json.load(f).get("sourceReaction")==marker:continue
            if len(payers)!=1:raise ValueError(("多个实际付费选择需拆卡",key,lv,payers))
            payer=next(iter(payers));spec=specs.get(key);parts=[];source=baseline[key]
            for option,weight in probabilities(cls,lv,spec).items():
                if not weight:continue
                ports=portfolio(key,lv,measure.make_portfolios(cls,lv,spec,option,initial));scopes=preparation(cls,lv,spec,option)
                signatures=measure.lane_keys(ports,scopes)
                for lane in LANES:
                    v=source[option][lane];old=[v["N"]["attributed"],v["own"]["attributed"],v["N"]["pct"],v["own"]["pct"]]
                    keyhash=key_digest([cls,lv,lane,payer,repr(signatures[lane]),physical])
                    received=cache.get(keyhash)
                    if received is None:
                        stored=db.execute("SELECT v FROM costs WHERE k=?",(keyhash,)).fetchone()
                        if stored:received=json.loads(stored[0])
                    if received is None:
                        relevant=[lane]+([lane.replace("aoe","burst")] if lane.endswith("aoe") else [])
                        changes=[]
                        for col in relevant:
                            admissible=[r for r in ports[col] if fits(r.access,Access(1))]
                            transformed=options(cls,lv,col,admissible,True,payer)
                            # A new nominal option which only exists under
                            # equipment or team support cannot win N or own.
                            if transformed!=admissible:changes.append(col)
                        if not changes:
                            received=[old,"可付费本人原始菜单无发行修订事件",keyhash];stats[0]+=1
                        else:
                            with patched(cls,lv,True,payer):
                                new=evaluate(cls,lv,lane,ports,scopes,store)
                            received=[new,"全个人候选粗筛与8192入围重投",keyhash];stats[1]+=1
                        with db:db.execute("INSERT OR IGNORE INTO costs VALUES (?,?)",(keyhash,json.dumps(received,ensure_ascii=False)))
                    new,kind,_=received;cache[keyhash]=received
                    parts.append([option,weight,lane,old,new,kind,keyhash]);stats[2]+=1
            levels={}
            for lane in LANES:
                subset=[r for r in parts if r[2]==lane];old=[math.fsum(r[1]*r[3][i] for r in subset) for i in range(4)]
                ref=targets[key,lv,lane];truth=[float(ref[k]) for k in ("N可归因%","own可归因%","N有效%","own有效%")]
                if old!=truth:raise ValueError(("逐配置不能还原正式未舍入原数",key,lv,lane,old,truth))
                new=[math.fsum(r[1]*r[4][i] for r in subset) for i in range(4)]
                mix=[a if a==b else math.fsum(((1-share)*a,share*b)) for a,b in zip(old,new)]
                levels[lane]=dict(old=old,conditional=new,mixed=mix)
            write(dest,dict(who=key,level=lv,share=share,payer=payer,eligibility=eligibility,rules=revision,dice=physical,sourceReaction=marker,
                       levels=levels,parts=parts))
    finally:db.close();store.close();stream.close()
    return cls,lv,stats

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--levels",nargs="+",type=int,default=list(range(1,21)))
    p.add_argument("--classes",nargs="+",default=["Bard","Sorcerer","Wizard"]);p.add_argument("--ids",nargs="+")
    p.add_argument("--workers",type=int,default=2);v=p.parse_args()
    todos=[(c,l,tuple(v.ids or ())) for l in v.levels for c in v.classes]
    if v.workers==1:
        for task in todos:print(personal_sample(*task),flush=True)
    else:
        with ProcessPoolExecutor(v.workers,max_tasks_per_child=1) as pool:
            for fut in as_completed([pool.submit(personal_sample,*task) for task in todos]):print(fut.result(),flush=True)
