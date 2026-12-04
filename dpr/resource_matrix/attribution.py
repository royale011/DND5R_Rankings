"""Physical damage ownership, independent of who paid for the deployment."""

ACTOR_COLUMNS=["本体加权有效HP","部署加权有效HP","本体加权有效%","部署加权有效%",
               "无额外部署机会%","额外部署机会净增pp"]


def credited_actors(result):
    hp=result["target"]["hp"]*result["target"]["count"]
    total=result["base"];unit=result["unit"];owner=total-unit
    if not -1e-9<=unit<=total+1e-9:raise ValueError(("damage ownership",total,unit))
    return (owner*hp/100,unit*hp/100,owner,unit,result["noLongPrep"],total-result["noLongPrep"])


def deployed_event(event):
    if event.get("selfForm") or event.get("ownerForm"):
        return False
    return bool(event.get("deployedActor") or event.get("simulacrumActor") or
                event.get("pet") or event.get("classCompanion"))


def actor_mode(turns):
    actors={deployed_event(e) for turn in turns for e in turn if not e.get("markOnly")}
    for turn in turns:
        for event in turn:
            riders=event.get("onceBonus",[])
            if isinstance(riders,dict):riders=[riders]
            if any(r.get("deployedActor") for r in riders):actors.add(True)
    if len(actors)==2:
        return "mixed"
    return "unit" if True in actors else "self"


def actor_job(job):
    if job.get("target",{}).get("count",1)>1 and any(e.get("ringFree") for tr in job["turns"] for e in tr):
        job["freeAreaReport"]=True
    # Pure owner/pure unit plans can reuse their four existing numeric outcomes.
    if actor_mode(job["turns"])=="mixed":
        job["actorReport"]=True
    elif any(e.get("pet") for t in job["turns"] for e in t) and any(
            e.get("stun") or e.get("studied") or e.get("mastery")=="vex" for t in job["turns"] for e in t):
        job["privateAttackState"]=1
    if any(e.get("npcCold") and e.get("kind") in ("auto","save") for t in job["turns"] for e in t):
        job["coldInitiativeRules"]=1
    return job


def measured(route, outcome):
    from .scoring import Value
    raw,hp,kill,se=outcome[:4]
    if len(outcome)>4:
        unit_raw,unit_hp=outcome[4:6]
    elif actor_mode(route.turns)=="unit":
        unit_raw,unit_hp=raw,hp
    else:
        unit_raw=unit_hp=0.
    free,free_unit=(outcome[6:8] if len(outcome)==8 and any(e.get("ringFree") for tr in route.turns for e in tr) else (None,0.))
    return Value(route,raw,hp,kill,se,unit_raw=unit_raw,unit_hp=unit_hp,free_hp=free,free_unit_hp=free_unit)
