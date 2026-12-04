"""Paired personal N/own replay with one named spell switched off upstream of all menus."""
import argparse
import csv
import gzip
import json
import math
import os
from pathlib import Path
import subprocess,sys
from collections import defaultdict
from official_damage import ROOT,CACHE,bounded_dice
sys.path.insert(0,str(ROOT))
from official_damage_export import save
from dpr.resource_matrix.model import LANES,CN,Access,targets
from dpr.resource_matrix.engine import SEED
from dpr.resource_matrix.subclasses.catalog import catalog
from dpr.resource_matrix.subclasses.adoption import probabilities
from dpr.resource_matrix.subclasses.deployment import preparation
from dpr.resource_matrix.scoring import fits

SUBJECTS=("Cleric","Cleric/Discipline Domain/WoW","Cleric/Life Domain/XPHB","Cleric/Grave Domain/RHW","Bard")
def full_measurements(folder):
    pairs=folder/"nova-physical-pairs.csv.gz";terms=folder/"nova-physical-terms.csv.gz"
    if not pairs.exists() or not terms.exists():return {}
    version=json.loads((CACHE/"active-run.json").read_text("utf8"))
    with gzip.open(pairs,"rt",encoding="utf-8-sig",newline="") as fp:
        signed={(r["身份"],int(r["等级"]),r["分项"]):r for r in csv.DictReader(fp)
                if r["依据"]=="完整菜单" and r["规则指纹"]==version["rules"] and r["投骰指纹"]==version["dice"]}
    configs=defaultdict(dict);out={};specs={s.key:s for s in catalog()}
    with gzip.open(terms,"rt",encoding="utf-8-sig",newline="") as fp:
        for r in csv.DictReader(fp):
            key=r["身份"],int(r["等级"]),r["分项"]
            if r["依据"]!="完整菜单" or key not in signed:continue
            configs[key][r["配置"]]=r
    for key,cards in configs.items():
        who,level,_=key;weights=probabilities(who.split("/")[0],level,specs.get(who))
        if weights.keys()!=cards.keys() or any(w!=float(cards[o]["份额"]) for o,w in weights.items()):continue
        values={mode:[math.fsum(w*float(cards[o][n+mode+kind+"%"]) for o,w in weights.items())
                      for kind in ("归因","原始") for n in ("N","own")] for mode in ("开","关")}
        if any(float(signed[key][n+mode+"%"])!=values[mode][i] for i,n in enumerate(("N","own")) for mode in ("开","关")):continue
        out[key]=values
    return out

def reconcile(official_rows,partial,repair=True):
    from official_damage_export import HERE
    path=HERE/"dpr-nova-counterfactual.csv"
    if not path.exists():return
    with path.open(encoding="utf-8-sig",newline="") as f:
        pairs={(r["身份"],int(r["等级"]),r["分项"]):r for r in csv.DictReader(f)}
    ready=[];missing=[];direct={};complete=full_measurements(HERE)
    folder=CACHE/"nova-replay"
    for p in folder.glob("full-off-exact-*.json"):
        direct.update({(k,int(p.stem.rsplit("-",1)[1]),CN[l]):q for k,lanes in json.loads(p.read_text("utf8")).items()
                       for l,q in lanes.items()})
    for r in official_rows:
        if r[0] not in SUBJECTS:continue
        k=(r[0],r[6],r[7]);a=pairs.get(k)
        if not a:continue
        witness=complete.get(k)
        if witness and witness["开"]==list(r[19:23]):
            ready.append((*k,*witness["关"][:2],"完整投影逐卡开关，对齐四个未舍入的官方百分比"))
            continue
        if a["N开%"]:
            if float(a["N开%"])!=r[19] or float(a["own开%"])!=r[20]:
                if k in direct:
                    ready.append((*k,*direct[k],"完整投影关闭神圣新星，含原筛选、同伴与部署竞争"))
                    continue
                missing.append((*k,r[19],a["N开%"],r[20],a["own开%"]))
                continue
        ready.append((*k,r[19]-float(a["N差pp"]),r[20]-float(a["own差pp"]),a["判定依据"]))
    save("dpr-nova-off-levels.csv.gz",("身份","等级","分项","N可归因%","own可归因%","口径"),ready)
    save("dpr-nova-projection-check.csv",("身份","等级","分项","全投影N","限制投影N","全投影own","限制投影own"),missing)
    if missing and not partial and repair:
        print("神圣新星全投影复原",len(missing),flush=True)
        requests=defaultdict(lambda:defaultdict(list))
        for k,lv,cn,*_ in missing:requests[lv][k].append(next(l for l in LANES if CN[l]==cn))
        for lv,wanted in requests.items():
            file=folder/f"full-request-{lv}.json";file.write_text(json.dumps(wanted),encoding="utf8")
            subprocess.run([sys.executable,"-B","-X","utf8",str(Path(__file__).resolve()),"--full-off",str(file),"--level",str(lv)],check=True)
        return reconcile(official_rows,False,False)
    if not partial and len(ready)!=len(SUBJECTS)*120:raise ValueError(("神圣新星反事实未齐",len(ready),len(missing)))
def profiles(lv):
    from dpr.resource_matrix.subclasses.measure import make_portfolios,lane_keys
    from dpr.resource_matrix.engine import native
    specs={s.key:s for s in catalog()}
    start={c:{l:native(c,lv,l) for l in LANES} for c in ("Cleric","Bard")}
    for key in SUBJECTS:
        cls=key.split("/")[0];spec=specs.get(key)
        for opt,w in probabilities(cls,lv,spec).items():
            ports=make_portfolios(cls,lv,spec,opt,start[cls])
            # No equipment/support/bonus build/warning consumer can win either of
            # these two personal projections. Keep every eligible deployment.
            ports={l:[r for r in rows if fits(r.access,Access(spend=1))] for l,rows in ports.items()}
            scope=preparation(cls,lv,spec,opt)
            yield (key,opt,w,ports,scope,lane_keys(ports,scope))

def obsolete_spell_off():
    from dpr.resource_matrix.subclasses import new_spells,simulacrum_copy
    new_spells.SAVES.pop("Holy Nova")
    simulacrum_copy.ADDITIONAL=tuple(r for r in simulacrum_copy.ADDITIONAL if r[0]!="Holy Nova")

def full_off(lv,request):
    from dpr.resource_matrix.subclasses import measure
    from dpr.resource_matrix import engine
    obsolete_spell_off();bounded_dice()
    wanted=json.loads(request.read_text("utf8"))
    manifest=json.loads((CACHE/"active-run.json").read_text("utf8"))
    numeric=CACHE/("dice-"+manifest["dice"])
    destination=request.parent/f"full-off-exact-{lv}.json"
    result=json.loads(destination.read_text("utf8")) if destination.exists() else {}
    specs={s.key:s for s in catalog()}
    for k,lanes in wanted.items():
        cls=k.split("/")[0];s=specs.get(k);w=probabilities(cls,lv,s)
        initial={l:engine.native(cls,lv,l) for l in LANES};scores={l:[[],[]] for l in lanes};cache={}
        dice=measure.JobCache(numeric/f"{cls}-{lv}.sqlite3")
        try:
            for o,p in w.items():
                ports=measure.make_portfolios(cls,lv,s,o,initial);scope=preparation(cls,lv,s,o);keys=measure.lane_keys(ports,scope)
                need=[l for l in lanes if keys[l] not in cache]
                if need:
                    _,_,measured=engine.solve_class_level(cls,lv,256,8192,SEED,portfolios=ports,simulation=dice,
                        lanes=need,party=True,deployments=scope)
                    cache.update({keys[l]:[measured[l][n]["attributed"] for n in ("N","own")] for l in need})
                for l in lanes:
                    for i in (0,1):scores[l][i].append(p*cache[keys[l]][i])
        finally:dice.close()
        result.setdefault(k,{}).update({l:[math.fsum(values) for values in parts] for l,parts in scores.items()})
    from tempfile import NamedTemporaryFile
    from official_damage_atomic import replace
    with NamedTemporaryFile(dir=destination.parent,mode="w",encoding="utf8",delete=False) as output:
        json.dump(result,output);pending=Path(output.name)
    replace(pending,destination)

def check(lv,mode,path,signatures=False):
    from dpr.resource_matrix.subclasses import new_spells,simulacrum_copy,measure
    from dpr.resource_matrix import engine
    if mode=="off":obsolete_spell_off()
    bounded_dice()
    manifest=json.loads((CACHE/"active-run.json").read_text("utf8"))
    curr=CACHE/("dice-"+manifest["dice"])
    out={};persist={}
    # This hook removes only gear/support purchases which neither projection can
    # afford. Their absence from the event loop also removes all teammate costs.
    engine.extend=lambda cls,level,lane,base,target:base
    samples={c:measure.JobCache(curr/f"{c}-{lv}.sqlite3") for c in ("Cleric","Bard")}
    local=CACHE/"nova-replay";local.mkdir(exist_ok=True)
    index=local/f"state-{lv}.json"
    if index.is_file():persist=json.loads(index.read_text("utf8"))
    changed_path=local/f"{lv}-changed.json"
    changed=json.loads(changed_path.read_text("utf8")) if not signatures else {}
    try:
        for key,opt,w,ports,scope,keys in profiles(lv):
            if signatures:
                out.setdefault(key,{})[opt]={l:repr(v) for l,v in keys.items()}
                continue
            cls=key.split("/")[0]
            needed=changed.get(key,())
            remaining=[l for l in needed if repr(keys[l]) not in persist]
            if remaining:
                _,_,table=engine.solve_class_level(cls,lv,256,8192,SEED,portfolios=ports,
                    simulation=samples[cls],lanes=remaining,party=False,deployments=scope)
                for l in remaining:persist[repr(keys[l])]=[table[l][n]["attributed"] for n in ("N","own")]
            for l in needed:
                v=out.setdefault(key,{}).setdefault(l,[[],[]])
                n,a=persist[repr(keys[l])];v[0].append(w*n);v[1].append(w*a)
    finally:
        for db in samples.values():db.close()
    if not signatures:index.write_text(json.dumps(persist,separators=(",",":")),encoding="utf8")
    if not signatures:
        out={key:{l:[math.fsum(v) for v in parts] for l,parts in lanes.items()} for key,lanes in out.items()}
    path.write_text(json.dumps(out,separators=(",",":")),encoding="utf8")

def main():
    cli=argparse.ArgumentParser();cli.add_argument("--mode",choices=("on","off"))
    cli.add_argument("--level",type=int);cli.add_argument("--output",type=Path);cli.add_argument("--signatures",action="store_true")
    cli.add_argument("--full-off",type=Path)
    args=cli.parse_args()
    if args.full_off:full_off(args.level,args.full_off);return
    if args.mode:check(args.level,args.mode,args.output,args.signatures);return
    folder=CACHE/"nova-replay";folder.mkdir(exist_ok=True)
    results=[(k,lv,CN[l],"","",0.,"","",0.,"未取得四环") for lv in range(1,7) for k in SUBJECTS for l in LANES]
    for lv in range(7,21):
        vals={}
        sig={}
        for mode in ("on","off"):
            path=folder/f"{lv}-{mode}-signatures.json"
            if not path.is_file():
                subprocess.run([sys.executable,"-B","-X","utf8",str(Path(__file__).resolve()),"--mode",mode,"--signatures",
                    "--level",str(lv),"--output",str(path)],check=True,stdout=subprocess.DEVNULL)
            sig[mode]=json.loads(path.read_text("utf8"))
        changed={k:[l for l in LANES if any(sig["on"][k][opt][l]!=sig["off"][k][opt][l] for opt in sig["on"][k])] for k in SUBJECTS}
        (folder/f"{lv}-changed.json").write_text(json.dumps(changed),encoding="utf8")
        for mode in ("on","off"):
            path=folder/f"{lv}-{mode}-fsum.json"
            if not path.is_file():
                subprocess.run([sys.executable,"-B","-X","utf8",str(Path(__file__).resolve()),"--mode",mode,
                    "--level",str(lv),"--output",str(path)],check=True,stdout=subprocess.DEVNULL)
            vals[mode]=json.loads(path.read_text("utf8"))
        for k in SUBJECTS:
            for l in LANES:
                if l not in changed[k]:
                    results.append((k,lv,CN[l],"","",0.,"","",0.,"同固定配置、动作、部署与单体后备"))
                    continue
                n,a=vals["on"][k][l];oldn,olda=vals["off"][k][l]
                results.append((k,lv,CN[l],n,oldn,n-oldn,a,olda,a-olda,"分别关闭两个法术来源，实测可归因胜者"))
        print("神圣新星配对",lv,len(results),flush=True)
    save("dpr-nova-counterfactual.csv",("身份","等级","分项","N开%","N关%","N差pp","own开%","own关%","own差pp","判定依据"),results)
if __name__=="__main__":main()

