# 复算 1A 的三层比较

[工作记录](../../docs/work-notes/2026-12-21-junction.md) · [交互对照](../../docs/weight-preview/junction.html) · [证据](../../docs/work-notes/junction-20261221/evidence.json)

本次使用[上一轮的一车任务](wagon.md)。按相同开场对照法师队和同级普通替补，二者都带牧师、魔契师、游荡者。位置、伤情、正在发生的威胁和已付费的带路承诺分开。有关消息与原文的对应见[来源指纹](junction_sources.json)。

## 从选择到结果

1. [采集路口状态](junction_observe.js.inc)时尚未开始休息。每名成员报告自己的行动能力、伤势、剩余生命骰、法术位、医疗包和能否合法支付治愈真言。口供只能给出已取得的消息。现场决策不读敌人生命、未来骰面、分值或成功路线。
2. [选择流程](junction.mjs)先决定直接出发、先交货或短休一次。如果选择短休，才允许读取同一队实际恢复后的状态，再决定追击或路口过夜。[观察记录](../../docs/work-notes/junction-20261221/observations.csv.gz)为核对两阶段决策保留了休息前后两次读取。每场还遮去位置重算选择。伤势和迫近危险两个额外消息只作对照。
3. 复用前先核实开场、人员、原始程序和声明的动作。相同的出发状态才能沿用同一路线。补齐[另一队没选的顺序](junction_matched.py)，让双方都有实际重放。直接追击只在至少一条预先定义的决策规则会选它时执行，不推广为完整的固定路线。
4. [坑底救援](junction_pit.py)在不短休直接出发后发生伤势变化时触发。基于实际下降、稳定、自然苏醒和剩余生命骰继续。延后一轮用同一危险的独立事件检验。[单人绳套](junction_snare.py)按出发人数筛选，不按是否会触发机关筛选。
5. [休息地点核对](junction_clock.py)按实际所在位置记录生命骰。在路口沿用原取值，坑底和人质洞分别记录每个人在当地掷了几次。只要有后续短休就重放，不能只挑有伤亡或成功的路线。对照先短休再过夜和只过夜，核实两组人物资源、进洞交锋、后续恢复和最终状态一致。原始开场与用于定位误差的旧读数均不可冒充正式成绩。
6. [H2 计算](junction_post.py)按原装备对先行者隐匿逐项枚举。先求全组最低总值的分布，再按这个共同难度算三名守卫各自的察觉结果。在相同突袭状态下，两只普通地精共用先攻，地精老大另掷。后队可立即介入与只有前队可以行动是两种时机边界，不能推断实际射程和有效伤害。

## 表和单位

[各队](../../docs/work-notes/junction-20261221/teams.csv)与[同场比较](../../docs/work-notes/junction-20261221/paired.csv)按等级、量距和批次分开。`square` 固定斜格五尺，`alternating` 交替五尺、十尺。`c`、`d` 为两批 128 个开场，`all` 为合并的 256 场。`full` 是法师队，`ref` 是普通替补队。整批按同一套量距完成。若固定五尺不自洽，须整批检查交替步，不能按结果选择。

| 代号 | 条件 |
| --- | --- |
| deliver、pursue | 先交货过夜后折返，或先短休后当天追踪 |
| camp、regroup、unled | 路口长休、先短休再在路口长休、短休后不接受带路 |
| regular、cautious、urgent | 常规、保守、激进 |
| unknown、injury、immediate | 伤情未知、另有伤势消息、另有迫近危险的可靠证据 |
| news、signs | 之前的口供触发与口供或拖痕触发对照 |
| direct、lost | 立即出发，或官道战败而未能作下一项决定 |

确认交货每场记 3 个单位，确认送回人质记 1 个单位。`total` 为合计，`uncertain` 保留仍未解决的份额。将同一批差值乘 25 再除开场数，得到百分点。生还、伤亡和时间不再另加分。[逐场清单](../../docs/work-notes/junction-20261221/runs.csv.gz)的 `model` 是决策条件，`plan` 是实际行动顺序，`execution` 是对应完整记录的指纹。

[顺序互换](../../docs/work-notes/junction-20261221/partition.csv)里，`observed` 是各自选择时的差额，`fullOrder` 与 `refOrder` 是都执行其中一队顺序时的差额。双方都未能继续或只有一队得以继续时，仅保留已经发生的差异。两种同序差额之和记作 `role2`，用两倍的实际差额减去它得到 `choice2`。两个字段均要先除以二才还原单位。两者之和严格等于两倍实际差额。这项对称拆分用来找原因，不表示两条路线的采用概率。

[前后变化](../../docs/work-notes/junction-20261221/changes.csv)的 `direction` 只描述已确认部分。`withOpen` 还会考虑各自未决的影响，共用完全相同的执行记录时不强行拉开两次未知结局。其余新建的表和校验见[工作记录](../../docs/work-notes/2026-12-21-junction.md)。

## 重建

在[送货复算](wagon.md)的基础上沿用相同版本、外部缓存路径、环境变量和函数。指定物理核心数 `n`。所有运行包及临时副本都放到同步目录外。第一次运行使用空的输出目录。

```bash
mkdir -p "$w/junction"
run_adventure_module junction_runs "$w/wagon/return3" "$w/junction/day" "$n"
run_adventure_module junction_pit "$w/junction/day" "$n"
run_adventure_module junction_matched "$w/junction/day" "$n"
run_adventure_module junction_clock "$w/wagon" "$w/junction/day" "$w/junction/clock" "$n"
run_adventure_module junction_snare "$w/wagon/survivors" "$w/junction/rope" "$n"
run_adventure_module junction_report "$w/wagon" "$w/junction/day" "$w/junction/rope" "$w/junction/clock" "$w/junction/result"
run_adventure_module junction_post "$w/wagon/return3" "$w/junction/result"
diff -qr "$w/junction/result" docs/work-notes/junction-20261221
```

只核对现有文件时在仓库根目录执行以下命令。

```bash
export DND5R_SOURCE_ONLY_ROSTER=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD:$PWD/tests"
python -B -m unittest test_junction test_wagon test_captive test_well test_adventure_grid
node --v8-pool-size=1 tests/adventure-junction.test.mjs
python -B -m strength.junction_view
python -B tools/build_review_skill_bundles.py --check
```
