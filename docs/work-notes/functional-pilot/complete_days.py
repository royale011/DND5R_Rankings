"""三种冒险日，同一支队的早晚共享资源；先决策，再揭晓晚间分支。"""
from dataclasses import dataclass,replace
from fractions import Fraction as F
from functools import lru_cache
from itertools import product

from complete_aspects import (REF,HOLD,WINDOWS,attack_chance,aura,break_concentration,casting,cha,
                              chance,check,dex,lock,pb,persuasion,saving_throw,spell,spell_level,wis,
                              attack,ruptures,save_damage,d20_hit)
from complete_damage import damage_day
from seats import advantage

DAYS=("驿站追缴","证人护送","封路撤回")
SHELLS=("混合队","同阶诗人队")


@dataclass(frozen=True)
class State:
    seat:bool
    bard:bool
    die:bool
    intervention:bool


@dataclass(frozen=True)
class Start:
    value:F
    state:State
    method:str


@dataclass(frozen=True)
class Cover:
    method:str
    wake:bool=False
    bless:bool=False
    fearless:bool=False
    inspire:bool=False


def bard_die(lv):return 10 if lv>=10 else 8


def morning(name,lv,day,w,solver,state):
    if day==DAYS[0]:
        p=lock(name,lv)
        yield Start(p,state,"工具，保留余位")
        if name=="牧师":
            tool=max(chance(15,2+pb(lv),guidance=True),chance(15,5,guidance=True))
            yield Start(tool,state,"神导巧手，熟练代理人")
            if w==WINDOWS[3] and state.seat:
                yield Start(advantage(p),replace(state,seat=False),"强化属性，由有工具者开锁")
        if state.seat and spell(name,lv,"Knock",w):
            yield Start(F(1),replace(state,seat=False),"席位施展敲击术")
        if state.bard:yield Start(F(1),replace(state,bard=False),"诗人施展敲击术")
        return

    dc=15
    guide=name=="牧师"
    # 此处的登记代理和在场诗人都可以发言。法术须在进入问话区前施展。
    ready=w!=WINDOWS[0] or day==DAYS[2]
    own=persuasion(name,lv,dc,guide=guide and ready)
    if solver:
        bard_mod=4+int(lv>=8)+pb(lv)
        bard_p=chance(dc,bard_mod,guidance=guide and ready)
        own=max(own,bard_p)
    yield Start(own,state,"授权代表交涉，保留余位")
    if state.die and day==DAYS[1] and ready:
        # 发给晨间代表后便不能转交夜间的另一名受护者。可靠才能在其合法检定上保留。
        mod=cha(name,lv)+(pb(lv) if name in ("游荡者","牧师",HOLD) else 0)
        floor=10 if name=="游荡者" and lv>=7 else 1
        size=bard_die(lv)
        guides=range(1,5) if guide else (0,)
        aided=sum(check(dc,mod+d+g,floor) for d,g in product(range(1,size+1),guides))/(size*len(guides))
        proxy=chance(dc,2,guidance=guide,die=size)
        yield Start(max(aided,proxy),replace(state,die=False),"诗人将最后一颗激励给晨间发言者")
    gate="Zone of Truth" if day==DAYS[1] else "Sending"
    gate_label="诚实之域" if day==DAYS[1] else "短讯术"
    if state.seat and spell(name,lv,gate,w):
        yield Start(F(1),replace(state,seat=False),"席位用"+gate_label)
    if state.intervention:
        yield Start(F(1),replace(state,intervention=False),"神圣干预施展"+gate_label)
    if day==DAYS[2] and state.bard:
        yield Start(F(1),replace(state,bard=False),"诗人传讯，消耗自己的三环位")


def seat_cover(name,lv,w,state,near):
    yield Cover("近处用公用药水" if near else "原地准备",wake=near)
    healer=name=="牧师"
    pal=name==HOLD
    if healer:yield Cover("神圣火花",wake=True)
    if state.seat:
        if healer or pal:
            yield Cover("援助术救醒",wake=True)
            yield Cover("祝福术＋近处药水或圣疗",wake=near,bless=True)
        if name=="法师" and lv>=7 and not near:
            yield Cover("任意门后附赠动作喂药",wake=True)
        if healer and spell(name,lv,"Calm Emotions",w):
            yield Cover("安定心神＋近处药水",wake=near,fearless=True)
        if pal and near and spell(name,lv,"Heroism",w):
            yield Cover("英雄气概＋圣疗",wake=True,fearless=True)
    if state.intervention:
        yield Cover("干预安定心神＋近处药水",wake=near,fearless=True)
        if state.seat:
            yield Cover("干预安定心神＋附赠治愈真言",wake=True,fearless=True)


def rear_cover(solver,state,near):
    yield Cover("后援守住通路")
    if solver:
        if state.die:yield Cover("诗人激励夜间守卫",inspire=True)
        if state.bard:
            yield Cover("诗人援助术＋保留的激励",wake=True,inspire=state.die)
            if near:yield Cover("诗人英雄气概",fearless=True)


@lru_cache(None)
def fear_save(dc,mod,bless=False,die=0,counter=False):
    if not counter:
        return chance(dc,mod,guidance=bless,die=die)
    # 每次失败只触发一次反迷惑。祝福骰保留，激励骰只能用一次。
    bonuses=range(1,5) if bless else (0,)
    result=F(0)
    for bonus in bonuses:
        retry=chance(dc,mod+bonus,adv=True)
        with_die=chance(dc,mod+bonus,adv=True,die=die)
        for face in range(1,21):
            deficit=dc-mod-bonus-face
            if deficit<=0:
                result+=1
            else:
                rescue=F(max(0,die-deficit+1),die) if die else F(0)
                result+=max(with_die,rescue+(1-rescue)*retry)
    return result/(20*len(bonuses))


@lru_cache(None)
def escort_night(name,lv,w,solver,state,suppress_protection=False,countercharm=True):
    measures=[]
    for near in (True,False):
        outcomes=[]
        for s,h in product(seat_cover(name,lv,w,state,near),rear_cover(solver,state,near)):
            immune=s.fearless or h.fearless or (name==HOLD and lv>=10 and near)
            react=countercharm and solver and lv>=7 and not immune
            saved=F(1) if immune else fear_save(15,2+(aura(name,lv) if near and not suppress_protection else 0),
                                                s.bless,bard_die(lv) if h.inspire else 0,react)
            value=(int(s.wake or h.wake)+saved)/2
            outcomes.append((value,s.method+"／"+h.method+("，失败后可用反迷惑" if react else "")))
        measures.append(max(outcomes,key=lambda x:x[0]))
    return (measures[0][0]+measures[1][0])/2,"近 "+measures[0][1]+"；远 "+measures[1][1]


def stop_runner(name,lv,fast,state):
    p=attack_chance(16,dex(name,lv)+pb(lv))
    if name=="游荡者":
        p=advantage(p)
        if fast:p*=1-saving_throw(8+dex(name,lv)+pb(lv),2)
        return p,"瞄准轻弩"+("与摔绊" if fast else "")
    if name=="法师":
        if state.seat:return F(1),"二环以上位蛛网"
        return (F(0) if fast else attack_chance(16,casting(name,lv)+pb(lv))),"冷冻射线"
    if name=="牧师":
        if state.intervention:return F(1),"干预施展疫病虫群封路"
        if state.seat:return 1-saving_throw(8+pb(lv)+wis(name,lv),2),"命令停下"
    if name==HOLD:
        p=attack_chance(16,4+pb(lv))
        a=F(0) if fast else 1-(1-p)**2
        can_order=state.seat or lv>=9
        b=1-saving_throw(8+pb(lv)+cha(name,lv),2) if can_order else F(0)
        return (a,"两次缓速标枪") if a>=b else (b,"命令或弃绝众敌")
    return F(0),"普通射击不能拦下完整移动"


@lru_cache(None)
def concentration_room(name,lv,w,state,per_dart=False):
    if state.intervention or (state.seat and spell(name,lv,"Dispel Magic",w)):
        return F(1),"解除魔法"
    plans=[(break_concentration(name,lv),"进攻专注者")]
    if name=="法师" and state.seat:
        dc=8+pb(lv)+casting(name,lv)
        missiles=1-saving_throw(10,2)**5 if per_dart else ruptures(tuple((5*(i+1),F(1,4)) for i in range(1,5)))
        plans.extend([(1-saving_throw(dc,2),"催眠图纹致失能"),(missiles,"五枚魔法飞弹"),(ruptures(save_damage(dc,2,8,6,half=True)),"火球术")])
    if name=="牧师" and state.seat and w==WINDOWS[3]:
        plans.append((1-saving_throw(8+pb(lv)+wis(name,lv),2),"定身类人"))
    if name==HOLD:
        # 本日有一次免槽至圣斩。有位时可在第一击确实命中时选用更高环。
        rank=min(spell_level(name,lv),3) if state.seat else 1
        plain=ruptures(attack(4+pb(lv),((1,6),),4))
        smited=ruptures(attack(4+pb(lv),((1,6),(rank+1,8)),4))
        hit,_=d20_hit(4+pb(lv))
        p=smited+(hit-smited)*plain+(1-hit)*smited
        plans.append((p,"标枪命中后至圣斩，逐击断专注"))
    return max(plans,key=lambda x:x[0])

@lru_cache(None)
def retreat_night(name,lv,w,solver,state):
    seat_dispel,method=concentration_room(name,lv,w,state)
    rear_dispel=F(1) if state.bard else (
        max(ruptures(attack(2+pb(lv),((1,6),),2)),ruptures(save_damage(8+pb(lv)+4+int(lv>=8),2,2,6)))
        if solver else break_concentration(REF,lv))
    rear_stop=(1-saving_throw(8+pb(lv)+4+int(lv>=8),2)) if state.bard else F(0)
    result=[]
    for fast in (False,True):
        p,act=stop_runner(name,lv,fast,state)
        ways=[((seat_dispel+rear_stop)/2,"席位"+method+"／后援拦截"),
              ((rear_dispel+p)/2,"后援"+("解除" if state.bard else "攻击专注者")+"／席位"+act)]
        result.append(max(ways,key=lambda x:x[0]))
    return (result[0][0]+result[1][0])/2,"慢 "+result[0][1]+"；快 "+result[1][1]


@lru_cache(None)
def schedule(name,lv,day,w,shell,combat_weight,suppress_protection=False,countercharm=True):
    solver=shell==SHELLS[1]
    state=State(name in ("法师","牧师",HOLD),solver,solver and day==DAYS[1],name=="牧师" and lv==10 and day!=DAYS[0])
    outcomes=[]
    for start in morning(name,lv,day,w,solver,state):
        rest=start.state
        if day==DAYS[0]:fight,act=damage_day(name,lv,rest.seat,solver,rest.bard)
        elif day==DAYS[1]:fight,act=escort_night(name,lv,w,solver,rest,suppress_protection,countercharm)
        else:fight,act=retreat_night(name,lv,w,solver,rest)
        u=(combat_weight*fight+(100-combat_weight)*start.value)/100
        outcomes.append((u,start.value,fight,start.method,act,
                         f"席位余位 {int(rest.seat)}／诗人余位 {int(rest.bard)}／激励 {int(rest.die)}／干预 {int(rest.intervention)}"))
    return max(outcomes,key=lambda x:x[0])
