"""共同战斗题。每个分项四个独立任务日，成对地形先在同一天预算下比较。"""
from mechanics import *
from control import passes_resistance

# The historical, six-skill comparison and its legacy panels are replayed
# separately from the current route rules by strength.function.route_controls.
ROUTE_RULES = True


def route(c,names,*,scarce=True):
    return next(((n,m) for n in names if (m:=c.access(n,scarce=scarce))),None)


def survive_panel(c):
    t=c.t-1;cls=c.cls;lv=c.lv;dc=DC[t];hp=(c.hp+3)//4
    cold=withstand(c,False);warm=withstand(c,True)
    s=self_save(c,"dex",dc,"blast");evasion=cls in ("Rogue","Monk") and lv>=7
    dmg=(12,20,36,54)[t]
    def pulse(active):
        damage=dmg//2 if active and cls=="Monk" and lv>=18 else dmg
        return s.p*int((0 if evasion else damage//2)<hp)+(1-s.p)*int((damage//2 if evasion else damage)<hp)
    blast=R((pulse(False)+pulse(True))/2,"敏捷半伤／反射闪避／预开防御")
    if c.access("Divine Shield",intervention=False,wish=False):blast=R(1,"圣盾术覆盖当次冲击")
    mental=avg(self_save(c,"wis",dc,"fear"),self_save(c,"wis",dc,"mental"))
    p=self_save(c,"con",10+t//2,"focus",False).p
    q=self_save(c,"con",10+t//2,"focus").p
    if "bangle" in c.gear or cls=="Rogue" and lv==20:
        repeated=limited(p,q-p)
    elif cls=="Fighter" and lv>=9:
        charges=1+(lv>=13)+(lv>=17)
        from math import comb
        repeated=p+sum(F(comb(3,k))*p**(3-k)*(1-p)**k*min(k,charges)*check(10+t//2,c.save_mod("con")+lv) for k in range(4))/3
    else:repeated=q
    return (avg(cold,warm),blast,mental,R(repeated,"三次专注，按实际补救／反应计"))


def wake(c,distance):
    """在伤员下次行动前回复真正 HP。角色可移动30尺的地方另立阈，远位为隔台。"""
    if hasattr(c,"wake_option") and (option:=c.wake_option(distance)):return option
    if c.cls=="Cleric" and c.lv>=2 and distance<=30:return R(1,"神圣火花")
    if distance<=5 and ("potion" in c.gear or c.lay):return R(1,"喂药／圣疗")
    spells=["Healing Word","Mass Healing Word","Aid","Heal","Mass Heal","Power Word Heal","Mass Cure Wounds","Holy Nova","Aura of Vitality","Life Transference"]
    if distance<=5:spells.insert(0,"Cure Wounds")
    for name in spells:
        if name not in SPELL:continue
        dist=SPELL[name]["range"]["distance"]
        reach=30 if name in ("Holy Nova","Aura of Vitality") else dist.get("amount",5 if dist["type"]=="touch" else 0)
        if c.access(name) and distance<=reach:return R(1,name)
    from task_permissions import familiar_available
    if distance<=30 and c.access("Cure Wounds") and familiar_available(c):
        return R(1,"已在伤员旁的使魔传递触碰治疗")
    if distance<=90 and "potion" in c.gear and c.access("Dimension Door"):return R(1,"任意门＋附赠喂药")
    return R(0,"稳定不等于恢复行动")


def fast_distance(c,resource=True):
    """到位后必须还有一个主要动作。无需额外行动的速度与不同附赠路线取最远。"""
    s=c.speed; choices=[(s,"步行")]
    if c.cls=="Paladin" and c.lv>=5:choices.append((120,"骑乘已召来的坐骑疾走"))
    if c.cls=="Druid" and c.lv>=2 and resource:choices.append((80 if c.lv>=8 else 60,"附赠荒野变形，保留动作"))
    if c.cls=="Monk" and c.lv>=2 or c.cls=="Rogue" and c.lv>=2:choices.append((2*s,"附赠疾走"))
    if ROUTE_RULES and c.cls=="Treasure Hunter" and c.lv>=2:
        choices.append((2*s,"战斗轮内用 Cunning Action 附赠疾走"))
    if ROUTE_RULES and c.cls=="Champion" and resource:
        choices.append((2*s,"本次 Surge of Vigour 用于疾走，休息前不能再用"))
    if resource and c.cls=="Fighter" and c.lv>=2:
        choices.append((2*s+(s//2 if c.lv>=5 else 0),"如潮疾走与战术转移"))
    if resource and c.cls=="Barbarian" and c.lv>=7:choices.append((s+s//2,"狂暴时直觉猛扑"))
    if c.access("Misty Step",scarce=resource):choices.append((s+30,"迷踪步并移动"))
    if c.access("Expeditious Retreat",scarce=resource):choices.append((2*s,"迅捷撤退"))
    if c.access("Jump",scarce=resource):choices.append((s+20,"跃动术"))
    if c.ready and c.access("Longstrider",scarce=resource):
        choices.append(((s+10)*(2 if c.cls in ("Monk","Rogue") and c.lv>=2 else 1),"预付大步奔行"))
    if c.ready and c.access("Haste",scarce=resource):choices.append((4*s,"预开加速并用额外疾走"))
    if c.ready and c.access("Fly",scarce=resource):choices.append((60,"预开飞行术"))
    if "speed" in c.gear:choices.append((2*s,"速度之靴"))
    if hasattr(c,"movement_options"):choices.extend(c.movement_options(resource))
    return max(choices,key=lambda x:x[0])


def transfer(c,distance,remote=False,liquid=False,group=False):
    if ROUTE_RULES and c.cls=="Monk" and c.lv>=10 and not remote and not group and distance<=2*c.speed:
        return R(1,"疾步如风付一点功力，带五尺内自愿的大型或更小邻伴疾走")
    if hasattr(c,"carry_option") and (option:=c.carry_option(distance,remote,liquid,group)):return option
    if c.access("Teleport") and (not remote):return R(1,"已知无误落点的传送术")
    if not remote and not group and c.access("Dimension Door") and distance<=500:return R(1,"任意门携邻伴")
    if c.access("Rescue") and distance<=120 and not group:return R(1,"救援术，乘员在原点60尺内")
    if liquid:
        if c.access("Water Walk"):return R(1,"水上行走")
        if c.cls=="Monk" and c.lv>=10 and not group:return R(1,"疾步带邻伴沿水面行走")
    if not remote:
        if not group and c.cls=="Druid" and c.lv>=8:return R(1,"已学巨鹰形态，指定同伴已有登乘窗口")
        if not group and c.cls=="Paladin" and c.lv>=5 and distance<=60:return R(1,"精类坐骑与唯一乘员")
        if not group and c.cls=="Paladin" and c.lv>=13:return R(1,"实际以四环召来的飞行坐骑")
        if c.access("Fly") and not group:return R(1,"给指定乘员飞行术")
        if "wings" in c.gear and not group and c.window in WINDOWS[2:] and distance<=60:return R(1,"乘员已同调并预先起飞，本回合可疾走60尺")
        if c.access("Wind Walk") and c.ready:return R(1,"预先同队风行")
        if c.access("Polymorph") and not group:return R(1,"自愿同伴变成可飞形态")
    return R(0,"指定人员未能及时通过")


def mobil(c):
    t=c.t-1;short=(30,45,60,60)[t];d=(45,60,80,100)[t]
    dist,note=fast_distance(c);repeat,base=fast_distance(c,False)
    paid=any([c.cls in ("Monk","Rogue") and c.lv>=2,c.cls=="Paladin" and c.lv>=5,repeat>=d])
    copies=3 if paid else (1 if c.cls=="Fighter" and c.lv<17 else min(3,sum(c.slots[1:])) if c.slots else 2 if c.cls=="Barbarian" and c.lv>=7 else 1)
    if c.cls=="Fighter" and c.lv>=17:copies=2
    if c.cls=="Druid" and c.lv>=2:copies=max(copies,2)
    if ROUTE_RULES and c.cls=="Champion":copies=1
    def repeated(target):
        if repeat>=target:return ONE
        if dist<target:return Z
        return F(min(3,copies),3)
    terrain=(c.cls=="Ranger" and c.lv>=6 or c.cls=="Monk" and c.lv>=9 or c.cls=="Druid" and c.lv>=4 or
             c.ready and (bool(c.access("Fly")) or "wings" in c.gear) or bool(c.access("Misty Step")) or
             c.cls=="Rogue" and c.lv>=2)
    self_move=avg(R((int(dist>=short)+int(dist>=d))/F(2),note),R(terrain,"30尺陡壁或水道，能否跨越并留下主动作" ) if t else R(dist>=short,"30尺平地"))
    return (self_move,transfer(c,(35,50,80,100)[t]),avg(transfer(c,(45,90,110,120)[t],True),transfer(c,(30,50,75,90)[t],liquid=True,group=True)),
            R((repeated(short)+repeated(d))/2,"常见与远端两档到位，各分三处"))


def rescue_panel(c):
    t=c.t-1;lv=c.lv
    available=fast_distance(c)[0];remote=bool(c.access("Healing Word") or c.access("Mass Healing Word"))
    reaches=[remote and d<=60 or available>=d for d in ((30,40),(40,60),(45,75),(60,90))[t]]
    a=avg(wake(c,(10,30,30,60)[t]),R(F(sum(reaches),2),"常见与远端伤员，赶到用医药包／及时治疗"))
    needed=(4,6,12,20)[t]
    defense=route(c,("Warding Bond","Protection from Energy","Death Ward","Polymorph"))
    aid=c.access("Aid"); gain=5*max(0,c.rank-1) if aid and aid not in ("神圣干预","储法物品") else 5 if aid else 0
    b=avg(R(bool(defense) or gain>=needed,defense[0] if defense else "援助术增加血线上限"),transfer(c,(35,50,70,90)[t]))
    condition=("中毒","麻痹","魅惑","震慑")[t]
    opts=[R(0,"没有及时解除")]
    if c.lay and (t==0 or lv>=14):opts.append(R(1,"圣疗／复苏之触"))
    allowed=(("Lesser Restoration","Protection from Poison","Heal","Power Word Heal"),("Lesser Restoration","Power Word Heal"),
             ("Calm Emotions","Greater Restoration","Power Word Heal"),("Power Word Heal",))[t]
    cure=route(c,allowed)
    if cure:opts.append(R(1,cure[0]+" 应对"+condition))
    if t==2 and c.cls=="Bard" and lv>=7:opts.append(R(adv(check(DC[t],2)),"反迷惑，当次失败可重掷"))
    earlier=base_recovery(c)
    from group_recovery import group_option
    group=group_option(c)
    return a,b,best(*opts),best(earlier,R(group,"三批各两名实到伤员，群疗逐槽结算并封顶"))


def base_recovery(c):
    # 三批各两名伤员，每人都有相同真实缺口。给一次治疗的患者不再领取别的治疗，
    # 圣疗池可分给其余患者；每一枚槽只用一次。
    t=c.t-1;lv=c.lv
    missing=(12,35,55,90)[t]
    def delivered(dist):return sum(p*min(x,missing) for x,p in dist)
    low=Z
    extra=getattr(c,"healing_modifier",0)
    if c.base_access("Cure Wounds"):low=delivered(dice(2,8,c.prime+extra))
    if c.base_access("Healing Word"):low=max(low,delivered(dice(2,4,c.prime+extra)))
    if c.base_access("Goodberry"):low=max(low,min(missing,10))
    special=[]
    if c.cls=="Cleric" and lv>=2:
        charges=chassis(c.cls)["classTableGroups"][0]["rows"][lv-1][0]
        special.extend([delivered(dice(1+sum(lv>=x for x in (7,13,18)),8,c.prime))]*charges)
    if c.cls=="Artificer" and lv>=11 and c.window==WINDOWS[3]:
        special.extend([delivered(dice(2,8,c.prime))]*(2*c.prime))
    if hasattr(c,"treatments"):special.extend(c.treatments(missing))
    if "potion" in c.gear:special.append(delivered(dice(2,4,2)))
    pool=5*lv if c.lay else 0
    big=[(0,0,Z,0)]
    for name,n,amount in (("Mass Heal",2,2*missing),("Power Word Heal",2 if c.cls=="Bard" and lv==20 else 1,missing*(2 if c.cls=="Bard" and lv==20 else 1)),
                          ("Heal",1,min(70,missing)),("Aura of Vitality",2,2*delivered(dice(10,6)))):
        method=c.access(name)
        if method:big.append((1,n,amount,int(method not in ("神圣干预","储法物品","秘奥") and not (method=="祈愿复制" and c.greater))))
    outcomes=[]
    for used,patients,large,expense in big:
        for i in range(1+min(3-used,max(0,sum(c.slots)-expense))):
            values=sorted([low]*i+special,reverse=True)
            for k in range(min(6-patients,len(values))+1):
                outcomes.append(large+sum(values[:k])+min(pool,(6-patients-k)*missing))
    return R(F(max(outcomes),6*missing),"三段战间六名伤员，单个缺口封顶并逐次扣除资源")


def stop(c,ground,count=1,margin=0,resource=True,lr=0,mindproof=False):
    t=c.t-1;cls=c.cls;lv=c.lv;N=count
    opts=[R(0,"目标照常完成动作")]
    def add(p,n,label):opts.append(R(p*F(min(n,N),N),label))
    def failed(bonus,spell_dc=None):
        return (1-check(spell_dc or c.dc,bonus)) if not lr else Z
    resist=ENEMY[t];h,_=hit(c,c.prof+(c.stat("str") if cls in ("Barbarian","Paladin") else c.stat("dex"))+
                              2*(cls=="Fighter" or cls=="Ranger" and lv>=2))
    if ground:
        if "watergem" in c.gear and resource:
            # 破一颗后水元素紧接操作者行动。狭道内至多两名中型目标能同处其空间。
            add(1-check(15,resist),2,"水元素包卷，额外行动者")
        if c.cls=="Barbarian" and c.lv>=3 and c.variant=="图腾" and not margin:
            add(ONE,N,"束地图腾回合末脉冲")
        for spell in ("Web","Entangle","Spike Growth","Grave Ground","Hunger of Hadar","Wall of Force","Wall of Stone","Insect Plague"):
            if c.access(spell,scarce=resource,intervention=resource):add(ONE,N,spell+" 必经地形")
        if cls in ("Fighter","Ranger","Rogue","Paladin","Barbarian"):
            edge=1 if cls=="Rogue" and lv>=3 or cls=="Barbarian" and lv>=2 or cls=="Ranger" and lv>=17 and resource else 0
            p=adv(h) if edge else h
            attacks=c.attacks*(2 if cls=="Fighter" and resource and lv>=2 else 1)
            if margin==0:
                if N==1:add(any_hit(p,attacks),1,"精通缓速／推离")
                else:add(p,min(attacks,N),"分配精通攻击")
            elif cls=="Barbarian" and lv>=9:add(h,1,"残暴打击减速15尺")
            elif cls=="Rogue" and lv>=5:add(p*failed(resist,8+c.prof+c.stat("dex")),1,"缓速＋摔绊")
            elif cls=="Fighter" and lv>=9 and attacks>=2:
                add(1-(1-h)**attacks-attacks*h*(1-h)**(attacks-1),1,"两次推离超过移动余量")
        if c.cls=="Warlock" and lv>=2:
            beams=1+sum(lv>=x for x in (5,11,17));p=hit(c,c.prime+c.prof)[0]
            if not margin:add(any_hit(p,beams) if N==1 else p,min(beams,N),"魔能爆斥力")
            elif beams>=2:add(1-(1-p)**beams-beams*p*(1-p)**(beams-1),1,"同目标至少两次斥力")
        if cls in ("Wizard","Artificer","Sorcerer") and not margin:
            p=hit(c,c.prime+c.prof,int(cls=="Sorcerer" and resource))[0];add(p,1,"冷冻射线")
    if cls=="Monk" and lv>=5 and resource:
        h=hit(c,c.prof+c.stat("dex"))[0];attempts=c.attacks+(0 if ground else 2+int(lv>=10))
        add(any_hit(h,attempts)*(1 if ground else failed(resist)),1,"震慑拳，成功豁免仍减半移动")
    if cls=="Rogue" and lv>=14 and not ground:
        add(adv(h)*failed(resist,8+c.prof+c.stat("dex")),1,"偷袭扣六骰击昏")
    if cls=="Paladin" and ground and lv>=9 and resource:add(failed(resist),c.prime,"弃绝众敌")
    for name,save,n in (("Command",resist,max(1,c.rank)),("Hold Person",resist,max(1,c.rank-1)),
            ("Hypnotic Pattern",resist,N),("Banishment",max(0,resist-2),max(1,c.rank-3)),("Mass Suggestion",resist,N),
            ("Power Word Stun",0,1),("Polymorph",resist,1),("Sleep",resist,1)):
        if mindproof and name in ("Hold Person","Hypnotic Pattern","Sleep","Mass Suggestion"):continue
        mode=c.access(name,scarce=resource,intervention=resource)
        if not mode:continue
        # 写清目标一直有足够HP抵住律令，普通类人无魅惑免疫。
        if name=="Power Word Stun":
            if ground:add(ONE,1,name+" 超过150HP时速度仍归零")
            continue
        effective_n=1 if mode in ("神圣干预","祈愿复制") and name in ("Command","Hold Person","Banishment") else n
        add(failed(save,c.dc+int(cls=="Sorcerer" and resource)),effective_n,name)
    if hasattr(c,"stop_options"):opts.extend(c.stop_options(ground,count,margin,resource,lr,mindproof))
    return best(*opts)


def anti_panel(c):
    t=c.t-1;lv=c.lv;dc=DC[t];r=(1,3,5,7)[t];hard=min(9,r+2)
    counter=c.access("Counterspell",intervention=False)
    a=R((1-check(8+c.prof+c.prime+int(c.cls=="Sorcerer" and c.ready),ENEMY[t])) if counter else 0,"法术反制反应" if counter else "无当前反应")
    # 高阶压力：施术无成分时，反制没有触发资格。
    if t>=2:a=avg(a,R(0,"无成分施法"))
    def strip(rank):
        mode=c.access("Dispel Magic")
        if not mode:return R(0,"法术源已离场")
        paid=(min(c.rank,9) if mode in ("常备","换备") else 3)
        p=ONE if paid>=rank else check(10+rank,c.prime+c.genius)
        return R(p,"解除魔法，"+mode)
    return a,strip(r),strip(hard),R(break_focus(c),"常驻武器／戏法按真实伤害逐次断专注")


def control_panel(c):
    t=c.t-1;n=(2,3,3,4)[t];res=ENEMY[t]
    runner=avg(stop(c,True),stop(c,True,margin=10))
    multi=avg(stop(c,True,n),stop(c,True,n,10))
    idle=stop(c,False) if t<2 else avg(stop(c,False),stop(c,False,mindproof=True))
    lr=(0,1,1,2)[t]
    close=R(0,"治疗者仍能触碰")
    for spell in ("Silence","Wall of Force","Wall of Stone","Forcecage"):
        if c.access(spell):close=R(1,spell+" 隔绝伤员");break
    if close.p==0:
        grip_dc=8+c.prof+c.stat("dex" if c.cls=="Monk" else "str")
        grip=1-check(grip_dc,res)
        count=c.attacks+(2+int(c.lv>=10) if c.cls=="Monk" and c.lv>=2 else 0)
        if c.cls=="Fighter" and c.lv>=2:count*=2
        p=passes_resistance([grip]*count,int(lr))
        close=best(close,R(p,"擒抱并拖离"),R(stop(c,False).p*(1-check(c.dc,res)) if lr==1 and c.access("Counterspell",intervention=False) else stop(c,False).p if not lr else 0,"先失能再反制"))
    distant=route(c,("Wall of Force","Wall of Stone","Forcecage","Hallow"))
    compressed=c.intervention or c.base_access("Wish")
    far=R(1,"实体分隔／60尺静默圣居") if compressed or distant and distant[0]!="Hallow" else R(idle.p if not lr else 0,"治疗者另有远距附赠治疗")
    archer_hit=attack_chance(AC[t],(4,6,8,10)[t])
    hard=stop(c,False,n)
    ranged=1-archer_hit*(1-hard.p)
    if route(c,("Wall of Force","Wall of Stone","Forcecage")):ranged=1
    elif c.access("Web"):ranged=max(ranged,1-archer_hit+archer_hit*(1-archer_hit)*(1-check(c.dc,res)))
    repeat=avg(stop(c,True,resource=False),stop(c,True,margin=10,resource=False))
    # 三个一小时间隔分开；只留一次有限主路线，另外两次重新选常驻后备。
    recurring=R((runner.p+2*repeat.p)/3,"余量一次＋两次常驻")
    soft=stop(c,False,resource=False)
    measured=F(1,2)+soft.p/2
    if c.access("Command",intervention=False):measured=max(measured,F(1,2)+F(1,4)*(1-check(c.dc,res)))
    return (avg(runner,idle),avg(multi,R(ranged,"实际三方射击／物理遮挡")),avg(close,far),avg(recurring,R(measured,"两次校准，保留专注")))
