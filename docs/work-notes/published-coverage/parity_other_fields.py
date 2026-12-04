"""Capabilities of other printed chassis in an independent, explicitly situated duty."""
from casting_book import base_subject
from library import plain

def options(c):
    cl,l=c.cls,c.lv;rows=[]
    def add(n,task,**kw):rows.append(dict(feature=n,task=task,**kw))
    if cl=="Magus":
        if l>=5:add("Arcane Ability","addToFailedCheck",abilities=("str","dex","con","int","wis","cha"),flatAbility="int",
            additional="highestUnexpendedMagusSlot",cost="oneShortRestUseOrActuallyExpendASlotToRestore",consume="oneUse",action="none")
        if l>=6:add("Magical Recovery","restoreSlotsOnShortRest",maxCombinedLevel=(l+1)//2,maxSlot=5,cost="oneUsePerLongRest",requires="actualCompletedShortRestAndExpendedSlots")
        if l>=10:add("All-Seeing Eye","trueSight",feet=60,minutes=10,action="bonus",cost="oneEsotericEyeAndOncePerLongRest")
        if l>=15:add("Sorcerous Shielding","saveAdvantage",requires="saveAgainstSpell")
        if l>=18:add("Spell Surge","castSelectedSixthAndRecover",spell="Disintegrate",cost="longRest",restoreSlots=1,
                     restoreMaxLevel=5,requires="sixthSpellFromMagusListAndExpendedSlotToRecover",distinctFrom="Lesser Spell Surge")
    elif cl=="Monster Hunter":
        tags=("monstrosity","undead",*(("fiend",) if l>=6 else ()),*(("aberration",) if l>=13 else ()))
        add("Monster Grimoire","grimoire",types=tags,requires="subjectMatchesOwnedType")
        if l>=2:add("Studied Response","oneReactionWeaponAttack",range=60,cost="reaction",requires="visibleCreatureAnnouncesWeaponOrSpellAttack",
                    timing="beforeItsAttackRoll",refund="ifHuntersAttackMisses")
        if l>=9:add("Knowledgeable Defense","substituteIntelligenceSave",requires="actuallyCausedByGrimoireType",types=tags)
        if l>=14:add("Lair Sense","saveAdvantageAndDamageResistance",requires="creatureCausedLairActionOrRegionalEffectOrMatchingGrimoireLegendaryAction",types=tags)
        if l>=17:add("Slayer's Aid","allyReactionAttack",requires="actualStudiedResponseAndAllyCanSeeOrHear",
                     cost="allyReactionRestoredIfMissingThenImmediatelySpent",allow="oneWeaponOrUnarmedAttack",refresh="startOwnTurn")
    elif cl=="Expert Sidekick":
        add("Helpful","help",action="bonus",requires="actualAllyCanPerformRelevantTaskAndCanReceiveHelp",effect="advantage",self=False)
        if l>=6:add("Coordinated Strike","helpAttack",feet=30,rider="2d6 on the sidekick's next hit before end of this turn",requires="actuallyUsedHelpfulToAidAnAllysAttack")
        if l>=11:add("Inspiring Help","allyD20",number=2 if l>=20 else 1,die=6,cost="actuallyGiveHelp",
                     requires="namedHelpRecipient",alternative="addToDamageOfHitInsteadOfAttackRoll")
        if l>=14:add("Reliable Talent","abilityCheckFloor",face=10,requires="actualProficiencyBonusApplied")
    elif cl=="Warrior Sidekick":
        if l>=7:add("Battle Readiness","initiativeAdvantage")
        if l>=11:add("Indomitable","rerollFailedSave",uses=2 if l>=18 else 1,refresh="longRest",mustUseNewRoll=True)
    elif cl=="Spellcaster Sidekick" and l>=20:
        add("Focused Casting","concentration",damageCannotBreak=True,requires="alreadyMaintainingSpell",incapacitationStillEnds=True)
    elif cl=="Captain":
        add("Leadership","temporaryHitPoints",targets=2*c.prof,range=30,action="main",amount=l+c.stat("cha"),cost="shortRest",requires="inCombatUnderstandAndSeeOrHear")
        if l>=3:add("Valiant","passiveSaveModifier",amount=c.prof//2,requires="saveLacksProficiency")
        if l>=10:add("Aura of Courage","frightenedImmunity",radius=10,requires="captainConscious",doesNotPrevent="DreadShadowPoints")
    elif cl=="Champion":
        add("Surge of Vigour","chooseSingleBonus",choices=("Attack","Dash","Disengage","Dodge","recover"),dice=(1,8),flat=l+c.stat("con"),cost="shortRest")
        if l>=9:add("Indomitable","conditionImmunity",conditions=("charmed","frightened"),doesNotPrevent="DreadOrSorceryShadow")
    elif cl=="Scholar":
        add("Rhymes of Lore","oneAllyOrSelfD20Die",number=1,die=10 if l>=10 else 8 if l>=5 else 6,
            targets=1,feet=30,action="bonus",requires="canHearUnderstandAndHasNoLoreDie",durationRounds=10,
            pool=max(1,c.stat("int")),refresh="shortOrLong" if l>=5 else "long",canChooseAfterRoll=True,
            retainDieOnFailure=l>=10,tests=("ability","attack","save"))
        if l>=2:
            add("Cunning Mind","bonusActionCheck",abilities=("int","wis"),other="stabilize",requires="inCombat")
            add("Hands of a Healer","healingDuringShortRest",targets=2*c.prof,perActuallySpentHitDie=(1,8 if l>=9 else 6),
                requires="friendlyTargetSpentAtLeastOneHitDieAtEndOfShortRest")
    elif cl=="Messenger":
        add("Folk-Lore","doubleProficiency",ability="int",skill="Old Lore",requires="FreePeoplesTraditionalCustomsBeliefsStories",grantsProficiency=True)
        add("Tireless and Swift","addToSave",amount=l,requires="journeyFatigueSavingThrow")
        if l>=3:add("Errand Runner","halfProficiency",amount=c.prof//2,requires="checkLacksProficiency")
        if l>=5:add("Uncanny Dodge","halveAttackDamage",cost="reaction",requires="visibleAttackerHitYou")
        if l>=10:add("Tireless and Swift","removeExhaustion",amount=1,requires="completedShortRest")
    elif cl=="Treasure Hunter":
        if l>=2:add("Cunning Action","bonusAction",choices=("Dash","Disengage","Hide"),requires="inCombat")
        if l>=5:add("Uncanny Dodge","halveAttackDamage",cost="reaction",requires="visibleAttackerHitYou")
        if l>=10:add("Reliable Talent","abilityCheckFloor",face=10,requires="actualProficiencyBonusApplied")
    elif cl=="Warden":
        tags=("orc",*(("undead",) if l>=6 else ()),*(("monstrosity",) if l>=10 else ()))
        add("Shadow-Lore","checkAdvantage",ability="wis",skills=("Hunting","Perception"),requires="findingFavouredFoe",types=tags)
        add("Warded Lands","doubleProficiency",abilities=("int","wis"),requires="trainedCheckOnChosenLand",territory="Arthedain")
        add("Warded Lands","trackFacts",facts=("number","sizes","elapsedTime"),requires="trackingInChosenLand",territory="Arthedain")
        if l>=3:add("Rumour of the Earth","detectFavouredFoePresence",miles=max(1,c.stat("wis")),types=tags,
                     doubleInWardedLand=True,cost="shortRest",action="main",gives=("presence","whichTypes"))
    elif cl in ("Ranger (Revised)","Ranger (Ambuscade)"):
        add("Natural Explorer","travel",minHours=1,requires="chosenTerrain" if cl=="Ranger (Ambuscade)" else "journey",
            ordinaryForageMultiplier=2,tracking=("number","sizes","elapsedTime"),avoidGettingLost="exceptMagical")
        if cl=="Ranger (Revised)":
            add("Natural Explorer","initiativeAdvantage")
            if l>=3:add("Primeval Awareness","detectFavouredFoes",minutes=1,rangeMiles=5,concentration=True,
                         reports=("whichTypes","number","generalDirection","distanceInMiles"),requires="actuallySelectedType")
        elif l>=3:add("Primeval Awareness","detectTypes",action="main",requires="expendRangerSpellSlot",rangeMiles=1,
                      terrainMiles=6,reports=("presence",),durationMinutesPerSlot=1)
    elif cl=="Mystic":
        if l>=2:add("Telepathy","sendMessage",range=120,requires="visibleCreatureUnderstandsALanguage",sharedLanguage=False)
        if l>=2:add("Mystical Recovery","selfHeal",amount="psiPointsJustPaidOnDiscipline",cost="bonus",requires="immediatelyAfterRealPayment")
    elif cl=="Warlord":
        if l>=13:add("Warlord's Intuition","replaceD20BeforeRoll",value=l,requires="proficientAbilityCheck",cost="longRest")
    elif cl=="Gunslinger":
        add("Quick Draw","initiativeAdvantage")
        if l>=13:add("Cheat Death","returnFromZero",restore=l+1,cost="shortRest",requires="notKilledOutright")
    elif cl=="Kindred":
        add("Kindred Biology","directSunlight",damage=5,damageType="radiant",requires="startOwnTurnInDirectSunlight")
        add("Feed","restoreBloodPoint",action="bonusOrMain" if l>=5 else "main",feet=5,requires="eligibleLimitedTargetOrWillingDonorActuallySpendsHitDie",
            maxHPReduction=True,noAutomaticRestRecovery=True)
    return tuple(rows)
