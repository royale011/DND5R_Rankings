"""十三张普通成长卡。技能、物品与实际选法在知道具体细题之前锁定。"""
from dataclasses import dataclass
from common import *
from gear import PRIMARY, package, native_items
from recon_cards import TIERS

# 字符顺序为力敏体智感魅。全部以 27 点创建，奖励已在 init 内计入。
STATS={
"Barbarian":((17,14,16,8,10,8),{4:(0,4),8:(0,0),12:(2,2),16:(2,2),19:(4,),20:(0,0,0,0,2,2,2,2)}),
"Fighter":((10,17,16,8,14,8),{4:(1,4),6:(1,1),8:(2,4),12:(2,4),14:(2,2),16:(4,4),19:(4,)}),
"Monk":((8,17,14,8,16,10),{4:(1,2),8:(1,1),12:(4,4),16:(4,4),19:(2,),20:(1,1,1,1,4,4,4,4)}),
"Rogue":((8,17,14,14,12,10),{4:(1,4),8:(1,1),10:(4,2),12:(3,3),16:(3,3),19:(2,)}),
"Ranger":((10,17,14,8,16,8),{4:(1,2),8:(1,1),12:(4,4),16:(4,4),19:(2,)}),
"Paladin":((17,10,14,8,8,16),{4:(0,4),8:(5,5),12:(5,5),16:(0,0),19:(4,)}),
"Artificer":((8,14,16,17,10,8),{4:(3,4),8:(3,3),12:(2,2),16:(2,2),19:(4,)}),
"Wizard":((8,15,14,17,12,8),{4:(3,1),8:(3,3),12:(2,2),16:(2,2),19:(2,)}),
"Cleric":((8,14,14,12,17,10),{4:(4,2),8:(4,4),12:(2,2),16:(2,2),19:(2,)}),
"Druid":((8,14,14,12,17,10),{4:(4,2),8:(4,4),12:(2,2),16:(2,2),19:(2,)}),
}
for _c in ("Bard","Sorcerer","Warlock"):
    STATS[_c]=((8,14,14,10,12,17),{4:(5,2),8:(5,5),12:(2,2),16:(2,2),19:(2,)})
ATTR=("str","dex","con","int","wis","cha")
SKILLS={
"Barbarian":"Athletics Intimidation Perception Survival","Fighter":"Perception Survival Stealth Sleight",
"Monk":"Acrobatics Stealth Investigation Perception Survival","Rogue":"Stealth Investigation Perception Sleight Persuasion Deception Survival",
"Ranger":"Survival Stealth Nature Investigation Perception Sleight","Paladin":"Athletics Insight Persuasion Investigation Perception",
"Artificer":"Investigation Perception Arcana Sleight Stealth","Wizard":"Investigation Perception Stealth Arcana Insight",
"Cleric":"Investigation Perception Persuasion Survival Insight","Druid":"Investigation Perception Nature Survival Stealth",
"Bard":"Investigation Perception Persuasion Stealth Deception Sleight","Warlock":"Investigation Perception Deception Arcana Persuasion Sleight",
"Sorcerer":"Investigation Perception Persuasion Deception Arcana Sleight"}
MAIN={"Barbarian":"str","Fighter":"dex","Monk":"wis","Rogue":"dex","Ranger":"wis","Paladin":"cha","Artificer":"int",
      "Wizard":"int","Cleric":"wis","Druid":"wis","Warlock":"cha","Sorcerer":"cha","Bard":"cha"}
HALF={
"Paladin":"Bless|Cure Wounds|Command|Shield of Faith|Aid|Lesser Restoration|Warding Bond|Revivify|Dispel Magic|Aura of Vitality|Death Ward|Banishment|Greater Restoration|Circle of Power|Raise Dead",
"Ranger":"Goodberry|Cure Wounds|Entangle|Longstrider|Pass without Trace|Spike Growth|Lesser Restoration|Dispel Magic|Plant Growth|Revivify|Freedom of Movement|Conjure Woodland Beings|Commune with Nature|Swift Quiver|Greater Restoration",
"Artificer":"Cure Wounds|Faerie Fire|Detect Magic|Longstrider|Web|Aid|Lesser Restoration|Fly|Dispel Magic|Revivify|Fabricate|Freedom of Movement|Wall of Stone|Greater Restoration|Animate Objects"}
# 2024 圣武士在 1–4 级的名额按等级单独选，5 级后的混合卡延续已试路径。
EARLY_HALF={"Paladin":[("Bless","Cure Wounds"),("Bless","Cure Wounds","Command"),("Bless","Cure Wounds","Command","Shield of Faith"),
                        ("Bless","Cure Wounds","Command","Shield of Faith","Heroism")],
"Ranger":[("Goodberry","Cure Wounds"),("Goodberry","Cure Wounds","Entangle"),("Goodberry","Cure Wounds","Entangle","Longstrider"),
          ("Goodberry","Cure Wounds","Entangle","Longstrider","Fog Cloud")],
"Artificer":[("Cure Wounds","Faerie Fire"),("Cure Wounds","Faerie Fire","Detect Magic"),("Cure Wounds","Faerie Fire","Detect Magic","Longstrider"),
             ("Cure Wounds","Faerie Fire","Detect Magic","Longstrider","Grease")]}
from dpr.resource_matrix.model import spell_data
SPELL={n:row for n,(row,owners) in spell_data().items()}
LISTS=js("spells/sources.json")


@lru_cache(None)
def default_list(cls,lv):
    if cls in FULL:return full_prepared(cls,lv,"混合卡")
    if cls not in HALF:return ()
    if lv<=4:return EARLY_HALF[cls][lv-1]
    names=HALF[cls].split("|")
    return tuple(names[:chassis(cls)["preparedSpellsProgression"][lv-1]])


@lru_cache(None)
def native(cls,s):
    if s in spell_data():
        return cls in spell_data()[s][1]
    r=SPELL[s]
    return any(x["name"]==cls and x["source"]==book(cls) for x in LISTS.get(r["source"],{}).get(s,{}).get("class",[]))


@lru_cache(None)
def attributes(cls,lv,feat_at=0):
    if cls=="Ref":return (12,14,14,14,14,14)
    base,choices=STATS[cls];stats=list(base)
    for when,points in choices.items():
        if lv>=when:
            use=(ATTR.index(MAIN[cls]),) if feat_at==when else points
            for i in use:stats[i]=min(24 if when==20 else 20,stats[i]+1)
    return tuple(stats)


@lru_cache(None)
def slot_table(cls,lv):
    if cls=="Ref":return ()
    c=chassis(cls)
    if cls=="Warlock":
        row=c["classTableGroups"][0]["rows"][lv-1]
        return tuple(0 if i!=row[-1] else row[-2] for i in range(1,6))
    table=next((t for t in c["classTableGroups"] if "rowsSpellProgression" in t),{})
    return tuple(table["rowsSpellProgression"][lv-1]) if table else ()


@dataclass(frozen=True)
class Card:
    cls:str
    lv:int
    window:str=WINDOWS[0]
    stock:str=PRIMARY[0]
    # 空元组是保持常备。None 用在独立备选日，单题可按实际时机改备。
    plan:tuple|None=None
    variant:str="标准"
    stored_choice:str=""
    released:tuple=()

    @property
    def t(self):return tier(self.lv)
    @property
    def prof(self):return pb(self.lv)
    @property
    def known(self):return full_prepared(self.cls,self.lv,self.sheet) if self.cls in FULL else default_list(self.cls,self.lv)
    @property
    def sheet(self):return "侦察卡" if "侦察" in self.variant else "混合卡"
    @property
    def feat_at(self):
        m=re.search(r"塑能(\d+)",self.variant)
        return int(m[1]) if m else 0
    @property
    def gear(self):return equipment(self.cls,self.lv,self.stock,self.variant)
    @property
    def ready(self):return self.window!=WINDOWS[0]
    @property
    def slots(self):return slot_table(self.cls,self.lv)
    @property
    def rank(self):return max((i for i,n in enumerate(self.slots,1) if n),default=0)
    def stat(self,key):return (attributes(self.cls,self.lv,self.feat_at)[ATTR.index(key)]-10)//2
    @property
    def prime(self):return self.stat(MAIN.get(self.cls,"wis"))
    @property
    def dc(self):return 8+self.prof+self.prime
    @property
    def aura(self):return self.stat("cha") if self.cls=="Paladin" and self.lv>=6 else 0
    @property
    def lay(self):return self.cls=="Paladin"
    @property
    def genius(self):return self.prime if self.cls=="Artificer" and self.lv>=7 else 0
    @property
    def bi(self):return 6+2*sum(self.lv>=n for n in (5,10,15)) if self.cls=="Bard" else 0
    @property
    def speed(self):
        extra=(int(chassis("Monk")["classTableGroups"][0]["rows"][self.lv-1][2]["value"]) if self.cls=="Monk" else
               10 if (self.cls=="Barbarian" and self.lv>=5 or self.cls=="Ranger" and self.lv>=6) else 0)
        return 30+extra
    @property
    def attacks(self):
        if self.cls=="Fighter":return 1+sum(self.lv>=n for n in (5,11,20))
        return 1+int(self.cls in ("Barbarian","Ranger","Monk","Paladin") and self.lv>=5)
    @property
    def ac(self):
        d=self.stat("dex")
        armor={"Ref":14+min(2,d),"Barbarian":max(10+d+self.stat("con"),14+min(2,d) if self.t>=2 else 0),
               "Monk":10+d+self.stat("wis"),"Paladin":(16 if self.t==1 else 17 if self.t==2 else 18)+2+int(self.lv>=2),
               "Fighter":12+d,"Ranger":(11 if self.t==1 else 12)+d,
               "Rogue":(11 if self.t==1 else 12)+d,"Wizard":13+d,"Sorcerer":(13 if self.lv>=2 else 10)+d,
               "Warlock":(11 if self.t==1 else 12)+d,"Bard":(11 if self.t==1 else 12)+d,
               "Cleric":(13 if self.lv==1 else 14)+min(2,d)+2,
               "Druid":11+d+2 if self.t==1 else 14+min(2,d)+2}
        return armor.get(self.cls,14+min(2,d)+2)+sum(k in self.gear for k in ("cloak","ring"))
    @property
    def hp(self):
        hd=chassis(self.cls)["hd"]["faces"] if self.cls!="Ref" else 6
        return hd+(self.lv-1)*(hd//2+1)+self.lv*self.stat("con")

    @property
    def intervention(self):return self.cls=="Cleric" and self.lv>=10 and "干预冷却" not in self.variant

    @property
    def greater(self):return self.intervention and self.lv==20 and "进阶干预就绪" in self.variant

    def trained(self,skill):
        if self.cls=="Ref":return False
        if self.cls=="Barbarian" and skill=="Survival" and (self.lv<3 or self.variant=="图腾"):return False
        return skill in SKILLS[self.cls].split()
    def expert(self,skill):
        return ((self.cls=="Rogue" and (skill in ("Stealth","Investigation") or self.lv>=6 and skill in ("Sleight","Perception")))
                or self.cls=="Wizard" and self.lv>=2 and skill=="Investigation"
                or self.cls=="Ranger" and (self.lv>=2 and skill=="Survival" or self.lv>=9 and skill in ("Perception","Stealth"))
                or self.cls=="Bard" and (self.lv>=2 and skill in ("Persuasion","Perception") or self.lv>=9 and skill in ("Investigation","Stealth")))
    def mod(self,skill,ability):
        v=self.stat(ability)
        if self.trained(skill):v+=self.prof*(1+self.expert(skill))
        elif self.cls=="Bard" and self.lv>=2:v+=self.prof//2
        if skill=="Sleight" and "gloves" in self.gear:v+=5
        return v
    def save_mod(self,attr):
        proficient=self.cls!="Ref" and (attr in chassis(self.cls)["proficiency"] or self.cls=="Monk" and self.lv>=14 or self.cls=="Rogue" and self.lv>=15 and attr in ("wis","cha"))
        return self.stat(attr)+self.prof*proficient+self.aura+sum(k in self.gear for k in ("cloak","ring"))

    def base_access(self,name,ritual=False):
        if self.cls=="Ref" or name not in SPELL:return ""
        r=SPELL[name];c=self.cls;l=self.lv
        if self.feat_at and name in ("Chromatic Orb","Shatter","Fireball","Vitriolic Sphere","Wall of Force") and r["level"]<=self.rank:return "塑能专家"
        if c=="Warlock":
            if self.sheet=="侦察卡" and l>=7 and name=="Speak with Dead":return "坟茔殁语"
            if any(name==v and l>=k for k,v in ARCANA.items()):return "秘奥"
            if l>=9 and name=="Contact Other Plane":return "宗主"
            if name in ("Find Familiar","Detect Magic") or name=="Comprehend Languages" and self.window in WINDOWS[2:]:return "书契"
        if c=="Wizard":
            mastery,signature=wizard_extra(l,self.sheet)
            if name in mastery:return "精通"
            if name in signature:return "招牌"
        if c=="Druid" and name=="Speak with Animals":return "常备"
        if c=="Bard" and l==20 and name in ("Power Word Heal","Power Word Kill"):return "创生圣言"
        if c=="Paladin" and (l>=2 and name=="Divine Smite" or l>=5 and name=="Find Steed"):return "职业特给"
        if c=="Ranger" and name=="Hunter's Mark":return "职业特给"
        dropped=(self.released or self.known[-len(self.plan):]) if self.plan else ()
        if name in self.known and name not in dropped:return "常备"
        can_choose=self.plan is None or name in self.plan
        if c=="Wizard" and name in wizard_book(l,self.sheet):
            if ritual and r.get("meta",{}).get("ritual"):return "书中仪式"
            if can_choose and (self.window==WINDOWS[3] or l>=5 and self.window==WINDOWS[2]):return "换备"
        if can_choose and c in ("Cleric","Druid","Artificer","Paladin","Ranger") and self.window==WINDOWS[3] and native(c,name) and self.rank>=r["level"]:return "换备"
        return ""

    def access(self,name,*,ritual=False,scarce=True,intervention=True,storage=True,wish=True):
        if name not in SPELL:return ""
        mode=self.base_access(name,ritual)
        if mode and (scarce or mode in ("精通","书中仪式") or ritual and SPELL[name].get("meta",{}).get("ritual")):return mode
        if scarce and storage and self.cls=="Artificer" and self.lv>=11:
            s=self.stored()
            if name==s:return "储法物品"
        if scarce and name=="Web" and "web" in self.gear:return "蛛网魔杖"
        if scarce and name=="Wall of Force" and "cube" in self.gear:return "力场魔方"
        if scarce and name=="Dimension Door" and "cape" in self.gear:return "披风"
        if scarce and name=="Teleport" and "helm" in self.gear:return "传送头盔"
        if name=="Scrying" and "crystal" in self.gear:return "水晶球"
        if scarce and intervention and self.intervention and SPELL[name]["level"]<=5 and native("Cleric",name) and SPELL[name]["time"][0]["unit"]!="reaction":return "神圣干预"
        if wish and scarce and SPELL[name]["level"]<=8 and SPELL[name]["time"][0]["unit"]!="reaction" and (
                self.base_access("Wish") or intervention and self.greater):return "祈愿复制"
        return ""
    def stored(self):
        if self.cls!="Artificer" or self.lv<11:return ""
        if self.stored_choice and self.window==WINDOWS[3]:
            assert storable(self.stored_choice)
            return self.stored_choice
        return "Web"


@lru_cache(None)
def storable(name):
    return native("Artificer",name) and 1<=SPELL[name]["level"]<=3 and SPELL[name]["time"][0]["unit"]=="action" and not consuming(name)


def consuming(name):
    m=SPELL[name].get("components",{}).get("m")
    return isinstance(m,dict) and bool(m.get("consume"))


@lru_cache(None)
def equipment(cls,lv,stock,variant="标准"):
    return package(cls,lv,stock,variant)


def validate():
    from recon_cards import validate_cards
    validate_cards()
    for cls in CLASSES:
        for lv in LEVELS:
            ch=Card(cls,lv);s=ch.known
            assert len(s)==len(set(s))==chassis(cls).get("preparedSpellsProgression",[0]*20)[lv-1],(cls,lv,s)
            if cls in HALF:assert all(native(cls,n) and SPELL[n]["level"]<=ch.rank for n in s),(cls,lv,s)
            assert ch.hp>=1 and ch.speed>=30 and all(3<=v<=25 for v in attributes(cls,lv))
