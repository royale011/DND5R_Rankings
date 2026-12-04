"""一份来源身份一次评测；只重开有职业法术或具名动作可进入的题。"""
from collections import Counter,defaultdict
from dataclasses import replace
from functools import lru_cache
from fractions import Fraction as F
from itertools import product
import gzip,csv,sys
from pathlib import Path
from sourcebook import HERE,BASE,SUBS,spell_access,groups,write,feature_name
from actor import Subject,MODES,active_rules,pool,parse_num
from registry import RULES,NOTES,SAVANTS,THIRDS,EXPANDED_PICKS,EXTRA_SPELLS
from panels import *
from corpus import variants,careers
from gear import weights
from common import read,CLASSES,TIER_LEVELS,WEIGHTS,band
from dpr.resource_matrix.subclasses.adoption import weight as feat_share

PANEL=(survive_panel,rescue_panel,control_panel,anti_panel,aid_panel,mobil,recon_panel,social_panel,explore,supply,campaign)
# A spell can feed distinct tests through preparation, one surviving action or a specific target.
SPELL_AXES=(
"Shield|Armor of Agathys|Death Ward|Polymorph|Moment of Prescience|Divine Shield",
"Healing Word|Cure Wounds|Mass Healing Word|Mass Cure Wounds|Aid|Heal|Mass Heal|Power Word Heal|Holy Nova|Aura of Vitality|Life Transference|Warding Bond|Protection from Energy|Death Ward|Polymorph|Lesser Restoration|Protection from Poison|Greater Restoration|Calm Emotions|Goodberry|Fly|Rescue|Dimension Door|Teleport",
"Web|Entangle|Spike Growth|Grave Ground|Hunger of Hadar|Wall of Force|Wall of Stone|Insect Plague|Command|Hold Person|Hypnotic Pattern|Banishment|Mass Suggestion|Power Word Stun|Polymorph|Sleep|Silence|Forcecage|Hallow|Counterspell",
"Counterspell|Dispel Magic",
"Bless|Haste|Faerie Fire|Hold Person|Guiding Bolt|Shining Smite|Heroism|Calm Emotions|Heroes' Feast|Enhance Ability|Foresight",
"Misty Step|Expeditious Retreat|Jump|Longstrider|Haste|Fly|Teleport|Dimension Door|Rescue|Water Walk|Wind Walk|Polymorph",
"Speak with Animals|Clairvoyance|Speak with Dead|Scrying|Comprehend Languages|Commune with Nature|Commune|Contact Other Plane|Hindsight|Foresight|Enhance Ability|Moment of Prescience|Find Familiar|Polymorph",
"Enhance Ability|Foresight|Zone of Truth|Suggestion|Mass Suggestion|Tongues|Comprehend Languages",
"Enhance Ability|Foresight|Pass without Trace|Dimension Door|Teleport|Transport via Plants|Knock",
"Purify Food and Drink|Create Food and Water|Create or Destroy Water|Goodberry|Cure Wounds|Shield|Fabricate|Creation|Mending|Enhance Ability",
"Sending|Teleport|Teleportation Circle|Transport via Plants|Word of Recall|Plane Shift|Gate|Revivify|Raise Dead|Resurrection|True Resurrection|Reincarnate|Healing Word|Knock|Foresight|Enhance Ability")
SPELL_AXES=tuple(frozenset(s.split("|")) for s in SPELL_AXES)
SPELL_AXES=tuple(choices|{2:{"Magnify Gravity","Gravity Sinkhole","Temporal Shunt"},
                          3:{"Temporal Shunt"},4:{"Gift of Alacrity"}}.get(i,set()) for i,choices in enumerate(SPELL_AXES))
OPS={
"ac":(0,),"armor":(0,),"hp":(0,),"temp":(0,),"ward":(0,),"selfheal":(0,),"reactarmor":(0,),"physicalresist":(0,),"attackdisadv":(0,),"negate":(0,),"reduce":(0,),
"saveprof":(0,),"saveadv":(0,),"saveimmune":(0,),"savebonus":(0,),"savefloor":(0,),"savedie":(0,),
"wake":(1,),"treat":(1,),"healingmod":(1,),"guard":(1,),"restore":(1,),"stop":(2,),"dispel":(3,),"interrupt":(3,),
"teamsave":(4,),"teamhit":(4,),"teamcheck":(4,),"initiative":(4,),"extraattack":(2,3),
"speed":(1,5,10),"flight":(1,5,10),"teleport":(1,5,10),"dash":(1,5,10),"terrain":(5,),"carry":(1,5),
"witness":(6,),"tongues":(7,),"stealth":(8,),"craft":(9,),"messages":(10,),"journey":(10,),"revive":(10,),
"skilladv":(6,7,8,9,10),"skillfloor":(6,7,8,9,10),"skilldie":(6,7,8,9,10),"skillmod":(6,7,8,9,10),"expert":(6,7,8,9,10),"proficient":(6,7,8,9,10),
"case":()}
ALL_SKILLS={"Investigation":(6,),"Perception":(6,),"Athletics":(10,),"Persuasion":(7,10),"Intimidation":(7,),"Survival":(8,9,10),"Stealth":(8,),"Sleight":(8,10)}
def affected(c):
    affected=set()
    for op,rows in c.rules.items():
        if op not in OPS:raise ValueError((c.key,op))
        if op.startswith("skill") or op in ("proficient","expert"):
            for _,v in rows:
                for sk in v.split("/")[0].split(","):affected.update(ALL_SKILLS.get(sk,()))
        else:affected.update(OPS[op])
    a,f,_,books=c.extra
    changed=set().union(a,f,books,set(c.known)^set(Card(c.cls,c.lv,variant=c.variant).known))
    if c.spec.file_class=="deathknight":affected.update((0,1,4))
    if c.spec.short=="Genie" and c.lv>=17 and c.invest:affected.update(range(11))
    if c.cls=="Fighter" and c.spec.short in ("Psi Warrior","Arcane Archer","Eldritch Knight"):affected.update(range(11))
    if "Wish" in changed or c.key in THIRDS:affected.update(range(11))
    else:affected.update(i for i,v in enumerate(SPELL_AXES) if changed&v)
    return affected


@lru_cache(None)
def career_weights(key,lv):
    spec=SUBS[key];cls=spec.cls;prev=F(0);extra=[]
    checkpoints=(4,6,8,12) if spec.short=="Eldritch Knight" else (4,8,10,12) if spec.short=="Arcane Trickster" else (4,8,12,16)
    for gate in checkpoints:
        if lv<gate:break
        current=F(str(feat_share(cls,gate,spec)))
        if current>prev:extra.append(("·塑能"+str(gate),current-prev))
        prev=current
    return tuple((tag+s,a*b) for tag,a in careers(cls,lv) for s,b in [("",1-prev),*extra])


def adjust(c,axis,values):
    vals=list(values);t=c.t-1;dc=DC[t]
    def boom(i,p,label):
        if p>vals[i].p:vals[i]=R(p,label)
    if c.spec.short=="Chronurgy":
        if axis==4 and c.ready and c.base_access("Gift of Alacrity"):
            one=chance(dc,dc-11,die=8)
            boom(2,F(1,2)+(one-F(1,2))/3,"Gift of Alacrity，事前触碰一名值守者")
        if axis==3 and c.base_access("Temporal Shunt"):
            boom(0,1-check(c.dc,ENEMY[t]),"Temporal Shunt，在一百二十尺内看到对方开始施法，成分不作额外前提")
    if axis==1:
        if c.rule("guard"):
            needed=(4,6,12,20)[t];move=transfer(c,(35,50,70,90)[t]).p
            for name,value in c.rule("guard"):
                q=sum(p for x,p in pool(c,value) if x>=needed)
                boom(1,(q+move)/2,name)
        cond=("poison","paralysis","charm","stun")[t]
        for name,v in c.rule("restore"):
            if cond in v.split(","):boom(2,ONE,name)
    if axis==3:
        for n,v in c.rule("dispel"):
            for i,rank in ((1,(1,3,5,7)[t]),(2,min(9,(1,3,5,7)[t]+2))):
                if c.base_access("Dispel Magic"):
                    p=ONE if c.rank>=rank else check(10+rank,c.prime+(c.prof if v=="prof" else 0))
                    if v=="adv":p=adv(p)
                    boom(i,p,n)
        for n,v in c.rule("interrupt"):
            p=1-check(c.dc,ENEMY[t]);boom(0,p*(F(1,2) if t>=2 and v=="components" else ONE),n)
    if axis==4:
        for n,v in c.rule("teamhit"):
            p=F(1,2)
            if v=="adv":q=adv(p)
            elif v=="melee":q=(adv(p)+p)/2
            elif v=="next":q=p+(1-p)*any_hit(hit(c,c.prof+c.prime)[0],c.attacks)/2
            elif v.startswith("d"):q=chance(dc,dc-11,die=int(v[1:]))
            else:q=attack_chance(dc,dc-11+parse_num(c,v))
            boom(0,q,n)
        if c.rule("teamsave") or c.spec.short in ("Diviner","Chronurgy"):
            ps=[]
            for near,panic in product((True,False),repeat=2):
                normal=assist_save(c,near,panic)
                ps.append(c.team_save(dc,dc-11+(c.aura if near or c.lv>=18 else 0),near,panic,normal.p,
                    bless=bool(c.access("Bless")),die=c.bi,counter=panic and c.cls=="Bard" and c.lv>=7))
            boom(1,sum(ps)/4,"／".join(n for n,_ in c.rule("teamsave")) or "已提前保留的骰与反应")
        for n,v in c.rule("initiative"):
            targets,kind=v.split("/")
            one=F(3,4) if kind=="adv" else chance(dc,dc-11,die=int(kind[1:])) if kind.startswith("d") else check(dc,dc-11+parse_num(c,kind))
            boom(2,F(1,2)+(one-F(1,2))*F(min(int(targets),3),3),n)
        for n,v in c.rule("teamcheck"):
            size=parse_num(c,v)
            boom(3,chance(dc,dc-11+c.genius,guidance=c.cls in ("Cleric","Druid","Warlock","Artificer"),die=max(c.bi,size)),n)
    if axis==5 and (c.rule("terrain") or c.rule("flight")) and t:
        dist,n=fast_distance(c);low=(30,45,60,60)[t];high=(45,60,80,100)[t]
        forms={v.rstrip("!") for _,v in c.rule("terrain") if c.ready or not v.endswith("!")}
        reach=max((int(v.rstrip("!")) for _,v in c.rule("flight") if c.ready or not v.endswith("!")),default=0)
        terrain=ONE if reach>=30 or "flight" in forms and not c.rule("flight") else F(len(forms&{"swim","climb"}),2)
        boom(0,(F(int(dist>=low)+int(dist>=high),2)+terrain)/2,"越过水面或陡壁后保留动作")
    if axis==6:
        # A/D keep the original investigation's three-document resource budget.
        for i,sk,attr,goal in ((0,"Perception","wis",(12,15,17,19)[t]),(3,"Investigation","int",(15,20,22,24)[t])):
            for s in c.skill_options(sk,attr,goal,c.mod(sk,attr),10 if c.cls=="Rogue" and c.lv>=7 and c.trained(sk) else 1,0,c.ready or i==3):
                boom(i,s.p,s.why)
        tests=(("Speak with Animals",),("Clairvoyance",),("Speak with Dead",),("Scrying",))[t]
        for n in tests:
            if n in c.extra[0]|c.extra[1] or n in c.known and n not in Card(c.cls,c.lv,variant=c.variant).known:
                boom(1,ONE,n)
        permissions=(("Comprehend Languages",),("Comprehend Languages",),("Commune with Nature","Commune"),("Hindsight",))[t]
        for n in permissions:
            if n in c.extra[0]|c.extra[1] or n in c.extra[3] and c.base_access(n):boom(2,ONE,n)
        for name,v in c.rule("witness"):
            allowed,task=v.split("/")
            if str(c.t) in allowed:boom(int(task),ONE,name)
    if axis==7:
        for name,v in c.rule("tongues"):
            # An ally must both speak and understand. A one-way effect earns only the written/representative alternative.
            p=skill(c,"Persuasion","cha",dc,allowed=False).p
            boom(3,p if v=="two" else p/2,name)
    if axis==8:
        for name,v in c.rule("stealth"):
            plain=check(dc,c.mod("Stealth","dex"),10 if c.cls=="Rogue" and c.lv>=7 else 1)
            own=ONE if v=="silent" else adv(plain)
            others=check(dc,0)
            for idx,required in ((0,2),(1,4)):boom(idx,team_prob([own,others,others,others],required),name)
    if axis==9:
        for name,v in c.rule("craft"):
            if v=="food":boom(0,ONE,name)
            if v=="water":boom(1,ONE,name)
            if v=="repair":boom(3,ONE,name)
            if v=="tools":
                # Four equal subcommissions: two distinct scrolls, whole gate, then rope/tool.
                scroll=sum(bool(c.base_access(n)) for n in ("Cure Wounds","Shield"))
                gate=bool(c.access("Fabricate"));boom(2,F(scroll+gate+1,4),name)
    if axis==10:
        for name,v in c.rule("messages"):
            if v=="far":boom(0,ONE,name)
        for name,v in c.rule("journey"):
            if t==0:continue
            if v=="planar":boom(1,(F(1,2) if t==2 else F(2,3)) if t>=2 else Z,name)
            elif v=="world":boom(1,(ONE,F(1,2),F(1,3))[t-1],name)
        for name,v in c.rule("revive"):
            if str(c.t) in v:boom(2,ONE,name)
    return tuple(vals)
