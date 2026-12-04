"""Apply the same SCC teammate and staff rules to the published extension classes."""
from contextlib import contextmanager
from functools import cache
from pathlib import Path
import hashlib
import inspect
import json
import sqlite3
import zlib
from official_damage_barbs_inputs import SCRATCH,key_digest
from official_damage_barbs_full import funded_scopes,helper_probability
from official_damage_barbs_run import Store,write
import official_damage_barbs_kernel as base_kernel
import official_damage_barbs_actions as scc
from extension_damage import code_stamp
from extension_damage_sources import cohort,book_cases,subjects
from extension_damage_engine import character_context,portfolios,scopes
from extension_damage_kernel import program as external_program,WORK,Stream
from dpr.resource_matrix import engine
from dpr.resource_matrix.model import LANES
from dpr.resource_matrix.subclasses.measure import lane_keys

@cache
def combined():
    source=inspect.getsource(base_kernel.program.__wrapped__).replace("@cache\n","")
    old='source=(matrix/"simulate.mjs").read_text("utf8")'
    if source.count(old)!=1:raise ValueError("通用银光内核入口变化")
    source=source.replace(old,"source=extended_source(matrix)")
    old='fix("&& !e.dunamancy && !e.ifHit","&& !e.dunamancy && !e.scc && !e.sccBurn && !e.ifHit")'
    if source.count(old)!=1:raise ValueError("银光快速路径守卫变化")
    source=source.replace(old,'fix("&& !e.dunamancy && !e.extPowerWord","&& !e.dunamancy && !e.scc && !e.sccBurn && !e.extPowerWord")')
    def extended_source(matrix):
        result=external_program()[0].read_text("utf8")
        for name in ("martial_events","dunamancy_events"):
            result=result.replace((matrix/f"subclasses/{name}.mjs").resolve().as_uri(),f"./subclasses/{name}.mjs")
        # New class-specific saves/ability checks actually present in the
        # physical plan go through the same finite reaction, after success.
        fixes=(
          ("if(random()<saveProbability(e,saves.con-2*pestExhaust[t],t))",
           "if(random()<saveProbability(e,saves.con-2*pestExhaust[t],t)||sccOnSuccess(e.scc,{...e,sccBonus:saves.con-2*pestExhaust[t]},t))"),
          ("if(random()>=failProb(e.extWormDC,saves.con))wormAlive=false;",
           "if(random()>=failProb(e.extWormDC,saves.con)&&!sccOnSuccess(e.scc,{dc:e.extWormDC,stat:'con'},target))wormAlive=false;"),
          ("if(random()<.5&&random()>=failProb(e.dc,saves.str)){web[t]=false;",
           "if(random()<.5&&random()>=failProb(e.dc,saves.str)&&!sccOnSuccess(e.scc,{dc:e.dc,stat:'str'},t)){web[t]=false;"),
          ("if(random()<failProb(Math.min(30,amount),saves.con)){",
           "if(random()<failProb(Math.min(30,amount),saves.con)||sccOnSuccess(e.scc,{dc:Math.min(30,amount),stat:'con'},target)){"),
          ("extensionPreviousIncap=random()<saveProbability(e,saves.con,0);",
           "extensionPreviousIncap=random()<saveProbability(e,saves.con,0)||sccOnSuccess(e.scc,e,0);"),
          ("random()<failProb(e.extGrappleHit,Math.max(saves.str,saves.dex)))extensionGrappled=true;",
           "(random()<failProb(e.extGrappleHit,Math.max(saves.str,saves.dex))||sccOnSuccess(e.scc,{dc:e.extGrappleHit,stat:'str',sccBonus:Math.max(saves.str,saves.dex)},0)))extensionGrappled=true;"))
        for a,b in fixes:
            if result.count(a)!=1:raise ValueError(("扩展特例触发锚变化",a))
            result=result.replace(a,b)
        return result
    ns={**base_kernel.__dict__,"extended_source":extended_source}
    exec(compile(source,"<same SCC state on expanded physical engine>","exec"),ns)
    return ns["program"]()

def revision():
    return key_digest([code_stamp(),combined()[1],hashlib.sha256(inspect.getsource(scc.annotate).encode()).hexdigest(),
                   hashlib.sha256(Path(__file__).read_bytes()).hexdigest()])

@contextmanager
def context(card):
    old_budget,old_saves=scc.budget,scc.has_save
    def limited(cls,lv,repeat):
        return card.budget(repeat) if cls==card.cls else old_budget(cls,lv,repeat)
    def saving(e):
        return old_saves(e) or any(e.get(k) for k in ("extPestilence","extBloodWorm","extPoisonTick","extGrave","extCleanFinish","extGrappleHit"))
    scc.budget=limited;scc.has_save=saving
    try:
        with character_context(card),scc.patched(card.cls,card.lv,False,"",True):yield
    finally:scc.budget=old_budget;scc.has_save=old_saves

def one(cls,lv,only=()):
    tag=revision();folder=SCRATCH/("extension-full-"+tag[:16]);folder.mkdir(parents=True,exist_ok=True)
    path,physical=combined();stream=Stream(path);store=Store(cls,lv,stream,physical)
    prefix=hashlib.sha256(cls.encode()).hexdigest()[:12]
    official=WORK/("dice-"+external_program()[1][:16])/(prefix+f"-{lv}.sqlite3")
    if official.exists():store.priors.append(sqlite3.connect(official.as_uri()+"?mode=ro",uri=True,timeout=120))
    db=sqlite3.connect(folder/f"{prefix}-{lv}.sqlite3",timeout=120)
    db.execute("CREATE TABLE IF NOT EXISTS measured(k TEXT PRIMARY KEY,v BLOB NOT NULL) WITHOUT ROWID")
    actual=subjects();tested=new=0;cache0={}
    try:
        for key,s in actual.items():
            if s.cls!=cls or lv>s.limit or only and key not in only:continue
            dest=folder/(key_digest(key)[:18]+f"-{lv}.json.gz")
            if dest.exists():continue
            record=[];results={}
            for book in book_cases(s):
                for w,card in cohort(key,lv,book):
                    ps=portfolios(card);base=scopes(card);signatures=lane_keys(ps,base)
                    funded=funded_scopes(base,cls,lv,None,card.career);codes={};missing=[]
                    for lane in LANES:
                        h=key_digest([tag,cls,lv,repr(signatures[lane]),"generic ally / staff",bool(card.pool)]);codes[lane]=h
                        if h not in cache0:
                            hit=db.execute("SELECT v FROM measured WHERE k=?",(h,)).fetchone()
                            if hit:cache0[h]=json.loads(zlib.decompress(hit[0]))
                            else:missing.append(lane)
                    if missing:
                        with context(card):
                            _,_,v=engine.solve_class_level(cls,lv,256,8192,engine.SEED,portfolios=ps,lanes=missing,party=True,simulation=store,deployments=funded)
                        with db:
                            for lane,z in v.items():
                                h=codes[lane];cache0[h]=z;db.execute("INSERT OR IGNORE INTO measured VALUES (?,?)",(h,zlib.compress(json.dumps(z,ensure_ascii=False,separators=(",",":")).encode(),3)))
                        new+=len(v)
                    for lane,h in codes.items():record.append((book,card.label,w,lane,h));results[h]=cache0[h];tested+=1
            write(dest,dict(who=key,cls=cls,level=lv,rules=tag,dice=physical,helperProbability=helper_probability(lv),
                            records=record,values=results))
            if len(cache0)>256:cache0.clear()
    finally:db.close();store.close();stream.close()
    return cls,lv,tested,new
