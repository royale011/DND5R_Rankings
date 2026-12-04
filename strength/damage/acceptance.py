"""Reweight, ban, change and acquisition controls against independently signed source outcomes."""
from pathlib import Path
from contextlib import closing
from math import fsum,isclose
import json
from .store import connection,identity_id
from .query import physical
from .score import Reader
from .replay import replay
from .planner import plan
from .banners import startup_controls,policy

SCC="r1/spell/SCC/Silvery%20Barbs"
EVER="r1/item/KibblesWarlordPlayerPack/Everlasting%20Banner"

def lane_number(folder,edition,who,level,lane):
    with closing(connection(Path(folder)/"damage.sqlite3")) as db:
        r=db.execute("""SELECT v.* FROM current_cell v JOIN cell c ON c.id=v.cell JOIN identity i ON c.who=i.id
            WHERE v.edition=? AND i.calculation_key=? AND c.level=? AND c.lane=?""",(edition,who,level,lane)).fetchone()
        if r is None:raise KeyError((edition,who,level,lane))
        return {k:r[k] for k in ("n","own","n_raw","own_raw","central","unit","scarce","rich","proof")}

def controls(output_dir):
    source=Path(output_dir);variants=source.parent/"damage-acceptance";variants.mkdir(exist_ok=True,parents=True)
    # The selected lane's real target and costs are retained on each fixed build.
    ordinary=physical(source,"Fighter",1,"close_burst",profile_weights={"ordinary|scc=unpaid":1.})
    full=physical(source,"Fighter",1,"close_burst")
    if not isclose(full["total_hp_pct"],37.625554146291336,abs_tol=1e-12) or not isclose(ordinary["total_hp_pct"],38.20033977309953,abs_tol=1e-12):
        raise ValueError("weights did not recover the actual fixed and mixed fighter controls")
    # Remove the specific reaction and restore the choice it had displaced.
    b={"resources":[{"op":"ban","id":SCC}]};off=variants/"bard4-no-scc";ticket=replay(source,b,identity="Bard",levels=[4],
             shelves=["same"],variant_dir=off,local_only=True)
    off_value=lane_number(off,ticket["edition"],"Bard",4,"ranged_burst")
    from official_damage_barbs_inputs import original
    ref=original()["Bard",4,"ranged_burst"]
    for observed,col in (("n","N可归因%"),("own","own可归因%"),("central","查档用未舍入%")):
        if not isclose(off_value[observed],float(ref[col]),abs_tol=2e-12,rel_tol=2e-15):raise ValueError((observed,off_value[observed],ref[col]))
    with Reader(source,edition=ticket["edition"],variant_dir=off) as read:
        terms=read.score_terms("Bard",4,"standard","mixed")
    if len(terms)!=20:raise ValueError("missing seat comparison")
    # A purely functional training purchase can be combined with repricing the
    # actual spell reaction at 20/60 feet. Perception does not change the
    # warlord's own physical damage or the pre-rolled enemy saving throw.
    w="base:Warlord/KT-CLL";range_only={"resources":[{"id":SCC,"op":"modify","parameters":{"range_ft":30}}]}
    trained={"op":"add","id":"project:paid-field-medicine","definition":{"type":"trained_skill","skill":"Medicine",
             "eligibility":{"classes":["Warlord"],"min_level":5},"payment":{"type":"replace_skill","skill":"Perception"}}}
    both={"resources":[*range_only["resources"],trained]}
    range_results=[]
    for label,change in (("range",range_only),("range-and-paid-skill",both)):
        dest=variants/("warlord12-"+label);t=replay(source,change,identity=w,levels=[12],shelves=["same"],
                  lanes=["ranged_aoe"],variant_dir=dest,local_only=True)
        range_results.append(lane_number(dest,t["edition"],w,12,"ranged_aoe"))
    if any(range_results[0][col]!=range_results[1][col] for col in ("n","own","n_raw","own_raw","central","unit","scarce","rich")):
        raise ValueError(("pure skill changes the actual damage menu",range_results))
    # A catalogue rarity is a stock assumption. The same item can work below T4
    # if a real matching very-rare genuine inventory actually replaces the crystal.
    early={"resources":[{"op":"add","id":EVER,"definition":{"handler":"warlord_banner","name":"Everlasting Banner",
                    "eligibility":{"classes":["Warlord"],"identities":[w],"minimum_level":2,"inventory":["crystal"]}}}]}
    dest=variants/"warlord2-earlier-very-rare";t=replay(source,early,identity=w,levels=[2],lanes=["close_sustained"],shelves=["same"],
                     variant_dir=dest,local_only=True)
    early_value=lane_number(dest,t["edition"],w,2,"close_sustained")
    if not any("everlasting" in c.flags for c in policy(w,2,1,inventory=("crystal",))) or any("everlasting" in x.flags for x in policy(w,2,1)):
        raise ValueError("an acquisition assumption incorrectly became a printed level prerequisite")
    result={"pure_reweight":{"registered":full["total_hp_pct"],"all_ordinary":ordinary["total_hp_pct"]},
            "ban_actual_source":{"new":off_value,"reference":{f:ref[f] for f in ("N可归因%","own可归因%","查档用未舍入%")},"seat_coordinates":len(terms)},
            "range_only_and_same_budget_skill":range_results,"early_real_rare_stock":early_value,"zero_start_d4":startup_controls()}
    out=source/"damage-acceptance.json";draft=out.with_suffix(".pending");draft.write_text(json.dumps(result,ensure_ascii=False,indent=2),"utf8");draft.replace(out)
    return result

def physical_interventions(output_dir):
    """Use the actual stored membership to reweight; physically replay a changed AC."""
    from .assignment import policy
    from .store import digest
    base=Path(output_dir);dest=base.parent/"damage-acceptance";dest.mkdir(exist_ok=True)
    cls="Fighter";lv=1;lane="close_burst";ed=policy()["edition"]
    original=physical(base,cls,lv,lane,edition=ed)
    where=dest/"regular-fighter-at-level-one"
    data={"scenes":[{"op":"mix","id":"damage.profile","parameters":{"identities":[cls],"levels":[lv],"lanes":[lane],
           "shelves":["same"],"weights":{"ordinary|scc=unpaid":1.}}}]}
    mixed=replay(base,data,variant_dir=where);selected=physical(base,cls,lv,lane,edition=mixed["edition"],variant_dir=where)
    expected=physical(base,cls,lv,lane,edition=ed,profile_weights={"ordinary|scc=unpaid":1.})
    if selected["total_hp_pct"]!=expected["total_hp_pct"]:raise ValueError(("saved complete profile did not reweight",selected,expected))
    harder=dest/"armored-level-one-target"
    change={"scenes":[{"op":"modify","id":"damage.target","parameters":{"identities":[cls],"levels":[lv],"lanes":[lane],
                  "environment":"standard","target":{"ac":24}}}]}
    split=replay(base,change,variant_dir=harder,local_only=True);tough=physical(base,cls,lv,lane,edition=split["edition"],variant_dir=harder)
    if not 0<tough["total_hp_pct"]<original["total_hp_pct"]:raise ValueError(("high AC did not reduce the measured physical hits",tough,original))
    verify_old=physical(base,cls,lv,lane,edition=ed)
    if digest(verify_old)!=digest(original):raise ValueError("a trial modified its published parent")
    report={"subject":cls,"level":lv,"lane":lane,"original":original["total_hp_pct"],"paid_career_only":selected["total_hp_pct"],
            "career_edition":mixed["edition"],"independent_rolls_for_pure_profile_change":0,"target_AC_24":tough["total_hp_pct"],
            "numeric_scenario":split,"parent_unchanged_sha256":digest(original)}
    path=base/"damage-intervention-controls.json";pending=path.with_suffix(".new");pending.write_text(json.dumps(report,indent=2),"utf8");pending.replace(path)
    return report
