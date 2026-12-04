"""Execute eligible counterfactuals on full, indivisible action sequences and actual paid preparations."""
from dataclasses import replace
from .actions import dependencies

def resources(output,change):
    specs=change.get("resources",())
    if not specs:return []
    from strength.resources import Catalog
    with Catalog(output) as cat:
        result=[]
        for spec in specs:
            row=cat.get(spec["id"])
            if row is None and spec["op"]!="add":raise KeyError(spec["id"])
            result.append((spec,row or spec.get("definition",{})))
    return result


def conditional_match(route,name):
    name=name.casefold()
    return name==route.name.casefold() or any(n.casefold()==name for n,_ in dependencies(route))


def change_event(event,name,params):
    copy=dict(event)
    if copy.get("castSpell")!=name and copy.get("castFeature")!=name and str(copy.get("weaponType","")).casefold()!=name.casefold():
        if "link" in copy:copy["link"]=change_event(copy["link"],name,params)
        return copy
    changes=set(params)-{"eligibility","lanes","actor","damage_dice","damage_flat","attack_bonus","dc","range_ft"}
    if changes:raise ValueError(("requires a joint rules implementation",name,sorted(changes)))
    if "damage_dice" in params:
        pools=params["damage_dice"]
        if any(len(x) not in (2,3) or x[0]<0 or x[1]<1 for x in pools):raise ValueError(("damage dice",name))
        copy["dice"]=[list(x) for x in pools]
    if "damage_flat" in params:copy["flat"]=params["damage_flat"]
    if "attack_bonus" in params and copy.get("kind")=="attack":copy["bonus"]=params["attack_bonus"]
    if "dc" in params and copy.get("kind")=="save":copy["dc"]=params["dc"]
    return copy


def changed_card(card,rules,lane):
    from .resource_links import actual_version,forgo_book_feat
    permitted=[]
    for request,rule in rules:
        if not actual_version(card,rule):continue
        permitted.append((request,rule))
        if request["op"]=="ban":card=forgo_book_feat(card,rule)
    bans=[];new={k:list(rows) for k,rows in card.ports.items()};current=card
    for request,rule in permitted:
        name=rule.get("name") or request["id"];operation=request["op"];params=request.get("parameters",{})
        if params.get("lanes") and lane not in params["lanes"]:continue
        if operation=="modify" and name=="Silvery Barbs" and set(params)<={"range_ft","lanes","actor","eligibility"} and "range_ft" in params:
            current=replace(current,choices={**current.choices,"scc_range_ft":params["range_ft"]})
            continue
        if operation=="ban":
            bans.append(name)
            if name=="Silvery Barbs" and current.selected:
                current=replace(current,selected=False,fee="",choices={**current.choices,
                    "counterfactual_preparation":{"removed":name,"restored":current.fee}})
        elif operation=="modify":
            if not set(params)&{"damage_dice","damage_flat","attack_bonus","dc","range_ft"}:
                raise ValueError(("rules extension must define affected actor, event and payment",request["id"]))
            for mode,routes in new.items():
                new[mode]=[r.variant(turns=[[change_event(e,name,params) for e in tr] for tr in r.turns],
                                     reach=params.get("range_ft",r.reach)) if conditional_match(r,name) else r for r in routes]
        elif operation=="add":
            spec=request["definition"]
            if spec.get("handler")=="warlord_banner":continue
            payment=spec.get("payment",{});typ=spec.get("type","");gate=spec.get("eligibility",{})
            allowed=gate.get("classes",spec.get("eligible_classes",()))
            minimum=gate.get("min_level",gate.get("minimum_level",spec.get("min_level",1)))
            if (allowed and card.cls not in allowed) or card.lv<minimum:continue
            if typ in ("trained_skill","save_bonus","granted_spell"):
                lost=payment.get("skill") if payment.get("type")=="replace_skill" else ""
                if (typ=="trained_skill" and spec.get("skill") in ("Investigation","Stealth") or lost in ("Investigation","Stealth")) and card.cls in ("Warlord","Rogue"):
                    if any("Tactical Insight" in r.name or "隐藏" in r.name or "Stealth" in r.name for r in new[lane]):
                        raise ValueError("a changed skill enters an actual opposed/hiding damage route; paired check required")
                if payment.get("type")=="replace_item":
                    item=payment.get("item","");names={"cloak":"Cloak of Protection","ring":"Ring of Protection"}
                    if item in names:bans.append(names[item])
                    else:raise ValueError(("confirm the paid item's damage, charge, hands, attunement and readiness",item))
                if payment.get("type") in ("replace_prepared","replace_spell"):
                    lost=payment.get("spell",payment.get("name"));bans.append(lost)
                if typ=="granted_spell":
                    spell=spec.get("spell")
                    from dpr.resource_matrix.model import spell_data
                    if spell not in spell_data():raise ValueError(("unknown granted spell",spell))
                    from dpr.resource_matrix import spells
                    from extension_damage_spells import bind
                    if card.sheet:
                        from extension_damage_spells import official_spells
                        factory=lambda k:official_spells(card.sheet,k,extra=(spell,))
                    else:
                        factory=lambda k:spells.spell_routes(card.cls,card.lv,k,extra_spells=(spell,))
                    for k in new:
                        for r in factory(k):
                            from official_damage_barbs_actions import present
                            if present(r,spell):new[k].append(r)
                current=replace(current,choices={**current.choices,"functional_payment":payment,"functional_effect":typ})
                continue
            # The additional resource needs a funded and fully stated legal route.
            # Unrecognized features go back to the rules implementer instead of publishing a fictitious zero.
            required={"name","lanes","eligibility","action","payment"}
            if not required<=spec.keys():raise ValueError(("new action definition missing",sorted(required-spec.keys())))
            from dpr.resource_matrix.model import Access,Route
            gate=spec["eligibility"];payment=spec["payment"];action=spec["action"]
            if card.lv<gate.get("minimum_level",1) or card.lv>gate.get("maximum_level",20):continue
            if gate.get("classes") and card.cls not in gate["classes"]:continue
            if payment.get("replace_prepared") and payment["replace_prepared"] not in set(card.choices.get("selected",())):
                continue
            if payment.get("replace_prepared"):bans.append(payment["replace_prepared"])
            if set(action)-{"turns","range_ft","concentration","loadout","deploy","conditions","action_cost"}:
                raise ValueError(("unknown action controls",action))
            for mode in spec["lanes"]:
                turns=action["turns"]
                if len(turns)!=(3 if mode.endswith("sustained") else 1):raise ValueError(("unpriced missing or extra turns",mode))
                if not all(isinstance(tr,list) and all(isinstance(e,dict) and e.get("kind") in ("attack","save","auto") for e in tr) for tr in turns):
                    raise ValueError("new joint action is not executable")
                new[mode].append(Route(name=spec["name"],turns=[[dict(e,castFeature=name) for e in tr] for tr in turns],
                       access=Access(**payment.get("access",{})),reach=action["range_ft"],ledger=payment.get("description",""),
                       loadout=action.get("loadout","职业特性"),conc=action.get("concentration",False),deploy=action.get("deploy",""),
                       conditions=action.get("conditions",""),occupied=action.get("action_cost",1.)))
    return replace(current,ports=new),bans
