"""Typed turn transitions for new/repriced actions and source-labelled isolated target tests."""
from __future__ import annotations
from copy import deepcopy
from math import dist
import random


class IllegalAction(ValueError):
    pass


def enact(initial, events, *, seed=1, rules=None):
    state=deepcopy(initial)
    actors=state["actors"];rng=random.Random(seed);trace=[];rules=rules or {}
    disabled=set(rules.get("excluded",()))
    def die(faces,sequence):
        v=sequence.pop(0) if sequence else rng.randint(1,faces)
        if type(v) is not int or not 1<=v<=faces:raise ValueError(("die outside faces",v,faces))
        return v
    def has(a,f):
        return (a.get("class")=="Warlord" and f not in disabled and f in a.get("held_banners",()) and not a.get("dead")
                and "unconscious" not in a.get("conditions",()) and a.get("hp",1)>0)
    def distance(a,b):
        return dist(a.get("position",[0,0]),b.get("position",[0,0]))
    def eligible(a):
        return not a.get("dead") and not {"incapacitated","unconscious","stunned","paralyzed","petrified"}.intersection(a.get("conditions",()))
    def pay(a,n):
        if not 1<=n<=a["lead_limit"]-a.get("lead_spent_turn",0) or n>a["leadership"]:raise IllegalAction("leadership pool or per-turn budget")
        a["leadership"]-=n;a["lead_spent_turn"]=a.get("lead_spent_turn",0)+n
        if a.get("demoralization"):
            a["dread"]=a.get("dread",0)+n;a["dread_expires"]=state.get("time",0)+60
    def add(kind,e,before,after,cost,out,**more):
        trace.append({"step":len(trace),"time":state.get("time",0),"turn":state.get("turn"),"kind":kind,
                      "actor":e.get("actor"),"target":e.get("target"),"action":e.get("action"),
                      "before":before,"cost":cost,"after":after,"outcome":out,**more})
    for given in events:
        e=deepcopy(given);name=e["action"];a=actors[e["actor"]];b=actors.get(e.get("target"),a)
        dice=list(e.get("dice",[]));before=deepcopy(a);previous_target=deepcopy(b)
        if name=="advance":
            delta=float(e["seconds"])
            if delta<0:raise IllegalAction("time must move forward")
            state["time"]=state.get("time",0)+delta
            for member in actors.values():
                if member.get("dread_expires",float("inf"))<=state["time"]:member["dread"]=0
            add("time",e,before,deepcopy(a),{"seconds":delta},{})
            continue
        if name=="start_turn":
            token=e.get("turn")
            if token is None or state.get("turn")==token:raise IllegalAction("a distinct real turn must begin")
            state["turn"]=token;state["active_actor"]=e["actor"]
            a.update(main=True,bonus=True,reaction=True,slot_spent=False)
            for x in actors.values():
                x["lead_spent_turn"]=0
                x["slot_spent"]=False
                if x.get("rally",{}).get("owner")==e["actor"]:x.pop("rally",None)
            value=0
            if has(a,"everlasting") and a.get("leadership")==0:
                value=die(4,dice);a["leadership"]=value
            add("transition",e,before,deepcopy(a),{},{"resource":"leadership","gained":value,"unit":"dice"})
            continue
        if name in ("short_rest","long_rest","dawn"):
            if name!="dawn":
                a["leadership"]=a.get("lead_max",a.get("leadership",0));a["lead_spent_turn"]=0
                a["dread"]=0
                if name=="long_rest" and "max_slots" in a:a["slots"]=list(a["max_slots"])
            else:
                stamp=e.get("dawn")
                if stamp is None or stamp==a.get("last_dawn"):raise IllegalAction("distinct dawn required")
                a["last_dawn"]=stamp
                if "life" in a.get("attuned_banners",a.get("held_banners",())):
                    a["life_charges"]=min(4,a.get("life_charges",4)+die(4,dice))
            add("transition",e,before,deepcopy(a),{},{"reset":name})
            continue
        if name in ("Banner of Life","Rallying Mark","Helpful Word","Urgent Orders","Warcry","Boost Morale","On Your Feet!","Battlefield Presence"):
            if a.get("class")!="Warlord" and name not in a.get("granted_features",()):raise IllegalAction("no source for this class feature")
            if not eligible(a) or a.get("hp",1)<=0:raise IllegalAction("actor cannot take this action")
            activation={"Banner of Life":"bonus","Rallying Mark":"bonus","Helpful Word":"bonus","Urgent Orders":"bonus",
                        "Warcry":"main","Boost Morale":"reaction","On Your Feet!":"bonus","Battlefield Presence":"main"}[name]
            origin=actors.get(e.get("range_from"),a)
            if not a.get(activation,True):raise IllegalAction("action unavailable")
            if activation!="reaction" and state.get("active_actor",e["actor"])!=e["actor"]:raise IllegalAction("not the owner's turn")
            feet={"Rallying Mark":60,"Helpful Word":30,"Urgent Orders":60,"Warcry":20,"Boost Morale":60,"On Your Feet!":5}.get(name)
            if name in ("Rallying Mark","Urgent Orders","Warcry") and a.get("booming_shout"):feet*=2
            if feet and feet>5 and has(a,"command"):feet*=2
            if name=="Banner of Life":feet=60
            if feet is not None and distance(origin,b)>feet:raise IllegalAction("outside the active feature's range")
            rolls=[];cost={activation:1};n=int(e.get("leadership",1));actual=0
            if name=="Banner of Life":
                if not has(a,"life") or a.get("life_charges",4)<1 or b.get("dead") or b.get("is_creature",True) is False:
                    raise IllegalAction("needs a held charged banner and one creature")
                pay(a,n);cost.update(charge=1,leadership=n)
                a["life_charges"]=a.get("life_charges",4)-1
                rolls=[die(a["lead_faces"],dice) for _ in range(n)]
                actual=0 if b.get("healing_blocked") else min(max(0,b["max_hp"]-b["hp"]),10+sum(rolls))
                b["hp"]+=actual
                if actual and previous_target["hp"]==0:
                    b["death_success"]=b["death_failure"]=0
                    b["conditions"]=[s for s in b.get("conditions",()) if s!="unconscious"]
            elif name=="Battlefield Presence":
                if b is a or a.get("side","party")!=b.get("side","party") or not e.get("sees_or_hears",True):
                    raise IllegalAction("requires a distinct receptive ally")
                if b.get("granted_attack_round")==e.get("round",state.get("turn")):raise IllegalAction("one grant per round")
                b["granted_attack_round"]=e.get("round",state.get("turn"));b["granted_attack"]=True
            else:
                free=a.get("level",0)>=20 and e.get("free_d4",False) and name in ("Rallying Mark","Urgent Orders","Helpful Word")
                if not free:pay(a,n);cost["leadership"]=n
                if name=="Rallying Mark":
                    b["rally"]={"owner":e["actor"],"count":n,"faces":4 if free else a["lead_faces"],"expires":"owner_start"}
                elif name=="Helpful Word":b["help_next"]=True
                elif name=="Urgent Orders":
                    if not b.get("reaction",True):raise IllegalAction("recipient has no movement reaction")
                    b["reaction"]=False;cost["target_reaction"]=1;b["order_move_ft"]=min(30,b.get("speed",30))
                elif name=="On Your Feet!":
                    rolls=[die(a["lead_faces"],dice)]
                    actual=min(b["max_hp"]-b["hp"],rolls[0]+(a.get("wis_mod",0) if b["hp"]==0 else 0));b["hp"]+=max(0,actual)
                elif name=="Warcry":
                    rolls=[die(a["lead_faces"],dice) for _ in range(n)];b["temp_hp"]=max(b.get("temp_hp",0),sum(rolls)+max(1,a.get("cha_mod",0)))
                elif name=="Boost Morale":
                    if not e.get("rally_hp_restored",0):raise IllegalAction("actual prior Rallying Mark recovery required")
                    actual=min(max(0,b["max_hp"]-b["hp"]),e["rally_hp_restored"]);b["hp"]+=actual
            a[activation]=False
            add("action",e,before,deepcopy(a),cost,{"rolls":rolls,"hp_restored":actual,"range_ft":feet},before_target=previous_target,after_target=deepcopy(b))
            continue
        if name in ("attack","save","check"):
            dc=e["dc"];bonus=e.get("modifier",0)
            panic=name=="save" and e.get("condition")=="frightened"
            immune=panic and a.get("class")=="Warlord" and a.get("level",0)>=17
            if immune:
                add("outcome",e,before,deepcopy(a),{},{"immune":True,"condition_applied":False,"rolled":False});continue
            flag=any(panic and has(giver,"dauntless") and eligible(giver) and "frightened" not in giver.get("conditions",()) and
                     giver.get("side","party")==a.get("side","party") and distance(giver,a)<=30 for giver in actors.values())
            advantage=bool(e.get("advantage") or flag or a.get("advantage_until",-1)>state.get("time",0))
            disadvantage=bool(e.get("disadvantage"))
            if a.get("advantage_until",-1)>state.get("time",0):a.pop("advantage_until")
            faces=[die(20,dice)]
            if advantage!=disadvantage:faces.append(die(20,dice))
            final=(max if advantage else min)(faces)
            def success(x):return ((x==20 or x!=1 and x+bonus>=dc) if name=="attack" else x+bonus>=dc)
            before_barbs=success(final);scc=e.get("reaction")
            if before_barbs and scc and "scc" not in disabled and not a.get("dead") and a.get("is_creature",True):
                mage=actors[scc["actor"]];cost_mage=deepcopy(mage)
                if ("Silvery Barbs" in mage.get("prepared",()) and eligible(mage) and mage.get("reaction",True)
                        and scc.get("visible",True) and distance(a,mage)<=rules.get("barbs_range_ft",60)):
                    slot=next((j for j,n in enumerate(mage.get("slots",())) if n and not mage.get("slot_spent",False)),None)
                    can_free=mage.get("free_barbs",0)>0
                    if slot is not None or can_free:
                        mage["reaction"]=False
                        if can_free:mage["free_barbs"]-=1
                        else:mage["slots"][slot]-=1;mage["slot_spent"]=True
                        second=die(20,dice);old=final;final=min(final,second)
                        g=scc.get("grant_to");grant=actors.get(g)
                        if grant is not None and grant is not a and not grant.get("dead") and scc.get("grant_visible",True) and distance(mage,grant)<=rules.get("barbs_range_ft",60):
                            grant["advantage_until"]=state.get("time",0)+60
                        add("reaction",{"action":"Silvery Barbs","actor":scc["actor"],"target":e["actor"]},cost_mage,deepcopy(mage),
                            {"reaction":1,"free_or_slot":"free" if can_free else slot+1},{"original":old,"reroll":second,"used_face":final,"grant_to":g if grant and "advantage_until" in grant else None})
            passed=success(final)
            if name=="save" and not passed and e.get("use_legendary_resistance") and a.get("legendary_resistance",0)>0:
                a["legendary_resistance"]-=1;passed=True
            if panic and not passed:a["conditions"]=list(dict.fromkeys([*a.get("conditions",()),"frightened"]))
            add("outcome",e,before,deepcopy(a),{},{"unit":"boolean","faces":faces,"selected":final,"success":passed,"prior_success":before_barbs,
                "advantage":advantage,"disadvantage":disadvantage,"flag_advantage":flag})
            continue
        raise IllegalAction(("unknown typed action",name))
    return {"initial":initial,"final":state,"transitions":trace,"seed":seed}


def walk(initial,events,*,seed=1,rules=None):
    """A failed declared action keeps its starting state; later scheduled turns still happen."""
    state=deepcopy(initial);all_steps=[]
    for i,entry in enumerate(events):
        try:
            frame=enact(state,[entry],seed=seed+i*104729,rules=rules)
        except IllegalAction as exc:
            all_steps.append({"step":len(all_steps),"time":state.get("time",0),"turn":state.get("turn"),"kind":"unavailable",
                              "actor":entry.get("actor"),"target":entry.get("target"),"action":entry["action"],"cost":{},
                              "outcome":{"performed":False,"reason":str(exc)}})
            continue
        for raw in frame["transitions"]:all_steps.append({**raw,"step":len(all_steps)})
        state=frame["final"]
    return {"initial":initial,"final":state,"transitions":all_steps,"seed":seed}
