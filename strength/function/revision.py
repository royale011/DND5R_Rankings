"""Evidence for projecting the new source data into the frozen functional task bank."""
from pathlib import Path
import gzip
import json
import sys
from .core import ROOT, PUB, NOTES, packed, sha
from strength.storage import write_json


def inspect(store):
    source=ROOT/"tmp/resource-refresh-20261202"
    names=("engine-projection-old.json.gz","engine-projection-new.json.gz","field-diff.csv.gz")
    old,new=[json.loads(gzip.decompress((source/f).read_bytes())) for f in names[:2]]
    eq={k:old[k]==new[k] for k in ("official_subclasses","slots","targets","native_spell_events","native_candidates",
                                    "shape_data","scopes","source_membership","owners","spell_permissions","savesingle","scribe_pages")}
    if not all(eq.values()):raise ValueError(("a functional projection has changed",eq))
    diff={n for n in old["rays"].keys()|new["rays"].keys() if old["rays"].get(n)!=new["rays"].get(n)}
    if diff!={"Mind Sliver"}:raise ValueError(("changed functional attack rows",diff))
    fire=set(new["spellfire_sources"])-set(old["spellfire_sources"])
    if fire!={"Holy Star of Mystra"}:raise ValueError(("additional Spellfire sources",fire))
    if str(PUB) not in sys.path:sys.path.insert(0,str(PUB))
    from spell_actions import for_spell
    restored=for_spell("Mind Sliver","XPHB")
    if restored!=old["rays"]["Mind Sliver"]:raise ValueError(("fixed compilation did not restore the complete old spell action",restored))
    if "Holy Star of Mystra" in old["rays"] or "Holy Star of Mystra" in new["rays"]:raise ValueError("the directly executed functional action menu must be rechecked for the Star")
    worlds={}
    for row in store.meta.execute("SELECT cohort,data,sha256 FROM world"):
        world=json.loads(gzip.decompress(row["data"]))
        entry=world.get("spells",{}).get("Mind Sliver")
        options=world.get("defaultRays",{})
        extra=world.get("printedRays",{})
        monsters=world.get("monsters",{})
        locations=[]
        def find(obj,where):
            if isinstance(obj,dict):
                if "Mind Sliver" in obj:
                    val=obj["Mind Sliver"]
                    locations.append({"at":where,"type":type(val).__name__,"value":val if len(packed(val))<2000 else None})
                for k,x in obj.items():
                    if k in ("spells","rays","defaultRays","printedRays","spellData","attacks","spell","cantrips","actions"):find(x,where+"/"+k)
        find(world,"world")
        if "Onyxia" in monsters:raise ValueError(("new encounter target really enters this functional world",row["cohort"]))
        worlds[row["cohort"]]={"input":row["sha256"],"locations":locations,"spell_present":bool(entry),
                               "ordinary_ray":options.get("Mind Sliver"),"new_creature_in_scenario_world":False}
    # These compiler paths establish presence, while the source-targeted
    # runtime coverage describes exactly what was (and was not) admitted.
    return {"source_files":{q:sha(source/q) for q in names},"previous_projection_preserved":eq,"changed_function_rays":sorted(diff),
            "spellfire_radial_options":sorted(fire),"worlds":worlds,
            "mechanical_delta":{"confirmation":"All functional compiler coordinates compared by the immutable input probe match after restoring the one spell. The source text for that spell stayed identical.",
                                "ray_after_compiler_fix":restored,"full_functional_rays":len(old["rays"]),"on_board_eligible_new_star_attacks":0,
                                "long_duration_riders":"The initial damage and the next-saving-throw condition are different resource coordinates. Unchanged weighting of the schedule is not evidence for a new DPR role."},
            "Create Magen":{"specific_old_immunity":"Inured to Undeath","new_AU_necromancer_waives_cost":False,
            "functional_domain":"Neither standard five days, setting days, 17 roles nor 11 fixed functional probes issue a ready Magen cohort. This payment changes no starting body/HP in their recorded roster.",
            "evidence":{p.relative_to(ROOT).as_posix():sha(p) for p in
                 (PUB/"official_func_sources.py",NOTES/"tier-adventure-days/cards.json",PUB/"setting_days.mjs")}}}
