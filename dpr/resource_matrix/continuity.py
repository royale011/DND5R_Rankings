"""Reconstruct the upper T4 witnesses from the previous audit using dice, so
per-target capping and the new resource model can be applied to the same routes."""
from .model import Access, Route, attack, auto, dice, repeated, save


def previous_routes(cls,lv,lane):
    if lv<17 or lane.endswith("aoe"):
        return []
    near=lane.startswith("close")
    sus=lane.endswith("sustained")
    nturns=3 if sus else 1
    out=[]
    def add(name,turns,reach,ledger,spend=0,kit="武器戏法",conc=False):
        out.append(Route(name,turns[:nturns],Access(spend),reach,ledger,kit,conc=conc))
    def hit(d,f=0,b=11,**kw):return attack(d,f,b,**kw)
    k=5 if lv<20 else 7
    if cls=="Monk":
        a=hit(dice(1,12),k,6+k,elf=True,stun=8+6+(5 if lv==20 else 3))
        seq=[dict(a,weapon="main")]*2+[dict(a,weapon="off")]
        seq += [dict(a,weapon="unarmed")]*3 if near else [dict(a,weapon="off")]
        # Four feats by 16: Elven Accuracy +1 DEX, Weapon Master +1 DEX,
        # Dual Wielder +1 DEX and legacy Fighting Initiate (TWF).
        add("T4 武艺·震慑",repeated(seq),5 if near else 20,"精灵之准、Nick、双持客、双武器战斗；投匕与震慑，近身另付疾风功力。",kit="匕首／徒手")
    if cls=="Fighter":
        core=hit(dice(1,10,3 if near else 1),11,11 if near else 13,studied=True,
                 graze=5 if near else 0,elf=not near,weapon="main",gwmBonus=6)
        for surge in (False,True):
            seq=[]
            for r in range(3):
                base=[core]*( (4 if lv==20 else 3)*(1+int(surge and r==0)))
                if near:base.append(dict(core,dice=dice(1,4,3),flat=5,hewDice=dice(1,10,3),actionEconomy="bonus",gwmBonus=0))
                seq.append(base)
            add("T4 长柄／重弩"+("如潮" if surge else ""),seq,10 if near else 100,
                "究明攻击逐击传递；巨武器大师、箭术／长柄大师；柄击可在前一击重击时用完整武器。",int(surge),"长柄/重武器" if near else "弩")
    if cls=="Barbarian" and near:
        main=hit(dice(1,10),k+10,6+k,edge=True,graze=k,weapon="main",gwmBonus=6)
        turns=[]
        for i in range(3):
            seq=[main,main]+([dict(main,dice=dice(1,4),hewDice=dice(1,10),flat=k+4,actionEconomy="bonus",gwmBonus=0)] if i else [])
            seq[-1]=dict(seq[-1],dice=seq[-1]["dice"]+dice(2,10),noAdv=True)
            if "hewDice" in seq[-1]:seq[-1]["hewDice"]=dice(1,10)+dice(2,10)
            turns.append(seq)
        add("T4 狂暴长柄蛮击",turns,10,"前两击狂暴；一次弃优增2d10，首轮附赠开狂暴。",kit="长柄/重武器")
    if cls=="Ranger" and near:
        mark=dice(1,10 if lv==20 else 6)
        light=hit(dice(1,6)+mark,5,edge=True,elf=True,weapon="main")
        nick=dict(light,weapon="off",lightAttack="nick"); rapier=dict(nick,dice=dice(1,8)+mark,actionEconomy="bonus",lightAttack="dual")
        add("T4 印记双持·刺剑附赠",[[light,light,nick],[light,light,nick,rapier],[light,light,nick,rapier]],5,
            "首轮标记，之后双持客以刺剑补击。精灵之准对致命猎杀的优势生效。",kit="双持",conc=True)
    if cls in ("Wizard","Sorcerer","Bard") and (sus or not near):
        fist=hit(dice(11,8),edge=cls=="Sorcerer")
        own=(hit(dice(1,8)+dice(3,6),5,edge=True,weapon="main",cantrip=True) if near and cls=="Sorcerer" else
             hit(dice(2,6)+dice(3,8),5,weapon="main",cantrip=True) if near else hit(dice(4,10),edge=cls=="Sorcerer",cantrip=True))
        add("T4 毕格比之手＋"+("近战戏法" if near else "火焰箭"),[[fist],[fist,own],[fist,own]],5 if near else 120,
            "八环魔手贯穿三轮，术士首轮附赠天生术法。近距术士以后两轮用武器克敌，远程用火焰箭。",conc=True)
    if cls=="Ranger" and not near:
        a=hit(dice(1,10)+dice(1,10 if lv==20 else 6),11,13,edge=True,elf=True,weapon="main")
        turns=repeated([a,a])
        add("T4 印记重弩",turns,90,"印记首轮附赠；精灵之准、箭术、重武器大师、弩专家。",kit="弩",conc=True)
        extra=[]
        for i,rank in enumerate((0,5 if lv>=19 else 4,4 if lv>=19 else 3)):
            e=dict(a,link=save(dice(rank,10),17,"dex")) if i else a
            extra.append([e,e])
        add("T4 印记重弩·棘雹",extra,90,"首轮印记，随后每轮首次命中后附赠棘雹术，单目标。",1,"弩",True)
        if lv>=19:
            base=hit(dice(1,10),11,13,weapon="main")
            add("T4 迅捷箭袋",repeated([base,base,dict(base,flat=5),dict(base,flat=5)]),100,
                "首轮附赠施法时即射两次，以后附赠两击；五环位。",kit="弩",conc=True)
    if cls=="Paladin":
        main=hit(dice(1,6)+dice(1,8)+dice(1,4),5,mastery="vex",weapon="main")
        off=dict(main,dice=dice(1,6 if near else 4)+dice(1,8)+dice(1,4),mastery="",weapon="off",lightAttack="nick")
        # Ongoing burning and its CON save occur on the target's turn.
        sr=5 if lv>=19 else 4
        burn=[main,main,off]
        onhit=[dict(e,burn=sr,burnDC=17) for e in burn]
        add("T4 神恩·炽焰斩", [burn,onhit,burn+[dict(main,weapon="off",actionEconomy="bonus",lightAttack="dual")]],5 if near else 20,
            "首轮神恩；次轮第一发命中后炽焰斩。目标回合先受灼烧再豁免。",1,"双持")
    if cls=="Warlock" and not near:
        arrow=hit(dice(1,8)+dice(1,6),12,12,first=dice(1,6),weapon="main")
        for smite in (False,True):
            a=dict(arrow,first=arrow["first"]+(dice(6,8) if smite else []))
            turns=[[a]*3]+[[arrow]*3+[auto([],5)] for _ in range(2)]
            add("T4 契弓·癫狂巫咒"+("·魔能斩" if smite else ""),turns,30,
                "三次契弓，脆弱诅咒专注，癫狂巫咒后两轮附赠、目标限30尺。",int(smite),"弓",True)
    if cls=="Artificer":
        pet=hit(dice(1,6),5,11,pet=True)
        elem=hit(dice(2,8),5,8,pet=True,count=2)
        construct=hit(dice(1,8),8,11,pet=True,count=2)
        blade=(hit(dice(2,6)+dice(2,6)+dice(3,8),5,weapon="main",cantrip=True) if near else
               hit(dice(1,8)+dice(3,6),7,13,weapon="main",cantrip=True))
        swift=(hit(dice(2,6)+dice(2,6),5,weapon="main") if near else hit(dice(1,8),5,11,weapon="main"))
        place=5 if near else 60
        add("T4 自制元素／构装＋加速",[[elem],[elem,construct,swift,pet],[elem,construct,swift,blade,pet]],place,
            "风／土两份不同的稀有计划分两场启动；仆从首轮储法加速，次轮主人召构装。自制焰舌／+2弩。",kit="自制加速",conc=True)
        for bead in (False,True):
            helper=save(dice(8,6),15,"dex") if bead else pet
            add("T4 构装加速"+("·火球珠" if bead else ""),[[construct],[construct,blade,swift,helper],[construct,blade,swift,helper]],
                place,"仆从首轮储法加速、随后用力击或两颗自制火球珠；主人独立专注。",int(bead),"自制加速",True)
            if lv>=19:
                fist=hit(dice(5,8),0,13)
                body=hit(dice(1,6)+dice(2,6)+dice(3,8),5,weapon="main",cantrip=True) if near else blade
                extra=hit(dice(1,6)+dice(2,6),5,weapon="main") if near else swift
                add("T4 自制魔杖魔手加速"+("·火球珠" if bead else ""),[[fist],[fist,body,extra,helper],[body,extra,fist,helper]],place,
                    "丘陵巨人力量腰带或+2弩、+2战法师魔杖；仆从储法加速，魔手占本人专注及后续附赠。",int(bead),"自制加速",True)
    if cls in ("Barbarian","Fighter","Ranger","Paladin"):
        from .subclasses.martial_objects import identify_weapon_objects
        return identify_weapon_objects(cls,lv,lane,out)
    return out
