"""Independently measure the leaders capable of changing the three pooled cutoffs."""
import argparse
import hashlib
import os
import csv
import math
import tempfile
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from statistics import mean
from ..engine import solve_class_level
from ..model import CN, DATA, LANES, OUT, ROOT, TIER_LEVELS
from ..rank_bands import REFERENCE_OPENINGS, bands_for
from .adoption import probabilities
from .deployment import preparation
from .catalog import catalog
from .measure import JobCache, make_portfolios
from ..engine import native
from .__main__ import fingerprint

def measure_one(task):
    k,lv,requested,seed,samples,cache,evidence=task
    folder=Path(evidence);slug=hashlib.sha256(k.encode()).hexdigest()[:16]
    files={l:folder/f"{slug}-{lv}-{l}.txt" for l in requested}
    previous={l:float(f.read_text("ascii")) for l,f in files.items() if f.exists()}
    lanes=[l for l in requested if l not in previous]
    if not lanes:return k,lv,previous
    spec=next(s for s in catalog() if s.key==k)
    cls="EldritchKnight" if spec.name=="Eldritch Knight" else spec.cls
    weights=probabilities(cls,lv,spec)
    initial={l:native(cls,lv,l) for l in LANES}
    jobs=JobCache(Path(cache)/f"{cls}-{lv}.sqlite3")
    scores=defaultdict(list)
    for o,w in weights.items():
        ports=make_portfolios(cls,lv,spec,o,initial)
        _,_,result=solve_class_level(cls,lv,512,samples,seed,portfolios=ports,simulation=jobs,lanes=lanes,party=True,deployments=preparation(cls,lv,spec,o))
        for lane in lanes:scores[lane].append(w*result[lane]["base"])
    jobs.db.close()
    for l,v in scores.items():
        score=math.fsum(v)
        with tempfile.NamedTemporaryFile(dir=folder,mode="w",encoding="ascii",delete=False) as fp:
            fp.write(repr(score));tmp=Path(fp.name)
        os.replace(tmp,files[l])
        previous[l]=score
    return k,lv,previous


def boundary_candidates(sets):
    """Keep the transition witnesses and both sides of the exceptional T4 area split."""
    selected = {}
    for phase in range(1, 5):
        sustained={bands_for("close_sustained",phase)[0],REFERENCE_OPENINGS["sustained"]}
        cuts = [(sustained, ("close_sustained", "ranged_sustained"), .25)]
        if phase == 4:
            high=bands_for("ranged_aoe",phase)
            cuts.extend([(high[:2],("ranged_aoe",),.25), (high[2:3],("ranged_aoe",),math.inf)])
        for thresholds, lanes, window in cuts:
            candidates = [(value, who, lane) for lane in lanes for value, who in sets.get((phase, lane), ())]
            for threshold in thresholds:
                if window==math.inf and not (any(row[0]<threshold for row in candidates) and
                                            any(row[0]>=threshold for row in candidates)):
                    continue
                for above in (False, True):
                    side = [row for row in candidates if (row[0] >= threshold) == above]
                    if side:
                        nearest = (min if above else max)(row[0] for row in side)
                        if abs(nearest-threshold) <= window:
                            selected.update({(who, phase, lane): value for value, who, lane in side if value == nearest})
    return selected


def write_checks(path, selected, measurements, seed, samples):
    handle = tempfile.NamedTemporaryFile(dir=path.parent, mode="w", encoding="utf-8-sig", newline="", delete=False)
    pending = Path(handle.name)
    try:
        with handle as f:
            writer = csv.writer(f, lineterminator="\n")
            writer.writerow(["身份","Tier","分项","主测未舍入%","独立种子复测%","差pp","复测种子","复测次数"])
            for (who,t,lane),value in sorted(selected.items()):
                lo,hi = TIER_LEVELS[t-1]
                check = mean(measurements[who,lv,lane] for lv in range(lo,hi+1))
                writer.writerow([who,t,CN[lane],repr(value),repr(check),repr(check-value),seed,samples])
        pending.replace(path)
    finally:
        pending.unlink(missing_ok=True)


def verification_cache(base,seed,samples):
    cache=base/("dice-"+fingerprint(Path(__file__).resolve().parents[1].rglob("*.mjs")))
    cache.mkdir(parents=True,exist_ok=True)
    package=Path(__file__).resolve().parents[1]
    dependencies=[*(p for p in package.rglob("*.py") if p.name not in ("report.py","check_ceiling.py","deployment_ex.py","planar_examples.py","rank_bands.py","__main__.py")),*package.rglob("*.mjs"),ROOT/"dpr/core/reference.py",
                  ROOT/"dpr/simulacrum_funding.py",ROOT/"dpr/lightning_ring.py",ROOT/"dpr/spike_growth.py",
        ROOT/"dpr/area_routing.py",ROOT/"dpr/area_conditions.py",ROOT/"official-review-checklist.md",DATA/"bestiary/bestiary-xmm.json",
                  DATA/"feats.json",DATA/"items.json",DATA/"optionalfeatures.json",DATA/"bestiary/bestiary-wow.json",DATA/"bestiary/bestiary-au.json",DATA/"generated/gendata-spell-source-lookup.json",
                  *DATA.glob("class/class-*.json"),*DATA.glob("spells/spells-*.json")]
    rules=fingerprint(dependencies)
    evidence=base/f"peak-{rules}-{seed}-{samples}"
    evidence.mkdir(exist_ok=True)
    return cache,evidence


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,default=OUT/"official")
    p.add_argument("--cache",type=Path,default=Path(tempfile.gettempdir())/"dnd5r-official-dpr")
    p.add_argument("--workers",type=int,default=5)
    p.add_argument("--samples",type=int,default=32768)
    p.add_argument("--seed",type=int,default=394221)
    args=p.parse_args()
    inv={v:k for k,v in CN.items()};sets=defaultdict(list)
    with (args.out/"tiers.csv").open(encoding="utf-8-sig",newline="") as f:
        for r in csv.DictReader(f):
            if r["范围"]=="官方子职":
                sets[int(r["Tier"]),inv[r["分项"]]].append((float(r["查档用未舍入%"]),r["身份"]))
    selected={}; tasks=defaultdict(set)
    # Verify all 24 stage/distance leaders. All candidates within a quarter pp
    # of each tier / damage-type maximum are also checked, so ties do not determine an anchor.
    for key,vals in sets.items():
        t,l=key;peak=max(x for x,k in vals)
        tier_peak=max(x for (u,other),rows in sets.items() if u==t and other.split("_")[1]==l.split("_")[1] for x,k in rows)
        for x,k in vals:
            anchor=k=="Fighter/Eldritch Knight/XPHB" and t==4 and l=="ranged_aoe"
            if x!=peak and x<tier_peak-.25 and not anchor:continue
            selected[k,t,l]=x
    adjacent=boundary_candidates(sets)
    for k,t,l in selected.keys() | adjacent.keys():
        lo,hi=TIER_LEVELS[t-1]
        for lv in range(lo,hi+1):tasks[k,lv].add(l)
    cache,evidence=verification_cache(args.cache,args.seed,args.samples)
    work=[(k,lv,sorted(lanes),args.seed,args.samples,cache,evidence) for (k,lv),lanes in tasks.items()]
    vals={};print(f"{len(selected)} ceiling cases, {len(adjacent)} boundary cases; {len(work)} character-levels",flush=True)
    with ProcessPoolExecutor(args.workers) as pool:
        for i,(k,lv,result) in enumerate(pool.map(measure_one,work),1):
            vals.update({(k,lv,l):v for l,v in result.items()})
            if i%25==0:print(i,flush=True)
    write_checks(args.out/"ceiling-check.csv",selected,vals,args.seed,args.samples)
    write_checks(args.out/"boundary-check.csv",adjacent,vals,args.seed,args.samples)

if __name__=="__main__":main()
