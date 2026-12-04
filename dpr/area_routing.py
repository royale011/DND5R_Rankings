"""Keep map/selection gates on their actual actor; value free area damage at the same remaining HP."""
from math import isfinite
from dpr.area_conditions import CONDITIONS
from dpr.resource_matrix.model import spell_data

def alternative_group(key,route):
    """Keep the ordinary action alongside the new field rotations at a pruning boundary."""
    ring=spike=False
    for turn in route.turns:
        for event in turn:
            ring=ring or "ringTrigger" in event or event.get("tableKey")=="闪电之环两场"
            spike=spike or "swarmGrowth" in event or "swarmGrowthRound" in event
    return (*key,("field",ring,spike)) if ring or spike else key

def merge_tags(*tags):
    return "+".join(sorted({bit for tag in tags if tag for bit in tag.split("+") if bit}))

def unpack_window(route):
    bits=set(route.deploy.split("+")) if route.deploy else set()
    gates=bits & CONDITIONS
    if not gates:return route
    return route.variant(deploy=merge_tags(*sorted(bits-gates)),
                         conditions=merge_tags(route.conditions,*sorted(gates)))

def qualify_eighth(cls,level,spec,route):
    """A permanent arcanum or Arcana Mastery choice belongs to the original spell, not the slot used to upcast it."""
    warlock=cls=="Warlock" and level>=15
    arcane=cls=="Cleric" and level>=17 and spec and spec.name=="Arcana Domain"
    if not warlock and not arcane:return route
    from dpr.simulacrum_funding import route_spells
    from dpr.resource_matrix.subclasses.crossbook import granted
    spells=spell_data()
    choice=set()
    for use in route_spells(route,replica=False):
        if use.via!="class":continue
        obj,owners=spells[use.name]
        if obj["level"]!=8:continue
        if arcane and ("Cleric" in owners or granted(spec,level,use.name)):continue
        if use.name=="Lightning Ring":
            choice.add("ring_arcanum" if warlock else "ring_mastery")
        else:
            choice.add("ring_other_arcanum" if warlock else "ring_other_mastery")
    if not choice:return route
    required=merge_tags(route.conditions,*sorted(choice))
    if "ring_arcanum" in required.split("+") and "ring_other_arcanum" in required.split("+"):return None
    if "ring_mastery" in required.split("+") and "ring_other_mastery" in required.split("+"):return None
    return route.variant(conditions=required)

def ring_candidates(cls,level,lane,spec,option,base):
    """Attach a source-qualified field before applying class abilities and preparing deployments."""
    if level<15 or cls not in ("Bard","Cleric","Druid","Sorcerer","Warlock","Wizard"):return base
    if cls=="Cleric" and not (spec and spec.name=="Arcana Domain" and level>=17):return base
    from dpr.lightning_ring import replace_lightning_ring
    return [unpack_window(r) for r in replace_lightning_ring(cls,level,lane,spec,base,option=option)]

def spike_candidates(cls,level,lane,spec,base):
    if not (cls=="Ranger" and level>=5 and spec and spec.name=="Swarmkeeper" and not lane.endswith("aoe")):return []
    from dpr.spike_growth import routes,geometry_tag
    out=[]
    for pre in (False,True):
        for r in routes(cls,level,lane,spec,base,geometry="full",precast=pre):
            out.append(unpack_window(r).variant(conditions=merge_tags(getattr(r,"conditions",""),geometry_tag(r))))
    return out

def finish_window(route):
    """The solver uses the complete eligibility set after all ability, copying, and actor choices are resolved."""
    r=unpack_window(route)
    if not r.conditions:return r
    return r.variant(deploy=merge_tags(r.deploy,r.conditions))

def optional_action_credit(total,unit,free,free_unit,owner_cost,unit_cost=None):
    """Keep all free HP. Apply the same-target opportunity gate to the paid marginal HP only."""
    from dpr.resource_matrix.opportunity import deployment
    if unit_cost is None:
        free=min(total,max(0.,free))
        free_unit=min(unit,free,max(0.,free_unit))
        paid=max(0.,total-free);gate=deployment(paid,owner_cost)
        return free+paid*gate,free_unit+(unit-free_unit)*gate
    owner=max(0.,total-unit)
    owner_floor=min(owner,max(0.,free-free_unit));unit_floor=min(unit,max(0.,free_unit))
    paid_owner=owner-owner_floor;paid_unit=unit-unit_floor
    unit_credit=unit_floor+paid_unit*deployment(paid_unit,unit_cost)
    return owner_floor+paid_owner*deployment(paid_owner,owner_cost)+unit_credit,unit_credit

def with_free_area(jobs,samples,seed,simulate):
    """Price the identical move without its paid action. Rolls and overkill still use the published simulator."""
    marked=[i for i,j in enumerate(jobs) if j.get("freeAreaReport")]
    if not marked:return simulate(jobs,samples,seed)
    from dpr.resource_matrix.attribution import actor_job, actor_mode
    queue=list(jobs);pair={}
    for i in marked:
        original=jobs[i];full={k:v for k,v in original.items() if k!="freeAreaReport"}
        queue[i]=full
        if all(e.get("ringFree") or e.get("markOnly") for t in original["turns"] for e in t):
            pair[i]=i
        else:
            remain=[[e for e in t if e.get("ringFree") or e.get("markOnly")] for t in original["turns"]]
            free={k:v for k,v in full.items() if k not in ("actorReport","privateAttackState","coldInitiativeRules")}
            free["turns"]=remain
            actor_job(free)
            free.pop("freeAreaReport",None)
            pair[i]=len(queue);queue.append(free)
    results=simulate(queue,samples,seed)
    def actor_totals(data,turns):
        if len(data)>=6:return data[4:6]
        return data[:2] if actor_mode(turns)=="unit" else (0.,0.)
    out=list(results[:len(jobs)])
    for i,j in pair.items():
        full,without=results[i],results[j]
        out[i]=[*full[:4],*actor_totals(full,queue[i]["turns"]),without[1],actor_totals(without,queue[j]["turns"])[1]]
    return out
