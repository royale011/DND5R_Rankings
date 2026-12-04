"""Measure the current official corpus; the cache may be safely resumed."""
import argparse
import hashlib
import json
import os
import tempfile
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor, as_completed
from ..engine import SEED
from ..model import CASES, DATA, ROOT, OUT
from .measure import compute, measure_subject


def fingerprint(paths):
    h=hashlib.sha256()
    for f in sorted(set(paths)):
        h.update(f.name.encode())
        h.update(f.read_bytes())
    return h.hexdigest()[:16]

def cache_directories(root,coarse,samples,seed,classes,base_only=False):
    matrix=Path(__file__).resolve().parents[1]
    dice= fingerprint(matrix.rglob("*.mjs"))
    shared=[*(p for p in matrix.glob("*.py") if p.name not in ("__main__.py","rank_bands.py")),*(p for p in Path(__file__).parent.glob("*.py")
        if not p.name.startswith(("martial_","full_","hybrid_")) and p.name not in ("report.py","check_ceiling.py","deployment_ex.py","planar_examples.py","__main__.py","catalog.py")),
        ROOT/"dpr/core/reference.py",ROOT/"dpr/simulacrum_funding.py",ROOT/"dpr/lightning_ring.py",ROOT/"dpr/spike_growth.py",
        ROOT/"dpr/area_routing.py",ROOT/"dpr/area_conditions.py",ROOT/"dpr/published_sources.py",ROOT/"dpr/cleave.py",ROOT/"dpr/drop_pacts.py",
        ROOT/"5etools-homebrew/collection/D&D Beyond; D&D Beyond Drops.json",
        Path(__file__).with_name("hybrid_spellfire.py"),DATA/"feats.json",DATA/"items.json",DATA/"optionalfeatures.json",
        DATA/"bestiary/bestiary-au.json",DATA/"bestiary/bestiary-wow.json",
        DATA/"bestiary/bestiary-xmm.json",DATA/"generated/gendata-spell-source-lookup.json",
        *DATA.glob("class/class-*.json"),*DATA.glob("spells/spells-*.json"),Path(__file__).with_name("catalog.py")]
    from .catalog import catalog
    # Changes to translated names, checklist completion marks, or partner rows
    # do not change an official damage job. A new identity or exact rule does.
    roster=sorted((s.key,s.short,s.file_class,s.record,s.features) for s in catalog())
    rule_bytes=json.dumps(roster,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()
    common=hashlib.sha256(fingerprint(shared).encode()+rule_bytes).hexdigest()[:16]
    prefix=f"{coarse}-{samples}-{seed}-{dice}"
    dice_cache=root/("dice-"+dice)
    dice_cache.mkdir(exist_ok=True,parents=True)
    cache_by_class={}
    for cls in classes:
        family=("martial" if cls in ("Fighter","Rogue","Monk","Barbarian","Ranger") else
                "full" if cls in ("Cleric","Bard","Wizard","Druid") else "hybrid")
        branch=fingerprint(Path(__file__).parent.glob(family+"_*.py")) if not base_only and cls in CASES and cls not in ("EldritchKnight","ValorTurret") else "base"
        cache=root/f"results-{common}-{prefix}-{branch}"
        cache.mkdir(exist_ok=True,parents=True)
        cache_by_class[cls]=cache
    return common,dice,dice_cache,cache_by_class


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cache",type=Path,default=Path(tempfile.gettempdir())/"dnd5r-official-dpr")
    cli.add_argument("--workers",type=int,default=min(8,os.cpu_count() or 1))
    cli.add_argument("--coarse",type=int,default=256)
    cli.add_argument("--samples",type=int,default=8192)
    cli.add_argument("--seed",type=int,default=SEED)
    cli.add_argument("--classes",nargs="+",choices=CASES)
    cli.add_argument("--subclass",help="只取某一正式来源身份键及其底盘，保留本级各固定配置，写入独立缓存")
    cli.add_argument("--levels",nargs="+",type=int,default=list(range(1,21)))
    cli.add_argument("--base-only",action="store_true")
    cli.add_argument("--measure-only",action="store_true")
    cli.add_argument("--regrade",action="store_true",help="从已发布的完整精度数据重查底盘与全部子职字母")
    cli.add_argument("--out",type=Path,default=OUT)
    args=cli.parse_args()
    subject = None
    if args.subclass:
        if args.regrade or args.base_only:
            cli.error("--subclass 与 --regrade、--base-only 使用不同的核算范围")
        from .catalog import catalog
        subject = next((s for s in catalog() if s.key == args.subclass), None)
        if subject is None:
            cli.error("找不到这个正式来源身份键，请对照 official/sources.csv 的身份列")
        cls = "EldritchKnight" if subject.name == "Eldritch Knight" else subject.cls
        if args.classes and args.classes not in ([cls], [subject.cls]):
            cli.error("--classes 与所选子职的核算底盘不符")
        args.classes = [cls]
        args.measure_only = True
    else:
        args.classes = args.classes or list(CASES)
    if args.regrade:
        from .report import regrade_published
        regrade_published(args.out,args.coarse,args.samples,args.seed)
        return
    if min(args.workers,args.coarse,args.samples)<1 or any(not 1<=i<=20 for i in args.levels):
        cli.error("等级为1至20，样本及进程数须为正。")
    cache_classes=list(dict.fromkeys([*args.classes,subject.cls])) if subject else args.classes
    common,dice,dice_cache,cache_by_class=cache_directories(args.cache,args.coarse,args.samples,args.seed,cache_classes,args.base_only)
    scope=(subject.key,subject.name,subject.cls,cache_by_class[subject.cls]) if subject else ("base" if args.base_only else "all")
    worker=measure_subject if subject else compute
    tasks=[(cls,level,args.coarse,args.samples,args.seed,cache_by_class[cls],dice_cache,scope)
           for cls in dict.fromkeys(args.classes) for level in dict.fromkeys(args.levels)]
    tasks.sort(key=lambda t:(-t[1],t[0]))
    print(f"{len(tasks)} class-level jobs, {args.workers} workers; cache {common}/{dice}",flush=True)
    if args.workers==1:
        for t in tasks:
            path=worker(t)
            if subject:print(path,flush=True)
    else:
        with ProcessPoolExecutor(args.workers) as pool:
            futures={pool.submit(worker,t):t for t in tasks}
            for i,f in enumerate(as_completed(futures),1):
                try:
                    path=f.result()
                    if subject:print(path,flush=True)
                except Exception as exc:
                    import traceback
                    print("Failed:",futures[f][:2],repr(exc),flush=True)
                    traceback.print_exception(exc)
                    for rest in futures:rest.cancel()
                    raise
                if i%15==0 or i==len(tasks):print(f"{i}/{len(tasks)}",flush=True)
    if not args.measure_only:
        if set(args.classes)!=set(CASES) or set(args.levels)!=set(range(1,21)) or args.base_only:
            cli.error("发布须有全部职业、等级与正式子职；部分核算请用 --measure-only")
        from .report import publish_corpus
        publish_corpus(cache_by_class,args.out,args.coarse,args.samples,args.seed)

if __name__=="__main__":main()
