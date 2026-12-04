"""Conditional physical thresholds always use the same intervention as the scored characters."""
from pathlib import Path
from .core import *
from .gates import functional,damage_and_joint,decide
from .store import ReplayRequired
from .variant import VariantStore


def roots_needed(store,key,t):
    cls=store.names[key]["class_name"]
    return sorted({k for k in CORE if k!=cls}|{"Bard",key})


def n_values(store,key,levels,directory,edition):
    from strength.damage import Reader
    from strength.damage.store import parse_name,identity_id,LANES as six
    from dpr.resource_matrix.model import CN
    values={};proof=[]
    if directory is not None and not (Path(directory)/"damage.sqlite3").is_file():
        raise ReplayRequired({"missing":"the counterfactual DPR sidecar numerical rows","path":str(directory)})
    with Reader(store.root,edition=edition,variant_dir=directory) as reader:
        for k in roots_needed(store,key,tier(levels[0])):
            natural,shelf=parse_name(k);i=identity_id(reader.db,natural,shelf)
            for lv in levels:
                cells=(reader.overlay.person(i,lv) if reader.overlay else
                       {r["lane"]:dict(r) for r in reader.db.execute("SELECT c.lane,p.* FROM cell c JOIN personal p ON p.cell=c.id WHERE c.who=? AND c.level=?",(i,lv))})
                if set(cells)!=set(six):raise ReplayRequired({"identity":k,"level":lv,"missing":"six source-qualified personal normal gear coordinates"})
                for lane,r in cells.items():
                    values[k,lv,CN[lane]]=float(r["n"])/100
                    proof.append((k,lv,lane,r["proof"]))
    return values,proof


def calculate(store,key,t,env,opt,*,damage_variant_dir=None,damage_edition=None):
    levels=[lv for lv in range(1,store.names[key]["cap"]+1) if tier(lv)==t]
    if not levels:raise ValueError(("tier outside publication",key,t))
    is_scc=opt["scc"]=="off" or opt["range"]!=60
    if opt["range"]!=60:
        raise ReplayRequired({"identity":key,"tier":t,"missing":"thirteen actual opponent cards with this modified reaction range. The SCC-off controls are a different intervention."})
    if is_scc:
        if any(store.counterfactual_file(lv) is None for lv in levels):
            raise ReplayRequired({"identity":key,"tier":t,"missing":"all 44 changed controlled tests and 13 corresponding independent opponent panels"})
        if damage_variant_dir is None and damage_edition is None:
            raise ReplayRequired({"identity":key,"tier":t,"missing":"the declared same-generation score and physical peer N values for the SCC intervention"})
    n,proof=n_values(store,key,levels,damage_variant_dir,damage_edition)
    all_steps=[]
    for lv in levels:
        if store.shared_current_budget(key,lv):
            with VariantStore(store,key,lv,opt) as v:
                tests=functional(v,key,lv,mode=3,day_weights=opt["weights"])+damage_and_joint(v,key,lv,3,n_rates=n)
        else:
            mode=1 if is_scc else 2
            base=functional(store,key,lv,mode=mode,day_weights=opt["weights"])
            region,share=store._region(key,lv)
            if env=="setting" and share or env not in ("standard","setting"):
                local_region=region if env=="setting" else env
                local={r["predicate"]:r for r in functional(store,key,lv,local_region,mode,day_weights=opt["weights"])}
                rate=share if env=="setting" else 1.
                merged=[]
                for standard in base:
                    title=standard["predicate"];there=local.get(title)
                    if not there:raise ReplayRequired({"identity":key,"level":lv,"missing":title,"environment":local_region})
                    m={**standard,"local_share":rate,"local_evidence":there}
                    if title=="第二个独立岗位":m["passed"]=standard["passed"] and there["passed"]
                    else:
                        direct=(1-rate)*standard["direct"]+rate*there["direct"];bridge=(1-rate)*standard["bridge"]+rate*there["bridge"]
                        m.update(direct=direct,bridge=bridge,passed=bool(standard["prereq"] and there["prereq"] and
                                 (direct+1e-9>=m["threshold"] or standard["passed"] and there["passed"] and bridge+1e-9>=m["secondary_threshold"])))
                    merged.append(m)
                base=merged
            tests=base+damage_and_joint(store,key,lv,mode,n_rates=n)
        all_steps.append(tests)
    return {**decide(all_steps),"tier":t,"environment":env,"actual_level_witnesses":list(zip(levels,all_steps,strict=True)),
            "normal_dpr_proofs":proof,"evidence":["real controlled task, task day, fixed-Bard and ordinary-replacement comparisons in one rule regime"]}
