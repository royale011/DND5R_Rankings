"""Build the 2017 Mystic's fixed discipline sheets from the actual costed abilities."""
from collections import defaultdict
from functools import cache
import re
from library import DATA,load,plain,sha,write,catalogue
from casting_book import base_subject,raw_table,numeric
from mechanisms import action,reach,ATTRIBUTES

OFFICIAL_PDF="https://media.wizards.com/2017/dnd/downloads/UAMystic3.pdf#page=24"
SHELVES={
    "灵能支援":("Psionic Restoration","Nomadic Mind","Mantle of Command","Telepathic Contact","Nomadic Step","Intellect Fortress","Precognition","Third Eye"),
    "灵能作战":("Psychic Assault","Mastery of Fire","Celerity","Psionic Restoration","Nomadic Step","Intellect Fortress","Precognition","Mantle of Command"),
}
ORDERS={
    "Immortal":("Iron Durability","Bestial Form","Psionic Restoration"),
    "Avatar":("Mantle of Command","Mantle of Courage","Crown of Despair"),
    "Awakened":("Precognition","Psychic Inquisition","Telepathic Contact"),
    "Nomad":("Nomadic Mind","Nomadic Step","Nomadic Arrow","Third Eye"),
    "Wu Jen":("Mastery of Fire","Mastery of Force","Mastery of Air"),
}
TALENTS={
    "灵能支援":("Mind Thrust","Mystic Hand","Mind Meld","Energy Beam"),
    "灵能作战":("Mind Thrust","Energy Beam","Mystic Hand","Mind Meld"),
}


@cache
def powers():
    return {r["name"]:r for r in load(DATA/"psionics.json")["psionic"] if r["source"]=="UATheMysticClass"}


def get_mode(mode):
    return "灵能作战" if "作战" in mode else "灵能支援"


@cache
def sheet(key,lv,mode):
    s=catalogue()[0][key];mode=get_mode(mode);core=base_subject("Mystic")
    unlocked=numeric(raw_table(core,lv,"Disciplines Known"))
    chosen=list(SHELVES[mode][:unlocked]);p=powers()
    assert len(chosen)==unlocked
    count=numeric(raw_table(core,lv,"Talents Known"))
    ts=TALENTS[mode][:count]
    extra=[]
    if lv>=3 and not s.base and any(f['name']=='Bonus Disciplines' for _,f in s.features):
        order=s.name.replace("Order of the ","")
        if order not in ORDERS:raise ValueError(order)
        for name in (*ORDERS[order],*p):
            if len(extra)==2:break
            if p[name].get("order")==order and name not in SHELVES[mode] and name not in extra:extra.append(name)
    return tuple(chosen),tuple(extra),tuple(ts)


def leaf_modes(r):
    for m in r.get('modes',[]):
        sub=m.get('submodes',[])
        if sub:
            for child in sub:
                yield {**m,**child,"name":m['name']+" / "+child['name'],"entries":m.get('entries',[])+child.get('entries',[])}
        else:yield m


# Explicit effects also store the printed spell-like power's own action, price and
# concentration separately. Attack-roll and saving-throw outcomes never share a roll.
DEFINED={
    "Mend Wounds":("heal",dict(amount="psiSpent*d8",target="oneTouchedCreature",range=5)),
    "Restore Health":("task",dict(task="removeCondition",range=5,choose=["blinded","deafened","paralyzed","poisoned","disease"])),
    "Restore Life":("rescue",dict(hp=1,range=5,condition="deadUnder1MinuteVitalPartsPresentNotOldAge")),
    "Restore Vigor":("task",dict(task="restoreAbilityReductionHPMaxOrOneExhaustion",range=5)),
    "Psychic Blast":("damage",dict(amount="8d8",extraPsi=1,extraAmount="2d8",save="int",half=True,shape="cone",range=60,targets="eachInArea",damageType="psychic",publisherCorrection=OFFICIAL_PDF)),
    "Psionic Blast":("damage",dict(amount="psiSpent*d8",damageType="psychic",range=60,save=None,on="oneVisibleCreature")),
    "Psychic Crush":("damage",dict(amount="8d8",save="int",half=True,range=120,shape="cube20",targets="eachInArea",damageType="psychic",onFail="stunnedUntilEndOfOwnNextTurn")),
    "Ego Whip":("damage",dict(amount="3d8",save="int",half=True,range=60,damageType="psychic",onFail="nextActionOnlyDodgeDisengageHide")),
    "Id Insinuation":("damage",dict(amount="5d8",save="int",half=True,range=60,damageType="psychic",onFail="nextActionOnlyDodgeOrAttack")),
    "Wandering Mind":("trained",dict(skills=["Animal Handling","Arcana","History","Medicine","Nature","Performance","Religion","Survival"],count="floorHalfPsiSpent",condition="completeTenMinutesThenOneHour",change="onCast")),
    "Find Creature":("task",dict(task="locateOneKnownCreature",precision="1To3MileAreaOrActualPlane",condition="completeHourOfConcentration")),
    "Item Lore":("task",dict(task="identifyObject",range=5,condition="remainWithinRangeFullConcentration")),
    "Psychic Speech":("language",dict(count=99,duration="1Hour",target="understandsAnyLanguage")),
    "Wandering Eye":("task",dict(task="remoteScout",range=60,movementPerAction=30,condition="samePlaneCanPass1InchOpening")),
    "Phasing Eye":("task",dict(task="remoteScout",range=60,movementPerAction=30,condition="samePlaneCannotEndInsideSolid",canPassThroughSolid=True)),
    "Step of a Dozen Paces":("move",dict(range="20*psiSpent",condition="noPriorMovementAndVisibleDestination",endSpeed=0)),
    "Defensive Step":("ac",dict(value=4,on="incomingHitAgainstSelf",also="teleport10")),
    "There and Back Again":("move",dict(range=20,extraMove="halfNormalSpeed",mayReturnAtEnd=True)),
    "Transposition":("move",dict(range=60,ally=True,condition="swapWithAllyAndFitNoPriorMovement",endSpeed=0)),
    "Baleful Transposition":("move",dict(range=120,ally=False,condition="bothFit",save="wis",swap=True)),
    "Phantom Caravan":("move",dict(range=5280,ally=True,targets="selfPlus6Within60",condition="canSeeDestinationAndRoomForAll")),
    "Nomad's Gate":("task",dict(task="placeLinkedPortals",range=5280,condition="bothSitesViewedWithin24HoursAndSpaceToArrive")),
    "Tremorsense":("task",dict(task="tremorsense",range=30)),
    "Unwavering Eye":("skillAdv",dict(stats=["wis"],skills=["Insight","Medicine","Perception","Survival","Animal Handling"],duration="1Minute")),
    "Piercing Sight":("task",dict(task="seeThroughBarrier",range=30,maximumThicknessFeet=1)),
    "Truesight":("task",dict(task="truesight",range=30)),
    "Forceful Query":("task",dict(task="oneTruthfulYesNoAnswer",range=30,save="wis",condition="seesHearsAndNotCharmImmune")),
    "Exacting Query":("task",dict(task="oneTruthfulAnswer",save="int",condition="telepathicCommunicationNotCharmImmune",successfulSaveLocksCreatureUntilRest=True)),
    "Occluded Mind":("control",dict(effect="believeOneStatement",save="int",maximumWords=10,duration="5Minutes",condition="telepathicTargetAndReferentVisibleNotCharmImmune")),
    "Broken Will":("control",dict(effect="chooseNextActionAndMovement",save="int",condition="telepathicTargetNotCharmImmune",successfulSaveLocksCreatureUntilRest=True)),
    "Psychic Grip":("control",dict(effect="paralyzed",save="int",range=60,repeatSave="endEachTurn",afterFailedRepeat="reactionToMoveHalfEnemySpeed")),
    "Psychic Domination":("control",dict(effect="chooseActionsAndMovement",save="int",range=60,repeatSave="endEachTurn",condition="notCharmImmune")),
    "Precognitive Hunch":("teamDie",dict(amount="1d4",target="self",on="D20")),
    "All-Around Sight":("attackDisadv",dict(on="incomingAttackHit")),
    "Danger Sense":("initiative",dict(amount=10,also="cannotBeSurprisedOrAttackedWithAdvantage")),
    "Victory Before Battle":("initiative",dict(amount=10,targets="selfPlus5",range=60,on="rollInitiative")),
    "Coordinated Movement":("move",dict(ally=True,targets=5,range=60,move="halfAllySpeed",actionCostEach="reaction")),
    "Commander's Sight":("attackAdv",dict(on="alliedAttacksAgainstSingleVisibleTarget",range=60,duration="startOfOwnNextTurn")),
    "Command to Strike":("bonusAttack",dict(count="entireAllyAttackAction",origin="ally",competes="allyReaction",range=60)),
    "Overwhelming Attack":("bonusAttack",dict(count="entireAttackActionPerAlly",targets=5,origin="allies",competes="oneReactionPerAlly",range=60)),
    "Strategic Mind":("teamDie",dict(amount="1d4",on="eachAttackDuringOwnTurn",target="alliesIn60",actionCostEach="bonus",alternative="dashOrDisengage")),
    "Agile Defense":("actionChoice",dict(choices=["dodge"])),
    "Surge of Action":("actionChoice",dict(choices=["dash","oneWeaponAttack"])),
    "Psychic Parry":("saveMod",dict(amount="psiSpent",stats=["int","wis","cha"],on="afterOwnRollBeforeEffect")),
    "Psychic Backlash":("attackDisadv",dict(on="seenAttackAgainstSelf",onStillHit="2d10PsychicToAttacker")),
    "Psychic Redoubt":("saveAdv",dict(stats=["int","wis","cha"],conditions=[],range=30,targets="chosenWithinRange",also="psychicResistance")),
    "Iron Hide":("ac",dict(value="psiSpent",on="incomingHit",duration="endOfOwnNextTurn",includesTriggeringAttack=True)),
    "Steel Hide":("resist",dict(types=["bludgeoning","piercing","slashing"],duration="endOfOwnNextTurn")),
    "Combustion":("damage",dict(amount="psiSpent*d10",damageType="fire",save="con",half=True,range=120,onFail="1d6EachEndTurnUntilExtinguishedOrConcentrationEnds")),
    "Detonation":("damage",dict(amount="7d6",damageType="fire",save="con",half=True,range=120,radius=20,targets="eachInArea",onFail="prone")),
    "Fire Form":("damage",dict(amount="3d6",damageType="fire",range=5,on="creatureEndsTurn",origin="aura")),
    "Wind Form":("terrain",dict(terrain="flight",range=60)),
    "Inertial Armor":("armorFormula",dict(base=14,add=["dex"],condition="notWearingArmor",also="forceResistance",duration="8Hours")),
    "Seeking Missile":("reroll",dict(on="missedRangedWeaponAttack",useSecond=True)),
    "Faithful Archer":("bonusAttack",dict(count=1,on="startOfOwnTurn",condition="rangedWeaponImbued")),
    "Enduring Invisibility":("task",dict(task="invisibilitySustained")),
}
FOCI={
    'Nomadic Mind':("trained",dict(skills=["oneChosenAnySkillOrTool"],count=1,alternative="readWriteOneLanguage")),
    'Psionic Restoration':("task",dict(task="stabilize",action="bonus",range=5,condition="touchCreatureAt0")),
    'Intellect Fortress':("resist",dict(types=["psychic"])),
    'Psychic Assault':("rider",dict(amount=2,on="psychicTalentDamage")),
    'Mastery of Fire':("resist",dict(types=["fire"],also="plus2ToFireDamageRolls")),
    'Precognition':("initiative",dict(advantage=True)),
    'Celerity':("speed",dict(value=10)),
    'Third Eye':("task",dict(task="darkvision",range=60,increaseExistingBy=10)),
    'Psychic Inquisition':("task",dict(task="detectLieDuringTelepathicConversation")),
}
TALENT_DATA={
    "Mind Thrust":("damage",{"amount":"1d10","scales":{5:"2d10",11:"3d10",17:"4d10"},"save":"int","range":120,"half":False,"damageType":"psychic"}),
    "Energy Beam":("damage",{"amount":"1d8","scales":{5:"2d8",11:"3d8",17:"4d8"},"save":"dex","range":90,"half":False,"damageType":"acidColdFireLightningOrThunder"}),
    "Mystic Hand":("task",{"task":"interactWithUnattendedObject","carryLb":10,"range":30}),
    "Mind Meld":("task",{"task":"telepathicMessageAndOneMemoryChosenByTarget","range":120,"condition":"visibleWillingTargetInt2OrHigher","duration":"endOfCurrentTurn"}),
}


@cache
def selected(key,mode):
    s=catalogue()[0][key];p=powers();base=base_subject("Mystic")
    active={}
    for lv in range(1,s.limit+1):
        chosen,additional,talents=sheet(key,lv,mode)
        permitted=chosen if s.base else additional
        limit=numeric(raw_table(base,lv,"Psi Limit"))
        def include(disc,option,description,effect,mincost=0,maxcost=0,conc=None,slot="discipline",raw=None):
            if not effect or mincost>limit:return
            marker=(disc,option)
            if marker in active:return
            kind,params=effect
            r=dict(level=lv,kind=kind,name=disc+" / "+option,feature="Psionic Disciplines and Talents" if s.base else "Bonus Disciplines",discipline=disc,sourceOption=option,optionType=slot,action=action(description.lower()),resource="psi" if mincost else "",minimumPsi=mincost,maximumPsi=maxcost,clause=sha(raw or description)[:12])
            r.update(params)
            if slot=='focus':r['condition']="activeFocus:"+disc
            if conc:r['concentration']=conc
            active[marker]=r
        for disc in permitted:
            r=p[disc]
            include(disc,"focus",plain(r.get('focus','')),FOCI.get(disc),slot="focus")
            for m in leaf_modes(r):
                name=m['name'];cost=m.get('cost',{});text=plain(m.get('entries',[]))
                include(disc,name,text,DEFINED.get(name),cost.get('min',0),7 if name=='Psychic Blast' else cost.get('max',0),m.get('concentration'),raw=m)
        if s.base:
            for talent in talents:
                r=p[talent]
                include(talent,'talent',plain(r['entries']),TALENT_DATA.get(talent),slot="talent",raw=r)
    return tuple(active.values())


def audit():
    printed=powers();rows=[]
    for n,r in printed.items():
        if r['type']=='T':
            rows.append((n,r.get('order',''),'talent',0,0,'',str(n in TALENT_DATA),'',sha(r)));continue
        rows.append((n,r.get('order',''),'focus',0,0,'',str(n in FOCI),'',sha(r.get('focus',''))))
        for m in leaf_modes(r):
            c=m.get('cost',{});name=m['name']
            rows.append((n,r.get('order',''),name,c.get('min',0),7 if name=='Psychic Blast' else c.get('max',0),m.get('concentration',''),str(name in DEFINED),OFFICIAL_PDF if name=='Psychic Blast' else '',sha(m)))
    write('source-effects-psionic-options.csv',['学科','所属学派','操作','灵能点最低','灵能点最高','专注','具名操作','出版勘误依据','条目指纹'],rows)
    return len(rows)

