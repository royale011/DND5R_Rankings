"""T2 同席位试评。普通四题、队伍对照及同日动作选择，采用精确分数。"""
import argparse
import csv
import io
import json
from dataclasses import dataclass
from fractions import Fraction as F
from functools import lru_cache
from itertools import product
from math import comb
from pathlib import Path

from measure import HERE, DATA, WEIGHTS, ALTERNATIVES, attack_chance, band, check, group, saving_throw, score


LEVELS = range(5, 11)
SUBJECTS = ("游荡者", "刺客", "盗贼", "法师", "剑咏者", "重力魔法")
AXES = ("战术机动与投送", "控场与战场分隔", "侦察与情报", "环境探索与操作")
SLOTS = json.loads((DATA/"class/class-wizard.json").read_text("utf-8-sig"))["class"]
WIZARD = next(row for row in SLOTS if row["source"] == "XPHB")
SLOT_TABLE = next(t["rowsSpellProgression"] for t in WIZARD["classTableGroups"] if "rowsSpellProgression" in t)
SPELLS = {r["name"]: r for r in json.loads((DATA/"spells/spells-xphb.json").read_text("utf-8-sig"))["spell"]}
BOOK = (
    ("Mage Armor", "Shield", "Magic Missile", "Detect Magic", "Comprehend Languages", "Find Familiar"),
    ("Feather Fall", "Burning Hands"), ("Web", "Misty Step"), ("Knock", "Invisibility"),
    ("Fireball", "Hypnotic Pattern"), ("Clairvoyance", "Counterspell"), ("Dimension Door", "Arcane Eye"),
    ("Greater Invisibility", "Dispel Magic"), ("Wall of Force", "Teleportation Circle"), ("Scrying", "Wall of Stone"),
)
DAILY = ("Mage Armor", "Shield", "Magic Missile", "Misty Step", "Web", "Fireball", "Hypnotic Pattern",
         "Invisibility", "Feather Fall", "Counterspell", "Dimension Door", "Dispel Magic", "Wall of Force",
         "Clairvoyance", "Teleportation Circle")


@dataclass(frozen=True)
class Card:
    name: str
    level: int

    @property
    def rogue(self):
        return self.name in SUBJECTS[:3]

    @property
    def pb(self):
        return 3 if self.level < 9 else 4

    @property
    def primary(self):
        return 4 if self.level < 8 else 5

    @property
    def dex(self):
        return self.primary if self.rogue else 3

    @property
    def intelligence(self):
        return 2 if self.rogue else self.primary

    @property
    def wisdom(self):
        return 2 if self.rogue and self.level == 10 else 1

    @property
    def max_hp(self):
        return (8*self.level+3) if self.rogue else (7*self.level+2)

    @property
    def prepared(self):
        if self.rogue:
            return ()
        return DAILY[:WIZARD["preparedSpellsProgression"][self.level-1]]

    def can_prepare(self, spell, notice):
        return not self.rogue and (spell in self.prepared or
               (notice and any(spell in pair for pair in BOOK[:self.level])))

    def skill(self, dc, ability, expertise=False, proficient=True):
        modifier = ability + self.pb * (1 + expertise) * proficient
        floor = 10 if self.rogue and self.level >= 7 and proficient else 1
        return check(dc, modifier, floor)

    def lock(self):
        # 双熟练只加一次 PB。盗贼工具与巧手同用给优势，6 级以后巧手已有专精。
        p = self.skill(15, self.dex, expertise=self.rogue and self.level >= 6)
        return advantage(p) if self.rogue else p

    def lock_turn(self):
        p=self.lock()
        return advantage(p) if self.name=="盗贼" else p


def advantage(p):
    return 1 - (1-p)**2


def together(own, backup):
    return backup + (1-backup)*own


def batteries(card, notice, specialist, fast_runner=False):
    zero = F(0)
    one = F(1)
    door = F(card.can_prepare("Dimension Door", notice))
    # 四种任务各是独立的备选日；D 内三次共用同一笔余量。
    mobility = (one, door, zero, one if card.rogue else F(2,3))
    shot = attack_chance(16, card.primary + card.pb)
    if card.rogue:
        shot = advantage(shot)
        if fast_runner:
            # 缓速本身仍允许走完全程。偷袭扣一骰摔绊，对方须再败一次敏捷豁免。
            shot *= 1-saving_throw(8+card.dex+card.pb,2)
        stop = (shot, shot/3, zero, shot)
    else:
        if fast_runner:
            follow=shot if card.name=="重力魔法" and card.level>=6 else zero
            repeat=(one+2*follow)/3
        else:
            repeat = one if card.name == "重力魔法" else (1+2*shot)/3
        stop = (one, one, zero, repeat)

    notice_detail = card.skill(15, card.wisdom, expertise=card.rogue and card.level >= 6)
    if not card.rogue:
        notice_detail = max(notice_detail, check(15,5))  # 事先选猫头鹰当唯一观察者。
    investigation = card.skill(20, card.intelligence, expertise=True)
    intel = (notice_detail, F(card.can_prepare("Clairvoyance", notice)),
             F(card.can_prepare("Comprehend Languages", notice)), investigation)

    stealth = card.skill(15, card.dex, expertise=card.rogue)
    companion = check(15,0)
    field = [group(stealth, companion, 2), group(stealth, companion, 4),
             card.lock_turn(), max(check(15,2), card.skill(15,card.wisdom,proficient=card.rogue))]
    if door:
        field[:2] = [one, max(field[1],companion**2)]
    if card.can_prepare("Knock",notice):
        field[2] = one

    baseline = [(zero,)*4, (zero,)*4,
                (check(15,2),zero,zero,check(20,2)),
                (group(check(15,2),companion,2), group(check(15,2),companion,4),check(15,5),check(15,2))]
    if specialist:
        archer = attack_chance(16,8)
        baseline[1]=(archer,zero,zero,archer)
        stop=(together(stop[0],archer),stop[1],stop[2],together(stop[3],archer))
        baseline[3]=(*baseline[3][:2],one,baseline[3][3])
        field[2]=one
    return list(zip(baseline,(mobility,stop,intel,tuple(field))))


@lru_cache(None)
def survive(card, song, slot):
    # 一次看得见的预备攻击，独立于是否通过传送入场。反应发生在人物自己的回合。
    ac = 12+card.dex if card.rogue else 13+card.dex+(card.primary if song else 0)
    current_hp = (card.max_hp+3)//4
    alive = F(0)
    for face in range(1,21):
        critical = face == 20
        if face == 1 or (not critical and face+7 < ac):
            alive += F(1,20)
            continue
        # 攻击掷骰总值公开。护盾术能挡才交，在本题中这种情况优于承伤。
        if not card.rogue and slot and not critical and face+7 < ac+5:
            alive += F(1,20)
            continue
        dice = 2 if critical else 1
        surviving = 0
        for roll in product(range(1,11),repeat=dice):
            damage = 9+sum(roll)
            if card.rogue:
                damage //= 2
            elif song and slot and card.level == 10:
                damage = max(0,damage-10)
            surviving += damage < current_hp
        alive += F(surviving,20 * 10**dice)
    return alive


@dataclass(frozen=True)
class Move:
    label: str
    hit: F
    stop: F
    hp: F = F(0)  # 守卫实际受伤期望，目标满血足以容纳最高骰。


def weapon(card, ability, *, true=False, sneak=False, advantaged=False):
    p = attack_chance(16, ability+card.pb)
    crit = F(1,20)
    if advantaged:
        p,crit=advantage(p),advantage(crit)
    die = F(9,2) if card.rogue or card.name=="剑咏者" else F(5,2)
    if true:
        die += F(7,2)
    if sneak:
        die += F(7,2) * ((card.level+1)//2)
    return p, p*ability + (p+crit)*die


def combat_moves(card, distant, slot, owl=False, archer=F(0)):
    """主动作、附赠、反应、专注与选用的一枚二环位。远近入场后都进敌方触及。"""
    bow = attack_chance(16,card.primary+card.pb)
    if card.rogue:
        yield Move("稳定瞄准＋轻弩缓速",0,advantage(bow))
    else:
        yield Move("冷冻射线",0,bow)
        if slot:
            yield Move("蛛网术封路",0,1)
        if card.name=="重力魔法":
            yield Move("调节密度",0,1)

    blade = card.name=="剑咏者"
    if distant and not card.rogue and not slot:
        return
    song = blade and not distant
    paid_step = distant and not card.rogue
    alive = survive(card,song,slot and not paid_step)
    aim = card.name=="刺客" and card.level>=9 and not distant
    p_first, hp_first = weapon(card,card.primary,true=not card.rogue,
                               sneak=card.rogue,advantaged=aim or (owl and not card.rogue))
    prefix = "疾走" if distant and card.rogue else "迷踪步" if paid_step else "剑歌" if song else "步行"
    if not blade or card.level<6:
        yield Move(prefix+"后近击",alive*p_first,0,alive*hp_first)
        return
    ability = card.primary if song else card.dex
    p_second, hp_second = weapon(card,ability)
    yield Move(prefix+"后克敌先机与刺剑",alive*together(p_first,p_second),0,alive*(hp_first+hp_second))
    # 先在敌人触及外用戏法射走卒，再移动攻击守卫。射线已交付的效果独立于随后是否倒地。
    p_only,hp_only=weapon(card,ability,advantaged=owl)
    yield Move("先冷冻射线、"+prefix+"近击",alive*p_only,bow,alive*hp_only)
    # 普通刺剑先打。尚余移动力可在警戒者花掉预备反应后退开，再用戏法。
    # 命中已取到标记时必选冷冻射线；失手则比较补取标记与拦截的边际。
    follow,follow_hp=weapon(card,card.primary,true=True)
    retry=follow >= (1-archer)*bow
    mark = p_only + (1-p_only)*follow*retry
    intercept = bow*(p_only if retry else 1)
    hp = hp_only + (1-p_only)*follow_hp*retry
    yield Move(prefix+"先刺剑、依命中选戏法",alive*mark,alive*intercept,alive*hp)


def best_combat(card, distant, slot, archer, owl):
    def utility(move):
        return (move.hit+together(move.stop,archer))/2
    best=max(combat_moves(card,distant,slot,owl,archer),key=lambda m:(utility(m),m.hp))
    return utility(best),best


def day(card, notice, specialist, combat_weight=60, owl=False, spare_slots=1):
    # 先选开锁方案；此时还不知道晚间是近路还是远路。开锁成败不取消晚间独立任务。
    archer = attack_chance(16,8) if specialist else F(0)
    key = F(1) if specialist else card.lock_turn()
    decisions = [("工具或现成钥匙",key,not card.rogue and spare_slots>0)]
    if card.can_prepare("Knock",notice):
        if spare_slots:
            decisions.append(("敲击术",F(1),spare_slots>=2))
    values=[]
    for method, unlock, slot in decisions:
        branches=[best_combat(card,d,slot,archer,owl) for d in (False,True)]
        fight=(branches[0][0]+branches[1][0])/2
        total=(combat_weight*fight+(100-combat_weight)*unlock)/100
        values.append((total,fight,unlock,method,branches))
    return max(values,key=lambda x:x[0])


def ordinary_day(level,specialist,combat_weight):
    # 普通替补与同级法师同 HP、AC 16，没有防御反应，近位一击 +5，远位赶不上。
    archer=attack_chance(16,8) if specialist else F(0)
    lock=F(1) if specialist else check(15,5)
    near=survive(Card("法师",level),False,False)*attack_chance(16,5)
    fight=(near/2+archer)/2
    return (combat_weight*fight+(100-combat_weight)*lock)/100


def exact(x):
    return str(F(x))


def csvdata(header,records):
    out=io.StringIO(newline="")
    writer=csv.writer(out,lineterminator="\n")
    writer.writerow(header)
    writer.writerows(records)
    return out.getvalue()


def paired_cases():
    rows=[]
    for lv in LEVELS:
        rogue=Card("游荡者",lv)
        forgery=rogue.skill(20,0)
        permission=rogue.skill(15,0)
        rows.append(("刺客","仅验熟悉声音后，另过授权问答",lv,forgery*permission,
                     permission if lv>=9 else forgery*permission))
        # 双方都未受突袭。与怪物先攻平手时两种裁定各半，行动前的初击必须命中。
        normal=ambush=0
        for a,b,e in product(range(1,21),repeat=3):
            enemy=e+2
            ordinary=a+rogue.dex
            better=max(a,b)+rogue.dex
            normal += 2*(ordinary>enemy)+(ordinary==enemy)
            ambush += 2*(better>enemy)+(better==enemy)
        hit=attack_chance(16,rogue.dex+rogue.pb)
        rows.append(("刺客","须移动并在目标本场首次行动前命中",lv,F(normal,16000)*hit,
                     F(ambush,16000)*advantage(hit)))
        rows.append(("盗贼","一个回合本人开锁并抄符",lv,0,rogue.lock()))
        wizard=Card("法师",lv)
        hit=attack_chance(16,wizard.primary+wizard.pb)
        rows.append(("重力魔法","保有另一道专注，用冷冻射线拦截速度40尺的目标",lv,0,hit if lv>=6 else 0))
        rows.append(("幻术师","70尺处声像双讯号且同回合拉闩，值班员按讯号行事",lv,0,1))
        rows.append(("幻术师","同题，值班员须收到独立证人确认才行事",lv,0,0))
    # 时间变幻在看见失败后使用，同日只有两次，三次场景隔开足以重获反应。
    p=check(15,4)
    saved=sum(F(comb(3,f))*p**(3-f)*(1-p)**f*min(f,2)*p for f in range(4))
    rows.extend([("时间魔法","三次盟友普通检定，实际挽回份额",7,p,p+saved/3),
                 ("时间魔法","持珠盟友可及时释放蛛网，比较其原本轻弩拦截",10,attack_chance(16,8),1),
                 ("雄辩学院锚点","游说+7，愿意交涉，DC15",7,check(15,7),check(15,7,10)),
                 ("雄辩学院锚点","同一人物，DC20",7,check(20,7),check(20,7,10))])
    return [[n,task,lv,exact(a),exact(b),exact(100*(b-a))] for n,task,lv,a,b in rows]


def moving_targets():
    records=[]
    for name in SUBJECTS:
        b,u=zip(*(batteries(Card(name,lv),False,False,fast_runner=True)[1] for lv in LEVELS))
        base,result=([sum(map(F,col))/len(LEVELS) for col in zip(*values)] for values in (b,u))
        gain=score(base,result)
        records.append([name,"T2",*map(exact,base),*map(exact,result),exact(gain),band(gain)])
    return records


def output():
    rows=[]
    stage=[]
    days=[]
    averages=[]
    for name in SUBJECTS:
        for notice,specialist in product((False,True),repeat=2):
            condition = ("预告" if notice else "无预告")+("／已有解法" if specialist else "／混合队")
            sums=[[[],[]] for _ in AXES]
            sample=[]
            for lv in LEVELS:
                card=Card(name,lv)
                for idx,(base,result) in enumerate(batteries(card,notice,specialist)):
                    sums[idx][0].append(base)
                    sums[idx][1].append(result)
                    gain=score(base,result)
                    rows.append([name,lv,condition,AXES[idx],*map(exact,base),*map(exact,result),exact(gain),band(gain)])
                for cw in (40,60,75):
                    total,fight,unlock,method,branches=day(card,notice,specialist,cw)
                    record=[name,lv,condition,cw,method,exact(unlock)]
                    for _,m in branches:
                        record += [m.label,exact(m.hit),exact(m.stop),exact(m.hp)]
                    days.append([*record,exact(fight),exact(total)])
                    sample.append((cw,unlock,fight,total))
            for axis,(base,result) in zip(AXES,sums):
                b,u=([sum(map(F,col))/len(LEVELS) for col in zip(*group_)] for group_ in (base,result))
                gain=score(b,u)
                alternatives=[score(b,u,w) for w in ALTERNATIVES]
                stage.append([name,"T2",condition,axis,exact(gain),f"{float(gain):.3f}",band(gain),
                              *(f"{float(g):.3f} {band(g)}" for g in alternatives)])
            for cw in (40,60,75):
                u=[r[1:] for r in sample if r[0]==cw]
                means=[sum(col,F(0))/len(LEVELS) for col in zip(*u)]
                ref=sum(ordinary_day(lv,specialist,cw) for lv in LEVELS)/len(LEVELS)
                rich=sum(day(Card(name,lv),notice,specialist,cw,spare_slots=2)[0] for lv in LEVELS)/len(LEVELS)
                help_=sum(day(Card(name,lv),notice,specialist,cw,owl=True)[0] for lv in LEVELS)/len(LEVELS)
                averages.append([name,"T2",condition,cw,*map(exact,means),f"{float(means[-1])*100:.3f}",
                                 exact(ref),exact(100*(means[-1]-ref)),exact(rich),exact(help_)])
    return {
        "seat-levels.csv":csvdata(["人物","等级","环境","分项",*"bA bB bC bD uA uB uC uD".split(),"缺口补足实值","试档"],rows),
        "seat-bands.csv":csvdata(["人物","Tier","环境","分项","缺口补足实值","显示分","试档","50/20/15/15","30/25/30/15"],stage),
        "seat-days.csv":csvdata(["人物","等级","环境","战斗权重%","日间做法","开锁率","近位动作","近位标记命中","近位本人拦截","近位守卫受伤HP","远位动作","远位标记命中","远位本人拦截","远位守卫受伤HP","战斗达成","全日达成"],days),
        "seat-summary.csv":csvdata(["人物","Tier","环境","战斗权重%","开锁率","战斗达成","全日达成","全日显示%","替补全日达成","比同队替补多达成pp","有两枚二环位时全日达成","使魔已协助对守卫首击时全日达成"],averages),
        "seat-cases.csv":csvdata(["子职","独立附题","等级","本职完成率","子职完成率","增量pp"],paired_cases()),
        "seat-control.csv":csvdata(["人物","Tier",*"bA bB bC bD uA uB uC uD".split(),"速度40尺时的控场分","试档"],moving_targets()),
    }


def verify():
    known=set()
    for lv,new in enumerate(BOOK,1):
        assert len(new)==(6 if lv==1 else 2) and not known.intersection(new)
        known.update(new)
        slots=SLOT_TABLE[lv-1]
        assert all(slots[SPELLS[x]["level"]-1] for x in new)
        if lv in LEVELS:
            card=Card("法师",lv)
            assert len(card.prepared)==WIZARD["preparedSpellsProgression"][lv-1]
            assert set(card.prepared)<=known
    for lv in LEVELS:
        assert (Card("游荡者",lv).lock()==1) == (lv>=7)
        for name in SUBJECTS:
            card=Card(name,lv)
            for notice,specialist in product((False,True),repeat=2):
                for b,u in batteries(card,notice,specialist):
                    assert all(0<=old<=new<=1 for old,new in zip(b,u))
                assert day(card,True,specialist)[0]>=day(card,False,specialist)[0]
                assert day(card,notice,True)[0]>=day(card,notice,False)[0]
    assert sum(WEIGHTS)==100
    assert survive(Card("游荡者",5),False,False)==F(491,500)
    assert survive(Card("游荡者",7),False,False)==1
    assert survive(Card("法师",5),False,False)==F(2,5)
    assert survive(Card("法师",5),False,True)==F(13,20)
    assert all(not m.hit for m in combat_moves(Card("剑咏者",7),True,False))
    assert score((0,0,0,0),(1,0,0,1))==55
    # 用全卡结果独立校验可直接继承的普通格，逐题比原值，同档也可能有差量。
    changed=set()
    for name,parent in (("刺客","游荡者"),("盗贼","游荡者"),("剑咏者","法师"),("重力魔法","法师")):
        for lv in LEVELS:
            full=batteries(Card(name,lv),False,False)
            chassis=batteries(Card(parent,lv),False,False)
            for axis,((b,u),(prior_b,prior_u)) in enumerate(zip(full,chassis)):
                assert b==prior_b
                changed.update((name,lv,AXES[axis],i) for i in range(4) if u[i]!=prior_u[i])
    expected={("重力魔法",lv,AXES[1],3) for lv in LEVELS}
    expected.update(("盗贼",lv,AXES[3],2) for lv in (5,6))
    assert changed==expected


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    opts=parser.parse_args()
    verify()
    for name,contents in output().items():
        path=HERE/name
        raw=contents.encode("utf-8-sig")
        if opts.check:
            if path.read_bytes()!=raw:
                raise SystemExit(f"与原始任务或脚本不一致：{name}")
        else:
            path.write_bytes(raw)
        print(f"{name}: {len(contents.splitlines())-1}")
