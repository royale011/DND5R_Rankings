"""Build short review-ready arguments from the published, unrounded measurements."""
import argparse
import csv
import gzip
from collections import defaultdict
from pathlib import Path

from .resource_matrix.model import CLASSES, OUT, tier
from .resource_matrix.subclasses.paladin_paths import decode_career_label, sheet_path


# One question per chassis, chosen for its mechanical relevance even if the
# contribution is zero. All quoted scores and routes come from the publication.
CASES = {
    "Barbarian": (17, "近距持续", "看狂暴中的实际攻击，以及角色离开近身距离后能改走的打法。得到优势的来源和已经有优势的回合分别记账。", "dpr-team-advantage"),
    "Bard": (17, "远程范围", "魔法奥秘可取得拟像术。提前用七环制作时，本体和复制人可各保留一枚九环位。用祈愿术在战中复制自己会改变法术位快照。", "dpr-simulacrum"),
    "Cleric": (10, "近距爆发", "魔法动作施展圣居后，轻武器额外攻击缺少攻击动作这个前提。战争祭司有独立的附赠攻击次数。普通牧师可用灵体武器，但要结算附赠动作、法术位和原先的专注。", "dpr-divine-intervention"),
    "Druid": (10, "近距持续", "德鲁伊亲自变形时，形态的攻击归本体。召来的生物另有行动时点和生命。比较两者时，应算入首轮变形、施法或已经预先启动的条件。", "dpr-transformation"),
    "Fighter": (20, "远程范围", "酸液飞溅对相邻三敌平均造成 21 HP，即 21／756＝2.78%。判断战士能从这次施法得到多少，要与对同组敌人射击比较。奥法骑士能以职业法术及战争魔法改变这个取舍。", "official-subclass-dpr"),
    "Monk": (19, "远程持续", "远程攻击按可及距离和实际攻击次数核算。秘术武者取得施法特性后，还可以另择学派宗师之恩惠。这个选择要占用一次恩惠，制作拟像另外要求材料和时间。", "dpr-simulacrum"),
    "Paladin": (16, "远程范围", "变化专家令有真实四环位的圣武士可以用变形术取得巨猿的掷岩。首轮能否掷岩仍取决于预先变形；没有可用法术位或三敌无法落在爆区时，回到当时可行的动作。", "dpr-transformation"),
    "Ranger": (11, "近距持续", "龙兽守卫的幼龙亲自咬击，以及用反应给一次盟友武器命中附伤，都有明确的受益者。后者只把幼龙追加的伤害记给部署。", "dpr-deployment-final"),
    "Rogue": (20, "远程爆发", "单体爆发使用角色的一个实际回合。偷袭、幸运一击和英勇战斗之恩惠需要逐次检查命中、重击及相互替代。队友在另一回合制造的攻击窗口另计。", "official-subclass-dpr"),
    "Sorcerer": (17, "远程范围", "祈愿术复制拟像时，用于制造它的九环位已经消耗。面对同一批敌人，术士自己能施展的法术、此前做好的副本和依赖极端准备的结阵火球分别比较。", "dpr-simulacrum"),
    "Warlock": (17, "远程持续", "军团召唤祈唤可提供具体生物；誓缚另需施法时间、材料、目标留在范围内且豁免失败。生物独立行动的伤害可进入持续窗口，不能挪到本人的单回合爆发。", "dpr-planar-deployment"),
    "Wizard": (17, "远程范围", "预付七环、十二小时和 1,500 GP 制作的拟像在施术者回合行动。对三名满血大法师，两个真实九环位可以同回合结算两次流星爆，第一发留下的实际余血限制第二发的有效收益。", "dpr-deployment-ex"),
    "Artificer": (19, "近距持续", "钢铁守卫、魔能炮或其他可单独摧毁的部署实际打掉的 HP 单独留存。某项部署有多值钱，要与同一奇械师失去它之后还可以执行的动作比较。", "dpr-deployment-final"),
}
SCORE = "查档用未舍入%"
PARENT = "底盘未舍入%"


def rows(path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8-sig", newline="") as stream:
        yield from csv.DictReader(stream)


def amount(value):
    v = float(value)
    if v and abs(v) < .001:
        return f"{v:.3g}"
    return f"{v:.3f}".rstrip("0").rstrip(".")


def clean(value):
    return value.replace("|", "／").replace("\n", " ")


def ordinary_profile(row):
    name=row["配置"]
    return name=="基准配置" or name.startswith("基准配置〔")


def physical_path(row):
    _,sep,career=row["配置"].partition("〔")
    if not sep:return None
    from .resource_matrix.subclasses.artificer_elements import LABEL
    path=career.removesuffix("〕")
    if path==LABEL:return "elements"
    return sheet_path(decode_career_label(path))


def representative(options):
    return max(options,key=lambda row:float(row.get("中央权重",1)))


def comparison_profiles(child,parent):
    """Illustrate two characters with the same trained weapon path."""
    shared={physical_path(x):x for x in parent}
    candidate=representative([x for x in child if physical_path(x) in shared])
    return candidate,shared[physical_path(candidate)]


def example(stages, levels):
    # The largest stage difference is useful even when the only change is a
    # cost. Its level example has the same sign as the stage difference.
    stage = max(stages, key=lambda r: abs(float(r[SCORE]) - float(r[PARENT])))
    delta = float(stage[SCORE]) - float(stage[PARENT])
    if not delta:
        return stage, None
    direction = 1 if delta > 0 else -1
    group = [r for r in levels if r["Tier"] == stage["Tier"] and r["分项"] == stage["分项"]]
    return stage, max(group, key=lambda r: direction * (float(r[SCORE]) - float(r[PARENT])))


def generate(out=OUT, evidence_folder=None):
    folder = Path(out) / "official"
    source_folder = Path(evidence_folder) if evidence_folder else folder
    dest = folder / "review-evidence"
    dest.mkdir(exist_ok=True)
    stage_rows, level_rows = defaultdict(list), defaultdict(list)
    for filename, target in (("tiers.csv", stage_rows), ("levels.csv", level_rows)):
        for row in rows(folder / filename):
            target[row["身份"]].append(row)
    sources = list(rows(source_folder / "sources.csv"))
    selected = {r["身份"]: example(stage_rows[r["身份"]], level_rows[r["身份"]]) for r in sources}
    needed = {(c,str(level),lane) for c,(level,lane,_,_) in CASES.items()}
    for identity, (_, r) in selected.items():
        if r:
            needed.update((k,r["等级"],r["分项"]) for k in (identity,identity.split("/")[0]))
    profiles = defaultdict(list)
    for r in rows(source_folder / "profiles.csv.gz"):
        key = r["身份"], r["等级"], r["分项"]
        if key in needed and ordinary_profile(r):
            profiles[key].append(r)
    if set(profiles) != needed:
        raise ValueError(("missing review examples", needed - profiles.keys()))

    split_file=source_folder/"paladin-career-deltas.csv"
    splits={(r["身份"],r["Tier"],r["分项"]):r for r in rows(split_file) if not r["等级"]} if split_file.exists() else {}
    first_party = sum(s["来源类型"]=="官方子职" for s in sources)
    controls = sum(s["来源类型"]=="EGW对照" for s in sources)
    index = ["# 六项 DPR 的正式评测依据", "",
             f"收录 {len(CLASSES)} 个职业底盘、{first_party} 个第一方子职版本及 {controls} 个标明 EGW 的对照。奥法骑士另保留原构筑对照，勇气诗人炮台单列。", "",
             "按职业查规则理由、测算条件和可直接引用的数值。每个子职列出已复核的机制，以及相对底盘阶段差量绝对值最大的一个例子。同阶段各等级等权。条件打法只说明该项如何兑现，整格百分比还包含其余合法配置和资源情形。", "",
             "规则资格、按规则核算的伤害和玩家会不会这样构筑，分别有自己的依据。引用一个选取概率时，请保留它的资源条件，并标明哪些比例来自本项目的估计。队伍环境改变后，可从固定配置重新加权。[构筑采用率](../adoption.csv) · [固定配置实测](../profiles.csv.gz)", "",
             "| 职业 | 已核子职版本 |", "|---|---:|"]
    for cls, name in CLASSES.items():
        subset = [s for s in sources if s["职业"] == name]
        index.append(f"| [{name}]({cls}.md) | {len(subset)} |")
        lv, lane, rule, note = CASES[cls]
        t = tier(lv)
        current = next(r for r in level_rows[cls] if r["等级"] == str(lv) and r["分项"] == lane)
        stage = next(r for r in stage_rows[cls] if r["Tier"] == str(t) and r["分项"] == lane)
        fixed = representative(profiles[cls,str(lv),lane])
        fixed_label=fixed["配置"]
        normal,extra=map(clean,(fixed["N路线"],fixed["own路线"]))
        if normal==extra=="无有效路线":
            itinerary=f"{fixed_label}在常规与自身追加两种资源条件下，这个分项的可归因贡献均为 0。评测可以引用同一动作原本能完成的工作解释这个 F。"
        else:
            itinerary=f"{fixed_label}的常规打法为「{normal}」，本体有效 {amount(fixed['N本体有效HP'])} HP，部署有效 {amount(fixed['N部署有效HP'])} HP。"
            itinerary+=("自身追加资源后仍沿用这条打法。" if normal==extra else f"采用自身追加资源时可选「{extra}」。")
        lines = [f"# {name}的 DPR 评测依据", "",
                 rule + f" [规则与对照](../../../2026-11-28-{note}.md)", "",
                 f"{lv} 级无子职{name}的{lane}为 {amount(current[SCORE])}%（{current['DPR评级']}）。其中本体削去 {amount(current['本体加权有效HP'])} HP，部署削去 {amount(current['部署加权有效HP'])} HP。两者均按各自实际打到的剩余血量结算。T{t} 同项为 {amount(stage[SCORE])}%（{stage['DPR评级']}）。",
                 "", itinerary+"[逐条件数据](../profiles.csv.gz) · [该职业本体及部署分账](../deployment-profiles.csv.gz)", ""]
        if cls=="Paladin" and splits:
            lines+=["以上取本级一般配置中占比最高的成长路径作例。正式每项同时计入剑盾、重武、早期双持和已经付费的晚期转型。黑锋另按当级固定符文，巨灵 13 级转型另有同路径无子职参照。[各路径实际份额](../paladin-careers.csv) · [同配置实测与采用差量](../paladin-career-deltas.csv) · [启动动作、专长与实物](../../../2026-11-28-paladin-weapon-paths.md)",""]
        deployment_lane={"Cleric":"近距持续","Wizard":"远程范围","Bard":"远程范围"}.get(cls)
        if deployment_lane:
            datum=next((r for r in stage_rows[cls] if r["Tier"]=="4" and r["分项"]==deployment_lane),None)
            if datum and "部署加权有效%" in datum:
                lines += [f"T4 {deployment_lane}共削去 {amount(datum[SCORE])}%，其中本体为 {amount(datum['本体加权有效%'])}%，部署为 {amount(datum['部署加权有效%'])}%。如果没有额外部署机会，角色仍可用当时最好的后备打法，所得为 {amount(datum['无额外部署机会%'])}%。因此，增加这些准备机会带来的净增量是 {amount(datum['额外部署机会净增pp'])} 个百分点。[各等级、准备条件与后备](../deployment-profiles.csv.gz)", ""]
        if cls=="Artificer":
            lines+=["10 级起另测固定仿制元素宝石与召唤器具的成长配置。两场各有自己的启动窗口，首场生物在第二场仍须存活且未满一小时。实际攻击发生在使用者回合之后。12–13 级装甲师额外护甲可以在普通名额空出后作为一次转变的材料。[阶段换档及成本](../../../2026-11-30-official-subclass-deltas.md) · [逐级时钟、比例与后备](../../../official-subclass-trial/elemental-level-sensitivity.csv)",""]
        lines += ["## 子职相对底盘的证据", ""]
        for s in subset:
            key = s["身份"]
            st, le = selected[key]
            lines += [f"### {s['子职']}（{s['正式来源']}）", "",
                      s["逐项判定依据"] + f" [本版职业源文](../../../../../{s['结构化源文件']})", ""]
            if key=="Paladin/Oath of the Ebon Blade/WoW":
                lines += ["黑锋之誓使用英雄职业的死亡缠绕。它从 1 级起把本体改为不死生物。即使选到能施展拟像术的恩惠，此人也只能复制实际在场的合格野兽或类人生物。若有外来供体，复制的是供体当时的能力和资源。[死亡骑士的类型变更](../../../../../5etools-src/data/class/class-deathknight.json) · [拟像的合法模板与分账](../../../2026-11-28-dpr-simulacrum.md)",""]
            if le is None:
                equal = all(r["复核结果"] == "等同本职" for r in stage_rows[key])
                note_equal = "已有逐项继承依据。" if equal else "候选已经与底盘同场比较，条件特性仍可在相应任务中引用。"
                lines += [f"四个阶段的六项与底盘同值。{note_equal} [全阶段数值](../tiers.csv)",""]
                continue
            d = float(st[SCORE]) - float(st[PARENT])
            k = (key,le["等级"],le["分项"])
            sample,std = comparison_profiles(profiles[k],profiles[cls,k[1],k[2]])
            sample_label=sample["配置"]
            shown=sample_label if sample_label==std["配置"] else f"{sample_label}与底盘的{std['配置']}"
            detail = (f"{shown}的常规选择同为「{clean(sample['N路线'])}」。"
                      if sample["N路线"] == std["N路线"] else
                      f"常规资源下，子职的{sample_label}采用「{clean(sample['N路线'])}」，底盘的{std['配置']}采用「{clean(std['N路线'])}」。")
            if cls=="Paladin" and (parts:=splits.get((key,st["Tier"],st["分项"]))):
                detail+=("保持武器、通用专长与恩惠一致时，子职机制贡献 "
                         f"{amount(parts['同配置机制差pp'])} 个百分点。两组的武器路径份额差贡献 {amount(parts['武器路径份额差pp'])}，"
                         f"通用专长与恩惠份额差贡献 {amount(parts['通用专长及恩惠份额差pp'])} 个百分点。")
            lines += [f"T{st['Tier']} {st['分项']}为 {amount(st[SCORE])}%（{st['DPR评级']}），同职业底盘 {amount(st[PARENT])}%，相差 {'+' if d>0 else ''}{amount(d)} 个百分点。{le['等级']} 级该项分别为 {amount(le[SCORE])}% 与 {amount(le[PARENT])}%。{detail} [逐级差量](../levels.csv) · [资源、动作与伤害](../profiles.csv.gz)", ""]
        lines += ["[同职业六项全表](../ranks.md) · [全部职业](README.md)",""]
        (dest / f"{cls}.md").write_text("\n".join(lines),encoding="utf-8",newline="\n")
    index += ["","## 两个构筑对照", ""]
    for key, lane, note in (("EldritchKnight","远程范围","奥法骑士的战争魔法会改变一次攻击与施法的替代成本。低环法术也应与整次动作施展的高环法术比较。"),
                            ("ValorTurret","近距爆发","固定炮台在 20 级为勇气诗人 16／魔契师 2／战士 2。八环魔咒武器用于施展咒唤微元素群。高环灼热射线、魔能爆的多段命中要对实际目标重算。")):
        r = next(row for row in stage_rows[key] if row["Tier"]=="4" and row["分项"]==lane)
        index += [f"{r['子职／底盘']}的 T4 {lane}为 {amount(r[SCORE])}%（{r['DPR评级']}）。{note} [底盘与构筑对照](../../ranks.md) · [实名目标与防守](../deployment-ex.csv)", ""]
    index += ["## 可复用的实战论据", "",
              "| 写入评测的问题 | 已核的对照 |", "|---|---|",
              "| 一次魔法动作后还可以怎么攻击 | [圣居与附赠攻击、灵体武器的专注，以及治疗祷言恢复的后续行动](../../../2026-11-28-dpr-divine-intervention.md) |",
              "| 优势或控制值多少伤害 | [闪耀斩等队伍造优的可用时点](../../../2026-11-28-dpr-party-advantage.md) · [攻击优势、单敌与整组豁免减益的逐目标比较](../../../2026-11-28-dpr-team-advantage.md) |",
              "| 能获得一道法术时多了哪些实战选择 | [塑能专家、力场墙及跨书配置](../../../2026-11-28-dpr-resource-screen.md) · [变化专家、巨猿、活化物件与施法当回合的移动](../../../2026-11-28-dpr-transformation.md) |",
              "| 部署与本人能否在同一回合兑现 | [七环拟像、祈愿与恩惠的不同库存](../../../2026-11-28-dpr-simulacrum.md) · [誓缚、誓盟、异界之门的控制权和先攻](../../../2026-11-28-dpr-planar-deployment.md) |",
              "| 特定条件下究竟能否破界 | [恒久结阵与延迟爆裂火球的准备、交付和反例](../../../2026-11-28-circle-delayed-fireball.md) · [双流星、巨神兵和泰拉斯奎的实名证据](../../../2026-11-28-dpr-deployment-ex.md) |", "",
              "20 级单体爆发另有统一的 CR 30 泰拉斯奎对照。按本人回合、目标 697 HP、反弹甲壳与传奇抗性重选动作。奥法骑士的本体、拟像和武士另有相同资源下的近战对照。[全体 20 级具名爆发](../tarrasque-20.md) · [近战与拟像实测](../../../2026-11-28-dpr-tarrasque-melee.md)", "",
              "[全部阶段表与档位](../ranks.md) · [来源与完整继承审计](../sources.csv) · [长期部署、行动时点与破界证据](../../../2026-11-28-dpr-deployment-final.md)",""]
    (dest/"README.md").write_text("\n".join(index),encoding="utf-8",newline="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,default=OUT)
    generate(parser.parse_args().out)
