"""复算十一项非 DPR 固定路线测量。使用 --check 核对随文 CSV。"""

import argparse
import csv
import io
import json
from fractions import Fraction as F
from pathlib import Path


HERE = Path(__file__).resolve().parent
DATA = HERE.parents[2] / "5etools-src" / "data"
WEIGHTS = (40, 25, 20, 15)
ALTERNATIVES = ((50, 20, 15, 15), (30, 25, 30, 15))
BANDS = (
    ("S+", 90), ("S", 80), ("S-", 70), ("A+", 60), ("A", 50), ("A-", 42),
    ("B+", 34), ("B", 27), ("B-", 21), ("C+", 15), ("C", 10), ("C-", 6),
    ("D", 3), ("E", 1),
)


def band(value):
    if value < 0:
        return "净拖累"
    for label, lower in BANDS:
        if value >= lower:
            return label
    return "E-" if value > 0 else "F"


def score(base, result, weights=WEIGHTS):
    if len(base) != 4 or len(result) != 4 or len(weights) != 4:
        raise ValueError("需要四个任务")
    if any(not 0 <= x <= 1 for x in (*base, *result)):
        raise ValueError("完成程度须在 0 至 1 之间")
    if sum(weights) != 100 or min(weights) < 0:
        raise ValueError("任务权重须非负且合计一百")
    remaining = sum(w * (1 - p) for w, p in zip(weights, base))
    if remaining == 0:
        raise ValueError("对照已完成所有任务，应另测成本或改题")
    gain = sum(w * (q - p) for w, p, q in zip(weights, base, result))
    return F(100) * gain / remaining


def check(dc, modifier, floor=1):
    return F(sum(max(roll, floor) + modifier >= dc for roll in range(1, 21)), 20)


def saving_throw(dc, modifier):
    # 一般豁免直接比较总值。只有明确适用的特性可以取代结果。
    return check(dc, modifier)


def attack_chance(ac, modifier):
    # 普通武器和法术攻击都按脸值判天然 1／20，独立于 AC 及额外加骰。
    hits = sum(roll == 20 or (roll != 1 and roll + modifier >= ac) for roll in range(1, 21))
    return F(hits, 20)


def with_die(chance, target, modifier, size):
    return sum(chance(target, modifier + roll) for roll in range(1, size + 1)) / size


def death_result(face, modifier=0):
    if face == 1:
        return "两次失败"
    if face == 20:
        return "恢复1 HP"
    return "一次成功" if face + modifier >= 10 else "一次失败"


def group(leader, other, required):
    probabilities = [F(1)]
    for p in (leader, other, other, other):
        previous = probabilities
        probabilities = [F(0)] * (len(previous) + 1)
        for successes, chance in enumerate(previous):
            probabilities[successes] += chance * (1 - p)
            probabilities[successes + 1] += chance * p
    return sum(probabilities[required:])


def available(on, off, count, opportunities):
    share = F(min(count, opportunities), opportunities)
    return share * on + (1 - share) * off


def slot_count(class_name, level, minimum):
    book = json.loads((DATA / "class" / f"class-{class_name}.json").read_text(encoding="utf-8-sig"))
    chassis = next(row for row in book["class"] if row["source"] == "XPHB")
    slots = next(table["rowsSpellProgression"] for table in chassis["classTableGroups"]
                 if "rowsSpellProgression" in table)
    return sum(slots[level - 1][minimum - 1:])


def measurements():
    rows = []

    def panel(aspect, level, base, routes):
        for label, result in routes:
            rows.append((aspect, level, label, tuple(map(F, base)), tuple(map(F, result))))

    miss = 1 - attack_chance(15, 7)
    mental = saving_throw(19, 2)
    concentration = saving_throw(10, 2)
    survival = (0, miss, mental, concentration)
    for level in (13, 17, 18, 19, 20):
        native = slot_count("paladin", level, 4)
        candidates = [("圣武士原生圣盾术", (1, 1, mental, available(1, concentration, native, 9)))]
        if level >= 19:
            full = slot_count("wizard", level, 4)
            for name, uses in (("全施法者招牌圣盾术", full + 1),
                               ("招牌圣盾术，保留全部六至九环位", 7),
                               ("圣武士原生兼取同一恩惠", native + 1)):
                candidates.append((name, (1, 1, mental, available(1, concentration, uses, 9))))
        if level == 19:
            candidates.extend([
                ("护盾术，一环余三枚", (0, 1 - attack_chance(20, 7), mental, concentration)),
                ("预置防死结界", (1, 1, mental, concentration)),
                ("体质豁免熟练，同体质", (0, miss, mental, saving_throw(10, 8))),
                ("招牌圣盾术兼有感知豁免熟练", (1, 1, saving_throw(19, 8), 1)),
            ])
        panel("自身生存与持续行动", level, survival, candidates)

    panel("队友防护、救援与恢复", 3, (0, 0, 0, 0), [
        ("暮光圣域，三级", (0, F(2, 6), 1, 0)),
        ("治愈真言，一环余三枚，感知+3", (1, 0, 0, F(24, 210))),
    ])
    panel("队友防护、救援与恢复", 7, (0, 0, 0, 0), [
        ("暮光圣域", (0, 1, 1, 0)),
        ("治愈真言，一环余三枚", (1, 0, 0, F(27, 210))),
        ("疗伤术，一环余三枚", (0, 0, 0, F(39, 210))),
    ])
    panel("队友防护、救援与恢复", 19, (0, 0, 0, 0), [
        ("强记疗伤术", (0, 0, 0, 1)),
    ])

    hit = attack_chance(15, 7)
    hold = 1 - saving_throw(16, 2)
    slow = 1 - (1 - hit)**2
    panel("控场与战场分隔", 9, (0, 0, 0, 0), [
        ("长弓缓速，两击", (slow, 2 * hit / 3, 0, slow)),
        ("定身类人，二环", (hold, hold / 3, 0, hold)),
        ("力场墙，五环余一枚", (1, 1, 0, F(1, 3))),
    ])

    arrow = attack_chance(16, 7) * (1 - saving_throw(10, 2))
    counter = 1 - saving_throw(15, 2)
    dispel = check(15, 4)
    repeat = available(1, arrow, 2, 3)
    panel("魔法反制与解除", 7, (0, 0, 0, arrow), [
        ("已知施法来源的侦测魔法，单测终止效果", (0, 0, 0, arrow)),
        ("箭术战斗风格压专注", (0, 0, 0, attack_chance(16, 9) * (1 - saving_throw(10, 2)))),
        ("只备法术反制", (counter, 0, 0, arrow)),
        ("只备解除魔法，三环", (0, 1, dispel, repeat)),
        ("反制与解除均已备妥", (counter, 1, dispel, repeat)),
    ])

    p = check(15, 4)
    checks = (attack_chance, saving_throw, check, check)
    support = tuple(fn(15, 4) for fn in checks)
    advantages = tuple(1 - (1 - original)**2 for original in support)

    def inspiration(size):
        return (with_die(attack_chance, 15, 4, size), with_die(saving_throw, 15, 4, size),
                p, with_die(check, 15, 4, size))

    panel("团队增益与行动支援", 3, support, [
        ("诗人激励 d6", inspiration(6)),
    ])
    panel("团队增益与行动支援", 7, support, [
        ("祝福术", (with_die(attack_chance, 15, 4, 4), with_die(saving_throw, 15, 4, 4), p, p)),
        ("诗人激励 d8", inspiration(8)),
        ("守望之誓哨卫灵光", (support[0], support[1], check(15, 7), p)),
        ("预言专家，余一次先见干预", (advantages[0], advantages[1], available(advantages[2], p, 1, 3),
                                 available(advantages[3], p, 1, 3))),
    ])

    panel("战术机动与投送", 13, (0, 0, 0, 0), [
        ("游荡者灵巧动作", (1, 0, 0, 1)),
        ("迷踪步，只余两次", (1, 0, 0, F(2, 3))),
        ("任意门", (0, 1, 0, 0)),
        ("WoW Rescue，只余两次", (1, 1, 1, F(2, 3))),
    ])

    notice = check(15, 2)
    research = check(20, 2)
    intel = (notice, 0, 0, research)
    panel("侦察与情报", 7, intel, [
        ("察觉和调查均熟练，各+6", (check(15, 6), 0, 0, check(20, 6))),
        ("双专精与可靠才能，各+9", (check(15, 9, 10), 0, 0, check(20, 9, 10))),
        ("鹰眼术", (notice, 1, 0, research)),
    ])
    panel("侦察与情报", 19, intel, [
        ("回望术，已知时地", (notice, 0, 1, research)),
        ("鹰眼术与回望术均已备", (notice, 1, 1, research)),
    ])

    talk = check(15, 2)
    talk_hard = check(20, 2)
    social = (talk, talk**2, 0, talk_hard)
    early = check(15, 5)
    early_hard = check(20, 5)
    panel("社交与交涉", 3, social, [
        ("游说普通熟练，总加值+5", (early, early**2, 0, early_hard)),
        ("雄辩学院巧舌如簧，同为+5", (1, 1, 0, early_hard)),
    ])
    trained, hard = check(15, 7), check(20, 7)
    suggestion = 1 - saving_throw(15, 2)
    cast_through = saving_throw(15, 2)
    # 两名守卫分别谈判。若只有一人拒绝，唯一一次暗示可用于那一人。
    one_guard = trained + (1 - trained) * suggestion
    both_guards = trained**2 + 2 * trained * (1 - trained) * suggestion
    panel("社交与交涉", 7, social, [
        ("游说普通熟练，总加值+7", (trained, trained**2, 0, hard)),
        ("雄辩学院巧舌如簧，同为+7", (1, 1, 0, hard)),
        ("普通熟练加暗示术", (one_guard, both_guards, cast_through * suggestion, hard)),
        ("同配置加惑控专家", (one_guard, both_guards, suggestion, hard)),
    ])

    follower = check(15, 0)

    def woods(stealth, others, lock, trail):
        return group(stealth, others, 2), group(stealth, others, 4), lock, trail

    lock, trail = check(15, 5), check(15, 2)
    env = woods(check(15, 2), follower, lock, trail)
    panel("环境探索与操作", 7, env, [
        ("领队隐匿普通熟练+7", woods(trained, follower, lock, trail)),
        ("领队隐匿专精+10", woods(check(15, 10), follower, lock, trail)),
        ("普通熟练领队加行动无踪", woods(check(15, 17), check(15, 10), lock, trail)),
        ("敲击术，只开锁", woods(check(15, 2), follower, 1, trail)),
        ("求生专精+10", woods(check(15, 2), follower, lock, check(15, 10))),
    ])

    ration = (F(1, 4), 0, 0, F(1, 12))
    panel("制造、补给与长期准备", 7, ration, [
        ("一环神莓术，只余一枚", (1, 0, 0, F(11, 12))),
        ("一环造水术", (ration[0], F(10, 12), 0, ration[3])),
        ("造粮术", (1, 1, 0, 1)),
        ("鬼斧神工", (ration[0], 0, 1, ration[3])),
    ])
    campaign = (0, 0, 0, F(1, 2))
    panel("战役级解题", 13, campaign, [
        ("传送法阵，已知印记", (1, 0, 0, 1)),
        ("死者复活", (0, 1, 0, F(1, 2))),
        ("位面转移，匹配音叉和异界印记", (0, 0, 1, F(1, 2))),
        ("牧师已备死者复活与位面转移", (0, 1, 1, F(1, 2))),
        ("诗人三项均合法选入并备妥", (1, 1, 1, 1)),
    ])
    return rows


def csv_text(header, rows):
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(header)
    writer.writerows(rows)
    return output.getvalue()


def resource_trials():
    rows = []
    for level in (13, 17, 18, 19, 20):
        native = slot_count("paladin", level, 4)
        grants = [("圣武士原生", native), ("法师只由恩惠取得", 0)]
        if level >= 19:
            full = slot_count("wizard", level, 4)
            grants[1] = ("法师只由恩惠取得", 1 + full)
            grants.extend([("法师保留六至九环位", 7), ("圣武士亦选恩惠", native + 1)])
        for name, uses in grants:
            rows.append(("圣盾术", level, name, uses, 9, str(F(min(9, uses), 9)),
                         "九个不同反应窗口中可防护的份额"))
    ordinary = F(3, 5)
    for name, forced, roll in (("普通", 0, ordinary), ("十二次均有优势", 0, 1 - (1 - ordinary)**2),
                               ("一具拟像，本体保留零力竭", 5, ordinary),
                               ("本体与拟像均承受五级", 10, ordinary),
                               ("本体五次并允许拟像第六次牺牲，按该次先结算", 11, ordinary),
                               ("钢铁之躯保护本体", 12, ordinary),
                               ("持有已生效的免疫神器", 12, ordinary)):
        rows.append(("收束未来", 15, name, forced, 12, str(roll**(12 - forced)),
                     "十二个关键结果全部成功的联合概率"))
    return csv_text(["任务", "等级", "条件", "可施次数或已决定次数", "窗口数", "结果_精确", "结果含义"], rows)


def tier_trials():
    rows = []
    for i, level in enumerate((3, 7, 13, 19)):
        pb = (2, 3, 5, 6)[i]
        ability = (3, 4, 5, 5)[i]
        dc = (12, 15, 17, 19)[i]
        difficult = dc + 3
        heal_needed = (8, 14, 20, 26)[i]
        damage = (8, 12, 20, 30)[i]
        ac = (15, 17, 19, 21)[i]
        enemy_spell = (1, 3, 5, 7)[i]
        attacks = (1, 2, 3, 3)[i]
        diners = (4, 8, 12, 20)[i]

        def add(aspect, name, ordinary, result, unit):
            rows.append((aspect, f"T{i+1}", level, name, str(ordinary), str(result), unit))

        recovery = F(sum(level + roll >= heal_needed for roll in range(1, 11)), 10)
        add("自身生存与持续行动", "1 HP 战士回气后扛过一次确定伤害", 0, recovery, "保持清醒概率")
        absorbed = F(sum(min(level + roll, damage) for roll in range(1, 7)), 6)
        add("队友防护、救援与恢复", "暮光圣域已在目标回合末授予，后受一次伤害", 0, absorbed, "实际吸收 HP")
        add("控场与战场分隔", "战士以长弓缓速阻止一名移动恰够用的敌人",
            0, 1 - F(7, 20)**attacks, "本回合阻止到位概率")
        removal = 0 if level == 3 else (1 if enemy_spell <= 3 else check(10 + enemy_spell, ability))
        add("魔法反制与解除", "只给普通法师三环解除魔法的预算", 0, removal, "持续法术终止概率")
        add("团队增益与行动支援", "一名盟友的关键武器命中，祝福术",
            attack_chance(ac, ability + pb), with_die(attack_chance, ac, ability + pb, 4), "命中概率")
        add("战术机动与投送", "武僧带走身旁一名愿意同行的盟友，保留主动作", 0, int(level >= 10), "投送成功")
        add("侦察与情报", "调查专精游荡者，智力16，7级起有可靠才能",
            check(difficult, 2), check(difficult, 3 + 2*pb, 10 if level >= 7 else 1), "查实概率")
        add("社交与交涉", "雄辩学院，普通游说熟练，巧舌如簧",
            check(difficult, 2), check(difficult, ability + pb, 10), "自愿让步概率")
        add("环境探索与操作", "普通熟练领队与三名+0队友，行动无踪",
            group(check(dc, ability + pb), check(dc, 0), 4),
            group(check(dc, ability + pb + 10), check(dc, 10), 4), "无人暴露概率")
        add("制造、补给与长期准备", "一环神莓术一次，无已有食物",
            0, F(min(10, diners), diners), "所需人日份额")
        add("战役级解题", "单职业牧师限时救回死亡两日的完整同伴",
            0, int(level >= 9), "合法完成概率，材料齐备")
    return csv_text(["分项", "阶段", "参照等级", "固定路线", "共同对照", "条件结果", "原始单位"], rows)


def conversion_trials(cycles=10):
    # 三个真实的空位可反复被恢复。补回的五环位及另造的一环位均受长休期限限制。
    points, fifth, first = 0, 1, 0
    second, fourth = 0, 0
    rows = []
    for turn in range(1, cycles * 3 + 1):
        if turn % 3:
            if fifth != 1 or second or fourth:
                raise ValueError("冥思术需要一个五环位及三个相应的已耗位")
            fifth -= 1
            second, fourth = 2, 1
            points += 2 * second + 4 * fourth
            peak = points
            second, fourth = 0, 0
            if not 7 <= points <= 9:
                raise ValueError("造位成本或术士九级点数上限不满足")
            points -= 7
            fifth += 1
            action = "五环冥思术，三份恢复位转点，附赠造一枚五环位"
        else:
            if points != 2:
                raise ValueError("缺少两点净收益")
            peak = points
            points -= 2
            first += 1
            action = "附赠消耗两点造一枚新一环位"
        rows.append((turn, action, peak, points, second, fourth, fifth, first))
    return csv_text(["轮", "行动", "轮内最高术法点", "轮末术法点", "两个指定二环位中可用数",
                     "指定四环位可用数", "可用五环位", "新增一环位"], rows)


def independent_trials():
    p = saving_throw(10, 2)
    base = (0, 1 - attack_chance(15, 7), saving_throw(19, 2), p)
    charm = (*base[:3], p + (1 - p**9) / 9)
    # 每次失败后才决定用定心镯，九次都自然成功时不会产生额外收益。
    rows = [("自身生存与持续行动", "学者定心镯，九次豁免至多挽回一次", base, charm),
            ("战术机动与投送", "13 级武僧，地面疾步，50 尺干沟无承载表面", (0, 0, 0, 0), (1, 0, 0, 1))]
    output = []
    for aspect, name, ordinary, result in rows:
        value = score(ordinary, result)
        output.append((aspect, name, *map(str, result), str(value), band(value)))
    return csv_text(["分项", "独立对照", "A", "B", "C", "D", "分数_精确", "档"], output)


def files():
    results = []
    cutlines = {}
    for aspect, level, label, base, route in measurements():
        central = score(base, route)
        other = [score(base, route, mix) for mix in ALTERNATIVES]
        results.append((aspect, level, label, *map(str, base), *map(str, route),
                        str(central), f"{float(central):.4f}", band(central), *(band(q) for q in other)))
        baseline = sum(w * p for w, p in zip(WEIGHTS, base)) / 100
        if aspect in cutlines and cutlines[aspect] != baseline:
            raise ValueError(f"{aspect}更换了参考题，需为新题设置独立主键")
        cutlines[aspect] = baseline
    cuts = []
    for aspect, baseline in cutlines.items():
        for label, threshold in (*BANDS, ("E-", 0), ("F", 0)):
            floor = 100 * baseline + (1 - baseline) * threshold
            rule = {"E-": "大于", "F": "等于"}.get(label, "大于等于")
            cuts.append((aspect, label, threshold, rule, str(floor), f"{float(floor):.4f}"))
    originals = {(level, name): (base, route) for _, level, name, base, route in measurements()}
    # 指定一项改变的场景，只修改该项受影响的分子及共同对照。合法后备始终可选。
    changes = [
        (7, "敲击术，只开锁", "锁旁有守卫，开锁须无声，改用原有工具", 2, None, "baseline"),
        (7, "敲击术，只开锁", "已安排沉默覆盖锁和声源，施术者在球外", 2, None, 1),
        (7, "同配置加惑控专家", "C 的守卫免疫魅惑", 2, None, 0),
        (19, "回望术，已知时地", "C 要求辨认从未露面的真身，无可用的新身份线索", 2, None, 0),
        (13, "任意门", "C 的受护者改在身旁，仍须把人送走", 2, None, 1),
        (7, "只备解除魔法，三环", "现有队友可在期限内解除 B，不消耗新席位资源", 1, 1, 1),
        (7, "暮光圣域", "B 改成 20 点集中伤害，仍要求保住原有实 HP", 1, None, 0),
        (19, "全施法者招牌圣盾术", "D 每战有一轮必须把反应留给其他任务", 3, None,
         available(1, saving_throw(10, 2), 6, 9)),
    ]
    variants = []
    for level, name, situation, col, new_base, new_route in changes:
        base, route = originals[level, name]
        changed_base, changed_route = list(base), list(route)
        if new_base is not None:
            changed_base[col] = F(new_base)
        changed_route[col] = changed_base[col] if new_route == "baseline" else F(new_route)
        old, new = score(base, route), score(changed_base, changed_route)
        variants.append((level, name, situation, "ABCD"[col], str(changed_base[col]), str(changed_route[col]),
                         f"{float(old):.4f}", band(old), f"{float(new):.4f}", band(new)))
    return {"probes.csv": csv_text(
        ["分项", "等级", "固定路线", *[f"对照{n}" for n in "ABCD"], *[f"路线{n}" for n in "ABCD"],
         "缺口补足分_精确", "分数显示", "中心档", "常规偏重档", "压力偏重档"], results),
        "bands.csv": csv_text(["分项", "档", "缺口补足分边界", "下界归属", "四题加权达成率百分数_精确", "仅供阅读"],
                              cuts),
        "resources.csv": resource_trials(),
        "tier-controls.csv": tier_trials(),
        "conversion.csv": conversion_trials(),
        "holdout.csv": independent_trials(),
        "counterexamples.csv": csv_text(
            ["等级", "原路线", "改变的场景", "改变的题", "新对照", "新路线", "原分", "原档", "新分", "新档"], variants)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.check:
        assert (attack_chance(30, 0), attack_chance(10, 12)) == (F(1, 20), F(19, 20))
        assert (check(30, 0), saving_throw(10, 12)) == (0, 1)
        assert with_die(attack_chance, 10, 12, 8) == F(19, 20)
        assert (death_result(1, 12), death_result(20, -12)) == ("两次失败", "恢复1 HP")
    for name, content in files().items():
        path = HERE / name
        if args.write:
            path.write_bytes(content.encode("utf-8"))
        if args.check and path.read_bytes() != content.encode("utf-8"):
            raise SystemExit(f"测量与保存的 {name} 不一致")
    rows = measurements()
    aspects = {row[0] for row in rows}
    print(f"{len(rows)} 条固定路线，{len(aspects)} 个功能分项")


if __name__ == "__main__":
    main()
