"""核对二十张题卡、出版场景和旧三日的选题效应，生成可读的题库与对照。"""
import argparse
import csv
import io
import json
import math
import sys
from collections import defaultdict
from fractions import Fraction
from functools import cache
from itertools import product
from pathlib import Path
from statistics import mean, median

from before_the_storm import day_share

HERE = Path(__file__).resolve().parent
NOTES = HERE.parent
ROOT = NOTES.parents[1]
DATA = ROOT / "5etools-src/data"
TRIAL = NOTES / "overall-score-trial"
sys.path.insert(0, str(TRIAL))
from calibrate import project
from shared import BASE, SHELLS, SUB, rows

OLD = ("驿站追缴", "证人护送", "封路撤回")


@cache
def load_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def objects(tree):
    if isinstance(tree, dict):
        yield tree
        for value in tree.values():
            yield from objects(value)
    elif isinstance(tree, list):
        for value in tree:
            yield from objects(value)


@cache
def chapter(book, number):
    path = DATA / f"adventure/adventure-{book}.json"
    return load_json(path)["adventureData"][0]["data"][number]


def section(book, number, name):
    return next(obj for obj in objects(chapter(book, number)) if obj.get("name") == name)


def evidence(book, number, name, *words):
    text = json.dumps(section(book, number, name), ensure_ascii=False)
    for word in words:
        if word not in text:
            raise ValueError(f"{book}/{number}/{name} 需要复核 {word}")


def render_cards():
    design = load_json(HERE / "cards.json")
    cards = design["cards"]
    titles = {x["id"].lower(): x["name"] for x in load_json(DATA / "adventures.json")["adventure"]}
    text = ["# 分阶段冒险日题卡", "",
            "这是项目设计的二十种冒险日。每张卡标出借鉴的实际房间或章节。时钟、人员、分段计分、休息代价属于项目改编。数字分配给任务结果，采用谈判、武力或法术都能取得相同的成果分。[总方案与证据](../2026-11-30-tier-adventure-days.md) · [数值对照](checks.md)", ""]
    for tier in range(1, 5):
        group = [c for c in cards if c["tier"] == tier]
        assert [c["id"] for c in group] == list("ABCDE")
        assert len({c["book"] for c in group}) == 5
        assert sum(c["combat_points"] for c in group) == 300
        for tag, wanted in [("双岗", 3), ("控反", 2)]:
            assert sum(tag in c["tags"] for c in group) == wanted
        text.extend([f"## T{tier}", ""])
        for c in group:
            book, number, loc = c["book"], c["chapter"], c["section"]
            section(book, number, loc)
            title = titles[book]
            url = "https://www.dndbeyond.com/sources/dnd/" + design["dndbeyond"][book]
            if "levels" in c:
                text += ['<a id="multiverse"></a>', ""]
            text.extend([f"### {tier}{c['id']}　{c['name']}", "",
                         f"{c['source_levels']}。原文定位为 {loc}。[{title}]({url}) · [章节数据](../../../5etools-src/data/adventure/adventure-{book}.json)", "",
                         f"- **日程**　{c['sequence']}",
                         f"- **{c['briefing']}**　{c['clock']}",
                         f"- **失手之后**　{c['setback']}",
                         f"- **交锋与休息**　{c['rest']}"])
            combat = c["combat_points"]
            if "levels" in c:
                text.append(f"- **20 级终局**　{c['combat_delivery']}")
            else:
                if combat:
                    text.append(f"- **遭遇目标 {combat}%**　{c['combat_delivery']}")
                if combat < 100:
                    text.append(f"- **战斗外成果 {100-combat}%**　{c['civil_delivery']}")
            if c["tags"]:
                text.append("- **另核高档资格**　" + "、".join(c["tags"]) + "。")
            text.append("")
            if (tier, c["id"]) == (4, "B"):
                text += ["《死亡陷阱》里异见法师愿意传送队伍，却可能坚持等要塞安全才亲身赴援。若法师没帮忙，原作仍留有使用其仪式的方法。项目再加入利益不同的第二方，检验双方能否履约。这一点参考了社区模组 The Sea Beneath the Trees 中海洋与森林两位神祇的争议。[Uncaged 项目](https://www.uncagedanthology.com/) · [篇目与内容](https://adventurelookup.com/adventures/the-sea-beneath-the-trees)", ""]
            if "levels" in c:
                assert [v["level"] for v in c["levels"]] == [17, 18, 19, 20]
                assert [v["level"] for v in c["levels"] if v.get("joint")] == [20]
                text += ["上述半位面与决战细节用于 20 级。每个等级读取下面对应的一行，仍只占本级冒险日的五分之一。17 级样本包含运送独角兽的支线。17–19 级依照 70%／30% 结算，20 级全额结算一次拯救多元宇宙的联合胜负。", "",
                         "| 等级／原章 | 敌对局势下的交付 | 战斗外成果或必要步骤 | 决策与休整时点 |", "|---|---|---|---|"]
                for v in c["levels"]:
                    section(book, v["chapter"], v["section"])
                    text.append(f"| {v['level']} 级／第 {v['chapter']} 章 | {v['hostile']} | {v['civil']} | {v['schedule']} |")
                text.append("")
    assert len(cards) == 20
    return "\n".join(text)


def leave_one_out():
    source = list(rows(TRIAL / "scores.csv"))
    lookup = {r["职业"]: r["身份"] for r in source if r["范围"] == "底盘"}
    day_scores = defaultdict(dict)

    def add(who, tier, day, shell, gain):
        assert day in OLD and shell in SHELLS
        group = day_scores[who, int(tier), day]
        assert shell not in group
        group[shell] = float(gain)

    for r in rows(BASE / "seat-days.csv"):
        if (r["战斗权重%"], r["起始剩余槽方案"], r["装备"]) == ("60", "1", "中心") and r["日程"] in OLD:
            add(lookup[r["职业"]], r["Tier"], r["日程"], r["队伍"], r["席位净增pp"])
    for r in rows(SUB / "seat-scenarios.csv.gz"):
        if (r["战斗%"], r["余位"]) == ("60", "1"):
            add(r["身份"], r["Tier"], r["日程"], r["队伍"], r["相对替补pp"])
    params = {int(r["Tier"]): tuple(float(r[c]) for c in ("原始净增中心pp", "档序中心", "每pp档序斜率"))
              for r in rows(TRIAL / "conversion.csv")}
    assert len(source) == len({(r["身份"], r["Tier"]) for r in source}) == 608
    assert len(day_scores) == len(source) * 3 and all(len(v) == 2 for v in day_scores.values())
    receipt = io.StringIO(newline="")
    out = csv.writer(receipt, lineterminator="\n")
    out.writerow(["身份","范围","名称","Tier","留出的日程","该日两队净增pp","原三日净增pp","余两日净增pp",
                  "总评原始净增变化pp","原定档分","原档","同尺对照分","同尺对照档"])
    totals = defaultdict(list)
    samples = {}
    for r in source:
        who, tier = r["身份"], int(r["Tier"])
        by_day = {d: mean(day_scores[who, tier, d].values()) for d in OLD}
        center = mean(by_day.values())
        assert math.isclose(center, float(r["原三日净增pp"]), abs_tol=1e-8)
        previous = float(r["扩展净增pp"])
        ceiling = r["资格上限"]
        assert project(previous, params[tier], ceiling)[1:] == (float(r["综合定档分"]), r["新档"])
        trials = []
        for omitted in OLD:
            two = mean(by_day[d] for d in OLD if d != omitted)
            change = 0.5 * (two - center)
            _, score, letter = project(previous + change, params[tier], ceiling)
            out.writerow([who,r["范围"],r["名称"],tier,omitted,f"{by_day[omitted]:.9f}",f"{center:.9f}",
                          f"{two:.9f}",f"{change:.9f}",r["综合定档分"],r["新档"],f"{score:.3f}",letter])
            trials.append((change, letter != r["新档"]))
        if r["范围"] == "官方子职":
            totals[tier].append((max(abs(x[0]) for x in trials), tuple(x[1] for x in trials)))
        if r["范围"] == "底盘" and who in ("Fighter", "Cleric", "Rogue", "Wizard") and tier == 4:
            samples[r["名称"]] = by_day
    return totals, samples, receipt.getvalue()


def roll(dc, bonus):
    return Fraction(sum(die + bonus >= dc for die in range(1, 21)), 20)


def exposure():
    levels = (range(1, 5), range(5, 11), range(11, 17), range(17, 21))
    cards = load_json(HERE / "cards.json")["cards"]
    shares = []
    for tier, span in enumerate(levels, start=1):
        group = [c for c in cards if c["tier"] == tier]
        unit = Fraction(1, len(span) * len(group))
        hostile = civil = joint = Fraction(0)
        for lv, c in product(span, group):
            if any(v["level"] == lv and v.get("joint") for v in c.get("levels", ())):
                joint += unit
            else:
                hostile += unit * Fraction(c["combat_points"], 100)
                civil += unit * Fraction(100-c["combat_points"], 100)
        assert hostile + civil + joint == 1
        shares.append((hostile, civil, joint))
    return shares


def rewrite_averted(touched, available_charges, payable_slots, hp, sight, chime_available, action):
    opened = min(touched, available_charges + payable_slots) == 3
    return opened and hp <= 50 and sight and chime_available and action


@cache
def fire_rescue(check_bonus, actions, remaining=(0, 12, 15)):
    """单席在三个同地目标间选择。0 表示无需掷骰的协助动作。"""
    if not actions or not remaining:
        return Fraction(0)
    best = Fraction(0)
    for task in remaining:
        p = roll(task, check_bonus) if task else Fraction(1)
        pending = tuple(t for t in remaining if t != task)
        on_success = 1 + fire_rescue(check_bonus, actions - 1, pending)
        on_failure = fire_rescue(check_bonus, actions - 1, remaining)
        best = max(best, p * on_success + (1 - p) * on_failure)
    return best


def xp_table(book, caption):
    tree = load_json(DATA / f"book/book-{book}.json")
    return dict((r[0], r[1:]) for r in next(o["rows"] for o in objects(tree) if o.get("caption") == caption))


def pressure():
    monsters = {m["name"]: m for m in load_json(DATA / "bestiary/bestiary-xmm.json")["monster"]}
    xp = xp_table("xmm", "Experience Points by Challenge Rating")
    budgets = xp_table("xdmg", "XP Budget per Character")

    def monster_xp(name, lair=False):
        cr = monsters[name]["cr"]
        if isinstance(cr, dict):
            if lair and "xpLair" in cr:
                return cr["xpLair"]
            cr = cr["cr"]
        return int(xp[cr][0].replace(",", ""))

    evidence("drde-tfv", 1, "G14: Garden of the Dragon", "Young Red Dragon|XMM")
    evidence("drde-bts", 1, "B13: Captain Sablewing's Lair", "Adult Black Dragon|XMM", "Three {@creature Darkmantle")
    evidence("icc", 4, "F2: Frostwing Hall", "Two {@creature Lich|XMM", "if she escaped here", "222 HP", "111 Hit Points")
    cases = [
        ("禁忌谷 G14，仅青年红龙", 9, monster_xp("Young Red Dragon", True)),
        ("风暴将临 B13，黑龙巢穴值加三只暗幕魔兽", 10, monster_xp("Adult Black Dragon", True) + 3 * monster_xp("Darkmantle")),
        ("冰冠 F2，两名巫妖，上一室敌人未逃入，场地为囚室", 19, 2 * monster_xp("Lich")),
    ]
    output = []
    for name, level, cost in cases:
        for size in (4, 5):
            limits = [size * int(s.replace(",", "")) for s in budgets[str(level)]]
            output.append(f"| {name} | {level} | {size} | {cost:,} | " +
                          "／".join(f"{n:,}" for n in limits) + f" | {cost / limits[2]:.1%} |")
    return output


def render_checks(totals, samples):
    text = ["# 冒险日的选题与规则验算", "",
            "## 旧三日的影响", "",
            "保留每阶的换算尺、高档资格和另一半日程。依次去掉一种旧冒险日，把其份额平分给另外两日，分别在同一混合队和诗人队比替补，再按两队等权合并。每格取三次改动中最大的绝对变化。下列 136 个第一方子职共用各自底盘，人数是覆盖统计。[全部逐格对照](old-day-leaveout.csv)", "",
            "| 阶段 | 撤追缴时跨档 | 撤护送时跨档 | 撤撤回时跨档 | 至少一次跨档 | 最大绝对变化的中位数 | 样本中最大的绝对变化 |",
            "|---|---:|---:|---:|---:|---:|---:|"]
    for t, values in sorted(totals.items()):
        assert len(values) == 136
        sizes = [x for x, _ in values]
        counts = [sum(flags[i] for _, flags in values) for i in range(3)]
        text.append(f"| T{t} | {counts[0]} | {counts[1]} | {counts[2]} | {sum(any(flags) for _, flags in values)} / 136 | {median(sizes):.2f} pp | {max(sizes):.2f} pp |")
    text += ["", "T4 无子职职业放在原有三日，各自相对同队替补的完成份额净增如下。每列先平均两种队伍。这是给旧题投满一次的收益，进入总评时每列原占六分之一。", "",
             "| 底盘 | 驿站追缴 | 证人护送 | 封路撤回 |", "|---|---:|---:|---:|"]
    for name, values in samples.items():
        text.append(f"| {name} | " + " | ".join(f"{values[d]:.2f} pp" for d in OLD) + " |")
    text += ["", "## 出版遭遇的敌方 XP", "",
             "用 2024 DMG 的同级每人低／中／高预算乘以人数。怪物取相应 2025 MM 数据，采用原文列明的参战者和适用巢穴值。XP 衡量战斗投入，命中率、地形、行动次数、准备情况和任务完成率均须另算。冰冠原书按五人设计，四人一行专供项目队伍对照。", "",
             "| 现场 | 等级 | 人数 | 敌方 XP | 低／中／高预算 | 相当于高难预算 |", "|---|---:|---:|---:|---:|---:|",
             *pressure(), "", "## 四阶的任务机制", ""]
    evidence("pabtso", 1, "H5: Overpass", "{@dc 12}", "no characters are using light sources", "flood")
    evidence("drde-bts", 1, "Trapped under the Beam", "{@dc 12}")
    evidence("drde-bts", 1, "Stuck in the Kitchen", "{@dc 15}")
    evidence("drde-bts", 1, "Unconscious on the Bar", "uninjured", "Help")
    evidence("drde-bts", 1, "B6: Loot Vault", "1 action to pick", "{@dc 20}", "Elemental Gem")
    evidence("drde-bts", 1, "Conclusion", "both", "before nightfall", "Broken Weather Vane")
    fighter = load_json(DATA / "class/class-fighter.json")
    features = {r["name"]: str(r["entries"]) for r in fighter["classFeature"]
                if r["source"] == "XPHB" and r["level"] in (1, 2)}
    assert "except" in features["Action Surge"] and "1d10" in features["Tactical Mind"]
    assert "isn't expended" in features["Tactical Mind"] and "one expended use" in features["Second Wind"]
    fighter_table = next(g for c in fighter["class"] if c["source"] == "XPHB"
                         for g in c["classTableGroups"] if "Second Wind" in g["colLabels"])
    assert fighter_table["rows"][9][fighter_table["colLabels"].index("Second Wind")] == "4"
    evidence("rot", 8, "Performing the Ritual", "10 rounds", "at least five", "2 rounds in succession", "need not even be alive")
    evidence("tofw", 3, "Portal to Xaos", "half", "quarter", "{@dc 20}")
    evidence("veor", 11, "Dismantling an Unreality", "Expend 1 charge", "7th level or higher")
    evidence("veor", 10, "Sealing Miska Away", "{@dc 25}", "reduced to 10")
    evidence("veor", 11, "Confronting Vecna", "50 hit points or fewer", "clear line of sight")
    items = {x["name"]: x for x in load_json(DATA / "items.json")["item"] if x["source"] == "VEoR"}
    rod = items["Rod of Seven Parts"]
    assert rod["charges"] == 7 and rod["recharge"] == "dawn"
    chime = str(items["Chime of Exile"]["entries"])
    assert "automatically fails" in chime and "next dawn" in chime
    text += [f"**T1 岗哨。** 破碎方尖碑 H5 要求无光才可用 DC 12 隐匿悄然通过。指定一名斥候，+2 与 +5 的成功率分别为 {float(roll(12, 2)):.0%}、{float(roll(12, 5)):.0%}。失败会让守卫发出放水信号，随后还有高路与救人的选择。这两个概率只管这一步。", "",
             "**T2 同一组三名村民。** 烧着的酒馆里，搬梁是 DC 12 运动，撞开厨房门是 DC 15 运动。酒保没有受伤，可背出或用协助动作叫醒。在这个受控对照中其余三人忙于外场，一个执行人已在三者旁边，每次主动作可尝试其中一件，失败可重试。目标是限时内救出尽可能多的人。逐次按成功、失败和剩余动作重新决定下一步，枚举所有合法顺序。", "",
             "| 可用主动作 | 运动 +2 期望救出人数 | 运动 +8 期望救出人数 | 归一到三人的差距 |",
             "|---:|---:|---:|---:|"]
    for actions in (2, 3, 4):
        a, b = [fire_rescue(bonus, actions) for bonus in (2, 8)]
        text.append(f"| {actions} | {float(a):.3f} | {float(b):.3f} | {100 * float(b-a)/3:.2f} pp |")
    text += ["", "项目中心的三轮压力和上表的单人动作数是两项条件。多人同场、摧毁门板、水桶队、角色的额外动作与法术要按真实动作和位置另跑。原作还允许当事人提供下一段调查的线索。", "",
             "**T3 仪式时钟。** 提亚马特终章要累计十个有效轮。假定已经累计九个有效轮，现场还剩六个能执仪的施法者。阻止其中一人行动仍留下五人，敌方可在本轮完成。阻止两人行动只留下四人，本轮没有进度。连续两轮把人数维持在四人或以下才清零。打倒戴面具的领袖、让尸体仍戴面具留在圣所，并不解除仪式。控场、伤害和移动敌人按同一目标兑现。", "",
             "**T4 通路要看人数和公共资源。** 《命运之轮的轮转》的 Xaos 出口要求留下半数魔冢。交涉 DC 20 成功，损失降到四分之一。仅考察接受交易且一次掷骰的路线，+4 与 +11 的交涉加值让期望通过比例从 " +
             f"{float((2+roll(20,4))/4):.2%} 到 {float((2+roll(20,11))/4):.2%}。另有慢速窄门、换取更低代价的筹码和其他路线，实际队伍要任选其一。", "",
             "同一条多元宇宙危机里，19 级要决定是否先摧毁飓风塔。对运动 +11 的角色，拔出七碎片之杖原为 DC 25，成功率 " +
             f"{float(roll(25,11)):.0%}。塔砸中堡垒后变成 DC 10，成功率 {float(roll(10,11)):.0%}。声势更大也会惊动卡斯，可能挤掉短休。", "",
             "20 级已摸到三个具现秘密且途中无黎明时，共用神器若有三充，三个半位面对无七环位的队伍也能全部拆除。若只剩两充且其他席位没有合资格余位，则最多拆除三分之二。用本席的一枚七环以上位补足即可开放终局，还需应对维克那。神器总共七充，额外消耗须追溯此前的实际行动。最终把维克那压到 50 HP 或以下，持钟者须有清楚视线、一个动作和可用的放逐钟琴。钟琴此时使目标自动豁免失败，用过后到下一次黎明才恢复。三个全拆但未能放逐时，多元宇宙依然失守，整道题为零。", "",
             "## 跨场实算 · 同一名战士先救人再取宝", "",
             "2D 中只有两枚宝石在入夜前一起回到风向标，聚落才得到保护。在这个对照中，其他三人能带回 B13 的宝石。受评席在火场有三个主动作，随后到 B6 打开另一枚宝石所在的锁室。锁室按原文一次动作进行 DC 20 的开锁检定。项目对照只给锁前一轮，成功后取物返程的时间充足。火场占 65%，聚落过夜安全占 35%。", "",
             "取 10 级战士，运动 +8、具备盗贼工具熟练的开锁检定 +7。本人可在检定失败后用战术思维加 d10，挽回仍失败就保留这次回气。中心对照有四次回气，途中完成一小时短休可恢复一次回气与一次动作如潮。两侧用同一张卡，分别允许和移除动作如潮。角色看得到失败的骰值和本题公开的 DC，可在看见下一骰前决定使用回气、保留如潮去开锁或现在多救一人。按当前库存逐个比较合法方案。窗口内额外动作均用于协助或操作物件。[战士原文](../../../5etools-src/data/class/class-fighter.json) · [两段行动递推](before_the_storm.py)", "",
             "| 出发时回气 | 火场后休整 | 移除动作如潮时的整日交付 | 有动作如潮 | 可归因差值 |",
             "|---:|---|---:|---:|---:|"]
    for winds in (4, 1):
        for rest in (False, True):
            a, b = (day_share(enabled, rest, winds) for enabled in (False, True))
            assert 0 <= a <= b <= 1
            text.append(f"| {winds} | {'完成短休' if rest else '无法短休'} | {float(a):.2%} | {float(b):.2%} | {100*float(b-a):.2f} pp |")
    text += ["", "一份回气的行是进场前已用三次的压力对照。整张题卡还允许钥匙、队友换岗、潜入或强攻等路线。只在上面固定的分工和物品状态下，表中差值可归因给动作如潮。通关率和职业最终总分仍要用完整队伍测量。", "",
             "## 整日部分的实际分配", "",
             "| 阶段 | 遭遇交付 | 战斗外独立成果 | 必须联合完成的终局 |", "|---|---:|---:|---:|"]
    for tier, masses in enumerate(exposure(), start=1):
        text.append(f"| T{tier} | " + " | ".join(f"{float(m):.1%}" for m in masses) + " |")
    yes = (True, True, True)
    assert rewrite_averted(3, 3, 0, 50, *yes) and rewrite_averted(3, 2, 1, 50, *yes)
    assert not rewrite_averted(3, 2, 0, 50, *yes) and not rewrite_averted(2, 3, 0, 50, *yes)
    for hp, sight, chime, action in product((50, 51), (True, False), (True, False), (True, False)):
        assert rewrite_averted(3, 3, 0, hp, sight, chime, action) == (hp == 50 and sight and chime and action)
    text += ["", "20 级的 4E 只占 T4 整日部分的 5%，即综合评价的 2.5%。固定其他条件且按出版路线时，三次触及、三份付款、50 HP 门槛、清楚视线、可用的钟琴及持有者的动作都要满足才算成功。程序检验了只缺其中一项和由法术位替代一充的边界。", "",
             "[题卡与出版物定位](cards.md) · [模型说明](../2026-11-30-tier-adventure-days.md) · [复算程序](check_design.py)", ""]
    return "\n".join(text)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="核对已生成文件，无写入")
    args = parser.parse_args()
    totals, samples, receipt = leave_one_out()
    outputs = {"cards.md": render_cards(), "checks.md": render_checks(totals, samples),
               "old-day-leaveout.csv": receipt}
    for name, body in outputs.items():
        path = HERE / name
        expected = body.encode("utf-8-sig" if name.endswith(".csv") else "utf-8")
        if args.check:
            if path.read_bytes() != expected:
                raise ValueError(f"需重新生成 {path}")
        else:
            path.write_bytes(expected)
    print("20 张题卡，4 组任务校验，608 个既有阶段评分，1,824 次留一日对照。")


if __name__ == "__main__":
    main()
