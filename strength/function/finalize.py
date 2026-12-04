"""Close the functional edition only after its original scores and all changed physical coordinates agree."""
import argparse
from collections import Counter
from pathlib import Path
import json
import sqlite3
from .arcana import THEURGY
from .core import sha,ROOT,PUB,CORE,LINKED,tier
from .store import FunctionStore
from .revision import inspect
from strength.storage import write_json


def run(root):
    root=Path(root)
    record=json.loads((root/"function-current-verification.json").read_bytes())
    if not all(record.get(k) for k in ("functional_joint_complete","arcana_joint_complete","printed_choices_complete","gate_complete")):
        raise ValueError("current joint measurements and their independent qualifications must both be present")
    if len(record.get("printed_programs",{}))!=4:raise ValueError("the four printed source shelves need the actual scenario executable signatures")
    with FunctionStore(root) as store:
        # All names, levels and environments that entered the published preview
        # remain queryable; the release's public-scope filter is separate.
        original_count=store.meta.execute("SELECT count(*) FROM cap").fetchone()[0]
        coverage={actor:sorted(set(lv for lv, in store.current.execute("SELECT lv FROM accepted WHERE who=?",(actor,))))
                  for actor, in store.current.execute("SELECT DISTINCT who FROM accepted")}
        if len(coverage)!=24 or not record.get('steel_program'):raise ValueError(("unaccounted current identities",list(coverage)))
        from .heliana import TARGETS as HEL
        from .missiles import TARGETS as MM
        from .steel import KEY as SMITH
        for who,levels in coverage.items():
            if levels!=list(range(3 if who in (THEURGY,SMITH,*HEL,*MM) else 5,21)):raise ValueError((who,levels))
            if store._region(who,20)[1]:raise ValueError((who,"unexpected local weight needs a local joint measurement"))
            gates=store.current.execute("SELECT count(*) FROM gate_tier WHERE who=?",(who,)).fetchone()[0]
            if gates!=8:raise ValueError((who,"incomplete tier permissions",gates))
        changes={(v["identity"],v["level"],v["team"]) for v in record["changes"]}
        if any(who not in coverage or lv not in coverage[who] for who,lv,team in changes):raise ValueError("correction outside measured scope")
        source=inspect(store)
        if original_count!=4888:raise ValueError(("previous numerical caps",original_count))
        samples={}
        family_matches={}
        for k,r in store.names.items():
            if r["official"] and k!=r["class_name"]:
                hit=store._parent(k,1,0)
                family_matches[k]={"parent":hit.parent,"cohort":hit.cohort,"first_feature":hit.first_feature,"basis":hit.basis}
        if len(family_matches)!=138:raise ValueError(("official paired subclasses",len(family_matches)))
        for k in ("Fighter/Echo Knight/EGW","Fighter/Eldritch Knight/XPHB","Rogue/Assassin/XPHB"):
            for lv in (2,5):
                lines=store.current_score_terms(k,lv,estimand="subclass_only")
                if len(lines)!=109 or lv==2 and any(x["raw_seat_pp"]!=0 for x in lines):raise ValueError(("paid parent comparison",k,lv))
                samples[f"{k}/{lv}"]={g:sum(x["contribution_pp"] for x in lines if x["group"]==g) for g in ("days","field","control")}
        controls=root/"function-scenario-controls.json"
        record.update(complete=True,sha256=sha(root/"function-current.sqlite3"),changes_coverage=coverage,
                      supersedes="signed former non-DPR observations, only for the listed actual actors/levels",
                      original_environment_witnesses=original_count,current_numeric_caps=8*len(coverage),
                      unchanged_scope_reason={"316":"the attuned actor must be a qualifying Warlord, and the standard replacement/support seats have no Warlord class levels; T1 has no funded eligible rarity",
                                              "AU":"this named Channel Arcana plus the Arcana domain only; ordinary Wizard, other domains, ordinary replacement and fixed rear do not possess this grant",
                                              "Heliana_and_Valda":"the culinary specialisation is a permanent career; one capsule is activated once; ordinary Wizards do not own the missile specialisation",
                                              "EFA":"the Steel Defender, Arcane Jolt and Battle Smith Spells require the named subclass; zero ordinary reference characters qualify"},
                      published_rules_projection=source,official_subclass_comparisons=samples,official_same_pool=family_matches,
                      counterfactual_scenario_file={"name":controls.name,"sha256":sha(controls)} if controls.is_file() else None,
                      evidence_hashes={p.relative_to(ROOT).as_posix():sha(p) for p in (PUB/"warlord-banners.json",PUB/"warlord_banner_profiles.py",
                          Path(__file__).with_name("arcana.mjs"),Path(__file__).with_name("arcana_control.py"),Path(__file__).with_name("heliana_runtime.mjs"),
                          Path(__file__).with_name("heliana_control.py"),Path(__file__).with_name("missiles.mjs"),ROOT/"strength/damage/printed_choices.py",
                          Path(__file__).with_name('steel_runtime.mjs'),Path(__file__).with_name('steel_control.py'),ROOT/'5etools-src/data/bestiary/bestiary-efa.json',
                          PUB/'official-nova-policy-choices.csv')})
    write_json(root/"function-current-verification.json",record)
    print({"complete":True,"current_identities":len(coverage),"candidate_levels":sum(map(len,coverage.values())),"cap_start_rows":record["current_numeric_caps"]})


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("output",type=Path);run(p.parse_args().output)
