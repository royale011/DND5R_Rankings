"""Printed day resources and action preconditions attached to the shared named build profile."""
from __future__ import annotations

INVOCATIONS={
    "咒唤微元素炮台":{1:["Pact of the Blade"],2:["Agonizing Blast (Eldritch Blast)","Eldritch Mind"]},
    "Pistolero 中程炮手":{1:["Pact of the Chain"],2:["Agonizing Blast (Eldritch Blast)","Fiendish Vigor"]},
    "魅力武器前排":{1:["Pact of the Blade"],2:["Agonizing Blast (Eldritch Blast)","Repelling Blast (Eldritch Blast)"],
        5:["Eldritch Smite"],9:["Lifedrinker"],11:["Thirsting Blade"],12:["Devouring Blade"]},
    "The Celestial Generalist（跨版本通才）":{1:["Pact of the Chain"],2:["Pact of the Blade","Otherworldly Leap"],
        5:["Thirsting Blade","Eldritch Smite"],7:["Investment of the Chain Master"],9:["Lifedrinker"],
        12:["Devouring Blade"],15:["Witch Sight"],18:["One with Shadows"]},
    "Sorlock 爆发炮台":{1:["Eldritch Mind"],2:["Agonizing Blast (Eldritch Blast)","Repelling Blast (Eldritch Blast)"]},
}
FORMS=((3,"Dire Wolf"),(6,"Saber-Toothed Tiger"),(9,"Giant Scorpion"),(12,"Elephant"),(15,"Giant Crocodile"),(18,"Mammoth"))


def capacities(slug,card):
    levels=card["levels"];lv=card["level"];pb=card["proficiency"];m=card["modifiers"]
    fighter=levels.get("Fighter",0);monk=levels.get("Monk",0);ranger=levels.get("Ranger",0)
    warlock=levels.get("Warlock",0);bard=levels.get("Bard",0);art=levels.get("Artificer",0);rogue=levels.get("Rogue",0)
    sorc=levels.get("Sorcerer",0);druid=levels.get("Druid",0);paladin=levels.get("Paladin",0);wiz=levels.get("Wizard",0)
    inv=[n for l,names in INVOCATIONS.get(slug,{}).items() if l<=warlock for n in names]
    extra=max(1,1+int(fighter>=5)+int(fighter>=11)+int(fighter>=20),1+int(monk>=5 or paladin>=5 or ranger>=5),
              1+int("Thirsting Blade" in inv)+int("Devouring Blade" in inv),
              1+int(card["subclasses"].get("Artificer")=="Battle Smith" and art>=5),
              1+int(card["subclasses"].get("Bard")=="College of Valor" and bard>=6))
    economy={"action":1,"bonus_action":1,"reaction_per_turn_interval":1,"concentration":1,"spell_slots_per_turn":1,
             "weapon_attacks_per_Attack":extra,"eldritch_blast_rays":1+sum(lv>=n for n in (5,11,17)),
             "cantrip_step":1+sum(lv>=n for n in (5,11,17)),"invocations":inv,
             "valor_cantrip_replacement":bard>=6 and card["subclasses"].get("Bard")=="College of Valor",
             "valor_bonus_weapon_after_action_time_spell":bard>=14 and card["subclasses"].get("Bard")=="College of Valor"}
    pools={}
    if fighter:
        pools.update(second_wind={"long":2+int(fighter>=4)+int(fighter>=10),"short_regain":1},
                     action_surge={"short":int(fighter>=2)+int(fighter>=17),"cannot_take":"Magic"})
    if card["subclasses"].get("Fighter")=="Battle Master":
        pools["superiority"]={"short":4+int(fighter>=7)+int(fighter>=15),"die":12 if fighter>=18 else 10 if fighter>=10 else 8}
    if warlock>=2:pools["magical_cunning"]={"long":1,"minutes":1,"pact_slots_regained":(card["pact_slots"]["count"]+1)//2}
    if paladin:pools["lay_on_hands"]={"long_points":5*paladin,"activation":"bonus"}
    if paladin>=2:pools["free_divine_smite"]={"long":1,"activation":"bonus_after_melee_hit"}
    if paladin>=5:pools["free_find_steed"]={"long":1,"rank":2}
    if monk:
        pools["martial_arts"]={"die":12 if monk>=17 else 10 if monk>=11 else 8 if monk>=5 else 6,
                              "bonus_unarmed":1,"flurry_unarmed":3 if monk>=10 else 2,"flurry_cost":1}
    if monk>=2:pools["focus"]={"short":monk,"uncanny_metabolism_once_long":True}
    if ranger:pools["free_hunters_mark"]={"long":2+int(ranger>=5)+int(ranger>=9)+int(ranger>=13)+int(ranger>=17),"concentration":True}
    if sorc>=2:
        pools["sorcery_points"]={"long":sorc,"metamagic":["Quickened Spell","Heightened Spell"]+
              (["Subtle Spell","Seeking Spell"] if sorc>=10 else [])+(["Careful Spell","Twinned Spell"] if sorc>=17 else [])}
    if sorc:pools["innate_sorcery"]={"long":2,"bonus":True,"ability_applies_to":"sorcerer spells only","dc_bonus":1}
    if bard:pools["bardic_inspiration"]={"count":max(1,m["cha"]),"die":12 if bard>=15 else 10 if bard>=10 else 8 if bard>=5 else 6,
                              "recharge":"short or long" if bard>=5 else "long"}
    if rogue:pools["sneak_attack"]={"dice":(rogue+1)//2,"die":6,"once":"each real turn","requires":"ranged or finesse and advantage or valid ally"}
    if wiz:pools["arcane_recovery"]={"long":1,"on":"short rest","sum_of_slot_ranks":(wiz+1)//2,"maximum_restored_rank":5}
    if card["subclasses"].get("Wizard")=="Diviner":pools["portent"]={"long":3 if wiz>=14 else 2,"type":"pre-rolled d20"}
    if druid>=2:pools["wild_shape"]={"count":4 if druid>=17 else 3 if druid>=6 else 2,"recharge":"long; one use per short",
                         "bonus":True,"concentration":False,"maximum_beast_cr":druid//3 if card["subclasses"].get("Druid")=="Circle of the Moon" else 0,
                         "fixed_form":next((n for l,n in reversed(FORMS) if druid>=l),None)}
    if art>=11:pools["spell_storing_item"]={"long_uses":max(2,2*m["int"]),"one_preselected_base_spell":True,"max_base_rank":3,"count":1,
                           "fast_hands_only_on_actual_magic_item":card["subclasses"].get("Rogue")=="Thief" and rogue>=3}
    if art>=7:pools["flash_of_genius"]={"long":max(1,m["int"]),"reaction":True}
    if card["subclasses"].get("Artificer")=="Battle Smith":
        pools["steel_defender"]={"one":True,"command":"bonus","forgone_bonus_action":"owner","shares_melee_attack_with_owner":False}
    if slug=="Pistolero 中程炮手":
        economy["stock_condition"]={"ordinary_pistol":"DEX; requires free loading hand","magical_pistol_with_pact":"CHA, only on the separately declared Pact of the Blade career",
           "ordinary_invocations":inv,"alternative_invocations_if_declared":["Agonizing Blast (Eldritch Blast)","Pact of the Blade","Pact of the Chain"],"CME_prepared":False}
    if slug=="Dora 探险支援" and art>=11:
        economy["exclusive_stored_spell_examples"]=["Cure Wounds","Web","Haste","Grease","Dispel Magic"]
    if slug=="咒唤微元素炮台":
        economy["CME"]={"native_available":bard>=10,"caster_origin":"Bard Magical Secrets","actual_slot_needed":4,"max_target_distance_ft":15,
                        "longest_prewarning_seconds":600,"uses_concentration":True,"warlock_slots_payable":False}
    if slug=="魔法装备武器平台":
        economy["repeating_shot"]={"available":art>=2,"weapon":"Hand Crossbow","bonus":1,"attunements":1,"free_ammunition":True}
    equipped=[]
    if slug=="魔法装备武器平台":
        if art>=2:equipped.extend(("Repeating Shot (hand crossbow)", "+2 Shield" if art>=10 else "+1 Shield"))
        if art>=6:equipped.append("+2 Half Plate" if art>=14 else "+1 Half Plate")
        if art>=10:equipped.append("Ring of Spell Refueling")
        if art>=14:equipped.append("Ring of Protection")
        if art>=18:equipped.append("Amulet of Health")
        card["occupied_attunements"]=int(art>=2)+int(art>=10)+int(art>=14)+int(art>=18)
        if art>=18:
            old=card["modifiers"]["con"];card["stats"]["con"]=max(19,card["stats"]["con"])
            card["modifiers"]["con"]=(card["stats"]["con"]-10)//2;card["hit_points"]+=lv*(card["modifiers"]["con"]-old)
        economy["steel_defender_rend"]={"die":"1d8","flat":2+m["int"],"attack":pb+m["int"],"activation":"owner bonus action, during owner turn"}
        economy["armor_class"]=18 if art<2 else 19 if art<6 else 21 if art<10 else 22 if art<14 else 24
    if slug=="塔拉什克侦探":
        marked=["Faerie Fire","Longstrider","Locate Animals or Plants","Mind Spike","Clairvoyance","Speak with Plants","Divination","Locate Creature","Commune with Nature"]
        free=card["spells"]["limited_uses"];free["Finder's Magic"]=["Hunter's Mark"]+(["Locate Object"] if lv>=3 else [])
        if lv>=5:
            pools["dragonmark_slot"]={"count":1,"rank":min(5,(lv+1)//2),"recharge":"short or long rest","usable_only_for":marked+free["Finder's Magic"]}
            card["spells"]["always_prepared"]["mark"]=marked+free["Finder's Magic"]
            if wiz>=6:pools["expert_divination"]={"trigger":"actually cast a rank 2+ divination using a slot","restore":"one already expended lower ordinary slot, maximum rank 5"}
    if slug=="远程武器专家":
        card["spells"]["limited_uses"]["Magic Initiate (Druid)"]=["Guidance","Starry Wisp","Healing Word"]
        if ranger>=3:
            card["spells"]["prepared"]["Ranger"]=["Goodberry","Fog Cloud","Hail of Thorns","Longstrider"]
        economy["armor_class"]=12+m["dex"]+int(ranger>=2)
    if slug=="护甲法师":
        equipped.extend(("Scale Mail","Shield","Rapier","Component Pouch","Arcane Focus","Criminal's daggers"))
        economy["armor_class"]=19 if lv<5 else 20
        economy["ordinary_armor_cases"]={"without_purchase":19,"with_half_plate":20,"gp":750,"central_assumed_from_level":5,
                                      "basis":"The manuscript fixes the starting and terminal items; T2 is the representative timing for ordinary wealth."}
        if lv>=5:equipped[equipped.index("Scale Mail")]="Half Plate"
    if slug=="技能控制混合":
        equipped.extend(("Leather Armor","Shortsword","Shortbow","Dagger","Thieves' Tools"))
        economy["optional_mundane_upgrade"]={"item":"Rapier","cost_gp":25,"replaces":"Shortsword"}
    return {"resource_pools":pools,"action_economy":economy,"locked_equipment":equipped}
