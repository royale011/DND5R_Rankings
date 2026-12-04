"""Paired trials for the AU effect corrections, retaining both feasible resource menus."""
from contextlib import closing
from dataclasses import replace
from math import fsum
from pathlib import Path
import json
from .store import connection,digest,packed,unpack
from .arcana_sources import THEURGY,NECRO
from .cards import all_builds
from .execute import calculate

def actual_success():
    faces=[(x,y) for x in range(1,21) for y in range(1,7)]
    original=sum(int(x+2<13) for x,y in faces)/len(faces)
    after=sum(int(x+2<13 or x+2-y<13) for x,y in faces)/len(faces)
    converted=sum(int(x+2>=13 and x+2-y<13) for x,y in faces)/sum(x+2>=13 for x,y in faces)
    if (original,after,converted)!=(.5,.675,.35):raise AssertionError((original,after,converted))
    return original,after,converted

def arcana(output,lv):
    from .sampler import Sampler
    from .store import LANES
    from dpr.resource_matrix.scoring import grade
    out=Path(output);d=connection(out/"damage-source-pairs.sqlite3",write=True)
    d.execute("""CREATE TABLE IF NOT EXISTS pair(identity TEXT,level INTEGER,lane TEXT,ordinary_old REAL,additional_old REAL,central_old REAL,
           ordinary_new REAL,additional_new REAL,central_new REAL,changed_menus INTEGER,basis TEXT,terms BLOB,PRIMARY KEY(identity,level,lane)) WITHOUT ROWID""")
    if lv not in range(3,21):raise ValueError(lv)
    with Sampler(out,"published-branch","Wizard",lv) as sampler:
        summary={l:[] for l in LANES}
        for c in all_builds(THEURGY,lv):
            before={lane:[r for r in options if not r.name.endswith("／Tenacious Spell（一道初次豁免）")] for lane,options in c.ports.items()}
            for lane in LANES:
                changed=len(before[lane])!=len(c.ports[lane]) or (lane.endswith("aoe") and len(before[lane.replace("aoe","burst")])!=len(c.ports[lane.replace("aoe","burst")]))
                a,old_h,old=calculate(out,THEURGY,"same",replace(c,ports=before),lane,sampler=sampler,scenario="Arcana/source-narrow-control")
                if changed:
                    b,new_h,new=calculate(out,THEURGY,"same",c,lane,sampler=sampler,scenario="Arcana/source-actual")
                else:b,new_h,new=a,old_h,old
                values=[c.label,c.weight,changed,old_h,new_h,
                    *[q[x]["attributed"] for q in (old,new) for x in ("N","own")],old["base"],new["base"]]
                summary[lane].append(values)
    report={}
    with d:
        for lane,rows in summary.items():
            if abs(fsum(r[1] for r in rows)-1)>1e-10:raise ValueError("incomplete paired build distribution")
            n,o,nn,oo,base,new=[fsum(r[1]*r[i] for r in rows) for i in range(5,11)]
            d.execute("INSERT OR REPLACE INTO pair VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",(THEURGY,lv,lane,n,o,base,nn,oo,new,sum(r[2] for r in rows),
                      "same finite channel pool, no action, first original save, one visible target",packed(rows)))
            report[lane]=[n,nn,o,oo,base,new]
    d.close();return {"level":lv,"source":THEURGY,"d20_control":actual_success(),"six":report}

def magen(output):
    from dpr.resource_matrix.subclasses.catalog import catalog
    from dpr.resource_matrix.subclasses import magen as item
    from .arcana_sources import magen_cost
    from .store import legacy_imports
    legacy_imports();spec=next(s for s in catalog() if s.key==NECRO)
    vars=("base","scarce","rich","extreme","own_only")
    rows=[]
    for lv in range(1,21):
        for v in vars:
            prior=item.preparation("Wizard",lv,spec,v)
            with magen_cost(NECRO,lv):actual=item.preparation("Wizard",lv,spec,v)
            plain=item.preparation("Wizard",lv,None,v)
            if actual!=plain:raise ValueError(("modern necromancer should pay the normal HP maximum",lv,v,actual,plain))
            if lv<13 and prior!=actual:raise ValueError(("early level changed",lv,v))
            rows.append((lv,v,prior,actual))
    path=Path(output)/"damage-au-magen-source.json"
    real={"identity":NECRO,"source":"AU Necromancer; no Inured to Undeath","hp_max_cost":3,
          "controls":rows,"unchanged_before":13,"notes":"Native/wish/boon follow their separate funds. The native Wizard route is active from level 13."}
    path.write_text(json.dumps(real,indent=2,ensure_ascii=False),"utf8")
    return {"rows":len(rows),"base13":next(r for r in rows if r[:2]==(13,"base"))}

def bonus_cases(output):
    from .bonus_price import KIND
    from .actions import create_catalog
    from .sampler import Sampler
    scenarios=(("Druid/Mage of Prismari (UA)/UA2021MagesOfStrixhaven",3,"close_aoe"),
               ("Fighter/Renegade/LoRDToB",18,"ranged_aoe"))
    results=[]
    for who,lv,lane in scenarios:
        card=next(all_builds(who,lv));orig=card.ports[lane]
        flags=[r.name for r in orig if r.loadout==KIND]
        if not flags:raise ValueError(("expected a printed source-paid bonus area",who))
        corrected={**card.ports,lane:[r.variant(loadout="职业特性") if r.loadout==KIND else r for r in orig]}
        with Sampler(output,card.source,card.cls,lv) as roll:
            m,_,a=calculate(output,who,"same",card,lane,sampler=roll,scenario="paper bonus in ordinary opportunity")
            _,_,b=calculate(output,who,"same",replace(card,ports=corrected),lane,sampler=roll,scenario="comparison full action price")
        with closing(create_catalog(output)) as g:
            x=g.execute("SELECT payload FROM conditional_receipt WHERE menu=? AND kind='same-target bonus attack opportunity'",(m,)).fetchone()
            if x is None:raise ValueError(("no same-target alternative in public trace",who))
            prices=unpack(x[0])
        if not all(row[3]>=0 for row in prices):raise ValueError(("negative opportunity cost",who))
        results.append({"identity":who,"level":lv,"lane":lane,"source_actions":flags,"measured_prices":prices,
                        "base_actual":a["base"],"base_priced_as_main":b["base"],"N":a["N"]["attributed"],"own":a["own"]["attributed"]})
    f=Path(output)/"damage-bonus-action-checks.json";q=f.with_suffix(".new");q.write_text(json.dumps(results,ensure_ascii=False,indent=2),"utf8");q.replace(f)
    return results

def printed_attacks(output):
    from .printed_attacks import FORGE,ENTROPY,HEROIC,forge_equipment
    from .printed_choices import CUISINE,BIOMANCY,CAPSULE,BANKED,design
    from .state_kernel import controls
    from .sampler import Sampler
    from dpr.resource_matrix import resources
    out=Path(output);special=controls("expanded");forms=[]
    for who,lv in ((CUISINE,5),(CUISINE,6),(BIOMANCY,13),(BIOMANCY,14)):
        counts={};n=0
        for card in all_builds(who,lv):
            label=card.choices.get("exclusive_source_choice","ordinary");counts.setdefault(label,[]).append(card.weight);n+=1
            if label=="Patissier" and (len(card.choices["source_choice_spells"])!=2 or
                    not set(card.choices["source_choice_spells"])<=card.sheet.known):raise ValueError("two actually acquired chef spells")
            if label in ("Brutish","Swift"):
                p=fsum(v for s,v in card.scopes["base"].items() if CAPSULE in s)
                q=fsum(v for s,v in card.scopes["base"].items() if BANKED in s)
                if abs(p-.25)>1e-12 or abs(q-.25)>1e-12:raise ValueError(("actual capsule stock before two fights",p,q))
        weights={k:fsum(v) for k,v in counts.items()};forms.append((who,lv,n,weights))
        if abs(fsum(weights.values())-1)>1e-12:raise ValueError(("incomplete build masses",weights))
    pairs=[]
    for who,lv,lane,tags in ((FORGE,5,"ranged_sustained",("Ghaal'Shaarat",)),
                            (HEROIC,6,"close_burst",("额外攻击·一换","武器攻击／")),
                            (ENTROPY,3,"close_sustained",("Ruin Incarnate",))):
        card=next(all_builds(who,lv));reduced={k:[r for r in rows if not r.name.startswith(tags)] for k,rows in card.ports.items()}
        if len(reduced[lane])==len(card.ports[lane]):raise ValueError(("printed attack missing",who,lane))
        with Sampler(out,card.source,card.cls,lv) as sampler:
            a,b,raw=calculate(out,who,"same",card,lane,sampler=sampler,scenario="actual source-printed attack")
            c,d,off=calculate(out,who,"same",replace(card,ports=reduced),lane,sampler=sampler,scenario="without that printed Attack choice")
        pairs.append({"who":who,"level":lv,"profile":card.label,"lane":lane,"with":[raw["N"]["attributed"],raw["own"]["attributed"],raw["base"]],
                   "without":[off["N"]["attributed"],off["own"]["attributed"],off["base"]],"menus":[a,c],"outcomes":[b,d],
                   "supplemental_dice":raw.get("source_state_kernel")})
    high=next(all_builds(FORGE,15));r=next(r for r in high.ports["close_sustained"] if r.name=="Ghaal'Shaarat／单手近战")
    with forge_equipment("Artificer",high.ports["close_sustained"]):
        gear=resources.physical_weapon_items("Artificer",15,"close_sustained",r)
    dragon=next(x for x in gear if "升华龙怒" in x.name)
    baseline=r.turns[0][0];held=dragon.turns[0][0]
    if (baseline["bonus"],baseline["flat"])!=(held["bonus"],held["flat"]):raise ValueError("two same-kind magical enhancement bonuses stacked")
    result={"card_shares":forms,"numeric_pairs":pairs,"source_specific_kernel":special,
            "held_magic_blade":{"level":15,"innate":baseline["bonus"],"with_ascendant":held["bonus"],"attack_count":held.get("count",1)}}
    from .handoff import atomic
    atomic(out/"damage-printed-attack-checks.json",json.dumps(result,ensure_ascii=False,indent=2).encode())
    atomic(out/"damage-printed-choice-priors.json",json.dumps(design(),ensure_ascii=False,indent=2).encode())
    return result

def weapon_geometry(output):
    from .sampler import Sampler
    from dpr.resource_matrix.subclasses.deployment import relevant_scopes
    from .geometry import shape
    from .handoff import atomic
    root=Path(output);trial=root/"damage-work/geometry-controls";trial.mkdir(parents=True,exist_ok=True)
    outcomes={};lane="close_aoe";lv=5
    members=("Fighter","Fighter/Cavalier/XGE","Fighter/Arcane Archer/AU")
    characters={who:next(all_builds(who,lv,only="ordinary|scc=unpaid")) for who in members}
    with Sampler(root,"official","Fighter",lv) as roller:
        for label,order in (("forward",members),("reverse",tuple(reversed(members)))):
            d=trial/label;d.mkdir(exist_ok=True)
            for who in order:
                c=characters[who];h,m,v=calculate(d,who,"same",c,lane,sampler=roller,scenario="matched raw attacks and per-source weapon choices")
                actual=[v["N"]["attributed"],v["own"]["attributed"],v["base"],v["unit"],v["scarce"],v["rich"]]
                if who in outcomes and outcomes[who]["values"]!=actual:raise ValueError(("first source's weapon budget leaked to another",who,outcomes[who],actual))
                from .geometry import measured
                outcomes[who]={"values":actual,"scope_receipt":digest(measured(v)),"last_menu":h}
    for a,b in zip(members,members[1:]):
        if outcomes[a]["scope_receipt"]==outcomes[b]["scope_receipt"]:raise ValueError(("different documented Cleave shares were merged",a,b))
    report={"level":lv,"lane":lane,"two_opposite_evaluation_orders":True,"same_declared_native_arrays":all(
      repr(characters[members[0]].ports[lane])==repr(characters[x].ports[lane]) for x in members[1:]),"subjects":outcomes}
    atomic(root/"damage-geometry-controls.json",json.dumps(report,ensure_ascii=False,indent=2).encode())
    return report
