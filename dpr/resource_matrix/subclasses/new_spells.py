"""Verified AU/WoW and earlier damage spells in the same action/slot windows."""
from ..model import attack, auto, dice, save, spell_data

# radius/length here is delivery reach, not the radius of a distant detonation.
# Each row is a full damage roll. Control/healing has no assigned HP value.
SAVES = {
    "Bonestorm": (10,"con",4,8,0,True), "Death and Decay": (60,"wis",2,6,0,True),
    "Astral Flood": (30,"dex",4,10,1,True), "Frost Fingers": (15,"con",2,8,1,True),
    "Spray of Cards": (15,"dex",2,10,1,True), "Antagonize": (30,"wis",4,4,1,True),
    "Collapsing Star": (60,"con",4,12,0,True), "Eye Beam": (15,"dex",3,6,1,True),
    "Infernal Strike": (10,"dex",2,6,1,True), "Consume Soul": (60,"con",4,4,1,True),
    "Chains of Ice": (30,"dex",1,10,1,True),
    "Delayed Blast Fireball": (150,"dex",12,6,1,True),
    "Fractured Awareness": (120,"int",12,10,0,True),
    "Wail of the Banshee": (60,"con",12,10,0,True),
    "Entrancing Mirrors": (90,"int",7,6,0,True),
    "Grave Ground": (120,"str",6,6,1,False),
    "Festering Blast": (60,"con",4,10,1,False),
    "Eruption": (60,"dex",3,8,1,True), "Frost Nova": (15,"con",2,6,1,True),
    "Emberstorm": (60,"con",6,8,1,True), "Holy Nova": (30,"con",5,6,1,True),
    "Lay Waste": (120,"dex",12,6,0,True), "Azure Sweep": (30,"con",7,8,0,True),
    "Remorseless Winter": (30,"con",6,6,1,True), "Rain of Fire": (120,"dex",3,8,1,True),
    "Starfall": (120,"dex",7,8,0,True), "Distorted Distance": (120,"int",2,10,0,False),
    "Enervation": (60,"dex",6,8,1,True), "Negative Energy Flood": (60,"con",3,10,1,True),
    "Vision of Elapsing Eons": (120,"int",10,12,0,False),
}
SINGLE = {"Consume Soul","Chains of Ice","Fractured Awareness","Negative Energy Flood","Enervation","Vision of Elapsing Eons","Antagonize"}
# These noninstantaneous spells can deal their own damage while the caster
# spends the two later actions elsewhere under the reference stationary formation.
PERSIST = {"Grave Ground","Distorted Distance","Rain of Fire","Illusory Dragon"}
CONCENTRATION = PERSIST | {"Enervation","Festering Blast","Fractured Awareness","Vision of Elapsing Eons","Azure Sweep"}

def extra_blasts(rank, near, count, atk, dc, edge, known, level, cls, sustained):
    out=[]
    source=spell_data()
    def can(name):
        return source[name][0]["level"]<=rank and known(name)
    def add(name, reach, actions):
        if (reach<=15)==near:
            out.append((name,reach,actions))
    for name,(reach,stat,n,sides,grow,half) in SAVES.items():
        if (reach<=15)!=near or count>1 and name in SINGLE or not can(name): continue
        base=source[name][0]["level"]
        event=save(dice(n+(rank-base)*grow,sides), dc,stat,half=half,targets=count)
        if name=="Negative Energy Flood":event["flat"]=25
        if sustained and name=="Festering Blast":event["failExtra"]=dice(2,10)
        actions=[event]
        if name=="Starfall" and sustained and cls=="Druid":
            actions.append(auto([],level,targets=count))
        add(name,reach,actions)
    if near:return out
    if count==1 and can("Searing Orb"):
        add("Searing Orb",60,[attack(dice(rank+1,4),0,atk,edge=edge)])
    if count==1 and can("Void Star"):
        impact=attack(dice(6+rank-7,12),0,atk,edge=edge)
        # The end of the target's next turn is outside the caster's one-turn burst.
        add("Void Star",source["Void Star"][0]["range"]["distance"]["amount"],
            [impact,auto(dice(3+rank-7,12),targetEnd=True)] if sustained else [impact])
    if count==1 and can("Jim's Magic Missile"):
        # One cast, one coupled catastrophe risk across ALL chosen darts. A
        # returned 1 voids the other darts; the caster's recoil is not enemy HP.
        n=rank+2
        add("Jim's Magic Missile",120,[attack(dice(2,4),0,atk,edge=edge,count=n,jimDarts=True)])
    if can("Chromatic Orb"):
        # Orb d8s are rolled once, both for their total and for the leap.
        e=attack(dice(rank+2,8),0,atk,edge=edge,orbDice=rank+2,maxLeaps=rank,targets=count)
        add("Chromatic Orb",90,[e])
    if can("Vitriolic Sphere"):
        e=save(dice(10+2*(rank-4),4),dc,"dex",targets=count)
        if sustained:e["failExtra"]=dice(5,4)
        add("Vitriolic Sphere",150,[e])
    if can("Azure Strike"):
        add("Azure Strike",60,[attack(dice(rank+1,6),0,atk,edge=edge,target=i)
                               for i in range(min(2,count))])
    if count==1 and can("Flurry"):
        # It can direct shards freely, so the genuine group itinerary spreads them.
        add("Flurry",120,[attack(dice(3,6),0,atk,edge=edge,target=i%count) for i in range(rank)])
    if can("Shattering Star") and count==1:
        add("Shattering Star",60,[attack(dice(10,8),0,atk,edge=edge)])
    if can("Illusory Dragon"):add("Illusory Dragon",120,[save(dice(6,6),dc,"int",targets=count)])
    if can("Power Word Pain") and count==1:add("Power Word Pain",60,[auto(dice(6,8))])
    if can("Upheaval"):
        add("Upheaval",90,[save(dice(rank-3,12)+dice(3,8),dc,"dex",targets=count,
                                failExtra=dice(1,6))])
    return out
