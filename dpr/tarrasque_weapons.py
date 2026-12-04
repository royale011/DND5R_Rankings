"""Cold, equipment-free L20 weapon turns against the XMM Tarrasque.

The ordinary attacks are physical unless a specific rule changes their type
or bypasses Resistance. The missile/ranged-spell carapace is not applied to
an ordinary bow or a thrown weapon. Every candidate is one actual owner turn.
"""
from collections import defaultdict
from dataclasses import dataclass, replace
from functools import lru_cache

from dpr.resource_matrix.model import read


@dataclass(frozen=True)
class WeaponResult:
    name:str
    source:str
    reach:int
    start:str
    slot:int
    raw:float
    effective:float
    kill:float
    note:str


@dataclass(frozen=True)
class Part:
    kind:str
    n:int=0
    sides:int=1
    flat:int=0
    floor:int=1
    double:bool=True


@dataclass(frozen=True)
class Strike:
    parts:tuple
    bonus:int=11
    advantage:bool=False
    disadvantage:bool=False
    elven:bool=False
    no_adv:bool=False
    crit:int=20
    vex:bool=False
    study:bool=False
    graze:int=0
    first:tuple=()
    first_bit:int=1
    sneak:bool=False
    independent_sneak:bool=False
    when:str=""
    set_edge:bool=False
    stun:bool=False
    combo:bool=False
    melee:bool=False
    # A save here has a confirmed successful result after a fresh LR. Fixed
    # rides can still occur if the rules provide damage on a successful save.
    fixed:str=""
    accuracy:int=0
    maneuver:int=0
    natural:int=0
    inspires:bool=False
    free_target:bool=False
    free_maneuver:bool=False
    shining:bool=False
    wounded:bool=False
    guided:bool=False
    certain:bool=False
    delay_sneak:bool=False
    portent:bool=False
    spare_on_failure:bool=False


def t(name,n=0,sides=1,flat=0,floor=1,double=True):
    return Part(name,n,sides,flat,floor,double)


PHYSICAL={"slashing","bludgeoning","piercing"}


@lru_cache(None)
def tarrasque():
    m=next(x for x in read("bestiary/bestiary-xmm.json")["monster"] if x["name"]=="Tarrasque")
    if (m["ac"][0],m["hp"]["average"])!=(25,697) or set(m["resist"])!=PHYSICAL or set(m["immune"])!={"fire","poison"}:
        raise ValueError("实名目标已更新")
    return m


@lru_cache(None)
def _d20(net,elven):
    if net==0:return tuple((v,1/20) for v in range(1,21))
    rolls=3 if net>0 and elven else 2
    return tuple((v,(v/20)**rolls-((v-1)/20)**rolls if net>0 else
                  ((21-v)/20)**rolls-((20-v)/20)**rolls) for v in range(1,21))


@lru_cache(None)
def block(parts,crit,bypass,save_half=False):
    # The mean of floor(X/2) is (mean(X)-P(odd))/2. Keep damage types
    # separate, but put a hit's fixed modifier and same-type dice together.
    sums=defaultdict(lambda:[0.,0,1.])
    for p in parts:
        if p.kind in ("fire","poison"):continue
        k=p.n*(2 if crit and p.double else 1)
        faces=tuple(max(x,p.floor) for x in range(1,p.sides+1))
        row=sums[p.kind];row[0]+=p.flat+k*sum(faces)/p.sides;row[1]+=p.flat+k*p.sides
        row[2]*=(-1)**p.flat*(sum((-1)**x for x in faces)/p.sides)**k
    avg=0.;bound=0
    for kind,(mean,maximum,parity) in sums.items():
        resistance=kind in PHYSICAL and not bypass
        if save_half and resistance:raise ValueError("此路线的双重折半须用完整分布")
        if save_half or resistance:
            mean=(mean-(1-parity)/2)/2;maximum//=2
        avg+=mean;bound+=maximum
    return avg,bound


@dataclass(frozen=True)
class Plan:
    name:str
    attacks:tuple
    reach:int
    source:str
    note:str
    boon:str="none"
    score:int=20
    luck:bool=False
    dice_left:int=0
    precision_limit:int=0
    slot:int=0
    alternate:tuple=()
    chance:float=1.
    replaced_twenty:bool=False


def expected(plan):
    # Different source labels can describe the same legal physical event schedule.
    normal=replace(plan,name="",reach=0,source="",note="",slot=0,alternate=(),chance=1.)
    value,bound=_expected(normal)
    if not plan.alternate:return value,bound
    second,other=_expected(replace(normal,attacks=plan.alternate))
    return plan.chance*value+(1-plan.chance)*second,max(bound,other)


@lru_cache(maxsize=1800)
def _expected(plan):
    need_hits=any(a.combo for a in plan.attacks)
    need_crit=any(a.when in ("crit","noCrit") for a in plan.attacks)
    need_18=any(a.when=="18" for a in plan.attacks)
    need_lastcrit=any(a.when=="lastCrit" for a in plan.attacks)
    # state: advantage token, flags for once-per-turn rides, remaining dice,
    # previous melee hits on this enemy, any crit, any 18-20, previous hit.
    start=(False,0,plan.dice_left,0,False,False,False)
    # probabilities and greatest attainable damage leading to each state
    states={start:(1.,0)};raw=0.
    for s in plan.attacks:
        following={}
        def push(state,prob,dmg):
            if prob<=0:return
            p,b=following.get(state,(0.,0))
            following[state]=(p+prob,max(b,dmg))
        for state,(shared,previous) in states.items():
            token,flags,charges,hits,gotcrit,high18,last=state
            if ((s.when=="crit" and not gotcrit) or(s.when=="noCrit" and gotcrit)
                or (s.when=="hit" and not last) or (s.when=="miss" and last)
                or (s.when=="any" and not(flags&64)) or (s.when=="none" and flags&64)
                or (s.when=="18" and not high18) or (s.when=="lastCrit" and not(flags&256)) or (s.when=="sneak" and not(flags&8192))):
                push(state,shared,previous);continue
            if s.fixed:
                amount,cap=block(s.parts,False,plan.boon=="irresistible",s.fixed=="half")
                raw+=shared*amount;push(state,shared,previous+cap);continue
            adv=((token and not s.free_target) or flags&32 or s.advantage) and not s.no_adv
            net=int(adv)-int(s.disadvantage)
            def transfer(roll,chance,f,c,precision_used=False,boost=0):
                nonlocal raw
                if chance<=0:return
                crit=roll>=s.crit;nat=roll==20
                hit=crit or (roll!=1 and roll+s.bonus+boost>=25)
                if not hit and roll!=1 and s.guided and c and roll+s.bonus>=15:
                    c-=1;hit=True
                if not hit and s.certain and not(f&2048):hit=True;f|=2048
                if not hit and plan.luck and not s.free_target and not(f&8):
                    hit=crit=True;f|=8
                    nat=plan.replaced_twenty
                    # Conservative: only a physical natural 20 receives the
                    # epic feat's extra score; a replaced roll is still a crit.
                if not hit and plan.boon=="prowess" and not s.free_target and not(f&4):
                    hit=True;f|=4
                amount=cap=0
                if hit:
                    parts=s.parts;eligible_first=not s.sneak or net>0 or s.independent_sneak and net>=0
                    if s.first and not(f&s.first_bit) and eligible_first and (not s.wounded or f&512) and (not s.delay_sneak or crit):
                        parts+=s.first;f|=s.first_bit
                        if s.sneak:f|=8192
                    if s.free_maneuver and not precision_used and not(f&128):
                        parts+=(t(s.parts[0].kind,1,8),);f|=128
                    elif s.maneuver and not precision_used and c:
                        parts+=(t(s.parts[0].kind,1,s.maneuver),);c-=1
                    if s.combo:parts+=(t(s.parts[0].kind,flat=hits),)
                    if plan.boon=="irresistible" and nat and not s.free_target:
                        parts+=(t(s.parts[0].kind,flat=plan.score),)
                    if s.natural and nat:parts+=(t(s.parts[0].kind,flat=s.natural),)
                    amount,cap=block(parts,crit,plan.boon=="irresistible" and not s.free_target)
                    f|=64
                    if s.shining:f|=32
                elif s.graze:
                    amount,cap=block((t(s.parts[0].kind,flat=s.graze),),False,plan.boon=="irresistible")
                if amount>0:f|=512
                next_edge=bool((s.vex and hit) or (s.study and not hit))
                if hit and s.stun and not(f&2):
                    next_edge=True;f|=2
                if s.set_edge and hit:next_edge=True
                next_hits=hits+int(hit and s.melee and not s.free_target) if need_hits else 0
                if need_lastcrit:f=(f|256) if crit else (f&~256)
                nxt=(next_edge,f,c,next_hits,need_crit and (gotcrit or crit),need_18 and (high18 or roll>=18),hit)
                raw+=shared*chance*amount
                push(nxt,shared*chance,previous+cap)
            distribution=_d20(net,s.elven)
            if s.portent and not flags&16384:
                # Only spend an actually recorded 20. If none of three rolled
                # after the Long Rest is 20, the attack roll is unaffected.
                has_twenty=1-(19/20)**3
                distribution=tuple((x,p*(1-has_twenty)) for x,p in distribution)+((20,has_twenty),)
                flags|=16384
            for roll,chance in distribution:
                failed=roll!=20 and (roll==1 or roll+s.bonus<25)
                if failed and s.inspires and not(flags&16):
                    for again,pr in _d20(0,False):transfer(again,chance*pr,flags|16,charges)
                elif failed and roll>1 and charges and s.accuracy and 25-roll-s.bonus<=plan.precision_limit:
                    if s.accuracy==-4:
                        for x in range(1,5):
                            for y in range(1,5):transfer(roll,chance/16,flags,charges-1,True,x+y)
                    else:
                        for boost in range(1,s.accuracy+1):
                            paid=not s.spare_on_failure or roll+s.bonus+boost>=25
                            transfer(roll,chance/s.accuracy,flags,charges-int(paid),True,boost)
                else:transfer(roll,chance,flags,charges)
        states=following
    max_damage=max((v[1] for v in states.values()),default=0)
    if max_damage>=697:raise ArithmeticError((plan.name,"需按此真实候选单独复核击杀分布",max_damage))
    return raw,max_damage


def weapon(kind,sides,mod,*,bonus=0,extra=(),flat=0,n=1,floor=1,**kwargs):
    return Strike((t(kind,n,sides,mod+flat,floor),*extra),6+mod+bonus,**kwargs)


def rule(spec):
    return spec.short if spec else ""


def class_word(cls,spec):
    return (spec.source+"／"+spec.name) if spec else ("EFA" if cls=="Artificer" else "XPHB")+"／"+cls

def _feat_variants(title,sequence,reach,source,note,score=21,**kw):
    actions=tuple(sequence)
    return [Plan(title+tag,actions,reach,source,note+" "+explanation,boon=b,score=score,**kw)
            for b,tag,explanation in (
                ("none","／常规抗性","不调用传奇恩惠。"),
                ("prowess","／英勇战斗","19级选择英勇战斗之恩惠，一次普通失手改命中。"),
                ("irresistible","／无敌攻势","19级选择无敌攻势之恩惠，物理伤害无视抗性，实际自然20加入该恩惠提升的属性值。"))]


def _fighter(cls,spec,close):
    sc=rule(spec);src=class_word(cls,spec)
    if cls=="EldritchKnight":sc="Eldritch Knight"
    count=8;score=21
    detail="20级额外攻击四次、动作如潮再做一次攻击动作。每日资源可用，同一回合只能发动一次动作如潮。"
    a=(weapon("slashing",10,5,flat=6,floor=3,study=True,melee=True,graze=5) if close else
       weapon("piercing",10,5,bonus=2,flat=6,study=True))
    pole=weapon("bludgeoning",4,5,floor=3,study=True,melee=True,graze=5)
    reach=10 if close else 100
    b=weapon("slashing",6,5,flat=6,n=2,floor=3,study=True,melee=True,graze=5)
    if sc=="Champion":
        a,pole,b=(replace(x,crit=18,inspires=True) for x in (a,pole,b))
        detail+=" 勇士18–20重击，回合开始自获英雄激励，只重掷一次失手。"
    def forms(label,seq,**kw):
        return _feat_variants(label,seq,kw.pop("distance",reach),src,detail,**kw)
    out=forms("长柄八击＋柄击" if close else "重弩八击",([a]*count+[pole]) if close else [a]*count)
    if close:
        out+=forms("巨剑八击／末击重击后追加", [b]*count+[replace(b,parts=(t("slashing",2,6,5,3),),when="lastCrit")],distance=5)
    if sc=="Battle Master":
        for cutoff in (0,4,8,12):
            main=replace(a,accuracy=12,maneuver=12,free_maneuver=True)
            tail=replace(pole,accuracy=12,maneuver=12,free_maneuver=True)
            out+=forms("战技附伤与精准补失"+str(cutoff),[main]*8+([tail] if close else []),dice_left=6,precision_limit=cutoff)
    if sc=="Samurai":
        base=b if close else a
        edge=replace(base,advantage=True,elven=not close)
        out+=forms("战意＋燕返", [replace(edge,no_adv=True),*[edge]*8],distance=5 if close else reach)
        if close:
            short=weapon("piercing",6,5,advantage=True,elven=True,study=True,melee=True)
            nick=weapon("slashing",6,5,advantage=True,elven=True,study=True,melee=True)
            out+=forms("敏捷武士／精灵之准、燕返及迅击",[replace(short,no_adv=True),*[short]*8,nick],distance=5)
    if sc=="Echo Knight" and close:
        # BONUS creates the Echo now, so no PAM or other BA strike.
        out+=forms("首轮显现回音／两次释放化身",[b]*10,distance=5)
    if sc=="Psi Warrior" and close:
        x=replace(a,first=(t("force",1,12,3,double=False),))
        out+=forms("灵能武士／30尺内一次灵能打击",[x]*8+[replace(pole,first=x.first)])
    if sc=="Rune Knight":
        base=b if close else a
        x=replace(base,first=(t(base.parts[0].kind,1,10),))
        out+=forms("巨人之力一次附伤",[x]*8)
    if sc=="Arcane Archer" and not close:
        x=replace(a,first=(t("psychic",2,12),))
        out+=forms("魔射手／魅惑射击附伤",[x]*8)
    if sc=="Eldritch Knight" and close:
        # Neither the cantrip replacement nor the additional pole strike is
        # assigned PB from Great Weapon Master. No voluntary movement damage.
        blade=weapon("slashing",10,5,floor=3,extra=(t("thunder",3,8),),study=True,melee=True,graze=5)
        out+=forms("战争魔法双攻击动作各换一次轰雷剑",
                   [blade,*[a]*3,blade,*[a]*3,pole],distance=5)
        core=replace(a,parts=a.parts+(t("cold",2,8),));booming=replace(blade,parts=blade.parts+(t("cold",2,8),))
        hit=replace(pole,parts=pole.parts+(t("cold",2,8),))
        out+=forms("冷开四环CME／随后如潮与一换轰雷剑",[booming,*[core]*3,hit],slot=4,distance=5)
    return out


def _barbarian(cls,spec,close):
    sc=rule(spec);src=class_word(cls,spec);mod=7;rage=4;score=25
    kind="slashing" if close else "piercing"
    a=(weapon(kind,6,mod,n=2,flat=rage+6,advantage=True,melee=True,graze=mod) if close else
       weapon(kind,6,mod,flat=rage,advantage=True,disadvantage=True))
    if sc=="Giant":
        a=replace(a,parts=tuple(replace(x,kind="lightning") for x in a.parts)+(t("lightning",2,6,0 if close else rage),))
    if sc=="Spiritual Guardian":
        a=replace(a,parts=a.parts+(t("cold",1,4),))
    rider=()
    if sc=="Zealot":rider=(t("radiant",1,6,10),)
    if sc=="Berserker":rider=(t(a.parts[0].kind,4,6),)
    a=replace(a,first=rider)
    note="附赠开狂暴、力量攻击采用鲁莽。60尺标枪长投的劣势抵消鲁莽。"
    def make(label,seq,reach=None):
        return _feat_variants(label,seq,reach or (5 if close else 120),src,note,score)
    seq=[a,a]
    if sc=="Spiritual Guardian" and close:seq.append(replace(a,when="18"))
    out=make("狂暴巨剑" if close else "狂暴投枪",seq)
    if close:
        # One surrendered advantage only on that roll, +2d10 to this actual hit.
        brute=replace(a,no_adv=True,parts=a.parts+(t(a.parts[0].kind,2,10),))
        out+=make("凶蛮打击",[a,brute])
        light=weapon("slashing",6,mod,flat=rage,advantage=True,melee=True,first=rider)
        off=weapon("slashing",6,mod,flat=rage,advantage=True,melee=True,first=rider)
        out+=make("二刀流与迅击／狂暴占附赠",[light,light,off]) # TWF via Fighting Initiate
    if sc=="Beast" and close:
        claw=weapon("slashing",6,mod,flat=rage,advantage=True,melee=True)
        out+=make("兽爪＋巨剑",[claw,claw,a])
    if sc in ("Elements","Storm Herald") and close:
        dice_n=4;panel=Strike((t("lightning",dice_n,6),),fixed="half")
        out+=make("开狂暴同时触发雷电",seq+[panel])
    if sc=="Giant" and not close:
        giantblade=weapon("lightning",6,7,n=2,flat=2*rage+6,extra=(t("lightning",2,6),),advantage=True,disadvantage=True)
        out+=make("疾返巨剑／60尺力量长投",[giantblade]*2,60)
    if sc=="Wild Magic":
        ordinary=tuple(seq)
        force=tuple(replace(e,parts=tuple(replace(p,kind="force") for p in e.parts)) for e in seq)
        out+=[replace(p,attacks=force,alternate=ordinary,chance=22/64,
                      note=p.note+" 14级可双掷狂野浪涌，任一为4或掷得另外一种对子才选到力场武器，共22/64。")
              for p in make("狂野浪涌／真实双骰",ordinary)]
    if not close:
        bow=weapon("piercing",8,2,flat=6)
        out+=make("常备重弓（敏捷14）",[bow,bow],150)
    return out


def _monk(cls,spec,close):
    sc=rule(spec);src=class_word(cls,spec);mod=7
    note="20级敏捷24、感知24。附赠疾风3拳、攻击动作2拳。每拳可选力场；震慑只用一次，目标花传奇抗性或本就豁免成功，优势只交给下一击。"
    a=weapon("force",12,mod,melee=True,stun=True)
    if sc=="Mercy":a=replace(a,first=(t("necrotic",1,12,7),))
    if sc=="Elements":a=replace(a,first=(t("force",1,12),))
    if close:
        out=_feat_variants("五次力场徒手",[a]*5,5,src,note,25)
        fury=replace(a,parts=(t("force",1,12,7,2),),combo=True,
                     first=tuple(replace(p,floor=max(2,p.floor)) if p.double else p for p in a.first))
        out+=_feat_variants("怒雷破·五次力场徒手",[fury]*5,5,src,note+" 普通专长4怒雷破，8级敏20，12/16级补感20。",25)
        if sc=="Ascendant Dragon":
            breath=Strike((t("lightning",4,12),),fixed="half")
            out+=_feat_variants("一换强化龙息＋四次力场徒手",[breath,*[fury]*4],5,src,note+" 强化吐息以一击与额外1功力发动。",25)
        if sc=="Mystic Arts":
            blade=weapon("radiant",12,7,extra=(t("radiant",3,6),),melee=True)
            out+=_feat_variants("一拳换克敌先击＋四拳",[blade,*[fury]*4],5,src,note+" 术士戏法用自己的感知，匕首以武艺骰，将本次初击改光耀。",25)
        if sc=="Astral Self":
            astral=replace(a,first=(t("force",1,12),))
            out+=_feat_variants("觉醒星我／三次主攻",[astral]*3,10,src,"附赠5功力唤出星我，首次星我命中再加1d12。初现豁免成功无伤。",25)
        if sc=="Open Hand":
            palm=Strike((t("force",10,12),),fixed="half",when="any")
            out+=_feat_variants("渗透劲：先四拳、末击引爆",[fury]*4+[palm,replace(fury,when="none")],5,src,note+" 第一拳命中才布置，换最后一击支付4功力，目标成功豁免仍半伤。",25)
        if sc=="Long Death":
            touch=Strike((t("necrotic",20,10),),fixed="half")
            out+=_feat_variants("永亡之触＋疾风三拳",[touch,*[a]*3],5,src,note+" 动作10功力触击，附赠另付1，无需先执行攻击动作。",25)
        if sc=="Mystic Brews":
            out+=_feat_variants("冷启动坚强防御／醉拳步法与游走",[a]*4,5,src,"本回合未预饮秘酿。附赠付一点功力坚强防御，醉拳步法的一拳及游走时同目标一次，主动作两击。",25)
    else:
        shot=weapon("piercing",6,mod)
        out=_feat_variants("60尺短弓双击",[shot]*2,80,src,"短弓是简易远程武器，普通武僧不把短弓伤害换成武艺骰。",25)
        if sc=="Kensei":
            k=weapon("piercing",12,mod,extra=(t("piercing",1,4),),first=(t("piercing",1,12),),inspires=True,stun=True)
            sharpen=replace(k,parts=(t("piercing",1,12,mod+3),),bonus=6+mod+3)
            out+=_feat_variants("剑圣长弓／剑圣射击",[k,k],150,src,"附赠给每箭1d4，命中一次锐击，失手一次重掷。",25)
            out+=_feat_variants("剑圣磨砺＋3／普通长弓",[sharpen,sharpen],150,src,"本回合附赠磨砺已使用，不再叠剑圣射击。",25)
        if sc=="Ascendant Dragon":
            breath=Strike((t("lightning",4,12),),fixed="half")
            out+=_feat_variants("一换强化90尺线吐息",[breath,shot],80,src,"一次替换在射程内，泰拉斯奎DEX豁免成功仍受半伤。",25)
        if sc=="Mystic Arts":
            dc=Strike((t("thunder",3,8),),fixed="half")
            out+=_feat_variants("短弓＋疾风两拳换粉碎音波",[shot,shot,dc],60,src,"二环及1功力，余下一拳够不到60尺。",25,slot=2)
    return out

def _ranger(cls,spec,close):
    sc=rule(spec);src=class_word(cls,spec);mod=5
    note="首轮附赠猎人印记（原生免费使用或一环位），精准猎手令本人攻击有优势，20级附伤每命中1d10力场。精灵之准只用于敏捷武器。"
    if close:
        a=weapon("piercing",6,mod,extra=(t("force",1,10),),advantage=True,elven=True,melee=True)
        off=replace(a,parts=(t("slashing",1,6,5),t("force",1,10)))
        core=[a,a,off];reach=5
    else:
        a=weapon("piercing",10,mod,bonus=2,flat=6,extra=(t("force",1,10),),advantage=True,elven=True)
        core=[a,a];reach=100
    out=[]
    rider={"Hunter":(t(a.parts[0].kind,1,8),),"Fey Wanderer":(t("psychic",1,6),),
           "Winter Walker":(t("cold",1,6),),"Gloom Stalker":(t("psychic",2,8),),
           "Swarmkeeper":(t("piercing",1,8,double=False),),"Demon Hunter":(),
           "Drakewarden":(t("cold",1,6),)}.get(sc,())
    planned=[replace(e,first=rider,wounded=sc=="Hunter") for e in core]
    if sc=="Demon Hunter":
        # Torment's optional Chaos Strike is fire, which the named monster ignores.
        note+=" 邪能混沌一击火焰无效。"
    if sc=="Winter Walker" and close:planned.append(Strike((t("cold",2,4),),fixed="full"))
    if sc=="Drakewarden":note+=" 条件为长期伴随且在主人30尺内的幼龙用反应灌注；幼龙自己的撕咬要等其回合。"
    out+=_feat_variants("猎人印记／双轻迅击" if close else "猎人印记／精灵重弩",planned,reach,src,note)
    if sc=="Beast Master":
        # Command the beast by replacing one Attack-action attack; BA still sets the mark.
        pet=weapon("slashing" if close else "piercing",8 if close else 4,3,flat=2 if close else 3,free_target=True,
                   first=(t("force",1,10,double=False),),first_bit=1024)
        # 7th-level Exceptional Training can turn the creature's own hit damage to Force.
        pet=replace(pet,parts=(replace(pet.parts[0],kind="force"),))
        out+=_feat_variants("猎人印记＋换击指挥原初伙伴",[*core[1:],pet,pet],reach,src,note+" 陆地/天空伙伴取法术命中+9；天空飞行60尺，伙伴在主人回合两击、其首次命中加印记。")
    if sc in ("Horizon Walker","Monster Slayer"):
        if close or sc=="Monster Slayer":
            extra=(t("force",2,8),) if sc=="Horizon Walker" else (t(a.parts[0].kind,1,6),)
            no=[replace(e,parts=(replace(e.parts[0],kind="force") if sc=="Horizon Walker" and j==0 else e.parts[0],),
                        advantage=False,elven=False,first=extra) for j,e in enumerate(core)]
            # Only the first actual hit changes to Force; if that particular
            # attack misses, subsequent ordinary hits retain a conservative physical type.
            out+=_feat_variants("位面战士" if sc=="Horizon Walker" else "杀手猎物",no,reach,src,"该附赠替代猎人印记。位面战士指定30尺，杀手猎物指定60尺。")
    return out


def _rogue(cls,spec,close):
    sc=rule(spec);src=class_word(cls,spec);reach=5 if close else 80
    kind="psychic" if sc=="Soulknife" else "piercing"
    sides=6 if sc=="Soulknife" or not close else 8
    if sc=="Soulknife":reach=5 if close else 60
    note="偷袭每回合仅一次，无相邻队友。附赠稳定瞄准；失败用幸运一击将检定改成20，额外骰按重击。只有实际自然20计不可阻挡攻势的额外定值。"
    sneak=t(kind,10,6,floor=3 if sc=="Scion of the Three" else 1)
    first=(sneak,)+( (t(kind,flat=20),) if sc=="Assassin" else ())
    if sc=="Assassin":note+=" 首轮刺杀固定20；泰拉斯奎可保留传奇抗性通过死亡打击的体质豁免。"
    melee=close
    a=weapon(kind,sides,5,advantage=True,melee=melee,sneak=True,first=first,vex=True)
    def make(n,seq,**kw):return _feat_variants(n,seq,reach,src,note,luck=True,**kw)
    out=make("稳定瞄准／物理偷袭" if sc!="Soulknife" else "稳定瞄准／念刃偷袭",[a])
    out+=make("稳定瞄准／精灵之准",[replace(a,elven=True)])
    if close:
        blade=weapon("piercing",8,5,extra=(t("thunder",3,8),),advantage=True,melee=True,sneak=True,
                     first=(t("piercing",10,6,floor=3 if sc=="Scion of the Three" else 1),)+( (t("piercing",flat=20),) if sc=="Assassin" else ()))
        out+=make("稳定瞄准＋轰雷剑",[blade])
        if sc=="Swashbuckler":
            solo=replace(blade,advantage=False,independent_sneak=True)
            next_hit=weapon("piercing",8,5,melee=True,when="any")
            out+=make("孤身决斗／轰雷剑后大师决斗者",[solo,next_hit])
    if sc=="Inquisitive":
        # XGE Insightful Fighting. An alternate Expertise in Insight plus
        # Reliable Talent guarantees the opposed check against this actual
        # CHA 11 monster without a Deception bonus (minimum 10+3+12=25).
        enemy=tarrasque()
        deception=int(enemy.get("skill",{}).get("deception",(enemy["cha"]-10)//2))
        if 25>20+deception:
            insight=replace(a,advantage=False,independent_sneak=True,first=(t(kind,13,6),))
            if close:insight=replace(insight,parts=insight.parts+(t("thunder",3,8),))
            out+=make("洞察战斗／弱点13d6",[insight])
    if close:
        # Steady Aim's BA is still compatible with Nick. The first blade's
        # Vex grants advantage to the second one; its own Nick does not.
        lone=sc=="Swashbuckler"
        main=weapon("piercing",6,5,advantage=True,vex=True,sneak=True,independent_sneak=lone,
                    first=(t("piercing",10,6,floor=3 if sc=="Scion of the Three" else 1),)+((t("piercing",flat=20),) if sc=="Assassin" else ()),melee=True)
        nick=weapon("slashing",6,5,sneak=True,independent_sneak=lone,
                    first=(t("slashing",10,6,floor=3 if sc=="Scion of the Three" else 1),)+((t("slashing",flat=20),) if sc=="Assassin" else ()),melee=True)
        after=[weapon("piercing",6,5,when="sneak",melee=True)] if lone else []
        out+=make("稳定瞄准／Vex短剑＋迅击",[main,nick,*after])
        out+=make("稳定瞄准／将偷袭优先留给重击",[replace(main,delay_sneak=True),nick,*after])
        if lone:
            lead=replace(main,advantage=False)
            out+=make("孤身决斗／迅击、双持客与大师追加",[replace(lead,delay_sneak=True),replace(nick,delay_sneak=True),nick,*after])
        if sc=="Assassin":
            # Actual XMM +18 initiative; Alert adds PB to own +5, Assassinate
            # supplies advantage. Ties awarded to monster for this lower bound.
            chance=sum(max(i,j)+11>k+18 for i in range(1,21) for j in range(1,21) for k in range(1,21))/8000
            early=[replace(main,delay_sneak=True),replace(nick,advantage=True,delay_sneak=True),replace(nick,advantage=True)]
            late=(replace(main,delay_sneak=True),nick)
            out+=[replace(p,alternate=late,chance=chance,note=p.note+" 以警觉及刺杀先攻优势对实际+18，平手给怪物；先行动才有三击整轮优势，较慢改用稳定瞄准。")
                  for p in make("刺客／按实际先攻交付",early)]
    if sc=="Scout":
        lead=replace(a,advantage=False)
        out+=make("瞬息打击／同一敌人仅一次偷袭",[lead,lead])
    if sc=="Soulknife":
        b=weapon("psychic",4,5,first=first,sneak=True)
        out+=make("双念刃，前击Vex后一击偷袭",[replace(a,advantage=False),b])
    return out


def _paladin(cls,spec,close):
    sc=rule(spec);src=class_word(cls,spec)
    note="力量20、魅力20（4级半专长、8级力量、12与16级魅力）。两次攻击＋轻型武器迅击；只有命中后才交附赠斩，未预施。"
    spellbonus=5 if sc=="Devotion" else 0
    holy=sc=="Devotion";venge=sc=="Vengeance" and close
    aura=5 if sc=="Oathbreaker" and close else 0
    others=[]
    if close:
        a=weapon("radiant" if holy else "piercing",6,5,bonus=spellbonus,flat=aura,
                 extra=(t("radiant",1,8),),vex=True,advantage=venge,melee=True,guided=sc=="Conquest")
        off=weapon("slashing",6,5,flat=aura,extra=(t("radiant",1,8),),advantage=venge,melee=True,guided=sc=="Conquest")
        core=[a,a,off];reach=5
        if holy:note+=" 圣洁武器随攻击动作启动，只祝圣主手：魅力加命中且可改光耀。"
        if venge:note+=" 仇敌誓言在攻击动作时发动，不抢附赠。"
        if venge:core=[replace(x,elven=True) for x in core];note+=" 双轻武器改用敏捷20及精灵之准；重武器仍由力量、不获精灵第3骰。"
        if sc=="Conquest":note+=" +10制导打击可耗已备引导神力，引导共三次。"
        if sc=="Noble Genies":note+=" 至圣斩命中后另花引导发动土巨灵碾压，其束缚无初始豁免／体型上限，从下一击起有优势。"
        spells=(("至圣斩",t("radiant",6,8)),("放逐斩",t("force",5,10)),("闪耀斩",t("radiant",5,6)))
        for title,p in spells:
            others+=_feat_variants("双轻武器＋五环"+title,
                     [replace(e,first=(p,),shining=title=="闪耀斩" or (sc=="Noble Genies" and title=="至圣斩")) for e in core],reach,src,note,slot=5,dice_left=3 if sc=="Conquest" else 0)
        others+=_feat_variants("五环魂灵环绕＋双武器",
                [replace(e,parts=e.parts+(t("cold",2,8),)) for e in core],5,src,note+" 附赠开TCE魂灵环绕，10尺内涉及的三次攻击各承受2d8寒冷。",slot=5)
        heavy=weapon("radiant" if holy else "slashing",6,5,bonus=spellbonus,flat=aura+6,n=2,extra=(t("radiant",1,8),),
                     first=(t("radiant",6,8),),advantage=venge,melee=True,graze=5,guided=sc=="Conquest")
        others+=_feat_variants("重武巨剑＋五环至圣斩",[heavy,heavy],5,src,note+" 强力武器大师与普通巨剑。",slot=5,dice_left=3 if sc=="Conquest" else 0)
    else:
        # Coherent DEX archer alternative: DEX 20, CHA16, STR13 for GWM.
        bow=weapon("piercing",10,5,flat=6,extra=(t("radiant",2,8),),guided=sc=="Conquest")
        others+=_feat_variants("神圣武器＋重弩双击",[bow,bow],100,src,
                  "另立敏捷20、力量13重弩构筑，弩专家解除装填限制、强力武器大师。附赠以五环神圣武器强化该弩，两击各加2d8光耀。",slot=5,dice_left=3 if sc=="Conquest" else 0)
        a=weapon("radiant" if holy else "piercing",6,5,bonus=spellbonus,extra=(t("radiant",1,8),),
                 first=(t("radiant",5,6),),shining=True,disadvantage=True)
        second=replace(a,bonus=11,parts=(t("piercing",1,6,5),t("radiant",1,8)))
        others+=_feat_variants("60尺两标枪＋五环闪耀斩",[a,second],120,src,
                      "标枪为近战武器；60尺长投。只有先命中才花附赠，第二枪仍是另一支普通标枪。",slot=5)
    if sc=="Ebon Blade":
        def runic(e):
            # The chassis' on-hit 1d8 is replaced by Runic Strikes. These
            # adjustments do not change the type of separately cast smites.
            return replace(e,parts=tuple(replace(d,kind="necrotic") if d.kind=="radiant" and d.n==1 and d.sides==8 else d for d in e.parts))
        others=[replace(p,attacks=tuple(runic(e) for e in p.attacks),
                        note=p.note+" 黑锋之誓由符文打击的1d8暗蚀替代11级光耀攻击；保留按正常占用已准备的斩击。")
                for p in others if "魂灵环绕" not in p.name and "神圣武器" not in p.name]
        if close:
            first=weapon("piercing",6,5,extra=(t("necrotic",1,8),),vex=True,melee=True,
                         first=(t("necrotic",6,8),t("cold",2,6,double=False)))
            nick=replace(first,parts=(t("slashing",1,6,5),t("necrotic",1,8),t("cold",1,4)),vex=False)
            breath=Strike((t("cold",8,6),),fixed="half")
            others+=_feat_variants("冰霜符文／一换吐息＋五环符文打击",[first,breath,nick],5,src,
                        "长休已铭刻冰霜。首击命中才花附赠5环符文打击；引导神力另使目标受2d6冰霜，迅击以轻型词条触发符文1d4。15级寒息换一击，成功半伤。",slot=5)
        else:
            arrows=weapon("piercing",8,5,flat=6)
            coil=Strike((t("necrotic",3,8),),fixed="half")
            others+=_feat_variants("暗蚀缠绕附赠＋长弓",[coil,Strike((t("necrotic",flat=3),),fixed="full"),arrows,arrows],60,src,"附赠以魅力16、3枚池骰发动死亡缠绕，60尺体质豁免成功半伤，强化缠绕在其后另加魅力3。",score=21)
    if sc=="Glory" and close:
        base=weapon("slashing",6,5,n=2,flat=6,extra=(t("radiant",1,8),),melee=True,graze=5,certain=True)
        others+=_feat_variants("活化传奇／单次补失重武器",[base,base],5,src,"这回合附赠启动20级传奇形态，本回合未再施斩；武器失手可改一次命中。")
    return others


def _warlock(cls,spec,close):
    sc=rule(spec);src=class_word(cls,spec)
    reach=10 if close else 150
    note="20魅力、力量13。XPHB刃之魔契／饥渴魔刃／吞噬魔刃共三击；武器每击可选光耀。一次饮命者1d6，另消耗契约位发动一次魔能斩6d8力场。"
    a=weapon("radiant",10 if close else 8,5,bonus=1,flat=7,melee=close)
    if sc=="Genie":a=replace(a,first=(t("thunder",flat=6),))
    cold=replace(a,first=(t("force",6,8),t("necrotic",1,6))+a.first)
    out=_feat_variants("当回合召契刃／魔能斩",[cold]*3,reach,src,note+" 附赠召出一件契武。XGE强化契约武器的职业+1及创造长弓条款，不用外部魔法物品。",score=17,slot=5)
    if close:
        sh=replace(cold,parts=cold.parts+(t("cold",2,8),))
        out+=_feat_variants("持既有契刃／魂灵环绕＋魔能斩",[sh]*3,reach,src,note+" 已有持握中的持久职业契刃，首回合本人才附赠开五环魂灵环绕；两枚契约位分别支付不同费用。",score=17,slot=5)
    else:
        he=replace(cold,parts=cold.parts+(t("necrotic",1,6),))
        out+=_feat_variants("持既有契弓／脆弱诅咒＋魔能斩",[he]*3,reach,src,note+" 已有契弓，附赠以五环契约位施诅咒；另付一枚五环契约位魔能斩。",score=17,slot=5)
    if sc=="Hexblade" and close:
        c=replace(cold,crit=19,parts=cold.parts+(t("necrotic",flat=6),))
        out+=_feat_variants("持既有契刃／咒剑诅咒＋魔能斩",[c]*3,reach,src,note+" 30尺内附赠指定，暴击19–20。",score=17,slot=5)
    if sc=="Undead":
        un=replace(cold,parts=(replace(cold.parts[0],kind="necrotic"),),
                   first=(t("force",6,8),t("necrotic",1,6),t("necrotic",1,10 if close else 8)))
        out+=_feat_variants("恐惧形态＋墓触／魔能斩",[un]*3,reach,src,note+"已有持久契刃；本回合附赠开恐惧形态，墓触仅一击多一枚暗蚀武器骰。",score=17,slot=5)
    if sc=="Fathomless":
        tentacle=weapon("cold",8,0,n=2,bonus=5) # +11 spell attack; the tentacle itself has no ability damage
        out+=_feat_variants("深海触须＋契刃／弓",[cold,cold,cold,tentacle],reach,src,note+" 附赠在60尺内唤出触须；独立职业特性的近战法术攻击，非反射甲壳的远程攻击法术。",score=17,slot=5)
    return out

def _caster(cls,spec,close):
    sc=rule(spec);src=class_word(cls,spec);n=1;reach=5 if close else 80
    cleric=cls=="Cleric";druid=cls=="Druid";artisan=cls=="Artificer"
    daily=(t("radiant",2,8),) if cleric else (t("cold",2,8),) if druid else ()
    if cleric and sc=="Death" and close:daily+=(t("necrotic",flat=45),)
    if cls=="Bard" and sc=="Whispers":daily+=(t("psychic",8,6),)
    truth="克敌先击以施法属性检定，武器的所有本次伤害可选光耀。远程武器施展该戏法是否也被反射甲壳覆盖有解释空间；正式60尺下界只保留不施法的箭炮与可核实的武器加成。"
    if close:
        # An actual obtained Booming Blade; the extra thunder proc requires
        # voluntary movement on a later turn and is omitted.
        b=weapon("force",6,5,n=2,extra=(t("thunder",3,8),),first=daily,melee=True)
        tr=weapon("radiant",8,5,extra=(t("radiant",3,6),),first=daily,melee=True)
        plain=weapon("piercing",8,3,first=daily,melee=True)
        out=_feat_variants("克敌先击·近击",[tr],5,src,truth)
        out+=_feat_variants("当轮橡棍术＋轰雷剑",[b],5,src,
             "附赠对普通木棒施橡棍术，2d6力场按施法主属性；动作用TCE轰雷剑。法表缺的戏法取法术学徒，必要时真人类的两项起源专长。只计初击雷鸣。")
        out+=_feat_variants("普通单手武器",[plain],5,src,"敏捷16普通攻击，保持本职的合格命中附伤。")
    else:
        bow=weapon("piercing",6,3,first=daily)
        out=_feat_variants("常备短弓", [bow],80,src,"本钱内的短弓、敏捷16；不是远程法术攻击。")
    if cls=="Sorcerer" and close:
        q=weapon("radiant",8,5,extra=(t("radiant",3,6),),melee=True)
        blade=weapon("piercing",8,5,extra=(t("thunder",3,8),),melee=True)
        if sc=="Wild Magic":q=replace(q,advantage=True)
        out+=_feat_variants("迅捷克敌先击＋普通克敌先击",[q,replace(q,advantage=False)],5,src,
                            "两道均是戏法。只有一次2术法点迅捷，未同回合开天生术法。狂野术法可用一次混沌之潮使第一击获优势。")
        out+=_feat_variants("迅捷轰雷剑＋普通轰雷剑",[blade,blade],5,src,
                            "另立敏捷20、魅力20的刺剑进度；两道戏法各自初击，未计敌人移动触发。")
    if cls=="Bard" and sc in ("Valor","Swords","Dance"):
        if sc=="Valor":
            if close:
                staff=weapon("force",6,5,n=2,melee=True)
                out+=_feat_variants("勇气额外攻击／一换轰雷剑",[staff,b],5,src,"附赠先橡棍术，攻击动作换一次轰雷剑；附赠已用，不再战斗魔法。")
                a=weapon("piercing",8,3,melee=True)
                out+=_feat_variants("勇气战斗魔法三次近击",[tr,a,a],5,src,"一击换克敌先击，主攻尚余一击；施放后附赠战斗魔法再用普通武器。")
            else:out+=_feat_variants("勇气短弓双击",[bow,bow],80,src,"冷启动不借外援与额外法术，动作内两箭。")
        elif sc=="Swords":
            base=weapon("piercing",8 if close else 6,5,first=(t("piercing",1,12),),melee=close)
            out+=_feat_variants("剑舞／两击及一次剑舞骰",[base,base],reach,src,"敏捷20，实际用一次激励骰增强一次命中。")
        elif close:
            dance=weapon("bludgeoning",12,5,melee=True)
            out+=_feat_variants("舞蹈学院普通徒手",[dance],5,src,"没有另一位可获诗人激励的盟友，不额外制造命中。")
    if cls=="Wizard" and sc in ("Bladesinging","Bladesinger"):
        if close:
            a=weapon("piercing",8,5,melee=True)
            blade=replace(a,parts=a.parts+(t("thunder",3,8),))
            if sc=="Bladesinging":
                a=replace(a,parts=(t("piercing",1,8,10),));blade=replace(a,parts=a.parts+(t("thunder",3,8),))
            out+=_feat_variants("剑歌双击／一换轰雷剑",[a,blade],5,src,"此回合附赠启剑歌，动作更换一次法师戏法；FRHoF取智力攻击，TCE高阶另有智力伤害。")
            if sc=="Bladesinger":
                w=weapon("force",6,5,n=2,melee=True)
                out+=_feat_variants("剑咏者额外攻击／橡棍＋轰雷",[w,b],5,src,"本回合附赠给橡棍，没花第二附赠开剑歌。")
        else:
            arrows=weapon("piercing",6,5)
            out+=_feat_variants("剑咏普通短弓双击",[arrows,arrows],80,src,"以敏捷攻击的另一路线，无须同时维持剑歌。")
    if druid and sc=="Moon" and close:
        mammoth=Strike((t("radiant",2,10,7),),10,first=(t("radiant",2,10),t("cold",2,8)),melee=True)
        out+=_feat_variants("月亮结社／猛犸双角",[mammoth,mammoth],10,src,"附赠荒野形态变已见过的CR6猛犸。月华改光耀，首击付一次月华2d10及元素狂怒2d8；不击倒超巨型目标。")
    if cleric and sc=="War":
        a=weapon("piercing",8,5,melee=close,first=(t("radiant",2,8),),guided=True)
        if close:
            ts=replace(tr,guided=True)
            out+=_feat_variants("战争祭司／克敌先击＋武器附赠",[ts,a],5,src,"附赠战争祭司与动作各一击；引导神力+10，命中后只一次神圣打击。",dice_left=4)
        else:out+=_feat_variants("战争祭司／制导双箭",[a,a],80,src,"战争祭司附赠一击。制导打击按可用引导池补失。",dice_left=4)
    if cleric and sc=="Forge" and close:
        # Blessing of the Forge is an independent long-rest expenditure, not a
        # second bought item. Present the bare-weapon counterpart above.
        forged=weapon("piercing",10,5,bonus=1,extra=(t("thunder",3,8),),flat=1,first=daily,melee=True)
        out+=_feat_variants("已施锻炉祝福的普通武器＋轰雷剑",[forged],5,src,"若此前长休用锻炉祝福制作自己的+1武器，无视普通抗性仍须靠独立恩惠。")
    if artisan and sc=="Armorer":
        k="force" if close else "lightning"
        a=weapon(k,6,5,bonus=1,flat=1,n=2,melee=close,first=() if close else (t(k,1,6),))
        out+=_feat_variants("无畏动力摧击" if close else "潜入者闪电发射器",[a,a],10 if close else 90,src,
                            "职业护甲为已穿的本职装具。提升特制武器+1，不借外部魔装。本体两击，潜入者每轮一次额外1d6。")
    if artisan and sc=="Battle Smith":
        magic=weapon("slashing" if close else "piercing",6 if close else 8,5,n=2 if close else 1,bonus=2,flat=2,
                     first=(t("force",4,6,double=False),),melee=close)
        out+=_feat_variants("战地匠师／当轮魔化武器＋奥能震荡",[magic,magic],5 if close else 150,src,
                            "以普通巨剑或长弓开始，附赠三环魔化武器才成为+2魔法武器。两击用智力，命中后独立奥能震荡4d6。",slot=3)
        # A force-dealing Shillelagh club is obtained this actual turn if desired;
        # using it costs the BA needed to command the steel defender.
        heavy=replace(magic,parts=(t("slashing" if close else "piercing",2 if close else 1,6 if close else 10,13),))
        out+=_feat_variants("战地匠师／魔化重剑或重弩＋强力武器大师",[heavy,heavy],5 if close else 100,src,
                           "智力20、力量13，普通重武器上附赠魔化+2，强力武器大师给攻击动作两击各+6；弩另取弩专家解除装填。",slot=3,score=17)
        if close:
            a=weapon("force",6,5,n=2,melee=True)
            out+=_feat_variants("战地匠师／当轮橡棍双击",[a,a],5,src,"当轮施橡棍选力场；XPHB法术没有说木棒成为魔法武器，故这条不触发奥能震荡。")
            defender=weapon("force",8,5,flat=2,free_target=True,first=(t("force",4,6,double=False),),first_bit=1024)
            own=weapon("piercing",8,3,melee=True)
            out+=_feat_variants("普通武器＋指令钢铁守卫",[own,own,defender],5,src,"附赠指令已有职业伙伴，守卫本回合内40尺移动＋5尺力场撕扯；它命中才引发独立奥能震荡。")
        else:out+=_feat_variants("战地匠师／普通弩双攻",[bow,bow],80,src,"普通弓弩用敏捷；守卫从60尺以40尺移动无法同时抵达并撕扯。")
    if not close:
        dex=weapon("piercing",6,5,first=daily)
        out+=_feat_variants("敏捷20／普通短弓",[dex],80,src,
                            "独立合法进度：施法主属性20，另用两次ASI将敏捷提高到20；普通短弓，不施放要求远程攻击的法术。")
    if close and (cls in ("Bard","Cleric","Wizard") or cls=="Sorcerer" and sc=="Divine Soul"):
        spirit=(t("cold",4,8),)
        tip="本人首轮附赠启动九环魂灵环绕，目标5尺内。以普通武器发动施法动作的轰雷剑，不需法术攻击。"
        arc=weapon("piercing",8,5,extra=(t("thunder",3,8),*spirit),first=daily,melee=True)
        other=weapon("piercing",8,5,extra=spirit,melee=True)
        attacks=[arc,other] if sc in ("Bladesinger","Bladesinging","Valor") else [arc]
        out+=_feat_variants("九环魂灵环绕＋近距武器戏法",attacks,5,src,tip+" 敏捷20，武器熟练；吟游由魔法奥秘、神圣之魂由牧师法表取得。",slot=9)
    if close and sc in ("Valor","Bladesinger"):
        strike=weapon("piercing",8,5,extra=(t("cold",7,8),),melee=True)
        out+=_feat_variants("冷施九环CME／战斗魔法追加一击",[strike],5,src,
                            "主动作真正用于启动，额外的武器攻击来自勇气14或FRHoF剑咏14的附赠。当回合仅这一击可交付7d8寒冷。",slot=9)
    if cleric or cls=="Bard" or cls=="Sorcerer" and sc=="Divine Soul":
        # Casting Spiritual Weapon really produces a MELEE spell attack even
        # when its caster and the Tarrasque are 60 ft apart.
        sw=Strike((t("force",8,8,5),),11,disadvantage=False,
                  first=(t("necrotic",flat=45),) if sc=="Death" else (),first_bit=4096)
        if close:
            physical=weapon("radiant",8,5,extra=(t("radiant",3,6),),melee=True,first=daily)
            if sc=="Tempest":
                th=weapon("piercing",8,5,extra=(t("thunder",3,8,floor=8),),first=daily,melee=True)
                out+=_feat_variants("毁灭之怒满雷鸣轰雷＋九环灵体武器",[th,sw],5,src,"轰雷剑雷鸣骰取最大，附赠另施九环灵体武器。同回合只花一位。",slot=9)
        else:physical=weapon("piercing",6,5,first=daily)
        out+=_feat_variants("本人普通武器／戏法＋九环灵体武器",[physical,sw],5 if close else 60,src,
                           "施法距离60尺，造出的武器在目标5尺内立即作近战法术攻击。反射甲壳不适用。死亡领域可分别在两个真实近战命中消耗两次引导。",slot=9)
    if druid and sc=="Stars":
        bow=Strike((t("radiant",2,8,5),),11,disadvantage=close)
        own=(weapon("radiant",8,5,extra=(t("radiant",3,6),),first=daily,melee=True) if close else weapon("piercing",6,5,first=daily))
        out+=_feat_variants("星相弓手＋本人武器",[own,bow],5 if close else 60,src,
                            "附赠启动星相形态并射箭。星相弓手是职业特性带来的远程法术攻击，不是施展一道要求该检定的法术；5尺依然承受通常劣势。")
    if cleric and sc=="Trickery" and close:
        out+=_feat_variants("双面间谍／克敌先击",[replace(tr,advantage=True)],5,src,"附赠启动复制幻象，双方同在目标5尺内，仅当其见到幻象时获得优势。")
    if cls=="Wizard" and sc=="Chronurgy":
        out+=_feat_variants("收束未来／让一次本职攻击命中",[replace(tr if close else bow,certain=True)],reach,src,
                            "反应消耗并承受一级力竭，使该检定恰好命中；不改成自然20。")
    if not close and (cls in ("Wizard","Sorcerer","Artificer","Bard")):
        bonus=2 if artisan else 3
        a=weapon("piercing",6,5,bonus=bonus,flat=bonus,first=daily)
        count=2 if sc in ("Valor","Swords","Bladesinging","Bladesinger","Armorer","Battle Smith") else 1
        out+=_feat_variants("当轮魔化普通短弓",[a]*count,80,src,
                            "从非魔法短弓开始，先付附赠魔化；箭伤仍承受印刷的穿刺抗性，除非角色另具无敌攻势。",slot=3 if artisan else 6)
    if artisan and sc=="Reanimator" and close:
        swipe=weapon("necrotic",6,5,free_target=True)
        out+=_feat_variants("掘坟人／常规武器＋凶猛伙伴拍击",[tr,swipe],5,src,
                            "冷启动时已有用职业特性制成的常驻伙伴；附赠指挥，RHW伙伴在本人回合以1d6+智力暗蚀攻击。")
    if artisan and sc=="Artillerist":
        # Empty turret frame at initiative. Fortified Position allows both
        # cannons to be created in ONE Magic action and activated by one BA.
        ball=Strike((t("force",3,8),),11,disadvantage=close)
        out+=_feat_variants("冷造双魔能炮台／力场炮",[ball,ball],120,src,
                    "本人用魔法动作造两台，支付免费制造和一枚位；同一附赠激活两台。炮台力场攻击来自职业特性，不是施展一道远程攻击法术。5尺射击承受劣势。",slot=1)
    if cls=="Bard" and sc=="Lore":
        out += [replace(p,name=p.name+"／绝伦技巧",attacks=tuple(replace(e,accuracy=12,spare_on_failure=True) if not e.free_target and not e.fixed else e for e in p.attacks),
                        dice_left=5,precision_limit=12,note=p.note+" 失败才以实际激励骰补救，未能挽回时不扣。") for p in list(out)]
    if cls=="Sorcerer" and sc=="Divine Soul":
        out += [replace(p,name=p.name+"／众神眷顾",attacks=tuple(replace(e,accuracy=-4) if not e.free_target and not e.fixed else e for e in p.attacks),
                        dice_left=1,precision_limit=8,note=p.note+" 一次短休资源，普通失手后加2d4挽回。") for p in list(out)]
    if cls=="Wizard" and sc in ("Chronurgy","Diviner"):
        def foresaw(e):
            if e.free_target or e.fixed:return e
            return replace(e,portent=True) if sc=="Diviner" else replace(e,certain=True)
        text=("三个预兆骰实际至少一个20的先验率为1−(19/20)^3；最多在本回合一个检定用它。" if sc=="Diviner" else
              "未用过的反应一次让普通失手恰好命中，真实承受一级力竭。")
        out += [replace(p,name=p.name+("／可用预兆" if sc=="Diviner" else "／收束未来"),
                        attacks=tuple(foresaw(e) for e in p.attacks),note=p.note+" "+text) for p in list(out)]
    return out


def weapon_scope_note(cls,spec,lane):
    """Source-audited scope of this turn; an omitted upper bound is not 0 damage."""
    sc=rule(spec)
    notes={
        ("Fighter","Banneret"):"旗将发给盟友的反应攻击没有接收者。",
        ("Fighter","Purple Dragon Knight (Banneret)"):"紫龙骑士的发令由盟友出手，未转给本人。",
        ("Fighter","Cavalier"):"骑兵印记的附赠反击须标记者此前伤及别人，冷启满血单体无此触发；冲锋击倒可被传奇抗性挡下。",
        ("Fighter","Eldritch Knight"):"动作如潮可以进行攻击动作与战争魔法换击，不能直接进行魔法动作。60尺不把远程射线伪装成武器。",
        ("Barbarian","Battlerager"):"战狂甲刺另需附赠，和本回合开始狂暴竞争；巨兽体型不支持普通擒抱。",
        ("Barbarian","Wild Heart"):"狼灵的攻击优势给盟友、公羊只对大型及以下，均不增加此处的本人攻击次数。",
        ("Barbarian","World Tree"):"增加触及及传送没有把两个固定站位合并。",
        ("Rogue","Thief"):"17级在同一战斗轮取得第二个独立回合；该回合的第二份偷袭在这一张首回合列外。",
        ("Rogue","Phantom"):"本任务没有第二个真实受术目标，亡者哀嚎及死亡之友不能启动。",
        ("Rogue","Scion of the Three"):"从697满血开打，单轮候选不足以先压到半血，嗜血触发没有来源。",
        ("Rogue","Mastermind"):"附赠协助用于盟友；当前孤身。",
        ("Ranger","Hollow Warden"):"恐慌被目标免疫，且它没有在本回合先伤害附近盟友来触发报复。",
        ("Ranger","Demon Hunter"):"WoW混沌一击受火免，灵魂顺劈的成功豁免不受伤。命中后需要另一次动作/回合的收益另核。",
        ("Ranger","Drakewarden"):"幼龙咬击在其自己的先攻回合。其反应灌注能在主人的命中时发生。",
        ("Monk","Shadow"):"盲视120尺使在黑暗中单方面看清对手的通常优势条件不成立。",
        ("Monk","Sun Soul"):"固定60尺超过30尺日光弹。高阶爆裂体质豁免成功无伤，燃烧之手受火免。",
        ("Monk","Mystic Brews"):"不预饮需1分钟的秘酿；双重附赠菜单不能当作冷启已开。",
        ("Paladin","Redemption"):"谴责暴行须目标伤害他人；开场仅有施术者与满血目标。",
        ("Warlock","Great Old One"):"透视之战先需豁免失败，六次传奇抗性在手时不直接赠本回合优势。",
        ("Druid","Spores"):"寒冷启动先用动作发动共生体；初始已邻接不等于目标在本回合第一次进入孢子光环。",
        ("Artificer","Battle Smith"):"EFA钢铁守卫可在本人回合行动，但从60尺以40尺正常移动仍够不到5尺撕扯。",
    }
    return notes.get((cls,sc),"") if spec else ""


def _fallback(cls,spec,close):
    # Guaranteed all-chassis option; a crossbow is a mundane physical attack.
    w=weapon("piercing",6,2,melee=close)
    return [Plan("常备武器下界",(w,),5 if close else 80,class_word(cls,spec),
                 "普通熟练武器、次要属性14，按真实物理抗性逐次向下取整。")]


@lru_cache(maxsize=320)
def _registered(cls,spec_key,lane):
    from dpr.resource_matrix.subclasses.catalog import catalog
    spec=next((s for s in catalog() if s.key==spec_key),None) if spec_key else None
    close=lane=="close_burst"
    skills={"Fighter":_fighter,"EldritchKnight":_fighter,"Monk":_monk,"Rogue":_rogue,"Ranger":_ranger,
            "Barbarian":_barbarian,"Paladin":_paladin,"Warlock":_warlock}
    if cls=="ValorTurret":
        # No 19th-level class boon or equipment. The actual fixed class
        # progression has only the named pair of class features at this level.
        if close:
            w=weapon("radiant",6,5,melee=True)
            blade=weapon("radiant",6,5,extra=(t("radiant",3,6),),melee=True)
            plans=[Plan("勇气炮台／本回合结契后两次攻击动作",(w,blade,w,blade),5,"XPHB／固定F2 W2 B16",
                        "附赠刃契，本体如潮做第二次攻击动作，各换一次实际准备的克敌先击。没有19级单职业恩惠、预施CME或反射射线命中。")]
            cme=(t("cold",6,8),)
            first=weapon("piercing",6,5,extra=cme,melee=True,vex=True)
            true=replace(blade,parts=blade.parts+cme)
            nick=Strike((t("slashing",1,6),*cme),11,melee=True)
            follow=weapon("piercing",6,5,extra=cme,melee=True,vex=True)
            plans.append(Plan("勇气炮台／本轮八环CME＋如潮、战斗魔法",
                              (first,true,nick,follow),5,"XPHB＋2025勘误／固定F2 W2 B16",
                              "主动作冷开八环CME选寒冷；附赠战斗魔法武器一击；如潮的攻击动作一刺、一换克敌先击及一次真正Nick。"
                              "普通轻武器，副手不加属性，没有外部魔装或第三名角色。",slot=8))
        else:plans=[Plan("勇气炮台／普通短弓四击",(weapon("piercing",6,5),)*4,80,"XPHB／固定F2 W2 B16","两次攻击动作，远程魔能爆不穿过反射甲壳。")]
    elif cls in skills:plans=skills[cls](cls,spec,close)
    else:plans=_caster(cls,spec,close)
    plans+=_fallback(cls,spec,close)
    results=[]
    scope=weapon_scope_note(cls,spec,lane)
    for plan in plans:
        if plan.reach<(5 if close else 60):continue
        avg,upper=expected(plan)
        note=plan.note
        if plan.luck and plan.boon=="irresistible":
            alternate,_=expected(replace(plan,replaced_twenty=True))
            note+=f" 若把幸运一击替换出的20也用于恩惠可选附伤，同一路线为{alternate:.3f} HP。"
        if cls in ("Sorcerer","Wizard","Cleric","Druid") and close and any(x in plan.name for x in ("武器","克敌","轰雷","迅捷")):
            note+=" 使用不在本职熟练内的刺剑时可在4级取军事武器训练（敏捷+1），8/12/16级补施法属性与敏捷。"
        results.append(WeaponResult(plan.name,plan.source,plan.reach,"冷启动／本人首回合",plan.slot,
                                    avg,avg,0.,note+(" "+scope if scope else "")+f" 此已核路线全中重击等所有骰面也至多{upper} HP。"))
    return tuple(results)


def weapon_candidates(cls,spec,lane):
    """Verified weapon candidates. cls is the base/holdout key, spec is a catalog Spec or None."""
    tarrasque()
    if lane not in ("close_burst","ranged_burst"):raise ValueError("泰拉斯奎武器对照只接受两种单回合爆发")
    return list(_registered(cls,getattr(spec,"key","") if spec else "",lane))
