"""Execute the same full multi-opportunity physical solve on an independent output."""
from contextlib import ExitStack,closing,contextmanager
from dataclasses import asdict
from functools import lru_cache
from math import fsum
from pathlib import Path
from unittest.mock import patch
import json
import os
import sqlite3
import time

from .store import LANES,ROOT,connection,create,digest,legacy_imports,packed,unpack
from .rebuild import SCHEMA,algorithm,impact,prepare,verify,work_cells,write


@contextmanager
def source_context(shared,work):
    """Route generated JS and optional raw caches to this new working directory."""
    shared=Path(shared).resolve();runtime=Path(work).resolve()/"damage-work";runtime.mkdir(parents=True,exist_ok=True)
    with ExitStack() as stack:
        stack.enter_context(patch.dict(os.environ,{"DND5R_DPR_SHARED":str(shared),"DND5R_RESOURCE_ARCHIVES":"0"}))
        legacy_imports()
        from . import portable,state_kernel,alias_checks,peer_dice,choice_probe
        import official_damage_barbs_kernel as official
        import official_damage_barbs_extension as expanded
        import extension_damage_kernel as external
        import official_damage_barbs_inputs as inputs
        import official_damage_barbs_cache_audit as former
        import dpr.resource_matrix.subclasses.catalog as catalogue
        from . import cards
        import library
        import extension_damage_sources as subjects
        from contextlib import nullcontext
        for module,attr,value in ((official,"SCRATCH",runtime/"kernels"),(expanded,"SCRATCH",runtime/"kernels"),
                                  (inputs,"SCRATCH",runtime/"raw-cache"),(external,"WORK",runtime/"kernels"),
                                  (former,"reader",lambda *a:None),(peer_dice,"apply",lambda *a:None),
                                  (peer_dice,"finish",lambda *a:None),(alias_checks,"possible",lambda *a:False),
                                  (alias_checks,"approved_current",lambda *a:False),
                                  (choice_probe,"measured",lambda *a:nullcontext(None))):
            stack.enter_context(patch.object(module,attr,value))
        from .rebuild_inputs import seed
        caches=[seed,official.program,expanded.combined,portable.program,portable.fast_candidate,
                cards.registries,catalogue.catalog,library.registry,library.catalogue,subjects.subjects]
        for f in (getattr(state_kernel,"module",None),getattr(state_kernel,"verified",None)):
            if hasattr(f,"cache_clear"):caches.append(f)
        for f in caches:
            if hasattr(f,"cache_clear"):f.cache_clear()
        try:yield
        finally:
            for f in caches:
                if hasattr(f,"cache_clear"):f.cache_clear()


def fixed_signature(who,shelf,card,lane,change,target,blocked,compiler,rule):
    from .graph_write_batch import keys
    body=[*card.ports[lane],*(card.ports[lane.replace("aoe","burst")] if lane.endswith("aoe") else [])]
    joint=[r[0] for r in keys(body)]
    scopes=tuple((v,[(sorted(s),p) for s,p in sorted(w.items(),key=lambda i:tuple(sorted(i[0])))])
                  for v,w in sorted(card.scopes.items()))
    return digest((SCHEMA,who,shelf,card.cls,card.lv,card.label,lane,card.source,card.fee,card.selected,
                   card.choices,card.values,card.resources,joint,scopes,target,sorted(blocked),change,compiler,rule))


def _read_prior(db,folder,signature,alg):
    if db is None:return None
    r=db.execute("SELECT f.*,v.body,v.sha256 FROM rebuild_fixed f JOIN current_value v ON v.measurement=f.measurement WHERE f.signature=? AND f.algorithm=?",
                 (signature,alg)).fetchone()
    if r is None:return None
    if digest(r["body"])!=r["sha256"]:raise ValueError("prior numerical payload no longer matches its signed digest")
    z=db.execute("SELECT provenance FROM current_fixed WHERE measurement=? AND level=? AND lane=? AND profile=? LIMIT 1",
                 (r["measurement"],r["level"],r["lane"],r["profile"])).fetchone()
    if z is None:raise ValueError("a reused numerical payload needs its corresponding complete decision proof")
    return unpack(r["body"]),{**unpack(z[0]),"verified_input":signature}


def run(output_dir,shared_dir,change=None,*,identity=None,levels=None,lanes=None,shelves=None,source_revision="current",
        predecessor=None,max_cases=None,part=0,parts=1):
    from .replay import aggregate,record,result_tables
    from .sampler import Sampler
    from .cards import all_builds
    from .execute import calculate
    from .interventions import resources,changed_card
    from .scenes import targets_for_case
    from .weights import for_lane,deployment
    from .banners import weighted
    from .portable import program
    from dpr.resource_matrix.model import targets
    from collections import Counter,defaultdict
    root=Path(output_dir).resolve();shared=Path(shared_dir).resolve()
    if root==shared or (root/"release.json").exists():raise ValueError("input release must remain immutable")
    if not 0<=part<parts:raise ValueError("invalid partition")
    if not (root/"damage-rebuild-inputs.json").exists():
        prepare(root,shared,identities=identity,levels=levels,lanes=lanes,shelves=shelves)
    if max_cases is not None and max_cases<1:raise ValueError("max_cases must be positive")
    plan=impact(root,shared,change,identity=identity,levels=levels,lanes=lanes,shelves=shelves)
    from .rebuild_inputs import source_state
    change=plan["change"];alg=algorithm();sources=source_state(shared)
    edition=digest((SCHEMA,source_revision,sources,alg,change));counts=Counter();groups=defaultdict(list)
    for t in plan["rows"]:
        if int(digest((t["identity"],t["shelf"],t["level"]))[:16],16)%parts==part:
            groups[t["identity"],t["shelf"],t["level"]].append(t)
    tick=time.perf_counter();prior=Path(predecessor).resolve() if predecessor else None
    if prior==root:raise ValueError("prior and destination must be different")
    with ExitStack() as stack:
        stack.enter_context(source_context(shared,root))
        db=stack.enter_context(closing(create(root)));result_tables(db)
        db.executescript("""CREATE TABLE IF NOT EXISTS rebuild_fixed(signature TEXT PRIMARY KEY,algorithm TEXT,compiler TEXT,
          measurement TEXT,menu TEXT,physical TEXT,identity TEXT,shelf TEXT,level INTEGER,lane TEXT,profile TEXT) WITHOUT ROWID;""")
        donor=stack.enter_context(closing(connection(prior/"damage.sqlite3"))) if prior and (prior/"damage.sqlite3").is_file() else None
        if donor is not None and not donor.execute("SELECT 1 FROM sqlite_master WHERE name='rebuild_fixed'").fetchone():
            donor=None
        rules=resources(shared,change) if change["resources"] else []
        ncase=0
        for (who,shelf,lv),batch in groups.items():
            p=db.execute("SELECT id FROM identity WHERE identity=? AND shelf=?",(who,shelf)).fetchone()[0]
            cells={r["lane"]:r["id"] for r in db.execute("SELECT id,lane FROM cell WHERE who=? AND level=?",(p,lv))}
            wanted={t["lane"]:t for t in batch if not db.execute("SELECT 1 FROM current_cell WHERE edition=? AND cell=?",(edition,cells[t["lane"]])).fetchone()}
            counts["already_signed_cells"]+=len(batch)-len(wanted)
            if not wanted:continue
            if max_cases is not None and ncase>=max_cases:break
            ncase+=1
            from .cohort_lock import claim
            with claim(root,who,shelf,lv,edition) as owner, ExitStack() as frame:
                if not owner:counts["held_by_other_worker"]+=len(wanted);continue
                frame.enter_context(targets_for_case(change["scenes"],who,lv))
                from .scenes import applies
                from .printed_choices import reweight_actual_profiles
                grouped=[s for s in change["scenes"] if s["id"]=="damage.profile" and "group_weights" in s.get("parameters",{})]
                already=list(all_builds(who,lv,shelf)) if grouped else None
                mixes={}
                for lane in wanted:
                    focus=[s for s in grouped if applies(s,who,lv,lane) and (not s["parameters"].get("shelves") or shelf in s["parameters"]["shelves"])]
                    if len(focus)>1:raise ValueError("conflicting weights for one source choice group")
                    if focus:
                        if focus[0]["op"]!="mix" or "weights" in focus[0]["parameters"]:raise ValueError("invalid source-group weights")
                        mixes[lane]=reweight_actual_profiles([dict(profile=c.label,weight=c.weight) for c in already],
                                                             focus[0]["parameters"]["group_weights"])
                    else:mixes[lane]=for_lane([s for s in change["scenes"] if s not in grouped],who,shelf,lv,lane,shared)
                sampler=None
                for card in already if already is not None else all_builds(who,lv,shelf):
                    compiler=program(card.source)[1]
                    if lv>=17 and "ranged_aoe" in wanted and not any(change.values()):
                        from .named_witness import joint_witness
                        joint_witness(root,who,shelf,card)
                    for lane,t in wanted.items():
                        weight=mixes[lane].get(card.label,0.) if mixes[lane] is not None else card.weight
                        if not weight:continue
                        if db.execute("SELECT 1 FROM current_fixed WHERE edition=? AND who=? AND level=? AND lane=? AND profile=?",
                                      (edition,p,lv,lane,card.label)).fetchone():counts["resumed_fixed"]+=1;continue
                        rr=[r for r in rules if r[0]["id"] in t["reasons"] or "external helper:"+r[0]["id"] in t["reasons"]]
                        active,blocked=changed_card(card,rr,lane) if rr else (card,())
                        active=deployment(active,change["scenes"],who,shelf,lane)
                        # Population weights are not physics. A changed target, paid
                        # resource, changed sequence or predeployment law is physics.
                        physics_change=[r for r in change["scenes"] if r["id"] not in ("damage.profile","known_days","adventure_days")]
                        signature=fixed_signature(who,shelf,active,lane,physics_change,targets()[lv,lane],blocked,compiler,alg)
                        inherited=_read_prior(db,root,signature,alg) or _read_prior(donor,prior,signature,alg)
                        if not inherited:
                            from .rebuild_archive import inherited as archive_match
                            inherited=archive_match(prior,who,shelf,active,lane,targets()[lv,lane],compiler,changed=bool(physics_change or blocked or rr))
                            if inherited:counts["reused_original_release_fixed"]+=1
                        if inherited:raw,proof=inherited;counts["reused_exact_fixed"]+=1
                        else:
                            if sampler is None:sampler=frame.enter_context(Sampler(root,card.source,card.cls,lv,local_only=True))
                            inv=next((s["parameters"]["inventory"] for s in physics_change if s["id"]=="damage.equipment.stock"),None)
                            tabletop=(active.cls=="Warlord" and getattr(getattr(active,"sheet",None),"subject",None) and
                                      active.sheet.subject.book=="KibblesWarlordPlayerPack" and (lv>=5 or inv is not None))
                            if tabletop:
                                menu,actual,raw=weighted(root,who,shelf,active,lane,sampler=sampler,bans=blocked,inventory=inv,local_only=True)
                            else:
                                menu,actual,raw=calculate(root,who,shelf,active,lane,bans=blocked,sampler=sampler,local_only=True,
                                                          source_version=source_revision,scenario=digest(change))
                            proof={"menu":menu,"result":actual,"physics":compiler,"source":card.source,"verified_input":signature}
                            counts["measured_fixed"]+=1
                        sid=record(db,edition,p,lv,lane,card.label,weight,raw,proof)
                        db.execute("INSERT OR IGNORE INTO rebuild_fixed VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                                   (signature,alg,compiler,sid,proof.get("raw_key") or proof["menu"],
                                    proof.get("result") or proof.get("archive_result") or sid,who,shelf,lv,lane,card.label))
                        db.commit()
                if sampler:
                    counts["actual_new_dice_jobs"]+=sampler.issued;counts["reused_dice_jobs"]+=sampler.reused
                for lane,t in wanted.items():
                    proof=aggregate(db,edition,cells[lane],p,lv,lane)
                    from .source_revision import needed,certify
                    certify(db,edition,cells[lane],needed(who,lv),proof);counts["signed_cells"]+=1
                db.commit()
    result={"schema":SCHEMA,"edition":edition,"algorithm":alg,"counts":dict(counts),"seconds":round(time.perf_counter()-tick,3),
            "planned_cells":plan["count"],"partition":[part,parts],"change":change,"source_revision":source_revision,"source_inputs":sources}
    write(root/f"damage-rebuild-run-{edition[:16]}-{part}of{parts}.json",result);return result


def named(output_dir,shared_dir,identities=None,levels=None,*,refresh_cards=False):
    """The manuscript identity and variant remain distinct at every measured level."""
    from .named_cards import PERSONAL_ARCHIVE,build_cards
    from .named_engine import run_cases
    root=Path(output_dir).resolve();shared=Path(shared_dir).resolve()
    if root==shared or (root/"release.json").exists():raise ValueError("separate unpublished output required")
    root.mkdir(parents=True,exist_ok=True);source=shared
    with source_context(shared,root):
        if refresh_cards or not (source/PERSONAL_ARCHIVE).is_file():
            build_cards(root,only=identities or (),source_dir=shared,original_inputs=True);source=root
        with closing(connection(source/PERSONAL_ARCHIVE)) as db:
            keys={tuple(r) for r in db.execute("SELECT DISTINCT id,variant FROM build")}
        if identities:keys={k for k in keys if k[0] in identities}
        if not keys:raise ValueError("no manuscript variant in the signed career catalog")
        return run_cases(root,sorted(keys),levels,source_dir=source)


if __name__=="__main__":
    import sys
    from .rebuild_code import observe
    observe(os.environ.get("DND5R_DPR_IMPORT_TRACE"))
    request=json.load(sys.stdin)
    print(json.dumps((named if sys.argv[1:]==["named"] else run)(**request),ensure_ascii=True))
