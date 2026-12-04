"""Validate an optional, narrow weapon sampling kernel against this release's complete CLI.

The documented full simulator and the optional certified weapon kernel both
work from a clean checkout. All unsupported jobs call the current full sim.
"""
import csv,hashlib,json,os,re,subprocess,sys,time
from pathlib import Path
from tempfile import gettempdir
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2];sys.path.insert(0,str(ROOT))
from dpr.resource_matrix.subclasses.__main__ import fingerprint
MATRIX=ROOT/"dpr/resource_matrix"
ARCHIVE=Path(gettempdir())/"dnd5r-fighting-style-delta/pure-weapon-fast"
KERNEL_SHA="adc6f9342b430258e7e96e7bebf1ed1b463c3b112b894e00883a7dcf77e52294"
ENGINE="0cd4cb57a7bde991"
FOLDER=ROOT/"tmp/published-coverage/dpr-jobs"/("weapon-fast-"+ENGINE)
RECEIPT=FOLDER/"verified.json"
def sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def approved_runner():
    if not RECEIPT.is_file():return None
    proof=json.loads(RECEIPT.read_text("utf8"));path=FOLDER/"simulate.mjs"
    if not path.is_file() or proof.get("dice")!=ENGINE or fingerprint(MATRIX.rglob("*.mjs"))!=ENGINE or proof.get("fallback")!=sha(MATRIX/"simulate.mjs") or proof.get("fast")!=sha(path):return None
    return path
def build():
    original=MATRIX/"simulate.mjs";include=HERE/"official_damage_weapon.inc"
    if fingerprint(MATRIX.rglob("*.mjs"))!=ENGINE or sha(include)!=KERNEL_SHA:raise ValueError("快核及现用投骰器需分别核验")
    s=original.read_text("utf8");code=include.read_text("utf8")
    # Preserve imports of the actual orb, duration and martial dispatchers.
    s=re.sub(r'from "(\./[^"]+)"',lambda m:'from "'+(MATRIX/m[1]).resolve().as_uri()+'"',s)
    if s.count("function evaluate(payload){")!=1 or s.count("output.push(sim(j));")!=1:raise ValueError("主程序结构变动")
    s=s.replace("function evaluate(payload){",code+"\nfunction evaluate(payload){")
    s=s.replace("output.push(sim(j));","const quick=pureWeapon(j);output.push(input.fastEligibility?quick!==null:(quick??sim(j)));")
    FOLDER.mkdir(exist_ok=True,parents=True);path=FOLDER/"simulate.mjs";path.write_text(s,encoding="utf8")
    return path
def execute(proc,jobs,n,seed,eligible=False):
    q=json.dumps(dict(jobs=jobs,trials=n,seed=seed,fastEligibility=eligible),separators=(",",":"))
    start=time.perf_counter();proc.stdin.write(q+"\n");proc.stdin.flush();line=proc.stdout.readline()
    data=json.loads(line)
    if "error" in data:raise ValueError(data["error"])
    return line,time.perf_counter()-start,data["values"]
def new_work(fallback_cases=False):
    from dpr.resource_matrix.engine import native,solve_class_level
    from dpr.resource_matrix.model import LANES
    from dpr.resource_matrix.subclasses.measure import make_portfolios,dice_event
    from dpr.resource_matrix.subclasses.catalog import catalog
    from dpr.resource_matrix.subclasses.deployment import preparation
    cases=(("Paladin",20,None,"ordinary","close_sustained"),("Paladin",20,None,"shadow_pact","close_burst"),
           ("Fighter",20,"Sorrow Knight","ordinary","close_aoe"),("Wizard",18,"Chronurgy Magic","ordinary","ranged_sustained"))
    if fallback_cases:
        cases+=(("Ranger",20,"Hunter","ordinary","ranged_burst"),("Fighter",20,"Champion","ordinary","close_burst"),
                ("Paladin",20,"Oath of Vengeance","ordinary+simulacrum","ranged_sustained"),
                ("Paladin",17,"Oath of the Noble Genies","ordinary@early_dual","close_sustained"))
    for cls,lv,name,o,lane in cases:
        spec=next((s for s in catalog() if s.cls==cls and s.name==name),None)
        initial={l:native(cls,lv,l) for l in LANES};ports=make_portfolios(cls,lv,spec,o,initial);got=[]
        class Enough(Exception):pass
        def take(jobs,n,seed):
            step=max(1,len(jobs)//64)
            got.extend(dict(j,turns=[[dice_event(e) for e in t] for t in j["turns"]]) for j in jobs[::step][:64])
            raise Enough()
        try:solve_class_level(cls,lv,256,8192,portfolios=ports,lanes=[lane],simulation=take,party=True,
                              deployments=preparation(cls,lv,spec,o))
        except Enough:pass
        yield cls+"/"+(name or o)+"/"+lane,got
def validate():
    path=build();root=MATRIX/"simulate.mjs";rows=[]
    args=dict(stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding="utf8",bufsize=1)
    normal=subprocess.Popen(["node",str(root),"--stream"],**args);fast=subprocess.Popen(["node",str(path),"--stream"],**args)
    try:
        cases=[]
        for name in ("pal-burst","pal-sustain","ranger-close_sustained","ranger-ranged_burst"):
            previous=ARCHIVE/(name+".json")
            if previous.is_file():
                jobs=json.loads(previous.read_text("utf8"))["jobs"];cases.append((name,jobs[::max(1,len(jobs)//72)][:72]))
        cases.extend(new_work(fallback_cases=True))
        for i,(name,jobs) in enumerate(cases):
            _,_,mask=execute(fast,jobs,1,81,True)
            for n,seed in ((256,7313621),(8192,7313621^142173),(8192,394221)):
                ref,t1,_=execute(normal,jobs,n,seed)
                result,t2,_=execute(fast,jobs,n,seed)
                if result!=ref:raise ValueError(("快核与完整计算逐字节不等",name,n,seed))
                rows.append((name,len(jobs),sum(mask),n,seed,t1,t2,t1/t2,hashlib.sha256(ref.encode()).hexdigest()))
        if not any(r[2] for r in rows):raise ValueError("没有覆盖可加速的事件")
    finally:
        for proc in (normal,fast):
            proc.stdin.close();proc.wait()
    from official_damage_export import save
    save('dpr-fast-validation.csv',("工单","骰式数","符合快核白名单","抽样数","种子","完整用时秒","专用用时秒","实测比","输出SHA256"),rows)
    proof=dict(dice=ENGINE,fallback=sha(root),fast=sha(path),source=KERNEL_SHA,verified_groups=len(rows))
    t=RECEIPT.with_suffix(".part");t.write_text(json.dumps(proof),encoding="utf8");os.replace(t,RECEIPT)
    report=[(z[0],z[2],round(z[7],2)) for z in rows if z[3]==8192 and z[4]==(7313621^142173)]
    print("同样本同随机流逐字节相等",len(rows),report,flush=True)
if __name__=="__main__":validate()

