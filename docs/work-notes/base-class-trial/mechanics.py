"""原子规则和各职业的攻击／干预路线；达成率与选用动作一起保存。"""
from dataclasses import dataclass
from itertools import combinations,product
from cards import *
from recon import chance
from complete_aspects import dice, plus, compress
from complete_days import fear_save
from gear import PRIMARY

DC=(12,15,17,19)
AC=(13,16,18,20)
ENEMY=(1,2,4,6)
REST=(5,10,15,20)
Z=F(0);ONE=F(1)


@dataclass(frozen=True)
class Result:
    p:F
    why:str


def R(value,why):return Result(F(value),why)
def best(*rows):return max(rows,key=lambda a:a.p)
def avg(a,b,why=None):return R((a.p+b.p)/2,why or a.why+"／"+b.why)
def adv(p):return 1-(1-p)**2
def any_hit(p,n):return 1-(1-p)**n
def limited(p0,correct,n=3):
    """一次有次数限制的确定补救，只有遇到可挽回的骰面才花费。"""
    return p0+(1-(1-correct)**n)/n


@lru_cache(None)
def skill(c,sk,attr,dc,*,allowed=True,own_only=False,quiet=False,luck=True,action=""):
    """一次检定。另一人只能在可代办题受益。准备动作与临场窗口分列。"""
    m=c.mod(sk,attr)
    floor=10 if (c.cls=="Rogue" and c.lv>=7 and c.trained(sk)) or ("bangle" in c.gear and sk=="Investigation" and c.trained(sk)) else 1
    stealth=sk=="Stealth"
    edge=int(stealth and "soft" in c.gear)-int(stealth and c.cls=="Paladin" and not c.ready)
    def get(add=0,extra=0,bonus=m,threshold=floor):
        e=edge+extra
        p=check(dc,bonus+add,threshold)
        return adv(p) if e>0 else p*p if e<0 else p
    normal=get()
    if quiet and stealth and "soft" in c.gear:return R(1,"精灵靴无脚步声")
    opts=[R(normal,"本人检定")]
    if c.cls=="Barbarian" and c.lv>=3 and c.variant!="图腾" and sk in ("Stealth","Survival","Perception","Intimidation","Acrobatics") and allowed:
        strength=c.mod(sk,"str")
        result=ONE if c.lv>=18 and dc<=attributes(c.cls,c.lv)[0] else adv(check(dc,strength))
        opts.append(R(result,"狂暴＋原始学识改力量"))
    if c.cls=="Fighter" and c.lv>=2:
        opts.append(R(sum(get(i) for i in range(1,11))/10,"战术思维，失败后加d10"))
    if c.genius:opts.append(R(get(c.genius),"灵光一闪，失败后用反应"))
    if luck and c.cls=="Rogue" and c.lv==20 and 20+m>=dc:opts.append(R(1,"幸运一击改骰"))
    from task_permissions import has_cantrip
    guide=has_cantrip(c,"Guidance")
    if guide and allowed:
        opts.append(R(sum(get(i+(c.genius if c.cls=="Artificer" else 0)) for i in range(1,5))/4,"神导术"+("＋灵光一闪" if c.genius else "")))
    if allowed and c.access("Enhance Ability"):
        opts.append(R(get(c.genius,1),"强化属性"+("＋灵光一闪" if c.genius else "")))
    if allowed and c.access("Foresight"):
        opts.append(R(sum(get(i,1) for i in range(1,5))/4 if guide else get(0,1),"预见术，预付九环或秘奥"))
    if not own_only:
        opts.append(R(check(dc,2),"普通代理人"))
        if c.bi and allowed:opts.append(R(chance(dc,2,die=c.bi),"向代理人发激励"))
        if guide and allowed:opts.append(R(chance(dc,2,guidance=True),"神导代理人"))
    if hasattr(c,"skill_options"):opts.extend(c.skill_options(sk,attr,dc,m,floor,edge,allowed))
    if getattr(c,"core",True) is False:
        from parity_probe_rules import check_options
        opts.extend(R(p,n) for p,n in check_options(c,sk,attr,dc,floor,action,allowed,get))
    return best(*opts)


@lru_cache(None)
def self_save(c,attr,dc,reason,limited_use=True):
    m=c.save_mod(attr);p=check(dc,m);cls=c.cls;lv=c.lv
    if attr=="dex" and cls=="Barbarian" and lv>=2:p=adv(p)
    if reason=="fear" and c.aura and lv>=10:return R(1,"勇气灵光")
    opts=[R(p,"本人豁免与已穿戴防护")]
    if reason=="fear" and cls=="Bard" and lv>=7:opts.append(R(fear_save(dc,m,counter=True),"反迷惑"))
    if limited_use:
        if cls=="Fighter" and lv>=9:opts.append(R(p+(1-p)*check(dc,m+lv),"不屈重掷＋战士等级"))
        if cls=="Monk" and lv>=14:opts.append(R(adv(p),"功力重掷"))
        if cls=="Rogue" and lv==20 and 20+m>=dc:opts.append(R(1,"幸运一击"))
        if c.genius:opts.append(R(check(dc,m+c.genius),"灵光一闪"))
        if reason=="focus" and "bangle" in c.gear:opts.append(R(1,"定心镯反应"))
        if c.access("Moment of Prescience") and 20+m>=dc:opts.append(R(1,"刹时预知"))
    if hasattr(c,"save_options"):opts.extend(c.save_options(attr,dc,reason,limited_use))
    return best(*opts)


@lru_cache(None)
def withstand(c,prepared):
    """一次可见物理攻击，命中/重击分开按真实血线结算；无预动作与一轮预警各测一次。"""
    t=c.t-1;lv=c.lv;cls=c.cls
    ac=c.ac;hp=(c.hp+3)//4
    options=[(ac,hp,False,0,"普通防护")]
    if c.access("Divine Shield",intervention=False,wish=False):return R(1,"圣盾术反应防住本次伤害")
    if c.base_access("Moment of Prescience"):return R(1,"刻时预知使这次命中变为天然1")
    if c.access("Shield") or "cube" in c.gear:options.append((ac+5,hp,False,0,"护盾术反应"))
    if cls=="Rogue" and lv>=5:options.append((ac,hp,True,0,"直觉闪避"))
    if cls=="Monk" and lv>=3:options.append((ac,hp,False,lv+c.stat("dex"),"拨挡攻击"))
    if prepared:
        if cls=="Monk" and lv>=18:options.append((ac,hp,True,lv+c.stat("dex"),"强韧防御叠拨挡"))
        if cls=="Barbarian":options.append((ac,hp,True,0,"先行狂暴"))
        if cls=="Fighter":options.append((ac,min(c.hp,hp+lv),False,-1,"先回气"))
        if cls=="Druid" and lv>=2:options.append((12,hp+lv,False,0,"先变狼，临时HP"))
        if cls=="Ranger" and lv>=10:options.append((ac,hp+max(1,c.stat("wis")),False,-2,"先坚韧"))
        if c.access("Armor of Agathys"):options.append((ac,hp+5*c.rank,False,0,"阿迦瑟斯之铠"))
        if c.access("Death Ward"):return R(1,"预置防死结界")
        if c.access("Polymorph") and lv>=7:return R(1,"先变巨猿，承受这一击时仍保持变形")
        if c.lay:options.append((ac,min(c.hp,hp+5*lv),False,0,"先付圣疗"))
    if cls=="Artificer" and lv==20 and native_items(cls,lv):return R(1,"解体一件罕见以上仿制品")
    def eval_(row):
        a,life,halve,mit,tag=row
        h=attack_chance(a,(4,7,10,13)[t])
        crit=F(1,20)
        save=1-h
        for k,part in ((1,h-crit),(2,crit)):
            roll=dice((t+1)*k,8,(3,5,7,9)[t])
            if mit>0: extra=dice(1,10,mit)
            elif mit==-1:extra=dice(1,10)
            elif mit==-2:extra=dice(1,8)
            else:extra=((0,ONE),)
            for amount,prob in roll:
                v=amount//2 if halve else amount
                survived=sum(px for delta,px in extra if (max(0,amount-delta)//2<life if tag=="强韧防御叠拨挡" else v<(min(c.hp,life+delta) if tag=="先回气" else life+delta)))
                if tag=="先行狂暴" and lv>=11:
                    survived+=(1-survived)*check(10,c.save_mod("con"))
                save+=part*prob*survived
        return R(save,tag)
    result=best(*(eval_(o) for o in options))
    result=best(result,*c.survival_options(prepared)) if hasattr(c,"survival_options") else result
    from task_permissions import reaction_defense
    return reaction_defense(c,prepared,result)


def hit(c,mod,edge=0):
    p=attack_chance(AC[c.t-1],mod);crit=F(1,20)
    return (adv(p),adv(crit)) if edge>0 else (p*p,crit*crit) if edge<0 else (p,crit)


@lru_cache(None)
def body_strike(kind,t):
    bonus,n,faces,flat={"气":(8,2,8,5),"水":(7,2,8,4)}[kind]
    h=attack_chance(AC[t-1],bonus);k=F(1,20)
    return compress([(0,1-h)]+[(x,p*(h-k)) for x,p in dice(n,faces,flat)]+[(x,p*k) for x,p in dice(2*n,faces,flat)])


@lru_cache(None)
def weapon_roll(c,near,boost=False,after_miss=False,smite=0):
    """无日耗的单次伤害及可用攻击数。射程不足时使用能合法达到的另一件武器。"""
    if hasattr(c,"ordinary_strike") and not c.core:return c.ordinary_strike(near)
    cls=c.cls;lv=c.lv;pr=c.prof;can=1+sum(lv>=i for i in (5,11,17))
    if cls in ("Wizard","Sorcerer","Warlock","Artificer","Druid","Cleric","Bard"):
        if cls=="Cleric" or cls=="Bard":
            stat="dex" if cls=="Cleric" else "wis"
            p=1-check(c.dc,ENEMY[c.t-1])
            n=8 if cls=="Cleric" else 6
            amt=dice(can,n,c.prime if cls=="Cleric" and lv>=7 else 0)
            return compress([(0,1-p)]+[(x,q*p) for x,q in amt]),1,("圣火术" if cls=="Cleric" else "恶言相加")
        beams=can if cls=="Warlock" else 1
        die=10 if cls in ("Sorcerer","Warlock","Artificer") else 8
        flat=c.prime if (cls=="Warlock" and lv>=2 or cls=="Druid" and lv>=7) else 0
        h,k=hit(c,c.prime+pr,int(boost and cls=="Sorcerer"))
        sizes=((1 if beams>1 else can,die),)
        label={"Wizard":"冷冻射线","Druid":"星光微芒","Sorcerer":"火焰箭","Warlock":"魔能爆","Artificer":"火焰箭"}[cls]
    else:
        dexstyle=cls in ("Ranger","Rogue","Fighter","Monk")
        mod=c.stat("dex" if dexstyle else "str");flat=mod
        # 远处60尺，标枪有劣势；武僧以短弓作为远距后备，弓不是武僧武器。
        edge=1 if cls=="Barbarian" and lv>=2 or cls=="Rogue" and lv>=3 or cls=="Ranger" and lv>=17 and boost or cls=="Fighter" and lv>=13 and after_miss else 0
        if not near and cls in ("Barbarian","Paladin"):edge-=1
        h,k=hit(c,mod+pr+2*(not near and (cls=="Fighter" or cls=="Ranger" and lv>=2)),edge)
        sizes=((1, (12 if cls=="Barbarian" else (6,8,10,12)[c.t-1] if cls=="Monk" else 8) if near else 6 if cls in ("Barbarian","Paladin","Monk","Rogue") else 8),)
        if cls=="Rogue":sizes+=(((lv+1)//2,6),)
        if cls=="Paladin" and lv>=11:sizes+=((1,8),)
        if cls=="Paladin" and smite:sizes+=((smite+1,8),)
        if cls=="Barbarian" and boost:flat+=2+(lv>=9)+(lv>=16)
        if cls=="Ranger" and boost:sizes+=((1,10 if lv==20 else 6),)
        beams=c.attacks+int(cls=="Monk" and near)
        label={"Barbarian":"重斧／标枪","Fighter":"刺剑／长弓","Rogue":"借邻伴偷袭","Paladin":"战锤／标枪","Monk":"武艺／短弓","Ranger":"刺剑／长弓" }[cls]
    normal=((flat,ONE),);critical=normal
    for n,d in sizes:
        normal=plus(normal,dice(n,d));critical=plus(critical,dice(n*2,d))
    return compress([(0,1-h)]+[(x,p*(h-k)) for x,p in normal]+[(x,p*k) for x,p in critical]),beams,label


@lru_cache(None)
def ordinary_weapon(cls,lv,near,feat_at=0):
    if cls not in ("Wizard","Sorcerer","Warlock","Bard"):return ()
    mod=(attributes(cls,lv,feat_at)[1]-10)//2
    h=attack_chance(AC[tier(lv)-1],pb(lv)+mod);k=F(1,20)
    face=4 if near else 8
    return compress([(0,1-h)]+[(max(0,x),p*(h-k)) for x,p in dice(1,face,mod)]+[(max(0,x),p*k) for x,p in dice(2,face,mod)])


@lru_cache(None)
def break_focus(c,near=False):
    if c.cls=="Ref":
        p=attack_chance(AC[c.t-1],c.prof+2)*(1-check(10,ENEMY[c.t-1]));return p
    dist,n,_=weapon_roll(c,near)
    one=sum(p*(1-check(min(30,max(10,x//2)),ENEMY[c.t-1])) for x,p in dist if x)
    if c.cls!="Fighter" or c.lv<13:
        result=any_hit(one,n)
        ordinary=ordinary_weapon(c.cls,c.lv,near,c.feat_at)
        if ordinary:result=max(result,sum(p*(1-check(min(30,max(10,x//2)),ENEMY[c.t-1])) for x,p in ordinary if x))
        if hasattr(c,"sheet_data"):
            from personal_attacks import cantrip_attacks
            for dist,count,_ in cantrip_attacks(c,near):
                broken=sum(p*(1-check(min(30,max(10,x//2)),ENEMY[c.t-1])) for x,p in dist if x)
                result=max(result,any_hit(broken,count))
        if "airgem" in c.gear:
            die=body_strike("气",c.t)
            one_body=sum(p*(1-check(min(30,max(10,x//2)),ENEMY[c.t-1])) for x,p in die if x)
            body=any_hit(one_body,2)
            result=(1-(1-result)*(1-body)) if c.ready else max(result,body)
        return result
    plain,following=ONE,Z
    groups=[(one,dict(dist)[0])]
    studied=weapon_roll(c,near,after_miss=True)[0]
    groups.append((sum(p*(1-check(min(30,max(10,x//2)),ENEMY[c.t-1])) for x,p in studied if x),dict(studied)[0]))
    for _ in range(n):
        hits,misses=zip(*groups)
        plain,following=sum(s*(1-h-m) for s,h,m in zip((plain,following),hits,misses)),sum(s*m for s,m in zip((plain,following),misses))
    return ONE-plain-following
