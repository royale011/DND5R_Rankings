"""把逐条确认的子职特性接回底盘的相同目标、装备与准备时点。"""
from dataclasses import dataclass
from functools import lru_cache
import re
from sourcebook import SUBS,spell_access,groups,feature_name,all_features
from mechanics import *
from panels import team_prob
from registry import RULES,MODES,EXTRA_SPELLS,EXPANDED_PICKS,THIRDS,SAVANTS
from dataclasses import replace


def available_cards(c):
    if c.lv<3:return (c,)
    short=c.spec.short
    branches=range(len(groups(c.spec))) if short=="Land" and c.window==WINDOWS[3] else (c.branch,)
    change=(short in ("Armorer","Mystic Brews") and c.window in WINDOWS[2:] or short=="Transmuter" and c.window==WINDOWS[3]
            or short in ("Stars","Wild Heart") and c.ready)
    modes=MODES[c.key] if change else (c.mode,)
    return tuple(replace(c,branch=b,mode=m) if (b,m)!=(c.branch,c.mode) else c for b in branches for m in modes)


@lru_cache(None)
def gates(key):
    s=SUBS[key]
    return {r["name"]:lv for lv,r in reversed(all_features(key))}

@lru_cache(None)
def active_rules(key,lv,mode):
    table={}
    for name,op,val,choice,earliest in RULES.get(key,()):
        if lv<max(gates(key)[name],earliest) or choice and choice!=mode:continue
        table.setdefault(op,[]).append((name,val))
    return table


def parse_num(c,val):
    if "+" in val:return sum(parse_num(c,part) for part in val.split("+"))
    if "x" in val and val[0].isdigit():
        times,term=val.split("x",1)
        return int(times)*parse_num(c,term)
    if val in ("level","half","double","prime","pb","dex","wis","cha","int","str","con","ward","wild","bard","psi","maneuver"):
        return {"level":c.lv,"half":c.lv//2,"double":2*c.lv,"prime":c.prime,"pb":c.prof,"ward":2*c.lv+c.stat("int"),
                "wild":3*c.lv,"bard":c.bi,"psi":6+2*sum(c.lv>=v for v in (5,11,17)),
                "maneuver":8+2*sum(c.lv>=v for v in (10,18)),**{v:c.stat(v) for v in ATTR}}[val]
    return int(val)


@lru_cache(None)
def extra_access(key,lv,choice,mode):
    s=SUBS[key];always=set();free=set();expanded=set();book=set()
    for level,kind,spell,uses in spell_access(key,choice):
        if lv<level:continue
        if kind=="expanded":expanded.add(spell)
        elif kind=="innate" or uses and "daily" in uses:free.add(spell)
        elif kind=="known" and s.cls=="Wizard":book.add(spell)
        else:always.add(spell)
    for level,name,kind in EXTRA_SPELLS.get(key,()):
        if level<=lv:(book if kind=="book" else free if kind=="free" else always).add(name)
    for level,name in SAVANTS.get(key,()):
        if level<=lv:book.add(name)
    return frozenset(always),frozenset(free),frozenset(expanded),frozenset(book)


SCHOOL={"Abjurer":"A","Conjurer":"C","Diviner":"D","Enchanter":"E","Evoker":"V","Illusionist":"I","Necromancer":"N","Transmuter":"T"}
GENERAL_BOOK=("Comprehend Languages","Detect Magic","Find Familiar","Feather Fall","Jump","Longstrider","Silent Image","Shield",
    "See Invisibility","Detect Thoughts","Knock","Enhance Ability","Invisibility","Misty Step","Web","Suggestion",
    "Clairvoyance","Counterspell","Dispel Magic","Fly","Tongues","Sending","Hypnotic Pattern","Speak with Dead",
    "Arcane Eye","Dimension Door","Polymorph","Fabricate","Banishment","Scrying","Wall of Force","Teleportation Circle",
    "Contact Other Plane","Creation","True Seeing","Disintegrate","Mass Suggestion","Teleport","Plane Shift",
    "Simulacrum","Demiplane","Mind Blank","Maze","Hindsight","Wish","True Polymorph","Foresight")

@lru_cache(None)
def acquired_book(key,lv,sheet):
    s=SUBS[key];school=SCHOOL.get(s.short)
    if not school or lv<3:return frozenset()
    standard=wizard_book(lv,sheet)
    book=set();last=set()
    for level in range(1,lv+1):
        regular=set(wizard_book(level,sheet));rank=min(9,(level+1)//2)
        normal_allowance=len(regular)-len(last)
        if level>=3 and level<=17 and level%2:
            quota=2 if level==3 else 1
            priority=[n for when,n in SAVANTS.get(key,()) if when<=level]
            alternate=[n for n,r in SPELL.items() if r["source"] in ("XPHB","AU") and r["school"]==school and 1<=r["level"]<=rank and native("Wizard",n)]
            options=dict.fromkeys([*priority,*GENERAL_BOOK,*sorted(alternate,key=lambda n:(-SPELL[n]["level"],n))])
            for n in options:
                if n not in book and SPELL[n]["school"]==school and 1<=SPELL[n]["level"]<=rank and native("Wizard",n):
                    book.add(n);quota-=1
                    if not quota:break
            if quota:raise ValueError((key,level,"学派免费入书名额不足"))
        needed=regular-book
        book.update(needed)
        for n in GENERAL_BOOK:
            if normal_allowance<=len(needed):break
            if n not in book and SPELL[n]["level"]<=rank and native("Wizard",n):
                book.add(n);normal_allowance-=1
        last=regular
    if not set(standard)<=book:raise ValueError((key,lv,"原书丢失"))
    return frozenset(book-set(standard))


@dataclass(frozen=True)
class Subject(Card):
    key:str=""
    branch:int=0
    mode:str=""
    invest:bool=True
    @property
    def spec(self):return SUBS[self.key]
    @property
    def lay(self):return self.cls=="Paladin" and self.spec.file_class!="deathknight"
    @property
    def rules(self):return active_rules(self.key,self.lv,self.mode)
    def rule(self,name):return tuple(self.rules.get(name,()))
    @property
    def extra(self):
        if self.lv<3:return (frozenset(),)*4
        a,f,x,book=extra_access(self.key,self.lv,self.branch,self.mode)
        if self.cls=="Wizard" and self.spec.short in SCHOOL:book=acquired_book(self.key,self.lv,self.sheet)
        return a,f,x,book
    @property
    @lru_cache(None)
    def known(self):
        if self.key in THIRDS and self.lv>=3:
            count=self.spec.record["subclassTableGroups"][0]["rows"][self.lv-1][0]
            return tuple(s for s in THIRDS[self.key] if SPELL[s]["level"]<=self.rank)[:int(count)]
        original=super().known
        if self.lv<3:return original
        added,_,expanded,_=self.extra
        known=list(original)
        if self.invest:
            for level,lost,new in planned_replacements(self.key,self.sheet,self.branch):
                if self.lv>=level and lost in known and new not in known and (new in expanded or self.spec.short=="Divine Soul"):
                    known[known.index(lost)]=new
        # A duplicate always-prepared spell frees an actual choice. Pick backups
        # from the same class, at a permitted rank; a wizard needs it in the book.
        backups=BACKUPS.get(self.cls,())
        for i,spell in enumerate(known):
            if spell not in added:continue
            for n in backups:
                if n in known or n in added or not native(self.cls,n) or SPELL[n]["level"]>self.rank:continue
                if self.cls=="Wizard" and n not in wizard_book(self.lv,self.sheet):continue
                known[i]=n;break
        if self.spec.source=="EGW" and self.spec.short in ("Chronurgy","Graviturgy"):
            from dunamancy import prepared
            return prepared(self.spec.short,self.sheet,self.lv,known)
        return tuple(known)
    @property
    def slots(self):
        if self.key in THIRDS and self.lv>=3:
            group=next(g for g in self.spec.record["subclassTableGroups"] if "rowsSpellProgression" in g)
            return tuple(group["rowsSpellProgression"][self.lv-1])
        return super().slots
    @property
    def prime(self):
        if self.key in THIRDS:return self.stat("wis" if self.cls=="Monk" else "int")
        return super().prime
    def stat(self,key):
        if self.cls=="Fighter" and self.spec.short in ("Psi Warrior","Arcane Archer","Eldritch Knight"):
            key={"int":"wis","wis":"int"}.get(key,key)
        if self.key not in THIRDS or not self.feat_at or self.cls=="Monk":return super().stat(key)
        base,steps=STATS[self.cls];values=list(base)
        for lv,pts in steps.items():
            if lv<=self.lv:
                for i in ((4 if self.cls=="Fighter" else 3,) if lv==self.feat_at else pts):
                    values[i]=min(20,values[i]+1)
        return (values[ATTR.index(key)]-10)//2
    def trained(self,sk):return super().trained(sk) or any(sk in vals.split(",") for _,vals in self.rule("proficient")+self.rule("expert"))
    def expert(self,sk):return super().expert(sk) or any(sk in v.split(",") for _,v in self.rule("expert"))
    def mod(self,sk,attr):
        result=super().mod(sk,attr)
        for _,v in self.rule("skillmod"):
            skills,amt=v.split("/");result+=parse_num(self,amt) if sk in skills.split(",") else 0
        return result
    @property
    def hp(self):return super().hp+sum(parse_num(self,v) for _,v in self.rule("hp"))
    @property
    def ac(self):
        ac=super().ac
        for _,v in self.rule("armor"):
            bonus=sum(k in self.gear for k in ("cloak","ring"))
            ac=max(ac,{"medium-shield":14+min(2,self.stat("dex"))+2,"heavy-shield":(16 if self.t==1 else 17 if self.t==2 else 18)+2,
                       "dance":10+self.stat("dex")+self.stat("cha"),"draconic":10+self.stat("dex")+self.stat("cha")}[v]+bonus)
        extra_armor=int(self.spec.short=="Armorer" and self.lv>=9)*(1+int(self.lv>=14))
        return ac+extra_armor+sum(parse_num(self,v) for _,v in self.rule("ac"))
    @property
    def speed(self):return super().speed+sum(parse_num(self,v) for _,v in self.rule("speed"))
    @property
    def attacks(self):return max(super().attacks,2 if self.rule("extraattack") else 1)
    @property
    def healing_modifier(self):return max((parse_num(self,v) for _,v in self.rule("healingmod")),default=0)
    def base_access(self,name,ritual=False):
        if self.spec.source=="EGW" and self.spec.short in ("Chronurgy","Graviturgy") and self.lv>=3:
            from dunamancy import choices
            additions,lost=choices(self.spec.short,self.sheet,self.lv)
            if name in lost:return ""
            if any(name==spell for spell,_ in additions):
                if name in self.known:return "常备"
                if self.window==WINDOWS[3] or self.lv>=5 and self.window==WINDOWS[2]:
                    if self.plan is None or name in self.plan:return "换备"
        if self.spec.short=="Genie" and self.lv>=17 and self.invest:
            if name=="Wish":return "秘奥"
            if name=="Foresight":return ""
        if self.spec.file_class=="deathknight" and name=="Divine Smite":return ""
        if self.spec.file_class=="deathknight" and self.lv>=2 and name=="Rune Strike":return "职业特给"
        if self.lv>=3:
            always,free,_,books=self.extra
            if any(n==name and k=="ritual" and lv<=self.lv for lv,n,k in EXTRA_SPELLS[self.key]):
                return "书中仪式" if ritual else super().base_access(name,ritual)
            if name in always:return "常备"
            if name in free:return "子职免槽"
            if name in books:
                if ritual and SPELL[name].get("meta",{}).get("ritual"):return "书中仪式"
                if self.window==WINDOWS[3] or self.window==WINDOWS[2] and self.lv>=5:
                    if self.plan is None or name in self.plan:return "换备"
        return super().base_access(name,ritual)
    def skill_options(self,sk,attr,dc,m,floor,edge,ready):
        choices=[]
        for op in ("skilladv","skillfloor","skilldie"):
            for name,v in self.rule(op):
                skills,arg=v.split("/")
                if sk not in skills.split(","):continue
                if arg.endswith("!"):
                    if not ready:continue
                    arg=arg[:-1]
                modifier=parse_num(self,arg)
                def rolled(add=0,raised=floor,advantage=0):
                    p=check(dc,m+add,raised);e=edge+advantage
                    return adv(p) if e>0 else p*p if e<0 else p
                if op=="skilladv":p=rolled(advantage=1)
                elif op=="skillfloor":p=rolled(raised=max(floor,modifier))
                else:p=sum(rolled(i) for i in range(1,modifier+1))/modifier
                choices.append(R(p,name))
        return choices
    def save_mod(self,attr):
        base=super().save_mod(attr)
        if any(attr in v.split(",") for _,v in self.rule("saveprof")) and attr not in chassis(self.cls)["proficiency"] and not (self.cls=="Monk" and self.lv>=14 or self.cls=="Rogue" and self.lv>=15 and attr in ("wis","cha")):
            base+=self.prof
        return base
    def save_options(self,attr,dc,reason,limited_use):
        mod=self.save_mod(attr);p=check(dc,mod);out=[]
        for op in ("saveadv","saveimmune","savebonus","savefloor","savedie"):
            for name,v in self.rule(op):
                what,_,arg=v.partition("/")
                if not ({reason,attr,"all"}&set(what.split(","))):continue
                if arg.endswith("!"):
                    if not limited_use:continue
                    if name in ("Wizened Brewer","Divine Foreknowledge","Trance of Order","Improved Circle Forms") and not self.ready:continue
                    arg=arg[:-1]
                if op=="saveadv":q=adv(p)
                elif op=="saveimmune":q=ONE
                elif op=="savefloor":q=check(dc,mod,int(arg))
                elif op=="savebonus":q=check(dc,mod+parse_num(self,arg))
                else:
                    size=parse_num(self,arg);q=sum(check(dc,mod+i) for i in range(1,size+1))/size
                out.append(R(q,name))
        return out
    def survival_options(self,prepared):
        out=[]
        for op in ("temp","ward","selfheal","reactarmor","physicalresist","attackdisadv","negate","reduce"):
            for name,v in self.rule(op):
                if v.endswith("!"):
                    if not prepared:continue
                    v=v[:-1]
                if op=="negate":out.append(R(ONE,name));continue
                ac=self.ac+(parse_num(self,v) if op=="reactarmor" else 0)
                extra=pool(self,v) if op in ("ward","temp","reduce","selfheal") else ((0,ONE),)
                if op=="selfheal":extra=tuple((min(d,self.hp-(self.hp+3)//4),p) for d,p in extra)
                resist=op=="physicalresist" or prepared and self.cls=="Barbarian" and op in ("ward","temp","reduce")
                if op in ("ward","temp") and self.access("Shield"):ac+=5
                p=survive_hit(self.t,ac,(self.hp+3)//4,tuple(extra),resist,op=="attackdisadv")
                if prepared and op=="reactarmor" and name in ("Agile Parry","Bladesong","Wrath of the Wild","Fortified Position","Smite of Protection"):
                    if self.access("Shield"):p=max(p,survive_hit(self.t,ac+5,(self.hp+3)//4,((0,ONE),)))
                    if self.cls=="Monk" and self.lv>=3:
                        p=max(p,deflect_with_ac(self.t,ac,(self.hp+3)//4,self.lv+self.stat("dex"),self.lv>=18))
                out.append(R(p,name))
        return out
    def movement_options(self,resource):
        opts=[]
        for op in ("teleport","dash","flight"):
            for name,v in self.rule(op):
                if v.endswith("!"):
                    if not resource:continue
                    v=v[:-1]
                n=parse_num(self,v)
                opts.append((self.speed+n if op=="teleport" else self.speed*2 if op=="dash" else n,name))
        return opts
    def carry_option(self,distance,remote,liquid,group):
        tags={v for _,v in self.rule("case")}
        if "windteam" in tags and not remote and (distance<=60 or liquid):
            return R(ONE,"风之魂给队员三十尺飞速，成员各有自身行动")
        if "seaally" in tags and not group and not remote and distance<=60:
            return R(ONE,"海洋之赐单独赋予邻伴风暴之子的飞速")
        for feat,v in self.rule("carry"):
            far,who,reach=v.split("/")
            if (not group or who=="group") and (not remote or far=="remote") and distance<=int(reach):return R(ONE,feat)
    def wake_option(self,dist):
        if any(v=="sparewake" for _,v in self.rule("case")) and dist<=15*2**sum(self.lv>=n for n in (5,11,17)):
            return R(1,"维生术起搏")
        for feat,v in self.rule("wake"):
            if dist<=int(v):return R(ONE,feat)
    def treatments(self,missing):
        result=[]
        for _,v in self.rule("treat"):
            qty,amount=v.split("/");d=pool(self,amount)
            result.extend([sum(p*min(x,missing) for x,p in d)]*min(6,parse_num(self,qty)))
        return result
    def rooms(self,slot,di):
        tags={v for _,v in self.rule("case")}
        rank=(1,3,5,7)[self.t-1]
        choices=[]
        if "clockdispel" in tags and rank<=6:choices.append((1.,"时械大巡游直接解除站点法术"))
        if "dispelheal" in tags and slot:
            p=ONE if rank<=3 else check(10+rank,self.prime)
            choices.append((float(p),"用位治疗后附加三环解除"))
        if "convfuture" in tags and self.lv>=14:
            choices.append((1.,"本日一次收束未来配合暂时凝滞，使合格的施法者失能并中断专注"))
        if "portent" in tags and slot>=3 and self.base_access("Hypnotic Pattern"):
            fail=1-check(self.dc,ENEMY[self.t-1]);low=any_hit(fail,2+int(self.lv>=14))
            choices.append((float(low+(1-low)*fail),"预先保留低预兆骰令催眠图纹造成失能"))
        return choices
    def stop_options(self,ground,n,margin,resource,lr,mindproof):
        choices=[]
        if self.spec.short=="Sorrow Knight" and self.lv>=10 and resource:
            from math import comb
            trials=2*self.attacks
            pool=4+int(self.lv>=15)
            h=hit(self,self.prof+self.stat("dex")+2)[0]
            fail=1-check(8+self.prof+self.stat("wis"),ENEMY[self.t-1])
            stopped=Z
            for hits in range(trials+1):
                p=comb(trials,hits)*h**hits*(1-h)**(trials-hits)
                dice=min(hits,pool)
                for failed in range(dice+1):
                    q=comb(dice,failed)*fail**failed*(1-fail)**(dice-failed)
                    stopped+=p*q*F(min(n,max(0,failed-lr)),n)
            choices.append(R(stopped,"远程攻击与如潮，逐次命中后支付有限哀伤骰，分别检定失能／定身"))
        for name,v in self.rule("stop"):
            kind,method,limit=v.split("/")
            if kind=="ground" and not ground or kind=="mind" and (mindproof or ground):continue
            if method.endswith("!"):
                if not resource:continue
                method=method[:-1]
            dc=self.dc;fail=1-check(dc,ENEMY[self.t-1]);h=hit(self,self.prof+max(self.prime,self.stat("dex"),self.stat("str")))[0]
            if method=="slow" and margin:continue
            if method=="safe":p=ONE
            elif method in ("push","slow"):p=any_hit(h,self.attacks)
            elif method=="hit-save":p=any_hit(h,self.attacks)*fail
            else:p=fail
            if lr and method in ("save","hit-save"):p=Z
            choices.append(R(p*F(min(n,int(limit)),n),name))
        if resource and not lr and any(v=="convfuture" for _,v in self.rule("case")) and self.spec.short=="Chronurgy":
            choices.append(R(F(1,n),"收束未来保留一次反应与力竭，令一个合格目标未过暂时凝滞豁免"))
        return choices
    def team_save(self,dc,mod,near,panic,base,*,bless=False,die=0,counter=False):
        result=base
        if self.spec.short=="Chronurgy":
            if self.lv>=14:return ONE
            if self.lv>=3:result=max(result,base+(1-base)*check(dc,mod))
        if self.spec.short=="Diviner" and self.lv>=3:
            ok=any_hit(check(dc,mod),2+int(self.lv>=14))
            result=max(result,ok+(1-ok)*base)
        for name,v in self.rule("teamsave"):
            target,kind,amount=v.split("/")
            if target=="near" and not near or kind=="fear" and not panic:continue
            if amount=="immune":p=ONE
            elif amount=="advantage":
                p=chance(dc,mod,adv=True,guidance=bless,die=die)
            elif amount.startswith("d"):
                n=int(amount[1:]);p=sum(fear_save(dc,mod+i,bless,die,counter) for i in range(1,n+1))/n
            else:p=fear_save(dc,mod+parse_num(self,amount),bless,die,counter)
            result=max(result,p)
        return result
    def escort_options(self,near,quick):
        out=[]
        for feat,v in self.rule("wake"):
            if int(v)>=(5 if near else 30):out.append((True,False,False,False,feat))
        if self.wake_option(5 if near else 30):out.append((True,False,False,False,"具备射程的子职救援"))
        return out

    def door_attack(self,near,slot):
        from door_actions import action
        return action(self,near,slot)

    def speak(self,dc):
        from extra_cases import extras
        base=R(max(check(dc,2),check(dc,self.mod("Persuasion","cha"))),"访问代表")
        return extras(self,7,(base,base,base,base))[0].p


@lru_cache(None)
def survive_hit(t,ac,hp,ward,resist=False,disadvantage=False):
    h=attack_chance(ac,(4,7,10,13)[t-1]);crit=F(1,20)
    if disadvantage:h*=h;crit*=crit
    survived=1-h
    for k,q in ((1,h-crit),(2,crit)):
        d=dice(t*k,8,(3,5,7,9)[t-1])
        survived+=q*sum(p*pw for x,p in d for w,pw in ward if (x//2 if resist else x)<hp+w)
    return survived


@lru_cache(None)
def deflect_with_ac(t,ac,hp,subtraction,resist):
    h=attack_chance(ac,(4,7,10,13)[t-1]);k=F(1,20);out=1-h
    for n,part in ((1,h-k),(2,k)):
        for x,p in dice(t*n,8,(3,5,7,9)[t-1]):
            out+=part*p*sum((max(0,x-j-subtraction)//(2 if resist else 1))<hp for j in range(1,11))/10
    return out


def pool(c,val):
    if val=="deathcoil":return dice(max(1,c.stat("cha")),8,c.lv if c.lv>=14 else 0)
    if "d" in val and re.match(r"\d+d",val):
        count,faces,extra=re.fullmatch(r"(\d+)d(\d+)(?:\+(.+))?",val).groups()
        return dice(int(count),int(faces),parse_num(c,extra) if extra else 0)
    if "+" in val:return ((sum(parse_num(c,x) for x in val.split("+")),ONE),)
    return ((parse_num(c,val),ONE),)


@lru_cache(None)
def planned_replacements(key,sheet,branch=0):
    spec=SUBS[key];result=[];used=set()
    for level,n in EXPANDED_PICKS.get(key,()):
        if spec.short!="Divine Soul" and not any(kind=="expanded" and spell==n and unlock<=level for unlock,kind,spell,_ in spell_access(key,branch)):continue
        initial=full_prepared(spec.cls,level,sheet)
        if n in initial:continue
        preferences=("Chromatic Orb","Magic Missile","Faerie Fire","Invisibility","Hold Monster","Misty Step","Stoneskin","Synaptic Static","Web") if spec.cls=="Sorcerer" else (
            "Hellish Rebuke","Suggestion","Scrying","Invisibility","Hold Monster","Hex")
        candidates=(*preferences,*initial)
        old=next((x for x in candidates if x in initial and x not in used and x not in ("Wish","Counterspell","Dispel Magic","Fireball","Foresight")),None)
        if old is None:continue
        result.append((level,old,n));used.update((old,n))
    return tuple(result)


def investment_choices(key):
    if not EXPANDED_PICKS.get(key):return ((True,ONE),)
    share=F(2,3) if SUBS[key].short in ("Divine Soul","Celestial","Hexblade","Genie") else F(1,2)
    return ((False,1-share),(True,share))

BACKUPS={
 "Cleric":("Enhance Ability","Create or Destroy Water","Zone of Truth","Detect Magic","Lesser Restoration","Dispel Magic","Sending","Commune"),
 "Druid":("Longstrider","Enhance Ability","Detect Magic","Water Walk","Dispel Magic","Speak with Plants","Scrying"),
 "Paladin":("Heroism","Detect Magic","Compelled Duel","Protection from Evil and Good","Zone of Truth","Magic Weapon","Find Steed"),
 "Ranger":("Fog Cloud","Jump","Longstrider","Enhance Ability","Spike Growth","Conjure Barrage"),
 "Artificer":("Grease","Jump","Longstrider","Feather Fall","Enhance Ability","Invisibility","Haste","Water Walk"),
 "Sorcerer":("Comprehend Languages","Detect Magic","Feather Fall","Enhance Ability","Invisibility","Dispel Magic","Fly"),
 "Warlock":("Comprehend Languages","Charm Person","Invisibility","Suggestion","Fly","Dispel Magic"),
 "Bard":("Heroism","Detect Magic","Enhance Ability","Knock","Sending","Dispel Magic"),
 "Wizard":("Comprehend Languages","Detect Magic","Feather Fall","Web","Clairvoyance","Dispel Magic")}
