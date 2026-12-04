"""Typed, level-qualified operations from KT-CLL pp. 86–97; no DDB errata are inferred."""
from collections import defaultdict
from functools import cache
import json
from warlord_source import BOOK,DDB,DDB_EIGHT,KCLL,OLD,HERE,edition,forms,identity,die_table,hashobj,write,compare

RULES=defaultdict(list)
def own(short):
    return lambda feature,kind,**p:RULES[short].append((feature,kind,p))
b=own('')
b('Battlefield Presence','grantAttack',action='replaceOneOwnAttack',target='willingFriendlySeesOrHears',when='nextRecipientOwnAttackAction',expiry='beginGiverNextTurn',cap='onePerRecipientPerRound',replaces='source_actionsPriorWarlordBase')
b('Leadership Dice','resource',pool='lead',refresh='short',uses='table:Leadership Dice',die='table:Leadership Die Size',limits={2:1,6:2,11:3,17:4})
b('Leadership Dice','rider',option='Rallying Mark',action='bonus',range=60,resource='oneToLimitLeadershipDice',trigger='nextAllyDamageToMarkedHostile',amount='spentDice',alsoHeal='attackerForSameRoll',expiry='beginGiverNextTurn')
b('Leadership Dice','move',option='Urgent Orders',action='bonus',range=60,resource='oneToLimitLeadershipDice',target='allySeesOrHears',usesRecipientReaction=True,feet='minSpeed30',temp='spentDice',noOA=True)
b('Leadership Dice','help',option='Helpful Word',action='bonus',resource='oneLeadershipDie',attackTargetRange=30,condition='allySeesOrHears')
b("Warlord's Expertise",'trainedOrExpert',skills=['Investigation','Insight','Intimidation','Persuasion'],choose=1)
b('Extra Attack','attacks',count=2,condition='takeAttackAction')
b('Prepare for Battle','temp',action='oneMinute',target='upTo5IncludingSelf',resource='oneToLimitLeadershipDice',amount='sameSumPerRecipient',actualHitDice='eachMaySpendUpToDiceSpent',expires='giversNextRest')
b('Press the Attack','heal',option='Boost Morale',trigger='firstAllyActuallyGainsRallyHP',action='reaction',resource='oneLeadershipDie',amount='sameRallyHeal',range=60,rangeOrigin='attacker',target='anotherCreature')
b('Press the Attack','move',option='Coordinated Movements',on='urgentOrders',targets='oneExtraPerExtraDieSpent',requiresRecipientReaction=True)
b('Press the Attack','teamDie',option='Expert Instructions',on='ownHelpRecipientD20RolledBeforeOutcome',resource='oneLeadershipDie',action='reaction',amount='leadDie')
b("Warlord's Intuition",'skillReplace',on='beforeProficientCheck',face='level',resource='long')
b('Shift the Field','move',target='upTo5FriendlySeeingOrHearing',action='main',resource='oneLeadershipDie',feet='halfEachSpeed',noOA=True)
b('Unbreakable Will','immune',conditions=['frightened','charmed'])
b('Tireless Leader','alternativeResource',die=4,only=['Rallying Mark','Urgent Orders','Helpful Word','Prepare for Battle'],earnedDemoralization=False)
q=own('Dancer')
q("Dancer's Grace",'armorFormula',base=10,add=['dex','cha'],condition='noArmorNoShield')
q("Dancer's Grace",'trainedOrExpert',skills=['Performance'],choose=1)
q('Graceful Entrance','initiative',add='cha',on='initiativeIfNotSurprisedAlsoMoveHalfSpeed',afterMove='selfAndCreaturesWithin5GainChaTemp')
q('Bewildering Steps','reduceAttack',option='Distract',action='bonus',range=30,resource='leadDie',on='chosenCreatureAttacksSomeoneElseWithDancerWithinItsAttackRange',ends='startGiverNextTurn',KRDAlternativeEnds='startTargetNextTurn')
q("Dancer's Dodge",'waiveOneDie',condition='takeDodgeWhileNoArmorNoShield',choices=['Distract','Helpful Word','Urgent Orders','Rallying Mark'],effectAsIf=1,bonusStillRequired=True)
q("Dancer's Dodge",'grantAttack',condition='takeDodge',resource='oneLeadershipDiePerGrantUpToLimit',cap='onePerRecipientPerRound',received='nextOwnAttackActionBeforeGiverNextTurn')
q('Battlefield Grace','recover',pool='lead',quantity=1,trigger='creatureMissesOwnAC',max='onePerGiverTurnInterval',moveFeet=5,avoidOA='KRDyesPrintDoesNotExplicitlySpecify')
q('Whirling Thorns','bonusAttack',count=1,action='bonus',requires='heldLightMeleeWeapon',eachExtra='oneLeadershipDieDifferentTargetWithinReach',ifDodged='oneExtraDistinctTargetWithoutDie')
q('Furious Tempo','rider',amount='cha',on='ownOrBattlefieldPresenceGrantedAttackDamage',recipient='actualAttacker')
q('Evasion','evasion',stat='dex',condition='saveForHalfDamage',succeed=0,fail=.5)
q('Elegant Exchange','redirect',action='reaction',range=15,condition='willingOtherCreatureTargetedByDamagingSpellAttackOrTargetedEffect',moveTarget=5,newTarget='Dancer',excludes='untargetedAreaDamage')
q=own('Dreadlord')
q('Dreadlord Proficiency','armor',training=['heavy'],skill='Intimidation')
q('Unapproachable','attackDisadv',on='firstHostileFirstAttackOnAllyWithin30AfterInitiative',max='oncePerCombat')
q('Demoralization Dice','resource',pool='demoralization',on='actuallySpendOneLeadershipDie',gain=1,faces='sameAsLead',expireAfterIdleSeconds=60,freeSubstitutesGrantZero=True)
q('Demoralization Dice','rider',option='Make it Excruciating',action='reaction',range=30,resource='oneToLeadLimitDemoralizationDice',trigger='targetTakesAllyWeaponAttackDamage',amount='sumSpentDiceSameType',upgradeRangeAt15=60)
q('Demoralization Dice','reduceAttack',option="Don't Touch That",action='reaction',range=30,resource='oneDemoralizationDie',on='allyIsAttacked',amount='oneDie',upgradeRangeAt15=60)
q('Demoralization Dice','forceMovement',option='Are You Sure?',action='reaction',range=5,resource='oneToLeadLimitDemoralizationDice',on='creatureFinishesTurn',save='wis',dc='8+cha+pb',usesTargetReaction=True,feet='10PerDie',autoPass='fearImmune',upgradeRangeAt15=10)
q('Iron Mask','skillDisadv',on='otherCreaturesInsightAgainstSelf',also='suppressOwnFearViaExclusiveConcentration')
q('Supernatural Dread','cast',spells=['Cause Fear'],resource='leadDiceEqualSlotRankUpToLimit',slot=False,ability='cha')
q('Supernatural Dread','cast',spells=['Fear'],resource='threeLeadershipDiceAndOnceLong',ignorePerTurnLimit=True,noMaterial=True,ability='cha')
q('Punish the Weak','rider',on='firstDamageToSingleMarkedCreatureEachDistinctTurn',amount='1d8',ifFrightenedOfOwner='1d12',noActionToMark='whenTargetingWithin60',ends='targetEndsTurnBeyond60DiesOrReplacement')
q('Expanded Dominion','range',applies='threeDemoralizationChoicesOnly',ranges=[60,60,10])
q('Instinctive Flinch','attackDisadv',on='targetPassesOwnWisSaveAgainstFearOrFlee',exceptIf='fearImmune',ends='firstAttackBeforeStartOwnNextTurn')
q('Dreadful Terror','control',on='targetActuallyBecomesFrightenedOfSelf',action='free',options={'Blind Terror':2,'Paralyzing Terror':3,'Panicked Terror':'numberUnspecified'},duration='startOwnNextTurnForBlindOrParalysis',paralyzedImmunityApplies=True)
q=own('Chieftain')
q("Chieftain's Proficiency",'training',weapons=['martial'],armor=['shield'],skills=['IntimidationOrReplacementIfAlreadyProficient'])
q('Wolfpack Rush','move',on='firstAllyMovesAfterInitiative',targets='max1ChaWillingWithin20',direction='followActualPath',distance='atMostHalfEachSpeedAndWithin20OfOwner')
q('Warcry','temp',action='mainOrReplaceOneAttack',range=20,resource='leadDiceUpToLimit',amount='spentDice+max1Cha',targets='max1(1+Cha)',also='optionalOneBAStrikeDisadvUnlessLight')
q('Savage Momentum','attackAdv',on='spendLeadershipDieThenNextAttackBeforeOwnTurnEnds')
q('Reckless Assault','rider',on='dealAnyDamageWhileHoldingTHPFromOwnWarlord',amount='floor(sacrificedTHP/2)',cost='sameTHPOnly')
q('Wolfpack Tactics','rider',on='firstWeaponHitAgainstCreatureDamagedByAllySinceEndLastTurn',amount='1d12',grantedFirstAttackOnly='1d4IfOwnerDamagedSameCreature')
q('Booming Shout','control',on='whenWarcry',save='wis',condition='chooseEnemiesInRange',resource='short',effect='frightenedUntilEndTheirTurn',also='doubleMainOrdersAndWarcryRanges')
q('Bloody Victory','temp',action='reaction',trigger='ownerOrAllyKillsHostileThatDamagedOwner',resource='chaPerLong',freeWarcryDie=12)
q=own('Commander')
q('Martial Proficiency','training',armor=['heavy','shields'],weapons=['martial'])
q('Form Up!','move',on='notSurprisedAtInitiative',range=30,targets='allFriendly',feet='minEachSpeedOrMax5(5*Wis)')
q('Keen Pointer','help',action='bonus',freeIf='within5OfHelpAttackTarget',also='mayPayRallyingMarkDiceOnSameTarget')
q('On Your Feet!','heal',action='bonus',resource='oneLead',range=5,target='friendly',amount='leadDie',ifInitially0='alsoWis',proneMayStand=True)
q('Martial Advantage','rider',on='weaponHitWithConsciousAllyWithin5OfTarget',once='turn',amount='2d6')
q('Bulwark','saveAdv',on='ownerPassesSameEffectSave',range=30,targets='otherFriendly')
q('No One Left Behind!','move',on='usingOnYourFeet',feet='upToSpeedToWithin5',resistAllDuringMove=True,extraHealingPerActualOA='1d8')
q=own('Noble')
q('Destined Leader','resource',pool='lead',additionalAt=[3,9,15],training=['rapier','longsword','PersuasionOrSubstitute'])
q('Call to Arms','attackAdv',on='firstAttackOfEachChosenAllyAfterInitiative',range=60,targets='max1Cha')
q('Inspiring Leader','attackReplace',on='firstAttackOfRecipientTurnWithPresenceGranted',bonus='pb+cha',eligibility='CRBelowHalfWarlordLevelOrFewerClassLevels')
q('Charismatic Leadership','increase',amount='cha',applies=['RallyDamage','OrderTHP','HelpfulWordAttackRoll'])
q('Divine Right','cast',spells=['Command'],ability='cha',resource='leadDiceEqualRankToLimit',alsoAC='maxPlus2ChaIfNoHeavyArmorOrShield')
q('Imperative Order','grantAttack',on='UrgentOrders',pay=2,action='allyReactionInsteadOfMovement',atThree='moveAndAttack')
q('Words of Conviction','cast',spells=['Bless','Heroism'],resource='leadDiceEqualRankToLimit',noMaterial=True)
q('Inspired Zeal','rider',amount='1d4',damageType='radiant',range=30,on='eachWeaponHitByChosenCreature',includes='selfIfChosen')
q('Untouchable Presence','ward',asSpell='Sanctuary',returns='startOwnTurn',dc='8+cha+pb')
q('Grand Decree','cast',spell='Command',targets='allEligibleChosenInRange',resource='long',slot=False)
q=own('Packleader')
q('Tools of the Wild','training',weapons=['martial'],skills=['SurvivalOrSubstitute'],tools=['HerbalismOrPoisoner'])
q('Concealed Approach','skillMod',amount='wis',skills=['Stealth'],after='1MinutePreparation',targets='selfPlus5',hiddenInitiativeBonus='wisWithin30')
q("Nature's Gift",'cast',spells=['Manipulate Earth','oneDruidCantrip','Fog Cloud','Snare','oneActionRank1DruidSpell'],levelledCost='oneLead',snareAction='main',ability='wis')
q('Shroud of Nature','help',on='ownSpellActuallyObscuresSelfOrFriendly',reaction='obscuredCreatureMayHide')
q('Trackless Trails','cast',spells=['Pass without Trace'],resource='twoLeadershipDice',noMaterial=True)
q('Fleeting Strikers','rider',amount='1d10',on='firstAttackThisTurnWhileRelocatedOrObscured',battlefieldPresenceMaySubstitute='dashInsteadOfAttack')
q('Ghosts of the Wild','help',on='activePassWithoutTrace',resource='oneLeadToHideEndOwnTurnFree',grantedAttackAdvantage='spendOneLeadOrFreeIfRecipientUnderPassWithoutTrace')
q('Warlord of the Wilds','castList',list='Druid',maximumRank=4,picks=5,changes='everyLongRest',resource='leadDiceEqualRank',also='afterCastMayPayBAForOneWeaponAttack')
q=own('Paragon')
q('Martial Proficiency','training',armor=['heavy','shields'],weapons=['martial'])
q('Lead the Charge','initiative',amount='cha',alsoTHP='cha+pb')
q('Fighting Style','choose',count=1,fromOptions=['Defense','Dueling','Great Weapon Fighting','Two-Weapon Fighting'])
q('Heroic Strike','rider',on='meleeWeaponAttackWithinAttackAction',once='turn',resource='oneToLimitLeadershipDice',amount='spentDice',also='attachRallyingMark')
q('Stand Defiant','rescue',on='reducedTo0',hp='max1ChaPlusActualValueOfLeadershipDiceRolled',cost='optionalLeadUpToFriendlyWithin60',resource='short')
q('Inspired Warrior','rider',on='nextOwnDamage',pool='allyDamagesOrIsDamagedWithin30OncePerTurn',die=4,max='max1Cha',expire='endOwnNextTurn')
q('Dauntless Resolve','saveOverride',on='failedOwnSave',result='success',resource='long')
q('Invincible Legion','rescue',on='friendlyReducedTo0NotKilledOutrightSeeingOrHearing',range=60,hp=1,resource='oncePerRecipientPerLong')
q=own('Tactician')
q("Tactician's Cunning",'trained',skills=['History','Investigation'],ifAlready='chooseReplacements',skillFloor=5,requires='minuteAndProficient')
q('Battle Plans','initiative',amount='int',maySwap='oneWillingFriendlyWithin60AfterRoll')
q('Tactical Insight','control',action='bonus',range=60,check='IntInvestigationVsChaDeception',choose=['disadvNextAttack','movePenalty10IfDeviates','noReaction','freeHelpfulWordAttackAdvantage'])
q('Tactical Flexibility','actionChoice',choices=['Tactical Insight','Rallying Mark','Helpful Word','Urgent Orders'],asActionOrBonus=True)
q('Control the Field','move',on='grantMovement',hostileOption='IntSaveMoveUpTo5MayProvokeOA',flank='firstAttackBeforeEnemyMovesHasAdvantage',alliesCrossAllySpaces=True)
q('Inscrutable Mind','saveMod',stats=['int','wis','cha'],resource='oneLead',action='reaction',amount='leadDie',also='intSaveProficiency')
q('Tactical Strike','rider',amount='2d6',on='nextDamageRollBySelfOrAllyOnTargetAfterWonTacticalInsight',expires='startOwnNextTurn')
q('Advanced Orders','actionChoice',reaction='recipientOnUrgentOrders',choices=['Use an Object','Search','Hide','Dodge'],replaces='movement')
q('Multilayered Tactics','resource',on='wonTacticalInsight',effectsChosen=2)
q('Unstoppable Schemes','move',on='UrgentOrdersOrShiftField',permits='throughHostileSpacesButNotEndingInside')

def policy(raw,is_sub,adapted=True):
    return max(3,raw) if is_sub and adapted else raw
def budget(level,short='',adapted=True):
    n,faces=die_table()[level]
    if short=='Noble':
        n+=sum(level>=k for k in (3,9,15))
    return dict(count=n,faces=faces,perTurn=0 if level<2 else 1+sum(level>=k for k in (6,11,17)))
@cache
def effects(key,level,adapted=True,with_base=True):
    if not 1<=level<=20:raise ValueError(level)
    lookup={identity(s):s for s in ('',*DDB_EIGHT)}
    if key not in lookup:return ()
    short=lookup[key]
    subs=edition()[3];base=edition()[2]
    output=[]
    for owner in (['',short] if short and with_base else [short]):
        fs=base if not owner else subs
        gates={n:(lv,row) for (cl,lv,n),row in fs.items() if cl==owner}
        for n,op,params in RULES[owner]:
            if n not in gates:raise ValueError((owner,n))
            raw,f=gates[n];gate=policy(raw,bool(owner),adapted)
            if level>=gate:output.append(dict(name=n,kind=op,level=gate,printedLevel=raw,warlordBook=BOOK,warlordPresence=owner,page=f['page'],**params))
    return tuple(output)

def write_reports():
    ss=forms();_,subs,_,_=edition()
    assert set(subs)==set(DDB_EIGHT)
    ident=[]
    for k,v in ss.items():
        r=v['record'];old='Warlord/'+r['name']+'/ktw' if 'className' in r and r.get('shortName') not in ('Dancer','Dreadlord') else 'base:Warlord/ktw' if 'className' not in r else ''
        ident.append((k,r['name'],r.get('shortName',''),str(KCLL.relative_to(KCLL.parents[2])),r['page'],'DDB 公布的八子职／本职；作者 KCLL 1.0.2 代测',old,hashobj(v['features'])))
    for name in ("Gifted's Presence","Spellweaver's Presence"):
        ident.append(('Warlord/'+name+'/ktwe',name,'',str(OLD.relative_to(OLD.parents[2])),'','作者 Expanded Tactics 另册','', ''))
    write('warlord-roster.csv',['身份','名称','子职简称','规则文件','印本页','归属','旧来源对应身份','具名原文指纹'],ident)
    rows=[];access=[]
    for short in ('',*DDB_EIGHT):
        k=identity(short)
        for e in effects(k,20,with_base=False):
            action=e.get('action',e.get('on',e.get('trigger','passive')))
            rows.append((k,e['printedLevel'],e['level'],e['name'],e['kind'],e['page'],action,e.get('resource',''),str({n:v for n,v in e.items() if n not in ('name','kind','level','page','warlordPresence','warlordBook','printedLevel')})))
        for lv in range(1,21):
            b=budget(lv,short);ac=effects(k,lv)
            access.append((k,lv,b['count'],b['faces'],b['perTurn'],len(ac)))
    write('warlord-effects.csv',['身份','出版取得级','本项目取得级','特性','效果','印本页','动作或触发','代价','完整参数'],rows)
    write('warlord-levels.csv',['身份','级','每短休领导骰','骰面','一般每回合最多消耗','当级已开放操作'],access)
    old=die_table('ktw')
    write('warlord-chassis-dice.csv',['级','旧骰数','旧骰面','新骰数','新骰面','每回合限额','单骰期望差'],
          ((lv,*old[lv],*die_table()[lv],budget(lv)['perTurn'],(die_table()[lv][1]-old[lv][1])/2) for lv in range(1,21)))
    bundle={'book':BOOK,'edition':'KCLL 1.0.2','publisherRoster':DDB,'digitalWording':'notVerified','levels':{identity(k):list(effects(identity(k),20,with_base=False)) for k in ('',*DDB_EIGHT)}}
    (HERE/'warlord_rules.json').write_text(json.dumps(bundle,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n','utf8')
    print(f'{len(ss)} sources, {len(rows)} effects, {len(access)} levels',flush=True)
if __name__=='__main__':write_reports()

