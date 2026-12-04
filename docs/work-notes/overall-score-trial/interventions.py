"""守闸脚本只发放当级角色卡实际有资格支付的干预。"""
from day_damage import payments
from recon_cards import WINDOWS
from mechanics import check


def moves(c):
    choices = []
    def add(name, kind, resource, action, *, flat=0, dice=0, sides=0, count=1, reach=30, conc=False, uses=1, delay=0):
        lightbringer=(30 if c.lv>=18 else 10) if short=="Holy" and c.lv>=7 and (kind=="pool" or "/" in name or "／" in name) else 0
        choices.append((name, kind, resource, action, flat, dice, sides, count, reach, int(conc), uses, delay,lightbringer))

    spec = getattr(c, "spec", None)
    short = spec.short if spec and c.lv >= 3 else ""
    life = short == "Life"
    divine = c.intervention or c.base_access("Wish") == "秘奥"
    # Each figure is from the 2024 spell or its verified published successor.
    spell_names = ("Aid","Heroism","Healing Word","Cure Wounds","Mass Healing Word","Mass Cure Wounds",
                   "Heal","Mass Heal","Power Word Heal","Aura of Vitality","Death Ward",
                   "Wall of Force","Wall of Stone","Wind Wall","Beacon of Hope","Prayer of Healing",
                   "Holy Nova","Healing Spirit","Leomund's Tiny Hut","Warding Bond","Prayer of Mending","Tortoise Shell","Motivational Speech")
    for spell in spell_names:
        for rank,_,_,method in payments(c,spell,c.rank,divine):
            resource={"用位":"slot","祈愿复制":"slot","干预":"intervention","进阶干预":"intervention",
                      "九环秘奥祈愿":"arcanum","储法":"storage"}.get(method,"free:"+spell)
            label=spell+"／"+method
            pulse_life=life and method=="用位"
            extra=c.prime+(2+rank if pulse_life else 0)
            if short=="Alchemist" and c.lv>=5 and method=="用位":extra+=c.stat("int")
            # Touch targets can gather before beginning work, but cannot leave a station afterwards.
            if spell=="Aid":add(label,"aid",resource,"main",flat=5*(rank-1),count=3)
            elif spell=="Heroism":add(label,"heroism",resource,"main",flat=max(0,c.prime),count=rank,reach=5,conc=True)
            elif spell in ("Wall of Force","Wall of Stone","Wind Wall"):
                add(label,"wall",resource,"main",count=4,reach=120,conc=True)
            elif spell=="Death Ward":add(label,"deathward",resource,"main",reach=5)
            elif spell=="Beacon of Hope":add(label,"beacon",resource,"main",count=4,conc=True)
            elif spell=="Prayer of Healing":
                if method in ("干预","进阶干预","祈愿复制","九环秘奥祈愿"):
                    # Each municipal operator still owns one d8 Hit Die and +2 Constitution.
                    add(label,"prayer",resource,"main",dice=2,sides=8,count=4,flat=2)
            elif spell=="Leomund's Tiny Hut":
                if method in ("干预","进阶干预","祈愿复制","九环秘奥祈愿"):
                    add(label,"hut",resource,"main",count=4,reach=10)
            elif spell=="Warding Bond":
                # The municipal kit has no paired platinum rings. These castings waive components.
                if method in ("干预","进阶干预","祈愿复制","九环秘奥祈愿"):
                    add(label,"wardbond",resource,"main",reach=5,flat=c.hp)
            elif spell=="Prayer of Mending":
                add(label,"mending",resource,"main",flat=c.prime,dice=1,sides=8,uses=rank+2,reach=60)
            elif spell=="Tortoise Shell":
                add(label,"tortoise",resource,"main",flat=3,reach=5,conc=True)
            elif spell=="Motivational Speech":
                if c.ready or method in ("干预","进阶干预","祈愿复制","九环秘奥祈愿"):
                    direct=method in ("干预","进阶干预","祈愿复制","九环秘奥祈愿")
                    add(label,"temp",resource,"main" if direct else "rest",flat=5*(rank-2),count=4,reach=60)
            elif spell=="Healing Spirit":
                add(label,"spiritheal",resource,"bonus" if method=="用位" else "main",
                    dice=rank-1,sides=6,uses=max(2,1+c.prime),reach=60,conc=True)
            elif spell=="Aura of Vitality":
                add(label,"vitality",resource,"main",dice=2,sides=6,conc=True)
            else:
                ba=spell in ("Healing Word","Mass Healing Word") and method not in ("干预","进阶干预","祈愿复制","九环秘奥祈愿")
                n,faces,flat,count,reach={
                    "Healing Word":(2*rank,4,extra,1,60),"Cure Wounds":(2*rank,8,extra,1,5),
                    "Mass Healing Word":(rank-1,4,extra,4,60),
                    "Mass Cure Wounds":(rank,8,extra,4,90),
                    "Heal":(0,0,70+10*(rank-6)+(2+rank if pulse_life else 0),1,60),
                    "Mass Heal":(0,0,700,4,60),"Power Word Heal":(0,0,700,2 if c.cls=="Bard" and c.lv==20 else 1,60),
                    "Holy Nova":(rank-1,6,(2+rank if pulse_life else 0),4,30)}[spell]
                if life and c.lv>=17:flat+=n*faces;n=0
                add(label,"heal",resource,"bonus" if ba else "main",dice=n,sides=faces,flat=flat,count=count,reach=reach)

    if c.cls=="Cleric" and c.lv>=2:
        add("神圣火花","heal","channel","main",dice=1+sum(c.lv>=v for v in (7,13,18)),
            sides=8,flat=c.stat("wis"))
    if c.cls=="Fighter" and c.lv>=9:add("不屈","focusreroll","indomitable","passive",flat=c.lv)
    if c.cls=="Monk" and c.lv>=14:add("功力挽回","focusreroll","focus","passive")
    if c.genius:add("灵光一闪","focusonce","genius","passive",flat=c.genius)
    if short=="Bladesinger":add("剑歌专注","focusbonus","bladesong","bonus",flat=c.stat("int"))
    if short=="Stars" and c.mode=="龙":add("龙形星象","focusfloor","wildshape","bonus",flat=10)
    if c.lay:add("圣疗","pool","lay","bonus",flat=5*c.lv,reach=5,uses=5)
    if short=="Twilight":add("暮光庇护","twilight","channel","main",flat=c.lv,dice=1,sides=6,count=4)
    if short=="Artillerist":
        add("防御者炮台","cannon","cannon","main",flat=max(1,c.prime),dice=1+int(c.lv>=9),sides=8,count=4,reach=10,delay=2 if c.lv>=15 else 0)
    if short=="Forge" and c.window==WINDOWS[-1]:
        add("熔炉祝福","armor","forge","rest",flat=1,reach=5)
    if short=="World Tree":
        add("树之活力","tree","rage","bonus",dice=2+(c.lv>=9)+(c.lv>=16),sides=6,reach=10,delay=1)
    if short=="Storm Herald" and c.mode=="冻原":
        add("冻原风暴灵光","tundra","rage","bonus",flat=2+sum(c.lv>=v for v in (5,10,15,20)),count=4,reach=10)
    if short=="Glamour":
        add("激励披风","mantle","inspiration","bonus",dice=1,sides=c.bi,count=max(1,c.stat("cha")),reach=60)
    if short=="Shepherd" and c.mode=="熊":
        add("熊灵图腾","temp","wildtotem","bonus",flat=5+c.lv,count=4,reach=90)
    if short=="Celestial":
        add("疗愈之光","healinglight","light","bonus",dice=min(1+c.lv,max(1,c.stat("cha"))),sides=6,flat=1+c.lv,reach=60,uses=5)
        if c.lv>=10 and c.window in WINDOWS[2:]:
            add("天界韧性","temp","resttemp","rest",flat=c.lv//2+c.stat("cha"),count=4,reach=60)
    if short=="Dreams":
        add("夏庭甘霖","dreamheal","dream","bonus",dice=max(1,c.lv//2),sides=6,flat=c.lv,reach=120,uses=5)
    if short=="Life":
        add("维持生命","preserve","channel","main",flat=5*c.lv,count=4)
    if short=="Discipline" and c.lv>=6:
        add("光明屏障","atonedshield","channel","bonus",flat=c.lv+c.stat("wis"),count=4,reach=1000)
    if short=="Holy":
        add("Beacon of Light","beaconlight","channel","main",reach=60)
        if c.lv>=20:add("Holy Deliverance","holyaura","holycap","bonus",flat=c.stat("cha")+c.prof,count=4,reach=30)
    if short=="Ancients" and c.lv>=7:
        add("抗魔灵光","radiantresist","aura","passive",count=4,reach=30 if c.lv>=18 else 10)
    if short in ("Redemption","Crown") and c.lv>=7:
        add("反应代受","redirect","reaction","passive",flat=c.hp,reach=30 if short=="Redemption" and c.lv>=18 else (10 if short=="Redemption" else 5),uses=5)
    if short=="Peace" and c.lv>=6:
        add("守护联结","bondguard","bond","main",flat=c.hp,count=min(4,c.prof-1),reach=60 if c.lv>=17 else 30,uses=5,delay=2 if c.lv>=17 else 0)
    if short=="Psi Warrior":
        add("庇护力场","reduce","psi","passive",dice=1,sides=6+2*sum(c.lv>=v for v in (5,11,17)),flat=c.stat("int"),uses=1)
    if short=="Spiritual Guardian" and c.lv>=6:
        add("英灵护盾","spiritguard","rage","bonus",dice=2+(c.lv>=9)+(c.lv>=16),sides=6,uses=5)
    if short=="Fathomless" and c.lv>=6:
        add("守护卷须","spiritguard","tentacle","bonus",dice=1+(c.lv>=10),sides=8,reach=10,uses=5)
    if short=="Abjurer" and c.lv>=6:
        add("投射护罩","wardpool","ward","passive",flat=2*c.lv+c.stat("int"),uses=5)
    if short=="Clockwork" and c.lv>=6:
        add("守序壁垒","bastion","sorcery","main",dice=min(5,c.lv),sides=8)
    return tuple(sorted(set(choices)))


FIELDS=("name","kind","resource","action","flat","dice","sides","targets","reach","concentration","uses","delay","healAura")


def return_gate(c,options):
    """One further action: break the spell on the relay or release its mechanical latch."""
    dc=(12,15,17,19)[c.t-1]
    mod=c.mod("Sleight","dex");floor=10 if c.cls=="Rogue" and c.lv>=7 and c.trained("Sleight") else 1
    hand=check(dc,mod,floor)
    if c.genius:hand=max(hand,check(dc,mod+c.genius,floor))
    if c.cls=="Fighter" and c.lv>=2:hand=sum(check(dc,mod+i,floor) for i in range(1,11))/10
    if c.cls=="Rogue" and c.lv==20 and 20+mod>=dc:hand=1
    paid=getattr(c,"paid","")
    def after_failure(goal,bonus,low=1):
        if paid!="Tactical Combatant":return check(goal,bonus,low)
        if c.cls=="Fighter" and c.lv>=2:
            return sum(check(goal,bonus+x+y,low) for x in range(1,7) for y in range(1,11))/60
        return sum(check(goal,bonus+x,low) for x in range(1,7))/6
    if paid=="Tactical Combatant":hand=max(hand,after_failure(dc,mod,floor))
    source=c.base_access("Dispel Magic")
    level=(1,3,5,7)[c.t-1]
    known=set(c.known);tested={"Dispel Magic","Wish"}
    tested.update(a[0].split("／")[0] for a in options if "／" in a[0])
    missing=tuple(sorted(n for n in tested if n!="Wish" and c.base_access(n)=="换备"))
    kept=tuple(sorted(known&tested))
    cap=0
    if c.window==WINDOWS[-1]:cap=3 if c.cls in ("Wizard","Cleric","Druid","Artificer","Apothecary") else 1
    if c.cls=="Wizard" and c.lv>=5 and c.window==WINDOWS[2]:cap=1
    variants=[];by_budget={}
    for allow in (False,True):
        values=[]
        for mask in range(16):
            slot=0 if mask&1 else c.rank
            di=(c.intervention and not mask&2) or (c.base_access("Wish")=="秘奥" and not mask&4)
            best=float(hand)
            if (slot,di) not in by_budget:by_budget[slot,di]=payments(c,"Dispel Magic",slot,di)
            for rank,_,_,how in by_budget[slot,di]:
                if how=="用位" and source=="换备" and not allow:continue
                check_mod=c.prime+(c.prof if getattr(getattr(c,"spec",None),"short","")=="Abjurer" and c.lv>=10 else 0)
                best=max(best,1. if rank>=level else float(after_failure(10+level,check_mod)))
            if getattr(getattr(c,"spec",None),"short","")=="Clockwork" and c.lv>=18 and level<=6 and not mask&8:best=1.
            values.append(round(best,12))
        variants.append(tuple(values))
    return (min(4,len(known)),cap,missing,kept,*variants)
