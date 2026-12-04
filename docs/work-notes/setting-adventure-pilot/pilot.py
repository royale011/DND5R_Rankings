"""场景设计试跑。精确枚举小队的可选动作和剩余资源，不使用历史评级。"""
import argparse
import json
import re
from collections import Counter
from fractions import Fraction as F
from functools import cache
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
TIERS = ((1, 4), (5, 10), (11, 16), (17, 20))
SLOTS = "ABCDE"
# One row per independently useful permission. Pure numerical upgrades of an
# existing permission do not create a second row. Canonical kits travel with PCs.
FAMILIES = {
    "城市领域": (
        (3, 0, "通用领域法术"), (3, 1, "随队载具和器材"), (3, 2, "城市之心的市民交涉"),
        (3, 2, "场内电子器件的就地操作"), (3, 2, "城市之魂的当地公共设施"),
        (6, 2, "街区观察"), (9, 2, "问道城市的地区事实"), (17, 3, "极速运输的同城站点对"),
    ),
    "科技魔法": (
        (3, 1, "个人存储法器与抄录"), (3, 2, "熟练工具对应的现场设备作业"),
        (3, 1, "随队配发的个人器材熟练"), (6, 1, "单设备预存"),
        (10, 3, "在线施法的两端与目标"), (14, 1, "持有设备代维持专注"),
    ),
    "柳艺结社": (
        (3, 0, "通用法表"), (3, 0, "长休制作的信物与远处接触法术"),
        (3, 0, "自制塑像"), (6, 0, "用塑像生命移除状态"), (10, 0, "给目标制偶"),
    ),
    "陵墓守卫": (
        (3, 0, "战士自带的灵骰及其战斗用途"), (7, 0, "从常见生物死亡恢复一枚骰"),
        (7, 0, "在检定中使用灵骰"), (10, 0, "坐骑越过困难地形"),
        (15, 0, "携乘员穿过实体"), (18, 0, "自身不需呼吸饮食睡眠"),
    ),
}

def share_at(features, level):
    demands = [d for unlock, d, _ in features if unlock <= level]
    return F(sum(demands), 4 * len(demands)) if demands else F(0)

def tier_shares(features):
    return [mean(share_at(features, level) for level in range(lo, hi + 1)) for lo, hi in TIERS]

def percent(value):
    return f"{100 * float(value):.2f}%"

def pp(value):
    return f"{100 * float(value):+.2f}"

def table(columns, rows):
    return ["| " + " | ".join(columns) + " |", "|" + "|".join(["---"] * len(columns)) + "|",
            *("| " + " | ".join(map(str, row)) + " |" for row in rows)]

def check(dc, mod, floor=1, edge=False):
    p = F(sum(max(face, floor) + mod >= dc for face in range(1, 21)), 20)
    return 1 - (1 - p) ** 2 if edge else p

def relay(backup, live, subclass, preloaded=False, fourth=1, third=1, forward_clerk=None):
    """M2-C. Two separate deadlines. Current feed is revealed before choice."""
    @cache
    def remaining(index, jumps, speed_spell):
        if index == 2:
            return F(0)
        steady = live[index]
        normal = backup + remaining(index + 1, jumps, speed_spell)
        plans = [normal]
        if jumps:
            plans.append(1 + remaining(index + 1, jumps - 1, speed_spell))
        if subclass and preloaded and index == 0:
            plans.append(1 + remaining(1, jumps, speed_spell))
        known = max(plans)
        if subclass and speed_spell:
            via_feed = 1 + remaining(index + 1, jumps, speed_spell - 1)
            return steady * max(known, via_feed) + (1 - steady) * known
        return known
    center = (check(17, 8) + remaining(0, fourth, third)) / 3
    if forward_clerk is None or not (fourth and third):
        return center
    # Make this choice at briefing, before either station's actual feed is revealed.
    # A different person must handle the morning record that arrives at the hub.
    forward = (check(17, forward_clerk) + 2) / 3
    return max(center, forward)

def beacon(backup_mod, dice, wind):
    """C2-C. A and B earn one receipt each; both are needed for the third."""
    @cache
    def finish(index, earlier_success, dice_left, wind_left):
        if index == 2:
            return F(earlier_success)
        dc = (15, 17)[index]
        def advance(ok, d, w):
            return int(ok) + finish(index + 1, earlier_success and ok, d, w)
        def pick_actor(use_die):
            d = dice_left - int(use_die)
            pool = range(1, 9) if use_die else (0,)
            score = F(0)
            for face in range(1, 21):
                for bonus in pool:
                    gap = dc - (face + 5 + bonus)
                    if gap <= 0:
                        value = advance(True, d, wind_left)
                    else:
                        value = advance(False, d, wind_left)
                        if wind_left and gap <= 10:
                            recover = F(11 - gap, 10)
                            corrected = recover * advance(True, d, wind_left - 1) + (1 - recover) * value
                            value = max(value, corrected)
                    score += value
            return score / (20 * len(pool))
        helper = check(dc, backup_mod)
        ordinary = helper * advance(True, dice_left, wind_left) + (1-helper) * advance(False, dice_left, wind_left)
        plans = [ordinary, pick_actor(False)]
        if dice_left:
            plans.append(pick_actor(True))
        return max(plans)
    return finish(0, True, dice, wind) / 3

def matrix(fn, before, after):
    bg, sg = fn(before, False), fn(before, True)
    ba, sa = fn(after, False), fn(after, True)
    return (bg, sg, ba, sa, sg-bg, sa-ba, (sa-ba)-(sg-bg))

def ports(backup, transit, cleric, sanctuary=True, accepted=True):
    # First leg stays within country A's city. Only the sanctuary or the
    # locally stationed team can deliver at the foreign port in this card.
    first = F(1) if transit and cleric else backup
    second = F(1) if sanctuary else backup
    return F(9, 20) * (first + second) + F(1, 10) * int(accepted) * first * second

def summarize(label, values):
    return [label, *(percent(x) for x in values[:4]), *(pp(x) for x in values[4:])]

def render():
    rows = []
    samples = {}
    forward_samples = []
    blank, half = (F(0), F(0)), (F(1, 2), F(1, 2))
    for label, mod in (("混合队", 2), ("诗人队", 9)):
        p = check(15, mod)
        for loaded in (False, True):
            vals = matrix(lambda env, sub: relay(p, env, sub, loaded), blank, half)
            rows.append(summarize("M2-C " + label + ("，已预存" if loaded else "，无预存"), vals))
            samples[label, loaded] = vals
            assert vals[0] == vals[2] and vals[4] >= 0 and vals[5] >= 0
            if loaded:
                assert vals[4] == vals[5] and vals[6] == 0
            else:
                assert vals[4] == 0 and vals[5] > 0
        clerk = 4 if label == "混合队" else 7
        mobile = matrix(lambda env, sub: relay(p,env,sub,forward_clerk=clerk),blank,half)
        forward_samples.append(mobile)
        rows.append(summarize("M2-C "+label+"，无预存、可预置本人",mobile))
        assert 0 <= mobile[6] <= samples[label,False][6]
        for rest in (False, True):
            # The pre-bought rest restores one die and one Second Wind to a
            # fighter below maximum. It takes place before the casualty.
            def mission(living, sub):
                return beacon(4 if label == "混合队" else 7, int(sub)*(int(rest)+int(living)), 1+int(rest))
            vals = matrix(mission, True, False)
            rows.append(summarize("C2-C " + label + ("，有安全短休" if rest else "，途中无短休"), vals))
            assert vals[6] <= 0
            if not rest:
                assert vals[5] == 0 and vals[4] > 0
        assert beacon(4 if label=="混合队" else 7,2,1)==beacon(4 if label=="混合队" else 7,3,1)
        local = check(17, 6 if label == "混合队" else 11)
        for sanctuary in (True, False):
            vals = matrix(lambda env, sub: ports(local, env, sub, sanctuary), False, True)
            rows.append(summarize("M4-A " + label + ("，国外有预置避难所" if sanctuary else "，国外无避难所"), vals))
            assert vals[4] == 0 and vals[5] > 0
        assert ports(local,False,True)==ports(local,False,False)
    city_plain = check(15, 1)
    city_trained = check(15, 3)
    city_adv = check(15, 3, edge=True)
    assert (city_plain, city_trained, city_adv) == (F(7,20), F(9,20), F(279,400))
    assert check(10, 9) == 1 and check(30, 8) == 0
    g = mean(samples[team,False][4] for team in ("混合队","诗人队"))
    a = mean(samples[team,False][5] for team in ("混合队","诗人队"))
    open_gain=mean(v[6] for v in forward_samples)
    use=share_at(FAMILIES["科技魔法"],10)
    lines = ["# 三幕短日的实跑与规则对照", "",
        "M2-C 和 C2-C 两张短日以战外工作计分。M4-A 用 90% 当场救援和 10% 跨国交接。表中百分数是当日交付比例，后三栏是子职相对同本职的百分点。G 是通用配对，A 是适配题。混合队及同阶诗人队各占一半。局面只有少数决策与骰子，程序精确枚举全部结果，并在掷骰前挑选有较高预期交付的合法行动。队友数值、准备与此前消耗限定在本次试题。本表可检验出题方向，单独使用时没有综合档位。","",
        *table(["日程和条件","G 本职","G 子职","A 本职","A 子职","G 增量 pp","A 增量 pp","环境改变的增量 pp"], rows),"",
        "## M2-C　能看见两座站台时法师能多送到几个人","",
        "10 级法师与科技魔法法师的固定卡均有调查 +8，名单 DC 17。另有一枚四环位可用任意门送自己与身旁一名愿意的、已指定的持签人到 500 尺内的站口。三环位可用一次加速术。两站各有不同的接应员，普通移动加疾走只有 60 尺，需要在一轮内走完 90 尺。两站与枢纽之间有合法公共接驳，班次间隔让先前行动的角色返回。两位远端接应员都已同意施法。其余人物与物资用于前段的乘客调度。","",
        "站点揭示当前画面后才选本班做法。通用站使用纸票，现代两站各有一半既通电又具备合格实时画面的机会，两个开闭状态独立。本人距设备 6 尺，目标距另一端 18 尺，两段合计 24 尺，合乎加速术 30 尺射程。普通远端视听只能帮助调度。10 级在线施法可以在这一端给特定生物加速。每站也可派一位本地后援，让工作人员赶到接应点，DC 15，混合队 +2，诗人队 +9。这个窗口只容一次主办，失败后该班已开。给两站复用一枚同环位会直接高估增量。","",
        "前两行分工从本人在枢纽开始，早班原始名单此时才送到，核实后下一轮第一班即开。无预存行从昨日资源已耗尽、没有留下有效法术的存档开始。已预存行给科技法师一台随身设备，昨日真实花四环位并固定第一站目的地与愿意随行的人，过夜后于 48 小时内由本人用动作启动。普通法师同样经过长休。两者都给当前的一枚四环位。此时即使公共站台离线，科技法师也可以在第一站用预存，第二站用当天的位。是一种离开现代网络仍能保留的优势。","",
        "另让两边都有机会在事前简报时改变分工。法师若预先去第一站，就能现场施展加速术，之后回枢纽送第二站。早班查册则必须交给留守者，混合队调查 +4，诗人队 +7。两席都可以取预期更高的分工。选择时尚未看到骰点或第一班是否有实时画面。这一行比强制本人守总台更接近子职总评需要的取值。","",
        "## C2-C　亡灵很多时，陵墓守卫还能从谁那里补骰","",
        "9 级战士与陵墓守卫均已用过资源，起始一份回气可用于战术心智。陵墓守卫已用尽灵骰，九级的骰为 d8。最后一次交班前，一名敌人在 30 尺内死亡。两组均由同伴处理这一敌人。G 为活体，A 为不死，反应在中央样本中可用。A 保留 Yorgrim、其余四处已完成的终仪和仍亮的原灯。分开的两班各要一名主办者辨路、核对信物，项目 DC 15／17，本人两项各 +5，另一位普通后援各 +4 或同阶诗人各 +7。两项各占一份，两项齐全才能按时交接，占第三份。","",
        "使用灵骰须在该次属性检定时决定，本例采取见到 d20 前宣告的读法。战术心智在失败后决定是否投 d10，仍失败就保留回气次数。角色可以叠用两项不同来源的修正，诗人代办时不消费战士自己的骰子。追加短休行给双方完整一小时，恢复一份已用回气，陵墓守卫还恢复一枚已用灵骰。反向复测时，若出发就有两枚灵骰，两次检定都已有供给，此时两版多回一枚的差为零。做完规定的第五处终仪并达到门口仍是共同的剧情条件。","",
        "## M4-A　三国参与救援，一次城市传送能覆盖哪一段","",
        "取 17 级入场档。第三国提供避难船，另外两国各接收一组。三方的同意已经取得。H 按两组真正交到人各半，C 需要两份有效交接记录同时返回。两组在各自水域遇险，接应钟相隔 8 分钟，中间没有短休。受评牧师持有能当面交给船队的救援印，普通牧师与城市领域在任一交接点只要及时亲至，都能让已就位的船员完成接应。未能亲至的交接点由当地留守人组织到船，项目 DC 17，混合队 +6，诗人队 +11，通过率分别为 50% 与 75%。两地值守分别掷骰。","",
        "第一段起点至国内接收站超过一英里，6 轮内普通步行来不及。G 的私人码头没有合格的公共交通站对，A 的都市港有同城公共站对。城市领域只在第一段使用极速运输，只运持印人自己。第二段须到另一国，设有避难所的两席均已预置回返真言，留有一个六环位，抵达后能在救援钟内赶到指定岗位。无避难所行则都用当地留守人。其余远行物资和高环位已在先前的跨境船队调遣中使用。若 G 的两座渡口本来就是合格的定班公共站，也应给 G 同一条极速运输路线，此例的环境增量随即归零。若一国未承诺接收，能暂时保住水面上的人，跨国交接 C 仍须等到有效回执。","",
        "## 三项可用于发现误判的对照","",
        f"- **城市中的一次谈判。** 3 级时魅力 +1、PB +2，DC 15。原本未受训的牧师为 {percent(city_plain)}，城市之心给本次熟练和优势后为 {percent(city_adv)}。本职已受训时为 {percent(city_trained)}，故子职增量分别为 {pp(city_adv-city_plain)} 和 {pp(city_adv-city_trained)} pp。只要两版都是合格城市，这一项的跨环境增量就是 0。在无人工建设的野外则关闭城市之心。这里是一名交涉者的独立检定。",
        "- **柳艺信物的有效投送。** 12 级、同位面、两人已各带一枚完好信物。在峡谷两侧互见、无遮挡，距离 90 尺且无法靠近，伤员活着，截止是本回合结束，卡上可用治疗为治疗伤势与治愈真言。柳艺德鲁伊能用接触治疗命中指定持有人，普通德鲁伊在该几何下两条路线均不够远。把两人放入同样布局的普通山谷，结论相同。若伤员是 *Wicker’s Vigil* 柳条人内部的祭品，施法者在外，两人的外部法术均无交付。进入内部后按新位置重新检查。每次治疗照常付自己的动作和法术位。",
        "- **奖励供给。** 若四名人物从 22 张不同大阿卡纳中均匀不放回地各抽一张，队中有人抽到 Judgement 的机会为 4/22（18.18%）。还有抵达指定墓室及取得物品两个条件。若 GM 直接指定抽牌，按该桌的已知牌记录。剧情奖励先归队伍，再测谁能把它用得更好。","",
        "## 把场合占比代回这个例子","",
        f"M2-C 无预存而固定本人守总台时，两队平均增量在 G 为 {pp(g)} pp，A 为 +{float(a*100):.3f} pp。允许事先把本人派到第一站后，跨环境增量只余 +{float(open_gain*100):.3f} pp。若只改当天，其在五日等权且占全评 50% 时贡献 0.5 × 1/5 × p × 这笔跨环境增量。按这个 10 级角色自己的 p = {percent(use)}，固定分工与开放分工对全评分别增加 {float(a*use*10):.3f} 与 {float(open_gain*use*10):.3f} pp。这个对照还可以按任意目标战役比例重算，其余岗位则须各自核算。","",
        "[设计和权重](index.md) · [可复算程序](pilot.py)"]
    return "\n".join(lines)+"\n"

def validate_decks():
    public = json.loads((HERE.parent/"tier-adventure-days/cards.json").read_text("utf-8"))
    existing = {(int(d["tier"]), d["id"]):d["combat_points"] for d in public["cards"]}
    for filename, prefix in (("modern.md","M"), ("wickermoor.md","C")):
        pattern = rf"^\| {prefix}([1-4])-([A-E])　[^|]+? · (\d+)% \|"
        rows = re.findall(pattern, (HERE/filename).read_text("utf-8"), re.M)
        assert len(rows)==20 and {(int(t),s):int(w) for t,s,w in rows}==existing, filename
    moon = json.loads((ROOT/"5etools-homebrew/collection/Avantris; Crooked Moon.json").read_text("utf-8"))
    assert len([s for s in moon["subclass"] if s["source"]=="CrookedMoon24"])==15
    ad=moon["adventureData"][0]["data"]
    assert ad[3]["name"]=="The Ghostlight Express" and ad[12]["name"]=="Maidenmist Cemetery" and ad[19]["name"]=="Moonfall"
    def objects(tree):
        if isinstance(tree,dict):
            yield tree
            for child in tree.values():yield from objects(child)
        elif isinstance(tree,list):
            for child in tree:yield from objects(child)
    overview=next(o for o in objects(ad[2]) if o.get("caption")=="Campaign Overview")
    chapters={r[1]:int(r[0]) for r in overview["rows"]}
    assert chapters["The Crooked Tree"]==13 and chapters["Maidenmist Cemetery"]==9
    final=next(o for o in objects(ad[17]) if o.get("name")=="Level Up")
    assert "remain at level 13" in " ".join(final["entries"])
    goals={o.get("name"):o for o in objects(ad[19]) if o.get("name") in ("Countdown to Extinction","Achieving Victory","Delaying the Inevitable")}
    for key,marker in (("Countdown to Extinction","thirteen nights"),("Achieving Victory","eight"),("Delaying the Inevitable","24 hours")):
        assert marker in str(goals[key]["entries"])
    ua=json.loads((ROOT/"5etools-unearthed-arcana/collection/Unearthed Arcana - Modern Magic.json").read_text("utf-8"))
    ua_features={o["name"]:o for o in ua["subclassFeature"]}
    assert ua_features["Express Transit"]["level"]==17 and "within the city" in str(ua_features["Express Transit"]["entries"])
    assert ua_features["Online Casting"]["level"]==10 and "specific creatures" in str(ua_features["Online Casting"]["entries"])
    for name,features in FAMILIES.items():
        assert all(level>=3 and 0<=d<=3 for level,d,_ in features)
        assert all(0<=v<=F(3,4) for v in tier_shares(features))
    assert share_at([(3,3,"site")],9)==F(3,4)
    assert share_at([(3,2,"city")],9)>share_at([(3,1,"kit")],9)>share_at([(3,0,"own")],9)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--check",action="store_true")
    args=parser.parse_args()
    validate_decks()
    doc=render()
    file=HERE/"results.md"
    if args.check:
        assert file.read_text("utf-8")==doc
    else:
        file.write_text(doc,encoding="utf-8")
    for name,features in FAMILIES.items():
        print(name,*(percent(s) for s in tier_shares(features)))

if __name__=="__main__":
    main()
