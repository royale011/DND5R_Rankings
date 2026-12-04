"""Named 2025 monster turns. Read the printed attack, DC, and damage dice directly."""
from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache
import re

from ..model import attack, auto, dice, read, save


@lru_cache(None)
def monsters():
    return {m["name"]:m for m in read("bestiary/bestiary-xmm.json")["monster"] if m["source"]=="XMM"}


def cr(m):
    value=m["cr"]
    return Fraction(value["cr"] if isinstance(value,dict) else value)


def text(name,action):
    a=next(a for a in monsters()[name]["action"] if a["name"].split(" {")[0]==action)
    return str(a["entries"][0])


def pool(line):
    pairs=[];flat=0
    for value in re.findall(r"\{@damage (\d+d\d+(?:\s*[+-]\s*\d+)?)\}",line):
        m=re.fullmatch(r"(\d+)d(\d+)(?:\s*([+-])\s*(\d+))?",value)
        pairs+=dice(int(m[1]),int(m[2]))
        if m[4]:flat+=int(m[4])*(1 if m[3]=="+" else -1)
    if not pairs:raise ValueError(("missing printed damage dice",line))
    return pairs,flat


@lru_cache(None)
def strike(name,action):
    line=text(name,action)
    # The direct hit ends before optional alternative damage / a conditional save.
    portion=line.split("{@h}")[1].split(".")[0].split(", or ")[0]
    d,flat=pool(portion)
    return attack(d,flat,int(re.search(r"\{@hit (\d+)\}",line)[1]),ownerForm=True,selfForm=True)


@lru_cache(None)
def pulse(name,action,n):
    line=text(name,action)
    d,flat=pool(line.split("{@actSaveFail}")[1].split(".")[0])
    return save(d,int(re.search(r"\{@dc (\d+)\}",line)[1]),
                re.search(r"\{@actSave (\w+)\}",line)[1],
                flat=flat,targets=n,half="{@actSaveSuccess} Half damage" in line,ownerForm=True,selfForm=True)


@dataclass
class Move:
    monster: str
    title: str
    reach: int
    action: list
    passive: list
    recharge: float=0.
    fallback: tuple=()
    own_spell: bool=False

    def turn(self,used):
        if not used or not self.recharge:return self.action+self.passive
        if self.fallback:
            # The engine's recharge/whenNoBreath gate uses a common roll (5–6).
            if self.recharge!=1/3:raise ValueError("unsupported fallback recharge")
            return ([dict(self.action[0],recharge=True)]+
                    [dict(e,whenNoBreath=True) for e in self.fallback]+self.passive)
        return [dict(e,triggerChance=self.recharge) for e in self.action]+self.passive


ZH={"Riding Horse":"乘用马","Elk":"麋鹿","Ape":"猿","Brown Bear":"棕熊","Giant Spider":"巨蜘蛛",
    "Giant Venomous Snake":"巨毒蛇","Giant Wolf Spider":"巨狼蛛","Warhorse":"战马",
    "Polar Bear":"北极熊","Giant Constrictor Snake":"巨蟒","Giant Wasp":"巨黄蜂",
    "Giant Scorpion":"巨蝎","Hippopotamus":"河马","Giant Crocodile":"巨鳄","Mammoth":"猛犸",
    "Giant Ape":"巨猿","Tyrannosaurus Rex":"霸王龙","Cloud Giant":"云巨人","Fire Giant":"火巨人",
    "Young Blue Dragon":"青年蓝龙","Adult Gold Dragon":"成年金龙","Ancient White Dragon":"远古白龙",
    "Archmage":"大法师","Planetar":"星天神使","Marilith":"六臂蛇魔","Goristro":"巨牛魔",
    "Balor":"炎魔","Pit Fiend":"深狱炼魔","Salamander Inferno Master":"火蜥蜴炎狱之主",
    "Animal Lord":"兽主","Death Knight":"死亡骑士","Iron Golem":"铁魔像"}


@lru_cache(None)
def moves(lane):
    near=lane.startswith("close");area=lane.endswith("aoe")
    n=2 if near and area else 3 if area else 1
    result=[]
    def add(name,label,reach,action,passive=(),recharge=0,fallback=(),spell=False):
        if near==(reach<=15):
            result.append(Move(name,label,reach,list(action),list(passive),recharge,tuple(fallback),spell))
    def strikes(name,reach,*sequence):
        if not area:add(name,"攻击动作",reach,[dict(strike(name,a),count=q) for a,q in sequence])
    if not area:
        strikes("Riding Horse",5,("Hooves",1))
        strikes("Elk",5,("Ram",1))
        strikes("Giant Venomous Snake",10,("Bite",1))
        strikes("Giant Wolf Spider",5,("Bite",1))
        strikes("Warhorse",5,("Hooves",1))
        strikes("Giant Wasp",5,("Sting",1))
        strikes("Polar Bear",5,("Rend",2))
        add("Giant Constrictor Snake","咬噬与勒抱",10,
            [strike("Giant Constrictor Snake","Bite"),pulse("Giant Constrictor Snake","Constrict",1)])
        strikes("Ape",5,("Fist",2))
        add("Ape","投石",25,[strike("Ape","Rock")],recharge=1/6)
        strikes("Brown Bear",5,("Claw",1),("Bite",1))
        strikes("Giant Spider",5,("Bite",1))
        strikes("Giant Scorpion",5,("Claw",2),("Sting",1))
        strikes("Hippopotamus",5,("Bite",2))
        strikes("Giant Crocodile",5,("Tail",1),("Bite",1))
        strikes("Mammoth",10,("Gore",2))
        strikes("Giant Ape",10,("Fist",2))
        strikes("Tyrannosaurus Rex",10,("Tail",1),("Bite",1))
        strikes("Cloud Giant",10,("Thunderous Mace",2))
        strikes("Cloud Giant",240,("Thundercloud",2))
        strikes("Fire Giant",10,("Flame Sword",2))
        strikes("Fire Giant",60,("Hammer Throw",2))
        strikes("Young Blue Dragon",10,("Rend",3))
        strikes("Adult Gold Dragon",10,("Rend",3))
        strikes("Ancient White Dragon",15,("Rend",3))
        strikes("Archmage",150,("Arcane Burst",4))
        strikes("Planetar",10,("Radiant Sword",3))
        strikes("Goristro",10,("Slam",2),("Brutal Gore",1))
        strikes("Marilith",5,("Pact Blade",6))  # no universal Medium-size constrict
        strikes("Death Knight",5,("Dread Blade",3))
        strikes("Iron Golem",120,("Fiery Bolt",2))
        strikes("Pit Fiend",10,("Bite",1),("Devilish Claw",2),("Fiery Mace",1))
        for reach,weapon in ((5,"Rend"),(120,"Radiant Ray")):
            # Animal Spirit's Hunter rider applies on either save outcome.
            add("Animal Lord","猎手灵兽和两击",reach,
                [pulse("Animal Lord","Animal Spirit",1),dict(strike("Animal Lord",weapon),edge=True,count=2)])
    # Each real sphere/cone has its own width and independent saves. No splitting
    # a multiattack to create fictitious area damage.
    add("Giant Ape","掷岩",90,[pulse("Giant Ape","Boulder Toss",n)],recharge=1/6)
    for name,action,reach,q in (("Young Blue Dragon","Lightning Breath",60,1/3),
                                  ("Adult Gold Dragon","Fire Breath",60,1/3),
                                  ("Ancient White Dragon","Cold Breath",90,1/3),
                                  ("Death Knight","Hellfire Orb",120,1/3),
                                  ("Iron Golem","Poison Breath",60,1/6)):
        add(name,"吐息／范围动作",reach,[pulse(name,action,n)],recharge=q)
    add("Planetar","两次神圣爆发",120,[pulse("Planetar","Holy Burst",n)]*2)
    if near:
        fire=auto(dice(3,8),targets=n,ownerForm=True,selfForm=True)
        balor=[] if area else [strike("Balor","Flame Whip"),strike("Balor","Lightning Blade")]
        add("Balor","火焰灵光"+("及双击" if balor else ""),5,balor,[fire])
        # Both effects happen on the creature's own turn. The second is a
        # bonus action moving a five-foot emanation into the selected targets.
        tail=[auto(dice(3,6),targets=n,ownerForm=True,selfForm=True),auto(dice(2,6),targets=n,ownerForm=True,selfForm=True)]
        basic=[] if area else [dict(strike("Salamander Inferno Master","Flame Trident"),count=2)]
        add("Salamander Inferno Master","火焰灵光＋附赠移动",5,basic,tail)
        add("Salamander Inferno Master","焰爆＋贴身移动",5,[pulse("Salamander Inferno Master","Inferno Blast",n)],
            tail,1/3,basic)
    return tuple(result)
