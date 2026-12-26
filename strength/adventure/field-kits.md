# 十三级出发、配法与山路重放

[装备与防护](../../docs/work-notes/2026-12-25-field-kits.md) · [持盾与反应](../../docs/work-notes/2026-12-25-spellguard.md) · [配法的影响](../../docs/work-notes/2026-12-25-road-growth.md) · [验收时点](rescue-window.md)

后续另有[精确权重、专长与行动、装备和剩余机会](road-checks.md)的复算命令。

## 哪些证据可以一起读

1. [锻造领域的人物卡](forge_profiles.py)对 `Wizard/Theurgy/Forge Domain/XGE` 的指定输入作版本化修正。按等级、库存和准备窗口调用 `produce`。默认 AC 按未施法记录。另存原 AC、施法后 AC、法术、消耗条件和新法术书见证。实际扣除一环位由[十三等级对照](forge_defense.py)逐次核实。只支持列明装备及当前选项。若以后人物另有重甲来源、施法专长或其他装备，应补新证据。不要改写旧版封存输入或只改汇总。
2. [五种防护](forge_results.py)在同一位置对比旧输入、未施法、付费、再加抗性、再强化同伴护甲。优先顺序为圣武士、战士、牧师、游侠、游荡者、魔契师、诗人，只收已核实的普通甲。若没有合适对象，不产生这项增益。死亡终止恩赐。对照止于当前任务能验证的结果，没把跨下一次长休的收益延长。
3. [装备单](opening_kit.py)核对 548 个席位的全部选择。每席各配法的整数份额之和为 `10**12`。保留原文指定的具名构筑和成长。每名成员的行动速度、护甲和实付法术位在开场再查。列 `load`、`capacity` 用百分之一磅，`cash` 用铜币。`load` 表示分担补给前的数值。另看实际分配后的 `margin`，即全队各人已知余量中的最小值。记有未标重量物品时留条件，不把空值当作已知的零。
4. [抽样核查](opening_pilot.py)首批 26 组各职业当队友六次。没抽到的手牌另排开局验收。[双批复核](opening_rotation.py)逐条执行危急可撤的山路。四个牧师领域连同另一身甲各跑两批。换甲先恢复未套用板甲减速的起始速度，再分别检查移动、力量、价格和 AC。[读回程序](opening_review.py)逐席核对 572 个开局、两套量距、原有 41 席和额外手牌。原开局前 26 组只算一次。
5. [覆盖核对](road_coverage.py)的 `paired` 表里，`live` 比开场 AC、移动和预付，`facts` 比山路状态、时钟和脱险依据，`witness` 比获救者编号，`different` 比获救总人数。没有执行的能力不能凭同一条记录判为没用。按人预留未标重量物品的 1、5、10 磅时，`reserves` 表中 `change` 表示旧分配要动，`absent` 表示按现行补给分配仍没有找到办法。另查护甲师的 `tools` 表，`drawn=1` 标记抽到的实际配法。先尝试本人，再按余量检查谁能单独代背十磅工具。每人重量、每件补给的持有者和工具只有一份的条件同时核实。只测能否装下，没给后续工具使用签收。
6. [护法之誓](oath_road.py)只替换山路中的执行办法，保留实际 HP、费用、剩余行动和到站人员。先按相同护具与原投入检查，`base` 用原本职抽法，`paired` 改选同成长，`native` 复现原子职。`matched` 是对齐后按收剑处理的本职。`neither`、`shield`、`counter`、`stow` 在收剑时分别允许零种、仅护盾术、仅反制、两者择一。`sword` 以持剑开场，倒地掉剑后可以用本人攻击动作在原地捡回。`leave` 先不捡。反应时不额外拔剑，空手的借机攻击仍可用徒手打击，计入 11 级光耀打击。没有给 13 级人物 15 级的连用和返还。后续税站沿用原执行器，不能据此确认站内任何一轮都能空出手，也没有凭空恢复法术位。
7. [护法重放](oath_report.py)中 `groups` 是每个条件的总数。`pairs` 的 `trail` 表示没有传送、也没有到站，`trip` 表示传送撤走，`fort` 表示实际到站。左列为原做法，右列为对照，`Plus`、`Minus` 分别记新增和失去。`blocked` 只记手上持剑、有反应和可用法术位却被命中的场次内次数，不能当成如果施法一定能挡住的次数。`delta12` 是相对普通替补的已确认分差，`low12`、`high12` 是净增上下界，均须除以 `12 × n` 才是每个开局的单题比例。
8. [成长配对](growth_slots.py)用相同属性、职业等级、近战与远程武器名称、人物卡上额外物品分组。保留相同区间，之后按固定顺序匹配同组余量，剩余部分仍按原权重分配。没有读取战果。开局抽取值取 1 至 `10**12`。[结果验收](growth_report.py)另在每个开局枚举 70 席全部 254 种已有配法，逐张核对已抽到的记录，再以整数份额加权。`comparison` 中 `exactNet` 为空表示只枚举了本职。`fixed` 为本职的加权获救总数，`exactNet`、`fixed` 和 `integrated` 中 `exact` 要除以 `10**12`。这里只消除了某一席位在已有配法之间抽取的波动。三名队友、地图和战斗骰仍用原来两批。

## 验收与重放

在仓库根目录验收。需要已固定的公开子模块。每次验收检查原始证据、来源和程序签名。所有表仅为诊断与对照。

```bash
export DND5R_SOURCE_ONLY_ROSTER=1 PYTHONPATH="$PWD:$PWD/tests" PYTHONDONTWRITEBYTECODE=1
python -B -m strength.adventure.forge_results
python -B -m strength.adventure.opening_review
python -B -m strength.adventure.road_coverage
python -B -m strength.adventure.oath_report
python -B -m strength.adventure.growth_report
python -B -m unittest test_adventure_forge_defense test_adventure_opening_review test_adventure_oath_road test_adventure_growth_slots
```

从头重放先按[原人物准备](volunteers.md)建立 `$roles`。以下步骤按已收录的前一批结果验证同一组前置条件。使用同步目录以外的工作区。按物理核心数设置工人数，每核一个线程，上限 16。只在原输入和程序一致时续跑。

```bash
set -eu
w=$(mktemp -d /tmp/5r-field-XXXXXXXX)
export TMPDIR="$w" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
n=1
python -B -m strength.adventure.forge_defense "$roles" "$w/forge" "$n"
python -B -m strength.adventure.forge_results "$roles" "$w/forge" "$w/cards"
python -B -m strength.adventure.opening_pilot "$roles" "$w/preview" "$n"
python -B -m strength.adventure.opening_rotation "$roles" "$w/full" "$n"
python -B -m strength.adventure.opening_review "$roles" "$w/preview" "$w/full" "$w/openings"
python -B -m strength.adventure.road_coverage "$w/coverage" create
python -B -m strength.adventure.oath_road "$roles" "$w/oath" "$n"
python -B -m strength.adventure.oath_report "$w/oath" "$w/change"
python -B -m strength.adventure.growth_slots "$roles" "$w/growth" "$n"
python -B -m strength.adventure.growth_report "$w/growth" "$w/weights"
```

最早一次核查把游侠推迟提升敏捷时的甲算成了没推迟的数值，换甲对照也曾重复带入原来的减速。两者都已按本次选择重新建卡再跑。临时分片不进入仓库。正式评测仍要求完整题目、同版本的全部配法与完整的行动来源，不能把本轮的山路验收表直接作为任务总分。
