"""共同日程的行动入口。一个行动者负责一道口，逐目标截断过量伤害。"""
from dataclasses import dataclass
from mechanics import *

SPELL_ATTACK={
 "Burning Hands":(3,6,1,0,"near"),"Shatter":(3,8,1,0,"all"),"Fireball":(8,6,1,0,"all"),
 "Spirit Guardians":(3,8,1,0,"near"),"Call Lightning":(3,10,1,0,"all"),"Conjure Barrage":(5,8,1,0,"all"),
 "Conjure Volley":(8,8,0,0,"all"),"Synaptic Static":(8,6,0,0,"all"),"Insect Plague":(4,10,1,0,"all"),
 "Fire Storm":(7,10,0,0,"all"),"Disintegrate":(10,6,3,40,"single"),"Chain Lightning":(10,8,0,0,"all"),
 "Meteor Swarm":(40,6,0,0,"all"),"Dissonant Whispers":(3,6,1,0,"single"),
 "Conjure Woodland Beings":(5,8,1,0,"near"),"Flame Strike":(10,6,2,0,"all")}
HP=(10,25,50,75)
OBJECTS=(2,3,3,4)


class Rear(Card):
    @property
    def known(self):return rear_list(self.lv)


@lru_cache(None)
def rear_list(lv):
    # 只登记后援真正在这三个日程使用的法术；其他法术名额保留给无关用途。
    by_level={1:("Healing Word","Heroism","Dissonant Whispers","Faerie Fire"),3:("Shatter","Knock"),
              4:("Zone of Truth",),5:("Dispel Magic","Sending"),6:("Hypnotic Pattern",),7:("Dimension Door",),
              8:("Aid",),9:("Synaptic Static",),10:("Calm Emotions",),13:("Forcecage",)}
    return tuple(name for level,names in by_level.items() if level<=lv for name in names)


def payments(c,name,slot,di):
    """各自合法的支付路线。slot 是同一天尚余的一枚最高环位；物品与特性单独记。"""
    if name not in SPELL:return ()
    rank=SPELL[name]["level"];out=[]
    mode=c.base_access(name)
    if mode and mode!="子职免槽" and slot>=rank:out.append((slot,0,di,"用位"))
    if mode=="子职免槽":out.append((rank,slot,di,"子职免槽"))
    if mode in ("秘奥","精通","招牌"):out.append((rank,slot,di,mode))
    if mode in ("进阶配方","长休换一配方"):out.append((rank,slot,di,mode))
    if di and c.intervention and rank<=5 and native("Cleric",name) and SPELL[name]["time"][0]["unit"]!="reaction":
        out.append((rank,slot,False,"干预"))
    if c.base_access("Wish") and slot==9 and rank<=8 and SPELL[name]["time"][0]["unit"]!="reaction":
        out.append((rank,0,di,"祈愿复制"))
    if di and c.base_access("Wish")=="秘奥" and rank<=8 and SPELL[name]["time"][0]["unit"]!="reaction":
        out.append((rank,slot,False,"九环秘奥祈愿"))
    if di and c.greater and rank<=8 and SPELL[name]["time"][0]["unit"]!="reaction":out.append((rank,slot,False,"进阶干预"))
    for entry,item_key in (("Dimension Door","cape"),("Teleport","helm"),("Web","web"),("Wall of Force","cube")):
        if name==entry and item_key in c.gear:out.append((rank,slot,di,"已配发物品"))
    if c.cls=="Artificer" and c.stored()==name:out.append((rank,slot,di,"储法"))
    return tuple(out)


@lru_cache(None)
def plain_attack(cls,lv,near,boost=False,miss=False,smite=0,feat_at=0):
    if cls!="Ref":return weapon_roll(Card(cls,lv,variant="塑能"+str(feat_at) if feat_at else "标准"),near,boost,miss,smite)[0]
    c=Card(cls,lv);h,k=hit(c,2+c.prof)
    return compress([(0,1-h)]+[(v,p*(h-k)) for v,p in dice(1,6,2)]+[(v,p*k) for v,p in dice(2,6,2)])


@lru_cache(None)
def repeated_attack(cls,lv,near,boost,smite,count,hp,feat_at):
    # Hit removes the first-hit smite; a miss enables Studied Attacks only on that same creature.
    states={(0,False,bool(smite)):1.0}
    for _ in range(count):
        nxt={}
        for (done,miss,unused),share in states.items():
            if done==hp:
                key=(hp,False,False);nxt[key]=nxt.get(key,0)+share;continue
            for amount,p in plain_attack(cls,lv,near,boost,miss and cls=="Fighter" and lv>=13,smite if unused else 0,feat_at):
                if not p:continue
                key=(min(hp,done+amount),amount==0,unused and amount==0)
                nxt[key]=nxt.get(key,0)+float(p)*share
        states=nxt
    return sum(done*p for (done,_,_),p in states.items())


@lru_cache(None)
def physical(cls,lv,near,slot,n,hp,feat_at):
    c=Card(cls,lv);boost=cls in ("Ranger","Barbarian","Sorcerer")
    attacks=1 if cls=="Ref" else weapon_roll(c,near,boost)[1]
    if cls=="Fighter" and lv>=2:attacks*=2
    if cls=="Monk" and lv>=2 and near:attacks+=1+(lv>=10)
    smite=max(slot,1) if cls=="Paladin" and lv>=2 else 0
    # 一个猎人印记目标；至圣斩也只预留给第一个目标的首个命中。
    last=[0.0]*(attacks+1)
    for target in range(n):
        use=boost and (cls!="Ranger" or target==0)
        vals=[repeated_attack(cls,lv,near,use,smite if target==0 else 0,k,hp,feat_at) for k in range(attacks+1)]
        last=[max(last[k-i]+vals[i] for i in range(k+1)) for k in range(attacks+1)]
    ordinary=ordinary_weapon(cls,lv,near,feat_at)
    benchmark=sum(float(p)*min(hp,x) for x,p in ordinary)
    return max(last[attacks],benchmark)/(hp*n)


@lru_cache(None)
def cast_value(name,paid,dc,t,n,hp,hit_die=0):
    minimum=SPELL[name]["level"]
    if name=="Magic Missile":
        darts=2+paid
        def target(k):
            # PHB 同时命中，统一 d4 骰，目标分配在掷骰前锁定。
            return sum(min(hp,k*(x+1)) for x in range(1,5))/4
        q,r=divmod(darts,n)
        return ((n-r)*target(q)+r*target(q+1))/(hp*n)
    if name=="Power Word Kill":return min(1+int(paid==10 and n>1),n)/n if hp<=100 else 0
    dice_n,faces,per,flat,scope=SPELL_ATTACK[name]
    save=float(check(dc,ENEMY[t-1]))
    if name=="Synaptic Static":save=float(check(dc,max(0,ENEMY[t-1]-2)))
    both=0
    roll=dice(dice_n+per*(max(paid,minimum)-minimum),faces,flat)
    if hit_die:roll=plus(roll,dice(2,hit_die))
    for amount,p in roll:
        half=0 if name=="Disintegrate" else amount//2
        both+=float(p)*((1-save)*min(hp,amount)+save*min(hp,half))
    targets=1 if scope=="single" else n
    return targets*both/(n*hp)


@lru_cache(None)
def damage(c,near,slot,di):
    t=c.t;n=1 if near else OBJECTS[t-1];hp=HP[t-1]
    v=physical(c.cls,c.lv,near,slot,n,hp,c.feat_at)
    best=(v,"武器或常用戏法（含实际可用的职业爆发）")
    for name in (*SPELL_ATTACK,"Magic Missile","Power Word Kill"):
        if name in SPELL_ATTACK and SPELL_ATTACK[name][-1]=="near" and not near:continue
        for rank,_,_,how in payments(c,name,slot,di):
            if name=="Power Word Kill" and c.cls=="Bard" and c.lv==20:rank=10
            add=chassis(c.cls)["hd"]["faces"] if c.feat_at and SPELL[name]["school"]=="V" else 0
            val=cast_value(name,rank,c.dc+int(c.cls=="Sorcerer"),t,n,hp,add)
            if val>best[0]:best=val,name+"／"+how
    if hasattr(c,"door_attack"):
        candidate=c.door_attack(near,slot)
        if candidate[0]>best[0]:best=candidate
    return best
