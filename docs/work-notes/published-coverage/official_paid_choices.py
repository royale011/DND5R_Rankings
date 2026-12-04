"""Cost a printed general/background choice on the existing card, keeping subclass grants."""
from dataclasses import dataclass,fields
from functools import cache
from fractions import Fraction as F
from official_func_controls import source
from cards import Card,STATS,ATTR,MAIN,SKILLS
from actor import Subject
from registry import THIRDS
from mechanics import R,check,adv

TACTICAL="Tactical Combatant";FEY="Fey Pact"
SHARES={"Fighter":1/8,"Rogue":1/10,"Ranger":1/16,"Bard":1/16}
FEY_CORE={"Arcana","Persuasion","Perception","Investigation","Deception","Nature"}
def intended(cls):return FEY if cls=="Bard" else TACTICAL if cls in SHARES else ""
def subclass_skills(c,op):
    if not isinstance(c,Subject):return set()
    return {s for _,v in c.rule(op) for s in v.split(",")}

@cache
def score_pair(cls,lv,feat_at,short,third):
    initial,changes=STATS[cls]
    old=list(initial);new=list(initial)
    special=bool(third and feat_at and cls!="Monk")
    for when,points in changes.items():
        if when>lv:continue
        if when==feat_at:
            points=(4 if cls=="Fighter" else 3,) if special else (ATTR.index(MAIN[cls]),)
        limit=20 if special else 24 if when==20 else 20
        for i in points:old[i]=min(limit,old[i]+1)
        for i in ((1,) if when==4 else points):new[i]=min(limit,new[i]+1)
    if cls=="Fighter" and short in ("Psi Warrior","Arcane Archer","Eldritch Knight"):
        for row in (old,new):row[3],row[4]=row[4],row[3]
    return tuple((v-10)//2 for v in old),tuple((v-10)//2 for v in new)

def project_profile(profile,purchase,*,general_four_open=False,qualified_at_four=False,
                    background_open=False,compatible_cha_con=False,new_ability_mods=None,
                    extra_proficiencies=(),extra_expertise=(),ability_projection=None):
    """Adapter for separately constructed UA/partner profiles from the same chassis.

    general_four_open excludes *every* prior investment in that specific slot.
    qualified_at_four certifies printed STR/DEX 13 when taken. External builds
    supply new_ability_mods from their real ASI ledger; complex derived-stat
    features may pass recalculated hp/ac/save/skills/dc/prime in ability_projection.
    background_open and compatible_cha_con certify a paid exchange for the actual
    origin and the same legal starting abilities, including origin-lock checks.
    """
    p={**profile};cls=p["cls"];lv=p["level"]
    if purchase!=intended(cls) or not purchase or p.get("officialPaidFeat",p.get("paidFeat")) in (TACTICAL,FEY):return p
    if purchase==TACTICAL:
        if lv<4 or not general_four_open or not qualified_at_four:return p
        if new_ability_mods is None:raise ValueError("战术斗士须提供扣除原四级位后的实际属性")
        d=[v-u for u,v in zip(p["stat"],new_ability_mods)]
        if len(d)!=6:raise ValueError("需要六项属性修正")
        p["stat"]=list(new_ability_mods);p["hp"]+=lv*d[2]
        p["save"]=[v+x for v,x in zip(p["save"],d)]
        p["skills"]=[v+d[ATTR.index(a)] for v,a in zip(p["skills"],source.SKILLS.values())]
        p["prime"]+=d[ATTR.index(MAIN[cls])];p["dc"]+=d[ATTR.index(MAIN[cls])]
        if d[1] and ability_projection is None:raise ValueError("敏捷改变时须据实际护甲重算 AC")
    else:
        if not background_open or not compatible_cha_con:return p
        base=set(SKILLS["Bard"].split());trained=set(p["trained"])
        retained=trained-base|set(extra_proficiencies)|set(extra_expertise);target=FEY_CORE|retained
        def expert(sk,old):
            if sk in extra_expertise:return True
            if lv>=2 and sk in ("Perception","Persuasion"):return True
            return lv>=9 and sk in ("Investigation","Stealth" if old or "Stealth" in retained else "Deception")
        def bonus(sk,has,old):return p["pb"]*(1+expert(sk,old)) if has else p["pb"]//2 if lv>=2 else 0
        p["skills"]=[v if sk=="Tools" else v+bonus(sk,sk in target,False)-bonus(sk,sk in trained,True)
                     for sk,v in zip(source.SKILLS,p["skills"])]
        p["trained"]=sorted(target);p["known"]=list(dict.fromkeys([*p["known"],"Guidance","Druidcraft"]))
    if ability_projection:p.update(ability_projection)
    p["officialPaidFeat"]=purchase
    if not p.get("paidFeat"):p["paidFeat"]=purchase
    return p

class Paid:
    def stat(self,attr):return self.mods[ATTR.index(attr)] if self.mods else super().stat(attr)
    def trained(self,sk):
        if self.paid!=FEY:return super().trained(sk)
        return sk in FEY_CORE|subclass_skills(self,"proficient")|subclass_skills(self,"expert")
    def expert(self,sk):
        if self.paid!=FEY:return super().expert(sk)
        sub=subclass_skills(self,"expert");retain="Stealth" in sub|subclass_skills(self,"proficient")
        return sk in sub or self.lv>=2 and sk in ("Persuasion","Perception") or self.lv>=9 and sk in ("Investigation","Stealth" if retain else "Deception")
    def base_access(self,name,ritual=False):
        if self.paid==FEY and name in ("Guidance","Druidcraft"):return "契约戏法"
        return super().base_access(name,ritual)
    def skill_options(self,sk,attr,dc,m,floor,edge,ready):
        fn=getattr(super(),"skill_options",None)
        opts=list(fn(sk,attr,dc,m,floor,edge,ready)) if fn else []
        def chance(add):
            p=check(dc,m+add,floor)
            return adv(p) if edge>0 else p*p if edge<0 else p
        if self.paid==TACTICAL:
            # One isolated check; the multi-check tests share the real pool.
            if self.cls=="Fighter" and self.lv>=2:
                p=sum(chance(a+b) for a in range(1,7) for b in range(1,11))/60
            else:p=sum(chance(a) for a in range(1,7))/6
            opts.append(R(p,"战术斗士；失败后支付补骰"))
        if self.paid==FEY:
            allow=ready and (sk not in ("Persuasion","Deception","Intimidation") or self.window==source.WINDOWS[-1])
            r=sum(chance(i) for i in range(1,5))/4 if allow else chance(0)
            if sk in ("Persuasion","Deception"):r=adv(r)
            opts.append(R(r,"妖精契约；具名技能、失败重掷与真实神导窗口"))
        return opts

@dataclass(frozen=True)
class PaidCard(Paid,Card):
    paid:str=""
    mods:tuple=()
@dataclass(frozen=True)
class PaidSubject(Paid,Subject):
    paid:str=""
    mods:tuple=()

def paid_card(c,*,occupied=(),background_open=True):
    option=intended(c.cls)
    if not option:return c
    if option==TACTICAL:
        if c.lv<4 or c.feat_at==4 or 4 in occupied or "general4" in occupied:return c
        short=c.spec.short if isinstance(c,Subject) else ""
        third=isinstance(c,Subject) and c.key in THIRDS
        before,after=score_pair(c.cls,c.lv,c.feat_at,short,third)
        if tuple(c.stat(a) for a in ATTR)!=before:raise ValueError(("需按新来源重建属性账",getattr(c,"key",c.cls),c.lv,c.variant))
        if STATS[c.cls][0][1]<13:return c
    else:
        if not background_open or "origin" in occupied or "background" in occupied:return c
        # Same 27-point creation 8/14/13/10/12/15, CHA+2 and CON+1.
        if STATS[c.cls][0]!=(8,14,14,10,12,17):raise ValueError(("需重新验证背景属性",c.cls))
        after=()
    cls=PaidSubject if isinstance(c,Subject) else PaidCard
    return cls(**{f.name:getattr(c,f.name) for f in fields(c)},paid=option,mods=after)

def paired_profile(c,**kwargs):
    alt=paid_card(c,**kwargs);p=source.profile(alt)
    if alt is not c:
        p["paidFeat"]=alt.paid
        if alt.paid==FEY:p["known"]=list(dict.fromkeys([*p["known"],"Guidance","Druidcraft"]))
    return p

@cache
def paid_seal(params,demand):
    dc,dex,cha,floor,fix,portent,studied,enhance,foresee,paid,can_guide=params
    assert not portent and fix in (0,(10,),"force"),params
    dc+=demand
    def distribution(bonus,low,edge,guided):
        out=[]
        for d in range(1,21):
            p=(2*d-1)/400 if edge else 1/20
            for g in range(1,5) if guided else (0,):out.append((dc-bonus-max(low,d)-g,p/(4 if guided else 1)))
        return tuple(out)
    def plan(first,second,guidance):
        stages=((((0,1.),) if studied else distribution(dex,1,first,False)),distribution(cha,floor,second,guidance))
        @cache
        def turn(i,feat,other,honey):
            if i==2:return 1.
            @cache
            def remedy(gap,extra,base,h,wind_used=False):
                if gap<=0:return turn(i+1,extra,base and not wind_used,h)
                opts=[0.]
                if extra:opts.append(sum(remedy(gap-d,False,base,h,wind_used) for d in range(1,7))/6)
                if base and not wind_used:
                    if fix==(10,):opts.append(sum(remedy(gap-d,extra,base,h,True) for d in range(1,11))/10)
                    elif fix=="force":opts.append(turn(i+1,extra,False,h))
                if h and i==1:opts.append(sum(w for deficit,w in stages[i] if deficit<=0))
                return max(opts)
            return sum(w*remedy(z,feat,other,honey) for z,w in stages[i])
        return turn(0,paid==TACTICAL,bool(fix),paid==FEY)
    choices=[plan(False,False,paid==FEY and can_guide)]
    if foresee:choices.append(plan(True,True,paid==FEY and can_guide))
    if enhance:choices.extend((plan(True,False,False),plan(False,True,False)))
    return max(choices)
