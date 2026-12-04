"""Reroll only officials able to enter melee against two foes and cast Spirit Guardians."""
from concurrent.futures import ThreadPoolExecutor
from collections import defaultdict
from functools import cache
import hashlib,json,os,re,subprocess
from official_func_run import CACHE,HERE,snapshot
from official_func_policy import MODES,PILOTS,engine_inputs,compact
from official_func_nova_ablation import read,save,characters,KEYS
from official_paid_run import ROSTER
from official_func_controls import export
from common import tier

def legal(data):
    own=set()
    for i,p in enumerate(data["profiles"]):
        # Every multi-enemy combat in the 20 official days uses the fixed
        # melee decision. The Rod fight has one enemy. External paid-helper
        # profiles are handled by their separate corpus.
        near=p["cls"] in ("Barbarian","Monk","Paladin","Cleric","Guard") or p["short"] in ("Bladesinger","Divine Soul")
        spells={n for key in ("known","flex","shortBook","longBook","free","arcanum","mastery") for n in p[key]}
        if near and (p["readyDI"] or p["greater"] or bool(spells&{"Spirit Guardians","Wish"})):own.add(i)
    return sorted(k for k,windows in data["families"].items()
        if any(i in own for stocks in windows for rows in stocks for ids,_ in rows for i in ids))

def execute(engine,cwd,l,tag,n,seed,keys,policies=None):
    target=cwd/tag/f"level-{l}.json.gz"
    if target.is_file():return
    args=[f"levels={l}",f"run={tag}",f"n={n}",f"seed={seed}","screen=160","train=290117",
          "keys="+"|".join(dict.fromkeys(["Ref","Bard",*keys]))]
    if tag in ("measured","repeat"):args.append("usage=guardians")
    if policies:args.append("policies="+policies)
    subprocess.run(["node",str(engine),*args],env={**os.environ,"DND5R_TRIAL_CACHE":str(cwd)},check=True)

def frozen_engine(previous_id):
    """Apply only the observed ordering change to the exact comparison engine."""
    base=CACHE/"revisions"/previous_id
    content={p.relative_to(base).as_posix():p.read_bytes() for name in ("tier-adventure-days","published-coverage")
             for p in (base/name).rglob("*") if p.is_file()}
    trial="tier-adventure-days/trial/"
    old=content[trial+"combat.mjs"].decode("utf8").replace("\r\n","\n")
    current=(HERE.parent/"tier-adventure-days/trial/combat.mjs").read_text("utf8")
    a=old.index("function spiritPulse(");b=old.index("export function enemy(",a)
    q=current.index("function spiritPulse(");t=current.index("export function enemy(",q)
    old=old[:a]+current[q:t]+old[b:]
    opening="  const a=day.party[i],p=a.p;if(a.hp<=0||!foes.length)return;\n  const e=foes[0], opt={round:1,ally:true,...options};"
    q=current.index("export function offense(");t=current.index("  if(day.publicParty)",q)
    entry=current[current.index("  const a=",q):t].rstrip()
    assert old.count(opening)==1 and "spiritPulse(day,i,foes)" in entry
    old=old.replace(opening,entry)
    late="  if(e.m.type!=='object'&&a.con==='Spirit Guardians'&&near)spiritPulse(day,i,foes);\n"
    assert old.count(late)==1
    content[trial+"combat.mjs"]=old.replace(late,"").encode("utf8")
    count=(HERE.parent/"tier-adventure-days/trial/spell-usage.mjs").read_text("utf8")
    content[trial+"spell-usage.mjs"]=count.encode("utf8")
    roll=content[trial+"roll.mjs"].decode("utf8").replace("\r\n","\n")
    replacements=[("import {usesOf} from './spell-usage.mjs';","import {usesOf,jointUses} from './spell-usage.mjs';"),
                  ("globalThis.trackHolyNova=args.usage==='nova';","globalThis.trackHolyNova=['nova','guardians'].includes(args.usage);"),
                  ("   return metrics;","   if(args.usage==='guardians')metrics.push(jointUses(day.party[0]));\n   return metrics;"),
                  ("new Array(globalThis.trackHolyNova?15:13)","new Array(args.usage==='guardians'?16:globalThis.trackHolyNova?15:13)")]
    for before,after in replacements:
        assert roll.count(before)==1,before;roll=roll.replace(before,after)
    content[trial+"roll.mjs"]=roll.encode("utf8")
    manifest={n:hashlib.sha256(v).hexdigest() for n,v in sorted(content.items())}
    revision=hashlib.sha256(json.dumps(manifest,sort_keys=True).encode()).hexdigest()[:16]
    directory=CACHE/"guardians-engine"/revision
    for n,v in content.items():
        dest=directory/n;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(v)
    (directory/"sources.json").write_text(json.dumps(dict(base=previous_id,files=manifest),indent=2)+"\n","utf8")
    return revision,directory

def run():
    primary=(CACHE/"revision.txt").read_text().strip()
    previous=CACHE/"nova-policy"/json.loads((CACHE/"nova-policy-request.json").read_text("utf8"))["revision"]
    old_choices=json.loads((previous/"choices.json").read_text("utf8"))
    older=json.loads((previous/"eligibility.json").read_text("utf8"))
    rev,snapshot_dir=frozen_engine(previous.name);dest=CACHE/"guardians"/rev
    dest.mkdir(parents=True,exist_ok=True)
    engine=snapshot_dir/"tier-adventure-days/trial/roll.mjs"
    scope={};world=read(CACHE/"world.json.gz")
    for mode in MODES:
        w={**world,"novaMode":mode}
        if mode=="off":w["spells"]={n:v for n,v in w["spells"].items() if n!="Holy Nova"};w["clericList"]=[n for n in w["clericList"] if n!="Holy Nova"]
        save(dest/mode/"world.json.gz",w)
    for l in range(1,21):
        raw=engine_inputs(l);keys=legal(raw);scope[str(l)]=keys
        assert not set(keys)&set(ROSTER) and "Bard" not in keys and "Ref" not in keys
        if not keys:continue
        keep=["Ref","Bard",*keys];doc=compact(raw,keep)
        for mode in ("original","reserve"):save(dest/mode/f"level-{l}.json.gz",doc)
        save(dest/"off"/f"level-{l}.json.gz",characters(doc,keep))
    meta=dict(primary=primary,prior=previous.name,revision=rev,subjects=scope)
    (CACHE/"guardians.json").write_text(json.dumps(meta,indent=2)+"\n","utf8")
    def pilot(job):
        l,mode,keys=job
        execute(engine,dest/mode,l,"pilot-0",384,PILOTS[0],keys)
        execute(engine,dest/mode,l,"pilot-1",384,PILOTS[1],keys,"pilot-0")
    eligible={str(l):sorted(set(scope[str(l)])&set(older[str(l)])) for l in range(1,21)}
    jobs=[(l,m,eligible[str(l)]) for l in range(1,21) if eligible[str(l)] for m in MODES]
    with ThreadPoolExecutor(5) as pool:list(pool.map(pilot,jobs))
    changed=set().union(*(set(k) for k in scope.values()))
    values=defaultdict(lambda:defaultdict(lambda:[0.,0.]))
    for l in range(1,21):
        if not older[str(l)]:continue
        for mode in MODES:
            for j in range(2):
                old=read(previous/mode/f"pilot-{j}"/f"level-{l}.json.gz")["rows"]
                src=dest/mode/f"pilot-{j}"/f"level-{l}.json.gz"
                replacement={} if not src.is_file() else {(r["key"],r["day"],r["shell"]):r for r in read(src)["rows"]}
                for r in old:
                    k=r["key"];d=r["day"]
                    if k not in changed or d>=20:continue
                    row=replacement.get((k,d,r["shell"]),r)
                    values[k,tier(l)][mode][j]+=100*row["means"][0]/((4,6,6,4)[tier(l)-1]*10)
    choices=dict(old_choices);selected_rows=[]
    for k in sorted(changed):
        for t in range(1,5):
            scores=values.get((k,t),{})
            if scores:
                chosen="off"
                for m in ("reserve","original"):
                    if all(scores[m][j]>scores[chosen][j]+1e-10 for j in (0,1)):chosen=m
                choices[k+"|"+str(t)]=chosen
            selected_rows.append([k,t,old_choices[k+"|"+str(t)],choices[k+"|"+str(t)],
                *[scores[m][j]-scores["off"][j] if scores else 0. for m in ("original","reserve") for j in range(2)]])
    export("official-guardians-policy.csv","身份 Tier 修正前策略 修正后策略 原打法甲对照pp 原打法乙对照pp 保留资源甲对照pp 保留资源乙对照pp".split(),selected_rows)
    export("official-guardians-scope.csv","身份 实际受检等级".split(),([k,"/".join(str(l) for l in range(1,21) if k in scope[str(l)])] for k in sorted(changed)))
    local={}
    for l in range(1,21):
        for k in scope[str(l)]:local[k+"|"+str(l)]=choices[k+"|"+str(tier(l))] if k in eligible[str(l)] else "original"
    (dest/"modes.json").write_text(json.dumps(local,indent=2)+"\n","utf8")
    def confirmed(job):
        l,mode=job
        keys=[k for k in scope[str(l)] if local[k+"|"+str(l)]==mode or k in KEYS and
              (mode=="original" or mode=="off" and k in eligible[str(l)])]
        if not keys:return
        execute(engine,dest/mode,l,"measured",2048,870251,keys)
        execute(engine,dest/mode,l,"repeat",2048,1208749,keys,"measured")
    with ThreadPoolExecutor(5) as pool:list(pool.map(confirmed,[(l,m) for l in range(1,21) if scope[str(l)] for m in MODES]))
    meta["complete"]=True
    (dest/"run.json").write_text(json.dumps(meta,indent=2)+"\n","utf8")
    print(sum(map(len,scope.values())),"个实际身份等级完成卫士相邻触发修正",flush=True)
if __name__=="__main__":run()
