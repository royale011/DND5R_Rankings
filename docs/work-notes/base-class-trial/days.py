"""同一席位的早晚二段。晨间先锁换备及付款，之后才揭晓晚间的两种站位。"""
from dataclasses import replace
from itertools import product,combinations
from panels import *
from day_damage import Rear, rear_list, payments, damage, SPELL_ATTACK

DAYS=("驿站追缴","证人护送","封路撤回")
SHELLS=("混合队","同阶诗人队")
COMBAT_WEIGHTS=(40,60,75)


def alt_plans(c,day):
    swaps=(("Knock","Fireball","Conjure Barrage","Flame Strike"),("Zone of Truth","Calm Emotions","Healing Word"),
           ("Sending","Dispel Magic","Web","Wall of Force"))[day]
    options=[n for n in swaps if not c.base_access(n) and replace(c,plan=(n,)).base_access(n)=="换备"]
    max_swap=len(c.known) if c.window==WINDOWS[3] and c.cls in ("Wizard","Artificer","Druid","Cleric") else 1
    stored=[""]
    if c.cls=="Artificer" and c.lv>=11 and c.window==WINDOWS[3]:
        stored.extend(n for n in (*swaps,"Aid","Cure Wounds") if n!="Web" and storable(n))
    expected=(set(SPELL_ATTACK)|{"Magic Missile","Power Word Kill"},
              {"Aid","Heal","Power Word Heal","Mass Healing Word","Mass Cure Wounds","Cure Wounds","Bless","Heroism","Dimension Door","Foresight"},
              {"Entangle","Spike Growth","Plant Growth","Hunger of Hadar","Wall of Stone","Hypnotic Pattern","Hold Person","Insect Plague","Command"})[day]
    reserved=expected|set(swaps)|{"Wish"}
    # 简报已给早晚职责，具体站位尚未揭晓。两种夜间分支都可能用到的法术排在最后换出。
    priorities=sorted(reversed(c.known),key=lambda n:n in reserved)
    for count in range(1+min(max_swap,len(options))):
        for plan,choice in product(combinations(options,count),dict.fromkeys(stored)):
            yield replace(c,plan=plan,stored_choice=choice,released=tuple(priorities[:count]))


def cheap_skill(c,day):
    if day==0:return float(lock(c,quiet=True).p)
    attr="cha";dc=DC[c.t-1];mod=c.mod("Persuasion",attr)
    floor=10 if c.cls=="Rogue" and c.lv>=7 and c.trained("Persuasion") else 1
    actual=max(check(dc,2),check(dc,mod,floor))
    if c.cls=="Fighter" and c.lv>=2:actual=max(actual,sum(check(dc,mod+i) for i in range(1,11))/10)
    if c.genius:actual=max(actual,check(dc,mod+c.genius))
    if c.cls=="Rogue" and c.lv==20 and 20+mod>=dc:actual=ONE
    if c.ready and c.cls in ("Cleric","Druid","Warlock","Artificer"):
        actual=max(actual,sum(check(dc,mod+c.genius+i,floor) for i in range(1,5))/4)
    if hasattr(c,"speak"):
        actual=max(actual,c.speak(dc),*(o.p for o in c.skill_options("Persuasion","cha",dc,mod,floor,0,c.ready)))
    return float(actual)


def morning(c,rear,day,rich):
    n=("Knock","Zone of Truth","Sending")[day]
    st=(c.rank,rear.rank,c.intervention or c.base_access("Wish")=="秘奥")
    routine=max(cheap_skill(c,day),cheap_skill(rear,day))
    yield routine,*st,"工具或授权代表"
    if day==2 and "stones" in c.gear:
        yield (1+routine)/2,*st,"一半驻军已获配对石，其余派代表"
    for j,owner in enumerate((c,rear)):
        for _,left,d,t in payments(owner,n,st[j],st[2] if j==0 else False):
            nxt=list(st);nxt[j]=left
            if j==0:nxt[2]=d
            if rich and t=="用位":
                # 走廊前仍有两枚实际存在的合资格位。晨间优先花最低能施此法的那枚。
                available=[i for i,nslots in enumerate(owner.slots,1) for _ in range(nslots)]
                eligible=[i for i in available if i>=SPELL[n]["level"]]
                if len(eligible)>=2:nxt[j]=owner.rank
                elif eligible and len(available)>1:nxt[j]=max(i for i in available if i<eligible[0])
            recovery=""
            if t=="用位" and owner.cls=="Artificer" and owner.gear & {"pearl","refund"}:
                nxt[j]=max(nxt[j],min(3,owner.rank));recovery="，用恢复物品取回已耗低环位"
            if t=="用位" and owner.cls=="Warlock" and owner.lv>=2:
                nxt[j]=owner.rank;recovery="，用一分钟秘法回流"
            if t=="用位" and owner.cls=="Druid" and owner.lv>=5:
                nxt[j]=max(1,nxt[j]);recovery="，自然复苏换一环"
            if t=="用位" and owner.cls=="Sorcerer" and owner.lv>=2:
                possible=max((i for i,points in enumerate((0,2,3,5,6,7)) if i<=owner.rank and points<=owner.lv),default=0)
                nxt[j]=max(nxt[j],possible);recovery="，预留术法点造位"
            yield 1.0,*nxt,("本席" if j==0 else "后援")+n+"／"+t+recovery


# 一个动作＋一个附赠的可行集合；药只在携带者自己的物资内。后援与本席有独立回合。
@lru_cache(None)
def escort_acts(c,near,slot,di,foresee):
    distance=5 if near else 30
    touch=near
    quick=touch and ("potion" in c.gear or c.lay)
    innate=c.cls=="Cleric" and c.lv>=2
    inspire=bool(c.bi)
    options=[(quick or innate,False,False,inspire and not quick,"火花／圣疗／药水／守位")]
    if quick and innate and inspire:options.append((True,False,False,True,"火花＋激励"))
    def ways(name):return payments(c,name,slot,di)
    for name in ("Healing Word","Aid","Heal","Power Word Heal","Mass Healing Word","Mass Cure Wounds","Cure Wounds"):
        if name=="Cure Wounds" and not touch:continue
        for _,_,_,source in ways(name):
            if name=="Power Word Heal" and not near and SPELL[name]["range"]["distance"].get("amount",0)<distance:continue
            bonus=SPELL[name]["time"][0]["unit"]=="bonus" and source not in ("干预","进阶干预","祈愿复制")
            options.append((True,False,False,inspire and not bonus,name+"／"+source))
    if not near and "potion" in c.gear and ways("Dimension Door"):
        options.append((True,False,False,False,"任意门＋喂药"))
    for name in ("Bless","Calm Emotions","Heroism"):
        if name=="Heroism" and not near:continue
        for _,remain,di_left,source in ways(name):
            brave=name!="Bless"
            options.append((quick,not brave,brave,inspire and not quick,name+"／"+source))
            if source in ("干预","进阶干预","精通") and payments(c,"Healing Word",remain,di_left) and slot:
                options.append((True,not brave,brave,False,name+"＋附赠真言"))
    if c.variant=="图腾" and c.lv>=3:
        # 图腾在本人回合末脉冲，受护者位于30尺内。
        options.append((innate,False,True,False,"战栗图腾脉冲"))
    if foresee and c.ready and c.base_access("Foresight") and (c.cls=="Warlock" or slot==9):
        options.append((quick or innate,False,False,False,"预见术在预警时施给守卫"))
    if hasattr(c,"escort_options"):options.extend(c.escort_options(near,quick))
    return tuple(options)


@lru_cache(None)
def escort(c,rear,slot,helper,di):
    scores=[]
    for near in (True,False):
        highest=(-1,"")
        for a,b in product(escort_acts(c,near,slot,di,True),escort_acts(rear,near,helper,False,False)):
            awake=a[0] or b[0]
            # 远侧守卫与圣武士相距25尺；后援在受护人附近。不同阶段谁实际具备反应逐次核对。
            fearless=a[2] or b[2] or (c.cls=="Paladin" and c.lv>=10 and (near or c.lv>=18))
            aura=c.aura if near or c.lv>=18 else 0
            die=max(c.bi if a[3] else 0,rear.bi if b[3] else 0)
            counter=c.lv>=7 and (c.cls=="Bard" or rear.cls=="Bard")
            p=ONE if fearless else fear_save(DC[c.t-1],2+aura+c.genius,a[1] or b[1],die,counter)
            if not fearless and hasattr(c,"team_save"):p=c.team_save(DC[c.t-1],2+aura,near,True,p,bless=a[1] or b[1],die=die,counter=counter)
            if not fearless and a[4].startswith("预见"):p=max(p,adv(check(DC[c.t-1],2+aura)))
            val=(float(p)+awake)/2
            if val>highest[0]:highest=val,a[4]+"／"+b[4]
        scores.append(highest)
    return (scores[0][0]+scores[1][0])/2,"近 "+scores[0][1]+"；隔台 "+scores[1][1]


@lru_cache(None)
def rooms(c,slot,di,margin):
    t=c.t-1;rank=(1,3,5,7)[t]
    disp=(float(break_focus(c)),"逐击打断专注")
    for used,_,_,how in payments(c,"Dispel Magic",slot,di):
        val=1. if used>=rank else float(check(10+rank,c.prime+c.genius))
        if val>disp[0]:disp=val,"解除／"+how
    for n in ("Hypnotic Pattern","Hold Person"):
        if payments(c,n,slot,di):
            v=float(1-check(c.dc,ENEMY[t]))
            if v>disp[0]:disp=v,n+"致失能"
    stop_base=stop(c,True,margin=margin,resource=False)
    halt=(float(stop_base.p),stop_base.why)
    # 每人分配到一间房；如潮、功力、引导、印记等仍可用，位与干预按早上的真实选择裁切。
    if c.cls in ("Fighter","Monk","Barbarian") or c.cls=="Paladin" and c.lv>=9:
        martial=stop(replace(c,plan=()),True,margin=margin,resource=True)
        if not any(k in martial.why for k in ("必经地形","Command","Hold Person","Banishment","律令","Power Word")):
            if martial.p>halt[0]:halt=float(martial.p),martial.why
    for n in ("Web","Spike Growth","Wall of Force","Entangle","Hunger of Hadar","Wall of Stone","Insect Plague","Plant Growth"):
        if payments(c,n,slot,di):halt=1.,n+" 必经地形";break
    if payments(c,"Command",slot,di):
        v=float(1-check(c.dc,ENEMY[t]))
        if v>halt[0]:halt=v,"命令术"
    if hasattr(c,"stop_options"):
        for option in c.stop_options(True,1,margin,True,0,False):
            if option.p>halt[0]:halt=float(option.p),option.why
    if hasattr(c,"rooms"):
        for option in c.rooms(slot,di):
            if option[0]>disp[0]:disp=option
    return disp,halt


@lru_cache(None)
def retreat(c,rear,slot,helper,di):
    ans=[]
    for margin in (0,10):
        x,y=rooms(c,slot,di,margin),rooms(rear,helper,False,margin)
        ways=[((x[0][0]+y[1][0])/2,"本人"+x[0][1]+"，后援"+y[1][1]),((x[1][0]+y[0][0])/2,"本人"+x[1][1]+"，后援"+y[0][1])]
        if "watergem" in c.gear and c.ready:
            p=float(1-check(15,ENEMY[c.t-1]))
            ways.extend(((a[0][0]+1-(1-b[1][0])*(1-p))/2,"预部署水元素额外包卷，另两人分房") for a,b in ((x,y),(y,x)))
        ans.append(max(ways))
    return sum(x[0] for x in ans)/2,"／".join(x[1] for x in ans)


@lru_cache(None)
def summoned_near(t,ready):
    from day_damage import HP
    h=HP[t-1];states={0:ONE}
    for who in (("气","气","水","水") if ready else ("气","气")):
        nxt={}
        for d,p in states.items():
            for x,q in body_strike(who,t):
                key=min(h,d+x);nxt[key]=nxt.get(key,Z)+p*q
        states=nxt
    return float(sum(k*p for k,p in states.items())/h)


@lru_cache(None)
def pursuit(c,rear,slot,helper,di):
    near=damage(c,True,slot,di);far=damage(c,False,slot,di)
    a=damage(rear,True,helper,False);b=damage(rear,False,helper,False)
    choices=[((near[0]+b[0])/2,"本人近 "+near[1]+"／后援远 "+b[1]),((far[0]+a[0])/2,"本人远 "+far[1]+"／后援近 "+a[1])]
    if "airgem" in c.gear:
        from elemental_gates import at_gates
        choices.append(at_gates(c,near[0],far[0],a[0],b[0]))
    return max(choices)


@lru_cache(None)
def schedules(c,shell,day,rich=False):
    rear=(Rear if shell==1 else Card)("Bard" if shell==1 else "Ref",c.lv,c.window,PRIMARY[0],plan=())
    best={wt:(-1,) for wt in COMBAT_WEIGHTS}
    for seat in alt_plans(c,day):
        for civil,slot,helper,di,early in morning(seat,rear,day,rich):
            fight,late=(pursuit,escort,retreat)[day](seat,rear,slot,helper,di)
            for wt in COMBAT_WEIGHTS:
                score=(civil*(100-wt)+fight*wt)/100
                previous=best[wt]
                if score>previous[0]+1e-14:
                    listed="／".join(seat.plan or ()) or "常备"
                    if seat.released:listed+="〔换出"+"／".join(seat.released)+"〕"
                    if seat.stored_choice:listed+="；另储"+seat.stored_choice
                    best[wt]=(score,civil,fight,early,late,listed,slot,helper,int(di))
    return best
