# 敌方选人、接手和同一开场的净增

[调查与实际结果](../../docs/work-notes/2026-12-20-attention.md) · [对照页](../../docs/weight-preview/attention.html) · [各题定位](../../docs/work-notes/attention-20261220/scope.csv)

## 复核现有文件

所有命令在项目根目录执行，使用当前锁定的规则资源、Python 与 Node 环境。下面的检查不需要旧运行目录。

```bash
export PYTHONDONTWRITEBYTECODE=1 DND5R_SOURCE_ONLY_ROSTER=1 PYTHONPATH="$PWD:$PWD/tests"
python -B -m unittest test_ritual_attention test_veor test_chime test_daystart test_cordon test_adventure_ritual test_adventure_grid
node --v8-pool-size=1 tests/adventure-attention.test.mjs
python -B -m strength.attention_view
python -B -m strength.chime_view
python -B tools/build_review_skill_bundles.py --check
```

## 从实际开场重建

临时程序和完整回合记录只放在同步目录外。这里用一个工作进程。并行时不超过本机可用物理核心数及 16。每次重放使用新的输出目录。

```bash
set -eu
export PYTHONDONTWRITEBYTECODE=1 DND5R_SOURCE_ONLY_ROSTER=1 PYTHONPATH="$PWD:$PWD/tests"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 UV_THREADPOOL_SIZE=1 NODE_OPTIONS=--v8-pool-size=1
w=$(mktemp -d /tmp/5r-attention.XXXXXXXX)
n=1
python -B -m strength.adventure.ritual_trials "$w/live" "$n"
python -B -m strength.adventure.ritual_pickup "$w/live" "$n"
python -B -m strength.adventure.ritual_results "$w/live" "$w/report"
python -B -m strength.adventure.ritual_drops "$w/live" "$w/drops"

python -B -m strength.adventure.daystart_trials build "$w/input"
base="$w/input/bases/workshop_exit"
python -B -m strength.adventure.daystart_trials "$base" "$w/original" "$n" march
python -B -m strength.adventure.hostile_workshop "$base" "$w/shop" "$n"
python -B -m strength.adventure.hostile_results "$w/original" "$w/shop" "$w/cordon"

python -B -m strength.adventure.temple_order "$w/temple" "$n"
python -B -m strength.adventure.temple_costs "$w/temple" "$w/third"
for f in "$w"/{report,drops,cordon,third}/*; do
  cmp "$f" "docs/work-notes/attention-20261220/${f##*/}"
done
python -B -m strength.attention_view --output "$w/page.html"
cmp "$w/page.html" docs/weight-preview/attention.html
```

4D 也可复用已核对的[原批次](daystart.md)程序和 `march` 回执。3E 原程序为 [ritual_edition](ritual_edition.py)，4E 以 [veor_trials](veor_trials.py) 两种已签收的执行包为父版本。只在新程序中改变决策，原始版本保持可重放。

## 选人的三个步骤

1. 由具体场景给出能感知且能对付的对象。已失去行动者能否继续成为目标仍按原文处理。这一段的维克那攻击仍站着的人。
2. 先处理原书指定的职责，随后才比较可见威胁、距离和同一回合延续性。当前 4E 假定普通挥击或施法在该次接触中可见。已经造成的异常法杖伤害及可信的事前预警具有更高优先级。有预警的钟琴先于杖，专门衡量这一种取舍。这里没有为研究物品额外赠送动作。
3. [target_draw.mjs](target_draw.mjs)接收场景给出的优先顺序。只对完全同等的最佳候选取骰。先按稳定席位排出候选编号，再按种子、场景、攻击者、轮次和动作地址产生均匀骰面。没有候选或唯一候选时不取骰。切换队伍不改变同一席的地址。调用者不得把固定席位偏好藏在优先顺序里。

## 4E

- 本组 `ritual_*` 中的 [ritual_trials.py](ritual_trials.py) 对应 4E 第 11 章。与 3E 旧版 `ritual_edition.py` 分开。[人物与替补](ritual_sides.py)保留原始行动身份与持物权限。每个席位分别换成 20 级普通角色。席位名用于配对，能力依据实际人物。普通替补不继承任何职业能力。预见术从实际准备中尝试，优先由诗人施放，缺席时检查法师。替代诗人的队伍由游荡者接手交涉，其技能加值为 +6，可靠才能使骰面最低为 10。
- 每套队伍从 144 次真实出发行程确认能进场的种子。敌方的选人条件从进入决战后才开始生效，不改前段。已抵达的每条策略从头实跑，核对三次拆解、支出和进场伤势。没有抵达的开场留在 `approach.csv`。两种量距的上游检查仍见[卡斯交接](chime.md)。中央室沿用同一条简化距离轴，未新增二维迷宫的范围判据。
- [情报与优先顺序](ritual_attention.mjs)和[行动预算](ritual_attack.js.inc)区分 `order` 旧顺序、`draw` 仅改平手、`near` 每击重看最近者、`observe` 已见的威胁、`names` 只认得物品、`rod` 和 `chime` 各自有可靠预警、`both` 两者均有预警。旧顺序与只改平手两组保留原来连续打同一目标的习惯。视线、站立和移动限制仍有效。按所见威胁另跑严格抗性对照。
- `sight` 使用预见术后击昏，`change` 先逼抗性再按命中数收手，`parallel` 边打边施法，`warn` 听到伤重信号转攻，`knock` 直接击昏。只有前两套重放全部情报条件。后面三套只列实际完成的重放。不会把没有尝试的组合补成零。
- [接手程序](ritual_pickup.py)只对可能影响行动的历史另建执行包。条件是原持有人曾自行恢复，或持钟人降至零且队伍实际击昏了敌人。按 [物品交接](ritual_pickup.js.inc)重放。落在别的房间不能取，接手后重新支付主动作。原持有人起身时扣除其起身费用。其他未覆盖的近身争夺仍待处理。时序明细 [drops.csv](../../docs/work-notes/attention-20261220/drops.csv) 只查原队预见术、腐烂命运、四种威胁条件中由他人交付的场次。`firstClose` 看首次掉落，`close` 看最后一次，均要求发生在维克那自己的回合且位于 5 尺内。`laterTurn` 只计在最后一次掉落与击昏之间再次开始腐烂命运选敌的情况。不能由这个字段推断还有未用动作。
- [验收程序](ritual_verify.py)重建可见成员、实际受击、合法候选、取骰、法术位、钟琴持有人、击昏和接手。[汇总程序](ritual_results.py)核对两边同一时刻的状态并生成[结果](../../docs/work-notes/attention-20261220/audit.json)。`scenes.csv.gz` 中每个种子、团队、计划、敌方行动与情报条件各一行。`before` 是只等原持有人，`won` 是允许接手，`hands` 是他人敲钟完成，`saved` 是新增完成。`death` 是有死亡的场次，`dead` 是死亡人次。`strict` 是严格对照的分母，零表示没跑这一项。`strictWon` 是严格对照确认完成的场次。
- `paired.csv` 同时保留全部出发、各队抵达和共同进场分母。只在共同进场中用原队减替补队，单列只在一边成功的记录。`effects.csv` 比较两种处理间的完成变化。原队变化和净增变化方向相反记为 `opposite`。净增本身越过零记为 `reversal`。两者独立。`history.csv` 接续前批的分类，新增行只表示已确认完成的变化。

## 4D 与 3E

4D 从成功整备开始走到工坊。不改变谁是已知施法者、重伤、距离、移动和法术的原有判断。七名追兵首次选目标时取一次，首发射线沿用这次选择，第二发再核实。[两组记录](../../docs/work-notes/attention-20261220/workshop.json)对照旧程序，用两套量距检验完整批次。不同程序的完整日志摘要包含不同的程序地址。未遇到平手的场次逐字段检查其他内容一致。进场前的情况与追击后的命令分别核对。未决目标保留上下界。

3E 用此前实际的十四级四人队、囚区与神殿。每条路线从头运行原程序、附加记录的原程序、独立取骰后保留旧偏向、独立取骰后去掉偏向。前两次核对结果完全一致。后两次只在偏向上有差别。目标以外的战斗机制沿用原程序，实际受击人改变时，后续反应和普通战斗骰仍可能随之改变。本轮只把选敌用的骰子独立出来。[记录](../../docs/work-notes/attention-20261220/temple.json)中 `partyChange`、`roundChange`、`scoreChange` 对照的是两种独立取骰的场次，每组只计一次。
