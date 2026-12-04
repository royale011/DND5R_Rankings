"""Real cold dice, archived alternatives and two independently priced interventions."""
from contextlib import closing
from pathlib import Path
import csv
import gzip
import json
import subprocess
import time

from . import rebuild
from .handoff import COLUMNS
from .rebuild_archive import archive_batch
from .store import LANES,ROOT,connection,digest

def inventory(work,shared):
    """Materialise a first actual paid menu for each admitted source shelf, plus higher-level branches."""
    import os
    from .cards import all_builds
    from .rebuild import roster,write
    from .rebuild_worker import source_context
    from .rebuild_code import observe
    out=Path(work).resolve();shared=Path(shared).resolve();out.mkdir(parents=True,exist_ok=True)
    observe(os.environ.get("DND5R_DPR_IMPORT_TRACE"))
    checked=[];wanted=[];caps={}
    for who,shelf,cls,cap,role in roster(shared):
        caps[who,shelf]=cap;wanted.append((who,shelf,min(3,cap)))
        if role=="reference" or role=="public" and (who==cls or who.startswith("base:")):
            wanted.append((who,shelf,min(17,cap)))
    endpoints=("Fighter/Eldritch Knight/XPHB","Paladin/Oath of Vengeance/XPHB","Paladin/Oath of the Noble Genies/FRHoF",
               "Artificer/Battle Smith/EFA","Wizard/Chronurgy Magic/EGW","Wizard/Necromancer/AU","Cleric/Discipline Domain/WoW",
               "Bard/College of Cuisine/HelianasGuidetoMonsterHunting","Wizard/School of Biomancy/HelianasGuidetoMonsterHunting",
               "Wizard/Theurgy/Arcana Domain/AU")
    wanted.extend((name,"same",min(17,caps[name,"same"])) for name in endpoints if (name,"same") in caps)
    tick=time.perf_counter()
    with source_context(shared,out):
        for who,shelf,level in sorted(set(wanted)):
            first=next(iter(all_builds(who,level,shelf)))
            if not first.label or set(first.ports)!=set(LANES):raise ValueError((who,shelf,level))
            checked.append([who,shelf,level,first.label,{k:len(v) for k,v in first.ports.items()}])
    outdoc={"funded_shelves":len(caps),"subject_shelf_levels":len(checked),"all_six_input_menus_constructed":True,
            "rolls_requested":0,"ordered_first_profile_and_candidate_counts_sha256":digest(checked),"seconds":time.perf_counter()-tick}
    write(out/"all-menu-source-audit.json",outdoc)
    return outdoc

def values(root,ed):
    with closing(connection(Path(root)/"damage.sqlite3")) as db:
        return {(r["identity"],r["shelf"],r["level"],r["lane"]):[r[x] for x in COLUMNS]
            for r in db.execute("""SELECT i.identity,i.shelf,c.level,c.lane,q.* FROM current_cell q JOIN cell c ON c.id=q.cell
                     JOIN identity i ON i.id=c.who WHERE q.edition=?""",(ed,))}


def check(output,shared,prior,ordinary_file=None):
    from .rebuild_delta import target_delta
    from .rebuild import run,verify,impact,prepare,write
    from .store import file_sha
    from math import fsum
    start=time.monotonic();out=Path(output);shared=Path(shared);prior=Path(prior)
    if out.is_dir() and any(out.iterdir()):raise ValueError("validation needs a genuinely fresh directory")
    out.mkdir(parents=True,exist_ok=True)
    kw=dict(identity=["Fighter","Fighter/Cavalier/XUA2025SubclassesUpdate","base:Blood Hunter/BH2022"],
            levels=[1,3],lanes=["close_burst","ranged_burst"],source_revision="v2.41.4")
    cold=run(out/"cold",shared,**kw);warm=run(out/"warm",shared,predecessor=prior,**kw)
    cv=values(out/"cold",cold["edition"]);wv=values(out/"warm",warm["edition"])
    archive_meta,arch=archive_batch(str(prior.resolve()),(prior/"damage-preserved-inputs.json").stat().st_mtime_ns)
    if cv!=wv or len(cv)!=12 or not cold["counts"].get("actual_new_dice_jobs") or warm["counts"].get("actual_new_dice_jobs",0):
        raise ValueError(("cold restoration/conserved parent mismatch",cold,warm))
    if warm["counts"].get("reused_original_release_fixed")!=len(arch):raise ValueError("unproved archival reuse")
    base_args=dict(identities=kw["identity"],levels=kw["levels"],lanes=kw["lanes"]);base=("Fighter","same",1,"close_burst")
    # Change a real XMM-derived target. All six save modifiers and all other levels are untouched.
    ac={"scenes":[{"op":"modify","id":"damage.target","parameters":{"identities":["Fighter"],"levels":[1],
                           "lanes":["close_burst"],"environment":"standard","target":{"ac":24}}}]}
    prepare(out/"changed",shared,**base_args)
    selected=impact(out/"changed",shared,ac)
    changed=run(out/"changed",shared,ac,source_revision="v2.41.4",predecessor=prior)
    altered=values(out/"changed",changed["edition"])
    if set(altered)!={base} or selected["count"]!=1 or not 0<altered[base][6]<cv[base][6]:raise ValueError(("target case",altered,cv[base]))
    mix={"scenes":[{"op":"mix","id":"damage.profile","parameters":{"identities":["Fighter"],"levels":[1],
          "lanes":["close_burst"],"shelves":["same"],"weights":{"ordinary|scc=unpaid":1.}}}]}
    prepare(out/"weight",shared,**base_args)
    weighted=run(out/"weight",shared,mix,predecessor=prior,source_revision="v2.41.4")
    outcome=values(out/"weight",weighted["edition"])
    if weighted["counts"].get("actual_new_dice_jobs",0) or outcome[base][6]!=arch[(*base,"ordinary|scc=unpaid")]["full_physical"]["base"]:
        raise ValueError("the same funded fixed card cannot be reweighted offline")
    # Full resource/provenance catalog is only required for scoped source interventions.
    edited_rule={"op":"add","id":"fixture/printed-paid-area/1","definition":{"name":"校验用单次魔法打击","kind":"classFeature",
         "eligibility":{"identities":["Fighter"],"classes":["Fighter"],"minimum_level":1,"maximum_level":1},"lanes":["close_burst"],
         "payment":{"description":"使用一整个主动作，替换同回合的攻击动作。","access":{}},
         "action":{"action_cost":1.,"range_ft":10,"turns":[[{"kind":"auto","dice":[],"flat":160}]]}}}
    plan={"resources":[edited_rule],"scenes":[]};prepare(out/"source-edit",shared,**base_args)
    rp=impact(out/"source-edit",shared,plan);rr=run(out/"source-edit",shared,plan,source_revision="QA-explicit-action-1",predecessor=prior)
    rv=values(out/"source-edit",rr["edition"])
    if rp["count"]!=1 or set(rv)!={base} or not rv[base][0]>cv[base][0] or not rr["counts"].get("actual_new_dice_jobs"):
        raise ValueError(("an explicitly paid actual new action was lost or leaked",rv))
    for name,result in (("cold",cold),("warm",warm)):
        if not verify(out/name,result["edition"])["complete"]:raise ValueError("incomplete numeric evidence")
    for name,res in (("changed",changed),("weight",weighted),("source-edit",rr)):
        if not verify(out/name,res["edition"],expected=[base])["complete"]:raise ValueError(("incomplete intervened output",name))
    regress=0
    if ordinary_file:
        with gzip.open(ordinary_file,"rt",encoding="utf-8-sig",newline="") as f:
            for r in csv.DictReader(f):
                key=(r["identity"],"same",int(r["level"]),r["lane"])
                if key in cv:
                    if cv[key]!=[float(r[n]) for n in COLUMNS]:raise ValueError(("released base-level raw values differ",key))
                    regress+=len(COLUMNS)
    book=ROOT/"5etools-src"
    before=json.loads(subprocess.check_output(["git","-C",str(book),"show","v2.41.3:data/bestiary/bestiary-xmm.json"]))
    td=target_delta(before,book/"data/bestiary/bestiary-xmm.json")
    if td["physical_cells"]:raise ValueError("expected identical v2.41.3 and v2.41.4 XMM target points")
    res={"complete":True,"source_archived":archive_meta,"source_generations":cold["source_inputs"],
         "cold":cold,"original_menu_reuse":warm,"all_real_raw_float_fields_equal":len(cv)*10,
         "independent_published_base_fields_equal":regress,"all_roles":["official","UA different base feature","published independent base"],
         "default_source_sha":digest(sorted(cv.items())),"harder_target":{"plan_count":selected["count"],"from":cv[base],"to":altered[base],"run":changed},
         "pure_weight":{"run":weighted,"values":outcome[base]},
         "source_action":{"synthetic":True,"role":"one registered paid action; not part of official rules","plan_count":rp["count"],"run":rr,"values":rv[base]},
         "edition_guard":{"all_different":len({cold["edition"],changed["edition"],weighted["edition"],rr["edition"]})==4},
         "XMM_v2_41_3_to_v2_41_4":td,"wall_seconds":round(time.monotonic()-start,3)}
    if not res["edition_guard"]["all_different"]:raise ValueError("intervention re-used the default edition id")
    write(out/"acceptance.json",res);return res

if __name__=="__main__":
    import argparse
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument("output",type=Path);ap.add_argument("shared",type=Path);ap.add_argument("prior",type=Path)
    ap.add_argument("--base-csv",type=Path);a=ap.parse_args();r=check(a.output,a.shared,a.prior,a.base_csv)
    print(json.dumps({k:r[k] for k in ("complete","all_real_raw_float_fields_equal","independent_published_base_fields_equal","wall_seconds")}))
