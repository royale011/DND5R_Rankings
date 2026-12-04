"""Independent post-freeze source deltas. The 593-identity baseline remains reproducible."""
from functools import cache
from collections import defaultdict
from library import catalogue,plain,write
from casting_book import mapped_level
from source_actions_parse import mapped_effect

RULES=defaultdict(list)
NATIVE="本职或官方同源条件另有实测"
def bind(key):
    def add(name,kind,**params):
        RULES[key].append((name,kind,params))
    return add
MAVERICK="Artificer/Maverick/ExploringEberron24"
BRUTE="Fighter/Brute (UA)/UAThreeSubclasses"
BIG="Ranger/Big Game Hunter/PartneredDDDoD"
DRAIN="Rogue/Magic Stealer/XUA2026MysticSubclasses"
MIND="Cleric/Mind Domain/ExploringEberron24"
MOON="Cleric/Moon Domain/TalDoreiCampaignSettingReborn"
REGRET="Monk/Warrior of Regret/GrimHollowPG24"
BARROW="Fighter/Barrow Guard/CrookedMoon24"
SPIRIT="Fighter/The Spirit-Fused/ObojimaTallGrass"
SCORN="Barbarian/Path of the Spell Scorned/CthulhuTorchlight"
FORTUNE="Rogue/Fortune Rogue/ObojimaTalesYatamon"
MASKV="Bard/College of Masks/ValdaPlayerPack2"
MASKO="Bard/College of Masks/ObojimaTallGrass"
MAL="Wizard/Malfeasant/GuideDrakkenheim"
DELIVERY="Paladin/Oath of Delivery/ObojimaTalesYatamon"

m=bind(MAVERICK)
m("Maverick Spells","castList",lists=["Artificer","Cleric","Wizard"],additionalPrepared="pb",oneCantrip=True)
m("Arcane Prototype","deploy",target="onlyMaker",refresh="long",list="ArtificerClericWizard",normalCastingTime=True,noMaterial=True,chargeTable=[[3,1,1,1],[5,2,2,3],[9,3,3,5],[13,3,4,7],[15,4,5,9],[17,4,6,11],[20,5,6,13]])
m("Tool Proficiency","task",task="halveMagicItemCraftTime",requires="legalComponentsAndDowntime")
m("Fine Tuning","spellRoll",amount="int",on="oneDamageRollOfArtificerSpell",condition="holdsTinkerTools")
m("Work in Progress","task",task="swapOneThreeListSpell",action="shortRest")
m("Final Breakthrough","task",task="swapPrototypeSameRankAtShortRest",also="ignoreClassSpeciesSpellLevelForUsingOrAttuning")
m("Variant Capstone: Improved Genius","castList",list="anySpellAtMost8",action="main",resource="long",condition="DMApprovedOptInReplacesSoulOfArtifice",noRequirements=True)
b=bind(BRUTE)
b("Brute Force","rider",amount="1d4",scales={10:"1d6",16:"1d8",20:"1d10"},on="weaponHit",condition="proficientWeapon")
b("Brutish Durability","saveMod",amount="1d6",on="eachSavingThrow",deathSaveAtLeast20="benefitOfNatural20")
b("Additional Fighting Style","choices",list="fightingStyle",additional=1,duplicate=False)
b("Devastating Critical","rider",amount="level",on="criticalWeaponHit",flat=True)
b("Survivor","heal",amount="5+con",on="startOwnTurn",condition="combatAnd0BelowHPAtMostHalf",target="self")
g=bind(BIG)
g("Bolas","control",effect="grappled",on="rangedAmmunitionHit",save="bestStrengthOrDexterity",resource="actualBolas",regenerate="wisPerLong")
g("Game Hunter","rider",on="rangedAttackHitLargeHugeOrGargantuan",amount="1d8ChosenSizeOtherwise1d4",once="twicePerTurn",changeSize="longRest")
g("Ranged Specialist","counter",against="adjacentEnemyDisadvantage",attack="rangedWeapon")
g("Improved Bolas","resource",pool="bolas",refresh="wisPlusDexPerLong")
g("Reliable Aim","reroll",on="missOneRangedWeaponAttackOwnTurn",resource="dex",once="ownTurn")
g("Finish the Hunt","damage",amount="10d10+30",action="main",resource="long",range=60,attack="automaticHitWithSpokenOrSignedQuip",onCurrentHPAtMost100="death",condition="unobscuredLargeHugeOrGargantuan")
g("Predator's Intuition","task",task="learnCurrentHP",condition="largeHugeOrGargantuanHitWithBolasOrSpecialShot")
r=bind(DRAIN)
r("Drain Magic","resource",pool="chosenExpendedSlotUpTo2",action="main",resource="short",range=5,condition="endOngoingRank1or2SpellOnWillingTarget")
r("Empower Sneak Attack","rider",amount="triggeringSpellRank*d6",damageType="force",on="nextSneakAttackUntilEndOwnNextTurn",range=30,action="reaction",resource="int",condition="witnessedLevelledSpell")
r("Disrupt Spell (Cost: 3d6)","control",effect="intSaveOrSpellFailsNoSlotLost",cost="3SneakDice",condition="targetNextCastBeforeOwnNextTurn")
r("Spell Susceptibility (Cost: 2d6)","saveDisadv",on="nextSaveAgainstSpell",cost="2SneakDice",duration="startOfOwnNextTurn")
r("Steal Resistance (Cost: 2d6)","damageType",on="remove1ResistanceAndGainForSelf",cost="2SneakDice",duration="startOfOwnNextTurn")
r("Improved Drain Magic","resource",pool="chosenExpendedSlotUpTo3",action="bonus",resource="short",condition="endOngoingRank1To3SpellOnWillingTarget")
r("Occult Shroud","cast",choices=["Nondetection"],target="self",on="finishLongRest",duration="24Hours")
r("Eldritch Implosion","counter",on="empowerSneakAttack",save="con",dc="8+pb+dex",onFail="spellDissipatesAndTargetStunnedUntilStartItsNextTurn")
q=bind(MIND)
q("Psychic Feedback","reroll",on="visibleTargetSucceedsWisSave",range=30,action="reaction",resource="channel",takeLower=True)
q("Psychic Force","spellRoll",amount="cha",on="oneTargetOfPsychicSpell",mayConvert="ownClericRadiantToPsychic")
q("Gestalt Anchor","saveMod",amount=2,stats=["int","wis","cha"],range=10,targets="selfAndAllies",nonstack=True,condition="notIncapacitated")
q("Bend Reality","saveReplace",face=20,on="allyVisibleWithin30FailsSave",resource="short")
q=bind(MOON)
q("Clarity of Catha","saveAdv",stats=["wis"],on="otherOrSelfVisibleSaveWithin30",action="reaction",resource="pb",refresh="long")
q("Channel Divinity: Blessing of the Full Moon","attackAdv",on="twoAlliesEngagedSameTarget",action="main",range=30,resource="channel",duration="10Minutes",alternative="watchfulMoonTrackForHour")
q("Channel Divinity: Mind of Two Moons","concentration",maximum=2,resource="channel",condition="bothActiveSpellsOnDomainList",save="disadvantageLoseBothIfFailed")
q("Eclipse of Ill Omen","saveDisadv",radius=60,targets="eachNotExemptedAtActivation",action="bonus",requiresConcentration=True,duration="1Minute",canCombine="mindOfTwoMoons",resource="long")
q=bind(REGRET)
q("Shade of Regret","deploy",actor="shade",resource="oneFocus",action="freeOnceOwnTurn",range=10,duration="endOfOwnNextTurn",command="bonusMove60")
q("The Road Not Traveled","move",ally=True,action="dashInsteadOfMove",range=60,destination="existingShade")
q("Aid Not Given","heal",amount="martialArtsDie+wis",action="bonus",target="touchedCreature",range=5,origin="selfOrExistingShade",resource="",alternative="BAHelp")
q("Crushing Guilt","damage",amount="3*martialArtsDie",save="wis",half=True,damageType="psychic",radius=20,resource="threeFocus",origin="selfOrExistingShade",onFail="prone")
q("Relive the Past","bonusAttack",count=1,condition="flurryAndActiveShade",origin="shade")
q=bind(BARROW)
q("Death Knight","reduce",amount="draugrDie+con",action="reaction",resource="draugr",also="competingMountAndGrappleOptions",poolTable=[[3,6,4],[5,8,6],[9,8,8],[11,10,8],[13,10,10],[17,12,12]])
q("Siphoning Souls","skillDie",amount="draugrDie",on="anyAbilityCheck",resource="draugr",recover="oneSRorNonConstructUndeadDiesWithin30Reaction")
q("Grave Lord","resist",types=["triggerDamageType"],condition="usingGraveGuard")
q("Might of the Necropolis","resource",pool="draugr",recoverTo=3,on="rollInitiative")
q=bind(SPIRIT)
q("Channel Essence","rider",amount="1d6",on="weaponHit",resource="oneEssenceDie",fullRecovery="short",alternative="addDieToAttackBeforeEffects")
q("Object Channeling","choices",list="oneLockedChannelingOption",resource="short")
q("Spirit Battery","task",task="powerFirstAgeMachine",spell="Jolt",duration="1Hour")
q("Improvised Armor","ac",value="essenceDie",on="incomingHit",action="reaction",resource="oneEssenceDie")
q("Backup Battery","resource",pool="secondWind",additional=1,onLowHP="mayUseWithoutAction")
q=bind(SCORN)
q("Instinctual Divination","skillReplace",skills=["Arcana","Religion"],replacement="wisSurvival",condition="StudyAction")
q("Spell Hammer","rider",on="firstStrengthHitPerTurnDuringRage",amount="2*rageDamage",condition="rage",ifLegendarySpellcastingOrSummoned="3*rageDamage")
q("Spell Shield","saveMod",amount="rageDamage",on="savesAgainstSpells",range=30,targets="selfAndAllies",condition="rage")
q("Sunder the Weave","cast",choices=["Counterspell"],resource="short",condition="rage",ignoreComponents=True,also="moveAndOneWeaponAttackAsSameReaction")
q("Bolstering Howl","reduce",factor=.5,action="reaction",on="selfOrOtherCanHearTakesDamage",duration="throughEndOfCurrentTurnSameType")
q("Dimensional Duel","cast",choices=["Banishment"],resource="sourceCharge",condition="rage",on="activateOrBonus",targets=3,concentrationAllowed=True)
q=bind(FORTUNE)
q("Beyond Coincidence","skillReplace",on="anyCheckBeforeRolling",replacement="pureChaExpertiseLuckCheck",resource="fortuneDice",capacity="ceilHalfLevel",refresh="long",noModifiers=True)
q("Cup Half Full","resource",pool="fortune",on="realD20TestNatural20Within60",recover=1)
q("Lucky Strike","attackReplace",roll="pureChaExpertiseLuckCheck",resource="fortuneDie",onHit="qualifiesForSneakOnce")
q("Boon of Fortuity","saveDCReplace",on="beforeAnySaveOnVisibleCreatureEffect",storedD20=2,once="turn",source="rolledLongRest")
q("The Skin of Your Teeth","reduce",replaceWith="storedFortuityRoll",on="selfOrAllyWithin60TakesAtMost100",charge="sameFortuityRollPool",storedAtLongRest=3)
q=bind(MASKV)
q("Persona Masks","choices",list="personaMasks",count=3,scales={6:4,14:5},equipped=1,change="oneEachLongRest",equipAction="bonus")
q("Virtuoso Skill","skillReplace",on="nonCharismaD20TestBeforeRolling",replacement="cha",resource="cha",once="turn")
q("Master of Many Faces","choices",list="canWearTwoOwnedMasksAtOnce",count=2)
q=bind(MASKO)
q("Copycat","cast",choices=["Alter Self"],mode="changeAppearance",resource="inspire",requiresSeenHumanoid=True,concentration=False,temp=5,endsIfTempSpent=True)
q("Tools of Performance","choices",list="ObojimaTheatreMasks",count=2,scales={7:3,11:4,15:5},change="duringLearningNewMask",equipAction="mainOrBonus")
q("Many-Masked Performance","control",effect="oneChosenCharmedFrightenedOrUnconscious",save="wis",range=60,targets="level",setup="1MinutePerformanceAndHears",resource="long")
q("Gift of Theatre","task",task="lendOwnedMask",action="main",resource="short",range=5,duration="1Minute")
q=bind(MAL)
q("Anomalous Materials","resource",pool="safeContaminatedCasts",uses="pb",refresh="long",condition="actualDeleriumMaterialStillPresent",also="doesNotConsumeMaterial")
q("Forbidden Study","spellbook",source="oneAdditionalContaminatedSpellPerLevel",prepareNormally=True)
q("Increased Threshold","saveTraining",choices=["con"],count=1,also="necroticResistanceAndHalfSymptomLevel")
q("Contaminated Casting","spellUpcast",cost="1ContaminationEachAddedRank",condition="notContaminatedSpellAndNoHigherThanHighestSlot")
q("Expel Contaminants","task",task="reduceContamination",amount="halfPb",on="longRest")
q("Apotheosis in Flesh","form",condition="actualMonstrousTransformationDMDetermines",control="1Minute",revert="24HoursUnlessDeadAndAcquireMadness")
q=bind(DELIVERY)
q("Courier's Seal","task",task="knowLocation",action="onHitOrBonusTouchObject",resource="channel",duration="1HourSamePlane")
q("Aura of Deliverance","reduce",amount="max1Cha",on="opportunityHitOnSelfOrAllyInAura",also="penalizeOAAttackBySameAmount")
q("Brigade's Bond","rider",amount="1d8",damageType="radiant",on="divineSmiteWithAllyAdjacent")
q("Brigade's Bond","cast",choices=["Scrying"],action="main",resource="endExistingSeal",condition="targetAlreadyStamped",save="automaticFail",noComponents=True)

@cache
def effects(key,level):
    s=catalogue()[0][key];owner=s.mapped or key
    if not RULES.get(owner):return ()
    use=catalogue()[0][owner]
    raw={};rows=[]
    for lv,f in use.features:raw.setdefault(f['name'],lv)
    for n,kind,p in RULES[owner]:
        if n not in raw:raise KeyError((owner,n))
        gate=10 if s.mapped and raw[n]==6 else mapped_level(s,raw[n],n)
        if not gate<=level<=s.limit:continue
        row=dict(name=n,kind=kind,level=gate,deltaOwner=owner,**p)
        if s.mapped:
            row=mapped_effect(row)
            if not row:continue
        rows.append(row)
    return tuple(rows)


def maverick_prepared(c,loadout):
    """Add exactly PB flexible preparations at the legal slot rank to a real card."""
    if c.key!=MAVERICK or c.lv<3:return loadout
    from dpr.resource_matrix.model import spell_data
    chosen,always,free,expanded,book,can,once=loadout
    # Cover different printed uses. No repeated copies of a spell already prepared.
    support=("Healing Word","Shield","Web","Pass without Trace","Counterspell","Revivify","Spirit Guardians","Dimension Door","Wall of Force","Heal","Fly","Misty Step","Clairvoyance","Dispel Magic","Scrying","Fireball","Detect Thoughts","Aid","Bless","Augury","Detect Magic")
    pressure=("Shield","Healing Word","Web","Fireball","Counterspell","Spirit Guardians","Misty Step","Wall of Force","Dimension Door","Revivify","Fly","Aid","Dispel Magic","Detect Thoughts","Bless","Mirror Image")
    allowed={"Cleric","Artificer","Wizard"}
    shelf=spell_data();level=max((i for i,n in enumerate(c.slots,1) if n),default=0)
    already=set(chosen)|set(always)|set(free)
    order=pressure if str(c.variant) in ('战斗卡','damage') else support
    eligible=[n for n in order if n in shelf and shelf[n][1]&allowed and 0<shelf[n][0]['level']<=level and n not in already]
    if len(eligible)<c.prof:
        eligible.extend(n for n in sorted(shelf) if n not in already|set(eligible) and shelf[n][1]&allowed and 0<shelf[n][0]['level']<=level)
    return (tuple(dict.fromkeys((*chosen,*eligible[:c.prof]))),always,free,expanded,book,can,once)


def prototype_loadout(level,known=()):
    if level<3:return ()
    from dpr.resource_matrix.model import spell_data
    rows=RULES[MAVERICK][1][2]['chargeTable'];_,count,highest,budget=max(r for r in rows if r[0]<=level)
    order=("Heal","Wall of Force","Dimension Door","Revivify","Fireball","Web","Healing Word","Dispel Magic","Detect Thoughts","Shield","Aid","Bless","Detect Magic","Cure Wounds")
    data=spell_data();out=[]
    for n in order:
        r,owners=data[n];rank=r['level']
        if rank>highest or rank>budget or len(out)>=count or not owners&{"Artificer","Cleric","Wizard"}:continue
        # Duplicating a known spell is legal, but under finite charges a
        # different equipped option has priority at the same rank.
        if n in known and rank>1:continue
        out.append((n,rank));budget-=rank
    return tuple(out)

def export():
    ss=catalogue()[0]
    keys=[k for k,s in ss.items() if (s.mapped or k) in RULES]
    rows=[]
    for k in keys:
        s=ss[k]
        for n,kind,p in RULES[s.mapped or k]:
            e=next((x for x in effects(k,s.limit) if x['name']==n and x['kind']==kind),None)
            if e:rows.append((k,s.source,e['level'],n,kind,str(p)))
    write('source-effects-delta.csv',['身份','来源','实际生效级','特性','操作','资源和门槛'],rows)
    monster_criteria()
    return sorted(keys)

def monster_criteria():
    import json,gzip
    from library import ROOT,HERE,DATA,load
    raw=json.loads(gzip.decompress((ROOT/'tmp/tier-adventure-days/world.json.gz').read_bytes()))
    out=printed_target_sizes(raw)
    (HERE/'source-effects-target-sizes.json').write_text(json.dumps(out,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n','utf-8')

def printed_target_sizes(raw):
    from library import DATA,load
    ids={n for n in raw['monsters']}
    options=defaultdict(list)
    for f in sorted((DATA/'bestiary').glob('bestiary-*.json')):
        for m in load(f).get('monster',()):
            if m.get('name') not in ids or not m.get('size'):continue
            options[m['name']].append(m)
    out={}
    for name,stat in raw['monsters'].items():
        versions=options[name]
        if not versions:continue
        chosen=next((v for v in versions if v['source'].casefold()==str(stat.get('source','')).casefold()),None)
        if chosen is None:chosen=next((v for v in versions if v['source']=='XMM'),versions[0])
        out[name]={'size':chosen['size'],'source':chosen['source'],'spellcaster':bool(chosen.get('spellcasting')),'legendary':bool(chosen.get('legendary'))}
    return out
if __name__=='__main__':print(export())

