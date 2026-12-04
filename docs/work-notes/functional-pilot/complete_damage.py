"""真实余血的单体／三目标一轮对照。使用有理数积分，后援在看见余血后选择动作。"""
from functools import lru_cache
from itertools import product
from fractions import Fraction as F

from complete_aspects import (REF, HOLD, attack, casting, cha, compress, d20_hit, dex, dice,
                              pb, plus, save_damage, saving_throw, wis)

HP=25


@lru_cache(None)
def capped(dist,left):
    return sum(p*min(value,left) for value,p in dist)


@lru_cache(None)
def hit_dice(parts,flat,critical):
    dist=((flat,F(1)),)
    for n,s in parts:dist=plus(dist,dice(n*(2 if critical else 1),s))
    return dist


@lru_cache(None)
def reinforcement(remaining,lv,solver,slot):
    if not any(remaining):return F(0)
    left=max(remaining)
    options=[capped(attack(2+pb(lv) if solver else 5,((1,6),),2 if solver else 3),left)]
    if solver:
        dc=8+pb(lv)+4+int(lv>=8)
        options.append(capped(save_damage(dc,2,2,6),left))
        if slot:
            thunder=save_damage(dc,2,4,8,half=True)
            options.append(sum(capped(thunder,hp) for hp in remaining))
    return max(options)


def area_rolls(number,dist,success,half):
    # 一次范围伤害共用一次伤害骰，各目标独立豁免。按相同余血的排列合并。
    from math import comb
    return [(tuple(sorted((min(HP,x),)*(number-k)+(min(HP,x//2 if half else 0),)*k)),
             p*comb(number,k)*success**k*(1-success)**(number-k))
            for x,p in dist for k in range(number+1)]


@lru_cache(None)
def encounter(name,lv,number,slot,solver,helper_slot,free_smite=True,spark=True):
    start=(HP,)*number
    def end(remaining):
        return number*HP-sum(remaining)+reinforcement(tuple(sorted(remaining)),lv,solver,helper_slot)
    def single(dist):
        return sum(p*end((max(0,HP-x),)+start[1:]) for x,p in dist)
    def area(dist,dc,bonus,half=True):
        return sum(p*end(tuple(HP-x for x in damage)) for damage,p in area_rolls(number,dist,saving_throw(dc,bonus),half))
    prof=pb(lv)
    primary=casting(name,lv)
    central_dc=8+prof+primary
    opts=[]
    if name==REF:opts=[(single(attack(5,((1,6),),3)),"普通一击")]
    if name=="游荡者":
        d=dex(name,lv)
        opts.append((single(attack(d+prof,((1,8),((lv+1)//2,6)),d,1)),"稳定瞄准与偷袭"))
    if name=="法师":
        opts.append((single(attack(primary+prof,((2,8),))),"冷冻射线"))
        if number==1:opts.append((single(attack(primary+prof,((1,4),(1,6)),primary)),"匕首克敌先机"))
        if slot:
            opts.append((area(dice(8,6),central_dc,2),"三环火球术"))
            # 魔法飞弹采用同时命中、同发共享1d4的读法，各枚预先指派。
            for split in product(range(6),repeat=number):
                if sum(split)!=5 or tuple(sorted(split,reverse=True))!=split:continue
                val=sum(end(tuple(max(0,HP-n*(face+1)) for n in split)) for face in range(1,5))/4
                opts.append((val,"三环魔法飞弹"))
    if name=="牧师":
        opts.append((single(attack(2+prof,((1,8),),2)),"轻弩"))
        opts.append((single(save_damage(central_dc,2,2,8,primary if lv>=7 else 0)),"圣火术"))
        if number==1:
            if spark:opts.append((area(dice(1+int(lv>=7),8,primary),central_dc,2),"神圣火花"))
            if slot:opts.append((area(dice(3,8),central_dc,2),"移动灵体卫士区域触发一次"))
    if name==HOLD:
        h,c=d20_hit(4+prof,-int(number==3))
        rank=3 if slot and lv>=9 else 2 if slot else 1
        @lru_cache(None)
        def sequence(left,attacks,allowed):
            if not attacks or not any(left):return end(left)
            # 目标同质。对已知余血的每种目标分别比较，投第二击时可重新择人。
            plans=[]
            for idx,health in enumerate(left):
                if not health or (idx and health==left[idx-1]):continue
                miss=(1-h)*sequence(left,attacks-1,allowed)
                value=miss
                for critical,prob in ((False,h-c),(True,c)):
                    choices=[]
                    for pay in range(1+int(allowed)):
                        parts=((1,8 if number==1 else 6),)+(((1+rank,8),) if pay else ())
                        total=F(0)
                        for x,weight in hit_dice(parts,4,critical):
                            after=list(left)
                            after[idx]=max(0,health-x)
                            total+=weight*sequence(tuple(sorted(after)),attacks-1,allowed and not pay)
                        choices.append(total)
                    value+=prob*max(choices)
                plans.append(value)
            return max(plans)
        opts.append((sequence(start,2,bool(slot or free_smite)),"战锤双击" if number==1 else "长射程标枪双击"))
    value,method=max(opts,key=lambda x:x[0])
    return value/(number*HP),method


def damage_day(name,lv,slot,solver,helper_slot):
    plans=[encounter(name,lv,n,slot,solver,helper_slot) for n in (1,3)]
    return (plans[0][0]+plans[1][0])/2,"单体 "+plans[0][1]+"／三人 "+plans[1][1]


@lru_cache(None)
def shining_encounter(lv,number,solver,helper_slot):
    """在已选闪耀斩且仍有位时，检验新造优路线能否超过原有至圣斩或延后用斩。"""
    prof=pb(lv)
    rank=3 if lv>=9 else 2
    def end(units):
        hp=tuple(sorted(h for h,marked in units))
        rear=reinforcement(hp,lv,solver,helper_slot)
        bonus,flat=(2+prof,2) if solver else (5,3)
        for health,marked in units:
            if marked:rear=max(rear,capped(attack(bonus,((1,6),),flat,1),health))
        return number*HP-sum(hp)+rear
    @lru_cache(None)
    def rest(units,attacks,can_smite):
        if not attacks or not any(h for h,m in units):return end(units)
        scores=[]
        for i,(health,marked) in enumerate(units):
            if not health or i and units[i]==units[i-1]:continue
            edge=int(marked)-int(number==3)
            h,c=d20_hit(4+prof,edge)
            score=(1-h)*rest(units,attacks-1,can_smite)
            for crit,prob in ((False,h-c),(True,c)):
                values=[]
                for use in ((0,1,2) if can_smite else (0,)):
                    parts=((1,8 if number==1 else 6),)
                    if use==1:parts+=((rank+1,8),)
                    if use==2:parts+=((rank,6),)
                    v=F(0)
                    for damage,p in hit_dice(parts,4,crit):
                        new=list(units)
                        new[i]=(max(0,health-damage),marked or use==2)
                        v+=p*rest(tuple(sorted(new)),attacks-1,can_smite and not use)
                    values.append(v)
                score+=prob*max(values)
            scores.append(score)
        return max(scores)
    return rest(((HP,False),)*number,2,True)/(number*HP)
