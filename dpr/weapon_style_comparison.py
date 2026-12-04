"""Paired weapon-style witnesses using the ordinary portfolio, target and dice cache."""
import argparse
import csv
import math
import tempfile
from collections import defaultdict
from pathlib import Path

from .resource_matrix.attribution import measured
from .resource_matrix.engine import SEED, native, route_job
from .resource_matrix.martial import style_family
from .resource_matrix.model import Access, CLASSES, CN, LANES, ROOT, targets
from .resource_matrix.scoring import fits, order
from .resource_matrix.subclasses.__main__ import fingerprint
from .resource_matrix.subclasses.catalog import catalog
from .resource_matrix.subclasses.measure import JobCache, make_portfolios
from .resource_matrix.subclasses.paladin_paths import career_label, encode_build


STYLES={"dual":"双持","polearm":"长柄","greatsword":"巨剑","shield":"单手盾"}
SPELLS=("魂灵环绕","咒唤微元素群","神圣武器")
ALL="该武器型最佳"
CASES=(
    ("Barbarian","",3),("Barbarian","",5),("Barbarian","Path of the Beast",5),("Barbarian","Path of the Beast",11),
    ("Barbarian","Path of the Berserker",11),("Barbarian","Path of the Giant",14),
    ("Barbarian","Path of the Spiritual Guardian",14),
    ("Fighter","",5),("Fighter","",20),("EldritchKnight","",13),("EldritchKnight","",19),
    ("Ranger","",5),("Ranger","",17),("Ranger","",20),
    ("Paladin","Oath of Vengeance",5),("Paladin","Oath of Vengeance",11),("Paladin","Oath of Vengeance",17),
    ("Paladin","Oath of the Noble Genies",5),("Paladin","Oath of the Noble Genies",13),("Paladin","Oath of the Noble Genies",17),
    ("Paladin","Oath of the Noble Genies",20),
)
HEADERS=("身份","对象","等级","分项","目标HP","目标AC","固定成长","预算与启动","比较条件","武器型",
         "原始HP/轮","有效HP/轮","未舍入削血%","有效HP抽样标准误","所选路线","资源与动作")


def compare(cls, lv, spec, career, lane, routes, cache, coarse, trials, seed):
    target=targets()[lv,lane]
    spells=cls in ("Paladin","EldritchKnight") and lv>=9
    windows=[("常规冷启",Access()),("自身追加冷启",Access(1,1))]
    if spells:windows.append(("自身追加，预警一回合",Access(1,1,special=1)))
    eligible=[]
    groups=defaultdict(list)
    for r in routes:
        style="shield" if r.loadout=="单手盾" else style_family(r)
        if style is None or r.deploy or not fits(r.access,windows[-1][1]):
            continue
        categories=[ALL]
        if spells:
            for name in SPELLS:
                if name in r.name and not any(other in r.name for other in (*SPELLS,"神恩","至圣斩","猎人印记") if other!=name):
                    categories.append(name)
                    if cls=="Paladin" and lv==20 and r.name.startswith(name+"（"):
                        # An explicit paired spell-only witness at identical gear,
                        # before adding an oath's independent damage or reaction.
                        categories.append("仅武器与"+name)
        index=len(eligible)
        eligible.append(r)
        for window,budget in windows:
            if fits(r.access,budget):
                for category in categories:groups[window,category,style].append(index)

    jobs=[route_job(cls,lv,lane,r,target) for r in eligible]
    preliminary=[measured(r,out) for r,out in zip(eligible,cache(jobs,coarse,seed))]
    finalists=set()
    for indexes in groups.values():
        best=max((preliminary[i] for i in indexes),key=lambda v:order(v,0))
        finalists.update(i for i in indexes if best.hp-preliminary[i].hp<=max(.025,3.5*(best.se+preliminary[i].se)))
    ids=sorted(finalists)
    measured_final={i:measured(eligible[i],out) for i,out in zip(ids,cache([jobs[i] for i in ids],trials,seed^142173))}
    name=spec.display if spec else CLASSES.get(cls,"奥法骑士")
    for (window,category,style),indexes in groups.items():
        winner=max((measured_final[i] for i in indexes if i in measured_final),key=lambda v:order(v,0))
        label=career_label(career,spec,lv) if cls=="Paladin" else "按武器型各取实际进度"
        yield (spec.key if spec else cls,name,lv,CN[lane],target["hp"],target["ac"],label,window,category,STYLES[style],
               repr(winner.raw),repr(winner.hp),repr(100*winner.hp/target["hp"]),repr(winner.se),
               winner.route.name,winner.route.ledger)


def generate(path, cache_root, cases=CASES, coarse=256, trials=8192, seed=SEED):
    specs={(s.cls,s.name):s for s in catalog()}
    matrix=Path(__file__).with_name("resource_matrix")
    dice=cache_root/("dice-"+fingerprint(matrix.rglob("*.mjs")))
    dice.mkdir(parents=True,exist_ok=True)
    rows=[]
    for cls,name,lv in cases:
        spec=specs[cls,name] if name else None
        initial={l:native(cls,lv,l) for l in LANES}
        paths=["heavy"]
        if cls=="Paladin":
            paths+=["early_dual","shield"]
            if lv>=9:paths.append("late12_heavy")
            if spec and spec.short=="Noble Genies" and lv>=13:paths.append("late16_heavy")
        cache=JobCache(dice/f"{cls}-{lv}.sqlite3")
        try:
            for career in paths:
                routes=make_portfolios(cls,lv,spec,encode_build("ordinary",career),initial)
                for lane in ("close_sustained","close_burst"):
                    rows.extend(compare(cls,lv,spec,career,lane,routes[lane],cache,coarse,trials,seed))
        finally:cache.db.close()
    if not rows or any(not math.isfinite(float(r[HEADERS.index("有效HP/轮")])) for r in rows):
        raise ValueError("武器对照中缺少可复核的伤害数值")
    path=Path(path)
    with tempfile.NamedTemporaryFile(mode="w",dir=path.parent,encoding="utf-8-sig",newline="",delete=False) as stream:
        writer=csv.writer(stream,lineterminator="\n");writer.writerow(HEADERS);writer.writerows(rows)
        staged=Path(stream.name)
    staged.replace(path)
    return len(rows)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,default=ROOT/"docs/work-notes/dpr-class-matrix/official/weapon-styles.csv")
    parser.add_argument("--cache",type=Path,default=Path(tempfile.gettempdir())/"dnd5r-official-dpr")
    args=parser.parse_args()
    print("同一目标与资源条件的武器对照",generate(args.out,args.cache))
