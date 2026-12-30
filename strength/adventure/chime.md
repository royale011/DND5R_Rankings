# 重放放逐钟琴和传奇抗性

[规则取舍和实测](../../docs/work-notes/2026-12-20-chime.md) · [切换同一批开场](../../docs/weight-preview/chime.html) · [规则与运行指纹](chime_sources.json) · [验收清单](../../docs/work-notes/chime-20261220/audit.json)

[后续复核](veor.md)沿用本批原始数据，另测预判、禁疗、队员伤亡和同距择敌。第 11 章采用指定目标触发结局，严格口径保留为对照。

本次保留旧执行包，另建按内容核对的版本。19 级由 [continuity_late](continuity_late.py) 接续，20 级从 [dismantle](dismantle.md) 的独立印记城起点出发。不同等级没有统一角色阵容，不能直接合并结果。

## 检查已签收的表格

在仓库根目录运行，使用项目固定的子模块与环境。

```bash
export PYTHONDONTWRITEBYTECODE=1 DND5R_SOURCE_ONLY_ROSTER=1 PYTHONPATH="$PWD:$PWD/tests"
python -B -m unittest test_chime test_continuity test_adventure_dismantle test_adventure_reseal test_adventure_grid
node --v8-pool-size=1 tests/adventure-chime.test.mjs
python -B -m strength.chime_view
python -B -m strength.continuity_view
python -B tools/build_review_skill_bundles.py --check
```

## 从人物出发

运行目录放在同步目录外，原文对象和执行包不入库。下例每次只用一颗物理核心。并行时工作进程数不超过可用物理核心数和 16，场景程序由项目的物理核心调度器执行。各批按下列顺序运行。每个输出目录第一次运行前均须不存在。

```bash
set -eu
export PYTHONDONTWRITEBYTECODE=1 DND5R_SOURCE_ONLY_ROSTER=1 PYTHONPATH="$PWD:$PWD/tests"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 UV_THREADPOOL_SIZE=1 NODE_OPTIONS=--v8-pool-size=1
w=$(mktemp -d /tmp/5r-chime.XXXXXXXX)
p="$w/assembled"
n=1
python -B -m strength.adventure.chime_baseline "$p" "$w/base" "$n"
python -B -m strength.adventure.chime_pressure "$p" "$w/pressure" "$n"
python -B -m strength.adventure.chime_confirm "$p" "$w/confirm" "$n"
python -B -m strength.adventure.chime_knock "$p" "$w/knock" "$n"
python -B -m strength.adventure.chime_boundary "$w" "$n"
python -B -m strength.adventure.chime_final_save "$p" "$w/form" "$n"
python -B -m strength.adventure.chime_supply "$p" "$w/supply" "$n"
python -B -m strength.adventure.chime_kas "$w/ksrc" "$w/kas" "$n"
python -B -m strength.adventure.chime_wait "$w/ksrc" "$w/kas" "$w/compare" "$n"
python -B -m strength.adventure.chime_checks "$w/ksrc" "$w/kas" "$w/alt" "$n"
python -B -m strength.adventure.chime_report "$w" "$w/result"
diff -qr "$w/result" docs/work-notes/chime-20261220
```

## 指标和使用边界

- `base` 复现原始骰序，先跑严格规则。每个开场有六种探索顺序。后续 `pressure` 给中央室各轮、行动者、意图和骰种分别取骰。它与原始骰序的变化不能直接归因于策略。`confirm` 另取两批新种子，每个只用一种顺序。比较同一打法的两种裁定时，按全部条件逐条配对。
- `knock` 用真实的近战伤害和昏迷状态。先手、预见术、延后进入与高环位实际支付均可查。`form` 的蛙形只在目标仍昏迷、真实生命为 1、变形术仍有专注和临时生命的条件下使用。传奇抗性暂不在新形态的数据中，原来剩下的一次没有记成已花掉。`supply` 比较不同充能和付款顺序，只执行严格口径。
- `ritual.csv` 的 `n` 是所有出发，`entered` 是进入中央室一段的记录，`paid` 是钟琴已经使用，`weak` 是支付时目标剩 1 至 50 点生命，`resisted` 是符合该条件后被传奇抗性挡下，`empty` 是此前已耗尽五次抗性。`limit` 是观察截止。只查 `won` 会漏掉尚未确认的结果。`seeds.csv` 保留真正成功的开场编号。
- `outcomes.csv.gz` 收录 18,336 条 20 级条件记录。探索顺序、是否公开 HP、战术与规则分支会重用开场。两套口径都执行的有 8,160 对，其余为严格规则的资源和变形试算。不能把出现频次解释为实桌比例。`details.csv.gz` 记录严格组进场后的付款和豁免。`activation.csv.gz` 逐条核实结局不同的现场，后续伤害另记。
- `steal.csv` 和 `carriers.csv.gz` 取自 3,072 条 19 级记录。比较不同的持有人、升级、近战处置和防御。`other` 是对应的未使用钟琴分支，`extra` 和 `minus` 分开记一边独有的成果。除持钟不使用的基准外，另有 2,304 条实际不敲对照。`pairing.csv.gz` 保留配对指纹和前置法术。
- `crossing.csv` 对三种持钟选择分别做 18 级两套量距的前段，沿用[整批回退](grid.md)。核对交接状态和时间完全相同后才共用后段。后面的室内交锋采用已有的局部直线距离，没有借此核验整张地图。`clocks.csv` 只说明哪些条件能确认钟琴已经恢复，没有给两个等级安排同一个虚构的黎明。
- 这些对照都标为 `rankEligible=false`。按规则消耗与按章节确认胜利分别保留，本轮没有改变主评分、占比或总榜。
