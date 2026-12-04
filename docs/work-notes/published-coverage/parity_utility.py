"""Individual source permissions for independent duties. Every result has explicit conditions."""
from itertools import product
from fractions import Fraction
from parity_profiles import profile
from body_pools import class_pack


def field_options(c):
    p=profile(c);cl=c.cls;l=c.lv
    if cl not in ("Blood Hunter","Illrigger","Pugilist","Psion"):
        from parity_other_fields import options
        return options(c)
    out=[]
    def add(feature,task,**params):out.append(dict(feature=feature,task=task,**params))
    if cl=="Blood Hunter":
        add("Hunter's Bane","checkAdvantage",ability="wis",skill="Survival",requires="trackingFeyFiendOrUndead")
        add("Hunter's Bane","checkAdvantage",ability="int",requires="recallingFeyFiendOrUndead")
        if l>=6:add("Brand of Castigation","bearing",requires="actuallyBrandedTargetOnSamePlane",permission="directionOnly",uses="oneBrandPerRest")
        if l>=9:add("Grim Psychometry","checkAdvantage",ability="int",skill="History",requires="touchingObjectOrAtPlaceWithSinisterOrTragicHistory")
        if l>=14:add("Hardened Soul","saveAdvantage",requires="charmedOrFrightened")
        if l>=3 and c.source.name=="Order of the Lycan":add("Heightened Senses","checkAdvantage",skill="Perception",requires="hearingOrSmell")
        if l>=7 and c.source.name=="Order of the Ghostslayer":add("Aether Walk","moveThroughSolid",cost="shortRest",rounds=max(1,c.prime),difficultTerrain=True,requires="notIncapacitated",endingInside="forceDamageAndShunt")
        if "Blood Curse of the Exorcist" in p["curses"]:add("Blood Curse of the Exorcist","endCondition",action="bonus",cost="maledict",range=30,conditions=("charmed","frightened","possessed"))
    if cl=="Pugilist":
        if l>=2:
            number,die=class_pack(c)["fists"]
            add("Swagger Streak","addToFailedCheck",abilities=("str","dex","con","cha"),number=number,die=die,faces=(number,die),pool="moxie",onSuccess="spend",onFailure="refundAndLockUntilRest")
        if l>=10:
            add("Herculean","carryLiftJump",strengthMultiplierForLoad=2,jumpMultiplier=2)
            add("Shake It Off","endOwnCondition",at="startOfOwnTurn",cost="longRestOrOneExhaustion",
                conditions=("blinded","charmed","deafened","exhaustionOne","frightened","paralyzed","poisoned","restrained","stunned"))
        if l>=14:add("Unbreakable","saveAdvantageAndFailedReroll",advantage=("str","dex","con"),reroll="anyFailedSave",cost="oneMoxieForReroll")
    if cl=="Illrigger":
        add("Forked Tongue","language",alwaysReadWrite="Infernal",otherCount=2+int(l>=9)+int(l>=3 and c.source.name=="Hellspeaker"),
            additionalCanRead=bool(l>=3 and c.source.name=="Architect of Ruin"),replace="oneKnownNameAfterLongRest")
        if l>=9:add("Forked Tongue","checkAdvantage",skill="Insight",requires="ascertainIntentionsOrSincerity")
        if p["mastery"]=="Inexorable":add("Inexorable","situationalSaveModifier",amount="min(5,actualHostilesWithin5)")
        if l>=10:add("Blood Price","addToFailedSave",die=10,pool="remainingOwnHitDice",consumeEvenOnFailure=True)
        if l>=6:add("Infernal Conduit","singleTargetHeal",reach=5,action="main",dice=class_pack(c)["conduit"],die=10,
                    cost="longRestPoolAndEqualUnreducibleNecroticSelfDamage",willingCanFail=True)
        if "Conflagrant Channel" in p["boons"]:add("Conflagrant Channel","selfTeleport",action="bonus",feet=60,requires="visibleUnoccupiedDestination",cost="unplacedSeal",share="oneActiveBoonPerTurn")
        if "Hellsight" in p["boons"]:add("Hellsight","trueSight",action="main",feet=60,minutes=60,cost="unplacedSeal",share="oneActiveBoonPerTurn")
        if "Abating Seal" in p["boons"]:add("Abating Seal","preventAllyDamage",reach=30,action="reaction",requires="visibleCreatureCausedDamage",dice=1,die=10,flat=l//2,cost="oneUnplacedSeal")
        if "Red Cant" in p["boons"]:add("Red Cant","abilityCheckFloor",ability="cha",face=10,cost="unplacedSeal",share="oneActiveBoonPerTurn")
        if "Foul Interchange" in p["boons"]:add("Foul Interchange","endCondition",action="main",range=30,cost="unplacedSeal",conditions=("blinded","charmed","dazed","deafened","frightened","paralyzed","poisoned"))
        if l>=17:add("Infernal Majesty","personalFlight",feet=60,minutes=10,action="bonus",cost="longRest")
    if cl=="Psion":
        add("Telepathic Connection","twoWayTelepathy",feet=60 if l>=6 and c.source.name=="Telepath" else 30,
            extension="10*actualEnergyDie",minutes=60,cost="bonus; first roll free per long rest, then one die")
        add("Subtle Telekinesis","manipulateUnattendedObject",spell="Mage Hand",invisible=True,somatic=False,action="main",feet=60 if c.source.name=="Psykinetic" and l>=3 else 30,
            pounds=20 if c.source.name=="Psykinetic" and l>=3 else 10)
        add("Psionic Spellcasting","classSpellComponents",requires="actuallyPreparedPsionSpell",remove=("verbal","unpricedUnconsumedMaterial"),
            retain=("somatic","consumedMaterial","pricedMaterial"))
        for action,n in (("Search","Expanded Awareness"),("Study","Observant Mind"),("Influence","Devilish Tongue")):
            if n in p["disciplines"]:add(n,"addToActionCheck",action=action,die=class_pack(c)["energy"][1],pool="psionicEnergy",
                                       declare="whenTakingAction",spend="onlyIfOriginalFailureBecomesSuccess",share="oneDisciplinePerTurn")
        if "Psionic Guards" in p["disciplines"]:add("Psionic Guards","endOwnCondition",at="startOfTurn",conditions=("charmed","frightened"),cost="onePsionicEnergyDie",until="startOfNextTurn")
    return tuple(out)


def carry_jump(c,*,running_start=True,medium=True):
    if c.cls!="Pugilist" or c.lv<10 or not medium:return None
    from physiology import scores
    score=scores(c.cls,c.lv,c.mode,c.feat_at)[0]
    return dict(carryPounds=score*30,liftPounds=score*60,longJumpFeet=score*(2 if running_start else 1),
                highJumpFeet=max(0,3+c.stat("str"))*(2 if running_start else 1))


def conditional_check(c,ability,action,dc,mod,*,skill=None,resource_available=True,edge=0):
    """Single check, with the honest roll before any feature. A natural 1/20 has
    no universal override on these ability checks. No second action is implied."""
    rule=profile(c)
    s=next((r for r in field_options(c) if r["task"]=="addToActionCheck" and r.get("action")==action or
            r["feature"]=="Swagger Streak" and ability in r["abilities"]),None)
    count=success=spent=lock=base=0
    d=s["die"] if s and resource_available else 1
    number=s.get("number",1) if s and resource_available else 1
    for faces in product(range(1,21),repeat=2 if edge else 1):
        face=max(faces) if edge>=0 else min(faces)
        for rolled_bonus in product(range(1,d+1),repeat=number):
            extra=sum(rolled_bonus)
            count+=1;rolled=face+mod
            if rolled>=dc:success+=1;base+=1
            elif s and resource_available and rolled+extra>=dc:success+=1;spent+=1
            elif s and resource_available and s["feature"]=="Swagger Streak":lock+=1
    return dict(ordinary=Fraction(base,count),success=Fraction(success,count),spent=Fraction(spent,count),locked=Fraction(lock,count))
