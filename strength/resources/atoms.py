"""Extract printed operands and predicates without evaluating them as independent character advantages."""
from __future__ import annotations

from collections import defaultdict
import re
from .schema import coordinates_row,digest,pack,resource_id
from .sources import chapter

ATTR=("str","dex","con","int","wis","cha")
SKILL_NAMES=("Acrobatics","Animal Handling","Arcana","Athletics","Deception","History","Insight","Intimidation",
             "Investigation","Medicine","Nature","Perception","Performance","Persuasion","Religion","Sleight of Hand","Stealth","Survival")
SELECTION_FIELDS=set(("ability skillProficiencies toolProficiencies armorProficiencies weaponProficiencies savingThrowProficiencies "
  "languageProficiencies skillToolLanguageProficiencies expertise feats additionalSpells subclassSpells optionalfeatureProgression "
  "featProgression startingEquipment startingProficiencies itemMasteries multiclassing raceName").split())
CONDITIONS=set(("prerequisite reqAttune reqAttuneTags requires excludes optionalfeatureProgression creatureTypes affectsCreatureType "
               "conditionImmune damageImmune damageResist damageVulnerable immune resist vulnerable damageInflict conditionInflict "
               "savingThrow spellAttack property mastery components concentrationsAllowed activationTypes inactiveBearerConditions "
               "trigger rangeStrictlyGreaterThanFt requiresHeldInHand abilitySource rechargeAt requiredLeadershipDiceAtTrigger").split())
PROGRESSIONS={
    "cantripProgression":("cantrips","cantrip"),
    "spellsKnownProgression":("known_spells","spell"),
    "preparedSpellsProgression":("preparation","spell"),
    "itemMasteriesProgression":("weapon_masteries","weapon"),
    "featProgression":("feat_selections","feat"),
}

def subtrees(x,ptr):
    if isinstance(x,dict):
        for k,v in x.items():
            key=ptr+"/"+str(k).replace("~","~0").replace("/","~1")
            yield key,v
            yield from subtrees(v,key)
    elif isinstance(x,list):
        for i,v in enumerate(x):
            key=ptr+"/"+str(i)
            yield key,v
            yield from subtrees(v,key)

def model_objects():
    path,sections=chapter()
    def entry(kind,name,sec,**meta):
        ptr,_=sections[sec][0]
        data={"name":name,"source":"MODEL","section":sec,**meta}
        return ("model","MODEL",kind,data,path,ptr)
    # Values are independent only after one generation method has been selected.
    yield entry("abilityInput","Ability generation method","step 3: determine ability scores",chooseOne=["standard_array","random_generation","point_cost"])
    yield entry("abilityInput","Standard array","standard array",allocation=[15,14,13,12,10,8],unit="score",distinctAssignments=True)
    yield entry("abilityInput","Rolled ability array","step 3: determine ability scores",roll="4d6 drop lowest",rows=6,unit="score",recordObserved=True)
    yield entry("abilityInput","Point buy","point cost",credit=27,minimum=8,maximum=15,priceByScore={str(x):n for x,n in zip(range(8,16),(0,1,2,3,4,5,7,9))})
    for a in ATTR:yield entry("abilityInput",f"Starting {a.upper()}","assign ability scores",ability=a,unit="score",assignOnce=True)
    for x in ("untrained","half proficiency","proficiency","expertise"):
        yield entry("proficiencyMode",x,"expertise" if x=="expertise" else "proficiency",
                    factor={"untrained":"0","half proficiency":"1/2","proficiency":"1","expertise":"2"}[x],
                    rounding="down",requiresFeature=x in ("half proficiency","expertise"))
    for n,sec,expression,keys,u in [
      ("Final ability score","adjust ability scores","apply in order with each effect's cap; max-setting items override only as printed",["allocated score","background/species boosts","ASI","other printed rules"],"score"),
      ("Ability modifier","determine ability modifiers","floor((score - 10) / 2)",["Final ability score"],"modifier"),
      ("Proficiency bonus","proficiency bonus","2 + floor((total character level - 1) / 4)",["character level"],"modifier"),
      ("Skill check modifier","ability checks","ability modifier + floor(proficiency multiplier * PB) + independent permitted modifiers",["Ability modifier","Proficiency bonus","proficiency mode"],"modifier"),
      ("Armor class","armor class","select one legal base AC calculation, then add compatible bonuses",["equipped armor or feature","Ability modifier","shield and applicable effects"],"AC"),
      ("Weapon attack modifier","attack rolls","chosen attack modifier + proficiency if trained + weapon bonus + other applicable effects",["Ability modifier","Proficiency bonus","training","equipped weapon"],"modifier"),
      ("Spell save DC","spellcasting ability","8 + spellcasting ability modifier + proficiency bonus + applicable rule adjustments",["Ability modifier","Proficiency bonus","spellcasting feature"],"DC"),
      ("Maximum hit points","hit point maximum","first-level hit die maximum, subsequent individual gains, Constitution and permitted adjustments",["class hit dice progression","Ability modifier","HP choices and rules"],"HP"),
      ("Damage roll","damage rolls","roll printed damage at legal scale, apply applicable per-hit rules, then resolve target defenses",["action, weapon or spell","paid resources","successful hit or save","target defenses"],"HP")]:
        desired=sec if sec in sections else {"spellcasting ability":"spellcasting","hit point maximum":"hit points"}.get(sec,sec)
        if desired not in sections:raise ValueError(("missing XPHB source anchor",sec))
        yield entry("derivedRule",n,desired,formula=expression,inputs=keys,unit=u)

def operands(kind,rid,r):
    values=[];formulas=[];selectors=[];budgets=[]
    numeric=lambda x:isinstance(x,(int,float)) and not isinstance(x,bool)
    def add(axis,val,unit,ptr,layer="rule",owner="actor"):
        if numeric(val) or isinstance(val,str) and re.fullmatch(r"[-+]?\d+(?:/\d+|\.\d+)?",val):
            values.append(coordinates_row(rid,axis,val,unit,ptr,layer,owner))
    def formula(axis,op,inputs,unit,ptr,owner="actor"):
        formulas.append((rid,axis,owner,str(op),pack(inputs),unit,ptr))
    def selector(typ,policy,x,ptr,gate=""):
        key="sel-"+digest([rid,ptr,typ,policy])[:24]
        selectors.append((key,rid,typ,policy,gate,pack(x),ptr))
    def budget(pool,period,cost,expr,ptr,exclusive=None):
        key="pay-"+digest([rid,pool,ptr])[:24]
        budgets.append((key,rid,period,pack(cost),exclusive,pack(expr),ptr))
    if kind=='derivedRule':
        formula(r["name"],r["formula"],r["inputs"],r["unit"],"");return values,formulas,selectors,budgets
    if kind=='abilityInput':
        selector("generation","select_then_allocate",r,"")
        if "credit" in r:
            add("generation_budget",r["credit"],"point","/credit","availability")
            for k,n in r["priceByScore"].items():add("point_cost_for_"+k,n,"point","/priceByScore/"+k)
            for k in ("minimum","maximum"):add("point_buy_"+k,r[k],"score","/"+k,"availability")
        for i,x in enumerate(r.get("allocation",())):add("standard_array_operand",x,"score",f"/allocation/{i}")
        if "roll" in r:formula("generate_array",r["roll"],["observed dice"],"score","/roll")
        return values,formulas,selectors,budgets
    if kind=="proficiencyMode":
        add("check_proficiency_multiplier",r["factor"],"multiplier","/factor")
        selector("qualification","requires_grant",{"requiresFeature":r["requiresFeature"],"rounding":r["rounding"]},"")
        return values,formulas,selectors,budgets
    for k in sorted(r.keys()&SELECTION_FIELDS):
        selector(k,"as_printed",r[k],"/"+k)
    for k in sorted(r.keys()&CONDITIONS):
        selector(k,"predicate",r[k],"/"+k)
    if "time" in r and kind=='spell':
        for i,p in enumerate(r["time"]):
            add("casting_time",p.get("number"),p.get("unit","unspecified"),f"/time/{i}/number")
            budget("casting_action",None,p,p.get("condition",""),f"/time/{i}")
        d=r.get("range",{}).get("distance",{})
        if "amount" in d:add("spell_range",d["amount"],d["type"],"/range/distance/amount")
        for i,x in enumerate(r.get("duration",[])):
            if isinstance(t:=x.get("duration"),dict):
                add("spell_duration",t.get("amount"),t.get("type","unknown"),f"/duration/{i}/duration/amount")
            if x.get("concentration"):budget("concentration",None,"hold one",x,f"/duration/{i}","concentration")
        m=r.get("components",{}).get("m",{})
        if isinstance(m,dict):
            add("material_price",m.get("cost"),"cp","/components/m/cost")
            budget("material",None,{"value_cp":m.get("cost"),"consume":m.get("consume",False)},m,"/components/m")
    if "level" in r:add("spell_rank" if kind=="spell" else "printed_level",r["level"],"spell level" if kind=="spell" else "class level","/level","availability")
    for name,(axis,unit) in PROGRESSIONS.items():
        vs=r.get(name)
        if isinstance(vs,list):
            for i,v in enumerate(vs):add(axis,v,unit,f"/{name}/{i}","availability")
    for g in ("classTableGroups","subclassTableGroups"):
        for gi,t in enumerate(r.get(g,())):
            for lv,row in enumerate(t.get("rowsSpellProgression",())):
                for rank,count in enumerate(row,1):
                    add(f"spell_slots_level_{lv+1}_rank_{rank}",count,"slot",f"/{g}/{gi}/rowsSpellProgression/{lv}/{rank-1}","availability")
    for key,unit in (("value","cp"),("weight","lb"),("strength","minimum STR"),("bonusWeapon","modifier"),
                     ("bonusAc","modifier"),("bonusSavingThrow","modifier"),("bonusSpellAttack","modifier"),("bonusSpellSaveDc","DC")):
        if kind in ("item","baseitem","magicvariant"):add(key,r.get(key),unit,"/"+key,owner="object")
    if kind in ("item","baseitem"):
        add("base_armor_operand",r.get("ac"),"AC","/ac",owner="object")
        for k in ("dmg1","dmg2"):
            if r.get(k):formula("weapon_damage" if k=="dmg1" else "alternate_weapon_damage",r[k],["successful weapon attack","weapon's actual ability modifier"],"HP","/"+k,"object")
        rg=r.get("range")
        if isinstance(rg,str) and re.fullmatch(r"\d+(/\d+)?",rg):
            for axis,v in zip(("weapon_range","weapon_long_range"),rg.split("/")):add(axis,int(v),"feet","/range",owner="object")
        if r.get("reqAttune"):budget("attunement","while bound",1,r["reqAttune"],"/reqAttune","attunement slots")
    if "hd" in r and isinstance(r["hd"],dict):
        for k,unit in (("faces","die faces"),("number","die")):add("hit_die_"+k,r["hd"].get(k),unit,"/hd/"+k)
    if kind=="monster":
        for k in ATTR:add("printed_ability_"+k,r.get(k),"score","/"+k,"derived","target")
        for ix,x in enumerate(r.get("ac",())):add("printed_AC",x.get("ac") if isinstance(x,dict) else x,"AC",f"/ac/{ix}","derived","target")
        if isinstance(r.get("hp"),dict):add("printed_average_HP",r["hp"].get("average"),"HP","/hp/average","derived","target")
        cr=r.get("cr");add("CR",cr.get("cr") if isinstance(cr,dict) else cr,"CR","/cr","availability","target")
    speed=r.get("speed")
    if numeric(speed):add("walk_speed",speed,"feet/turn","/speed",owner="target" if kind=="monster" else "actor")
    elif isinstance(speed,dict):
        for key,x in speed.items():add("speed_"+key,x.get("number") if isinstance(x,dict) else x,"feet/turn","/speed/"+key,owner="target" if kind=="monster" else "actor")
    if kind=="item" and r.get("source")=="KibblesWarlordPlayerPack":
        for key,axis,unit,owner in (("rangeStrictlyGreaterThanFt","strict_original_range_lower","feet","actor"),
           ("rangeMultiplier","range_multiplier","multiplier","actor"),("chargeMaximum","charge_capacity","charge","object"),
           ("chargesPerUse","charge_cost","charge","object"),("rangeFt","target_range","feet","ally"),("radiusFt","eligible_radius","feet","ally"),
           ("leadershipDiceMinimum","minimum_leadership_dice","die","actor"),("healingBase","healing_base","HP","ally"),
           ("healingRollsPerLeadershipDieSpent","additional_healing_rolls","roll/die","ally"),
           ("requiredLeadershipDiceAtTrigger","prior_pool","die","actor")):
            add(axis,r.get(key),unit,"/"+key,owner=owner)
        if r.get("rechargeDice"):formula("dawn_recharge",r["rechargeDice"],["at dawn","maximum charges"],"charge","/rechargeDice","object")
        if r.get("leadershipDiceGained"):formula("leadership_refill",r["leadershipDiceGained"],[r["trigger"],"pool exactly zero"],"die","/leadershipDiceGained")
        if "chargesPerUse" in r:budget("one_activation","per use",{"action":r["activation"],"charges":r["chargesPerUse"],"leadership":"chosen dice"},"same activation","/chargesPerUse","one jointly paid heal")
    for ptr,s in subtrees({k:r[k] for k in ("entries","entriesHigherLevel","scalingLevelDice") if k in r},""):
        if not isinstance(s,str):continue
        for i,m in enumerate(re.finditer(r"\{@(damage|scaledamage|dice|scaledice) ([^}]+)\}",s)):
            # A quoted die is a rule operand. Its targets, legal trigger and payment
            # must be bound by an action handler before it yields damage or healing.
            formula("printed_roll",m[2],["source clause at "+ptr,"legal trigger and payment"],"dice expression",ptr+"#roll"+str(i),
                    "target" if kind=="monster" else "actor")
    return values,formulas,selectors,budgets
