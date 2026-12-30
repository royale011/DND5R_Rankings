# 2A、3A　复核跨配法和跨队伍的计算

[结果和边界](../../docs/work-notes/2026-12-28-scope.md) · [逐项证据](../../docs/work-notes/scope-20261228/) · [上次的决策与复用检查](../adventure_options/README.md)

本目录只给指定版本、题目、行动和计时条件的证据。未标定的职业和新机制不能套用已有分组。各组均保留 `rankEligible=false`。

## 复核保留的表格

在此提交的仓库根目录运行，使用 Python 3.12、Node.js 以及对应的项目子模块。

```bash
set -eu
lab="$PWD/tools/adventure_scope"
export PYTHONPATH="$lab:$PWD/tools/adventure_options:$PWD/tools/adventure_weapons:$PWD/tools/adventure_dispatch:$PWD/tools/adventure_resume:$PWD/tools/adventure_branches:$PWD/tools/adventure_anchors:$PWD/tools/adventure_wait:$PWD/tools/adventure_exact:$PWD:$PWD/tests"
export DND5R_SOURCE_ONLY_ROSTER=1 PYTHONDONTWRITEBYTECODE=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 UV_THREADPOOL_SIZE=1 NODE_OPTIONS=--v8-pool-size=1
python3 -B "$lab/scope_checks.py"
```

- [briefing.py](briefing.py) 从同级人物卡提取本次问题需要的支援承诺。先合并同一角色能作出同样声明的配法，再乘各自原有的份额。另跑全部独立组合验算，检查覆盖每种三人组合。它只提出留位或分队的选择，不能代表战斗、命中、救援或送达。
- [dependencies.py](dependencies.py) 为已接入的行动保留整队输入、分工、每名角色的能力值、装备和实际可用的法术来源。3A 还保留持图角色的原身份，2A 保留火球术的授权差异。只按当前行动会读取的内容分组。未绑定的准备清单仍归各自角色。新增一种法术的用法或改变队友会读到的条件时要重审。不能从这份记录推断其他法术无用。
- [schedule.py](schedule.py) 先核验运行包和人物组合。按本职记录进行的[计时选择](../adventure_options/policy_costs.py)不能批准额外复用。每个开局保留两批的区分。2A 用同一量距、同一批次的相邻开局，普通队与替补队一起比较。3A 固定布防与出发条件，按可选配法中两套不同的魔契师比较，同路和分路都算。交错安排两种执行方法。每组分别用进程的实际占用秒数除以代表的位置数。四组都更快且扣除波动后仍值得才合并余下工作。
- [observations.py](observations.py) 和 [reconcile.py](reconcile.py) 逐次核对独立重放。先还原每名角色自己的准备、来源标记、余量和结果，完成后再打开独立结果核对。现场记录只共用已经验证的数值经过。支付、原始事件凭据和物品操作的授权不能转给另一个角色。
- [seat.mjs](seat.mjs) 将未实现的候选说明从决策经过中分离。3A 对比行动、经过、地形状态、治疗提议、付款与事件计数，另存完整观察摘要。2A 还核对初段、末段、移动和各次受伤。若要从中途恢复，需要另外核验整个可继续的现场。这些结果只支持本次观察终点。
- [fire.py](fire.py) 和 [contrasts.py](contrasts.py) 另测法术、材料包、分工和留位。法术必须有实际授予和支付记录，按当时已见目标、友方、地形与有效距离选择区域。另核范围内每个受影响对象及各自豁免。只有另发材料包的对照才给第三位队员增加这件物品。
- [meeting.py](meeting.py) 对照两份初始计划在营地实际得到的部署。没有听到消息、没有资源、双方分工不同或初始条件变化，保留分别执行的结果。[fold.py](fold.py) 在这批已经验证的条件下实际合并后续，保留个人的计划、行为和支出。每份返回都要独立比对。
- [margins.py](margins.py) 分开计算参评队、替补队及其差。累计登记只加合并开局后的四项，两批分别保留作复核。不能把同一批开局的重复比较视为互相独立。

## 重做独立执行与计时

需要可用的 16 个物理核心，以及[前次保留的运行包](../adventure_branches/README.md)。下面的临时目录用于重建可派发的实体运行包和逐项回放，放在同步目录外。正式保留 300 GiB，另有 16 GiB 余量和独立临时空间。保持一次只跑一个密集计算任务。重新计时不要求得到完全一样的秒数或选路。

```bash
work=$(mktemp -d /tmp/5r-shared-XXXXXXXX)
export TMPDIR="$work"
cache="$HOME/.cache/dnd5r-adventure/20261228-branch-pool-88c9d114"
program="$work/runtime"
PYTHONPATH="$PWD:$PWD/tests" python3 -B "$lab/briefing.py" "$work/signals.json"
python3 -B "$lab/prepare_scope.py" "$work/five" 5
python3 -B "$lab/prepare_scope.py" "$work/eleven" 11
python3 -B "$lab/exercise.py" setup "$cache" "$work" "$program"
python3 -B "$lab/openings.py" "$cache" "$program" "$work/cleanEntries"
python3 -B "$lab/openings.py" "$cache" "$program" "$work/reports" "$work/cleanEntries"

python3 -B "$lab/batch.py" "$cache" "$program" "$work/town" 2A brief 8
python3 -B "$lab/batch.py" "$cache" "$program" "$work/road" 3A team 4
python3 -B "$lab/observations.py" "$work" "$cache" town 2A
python3 -B "$lab/observations.py" "$work" "$cache" road 3A
python3 -B "$lab/geometry.py" "$work" "$work/distances.json"

python3 -B "$lab/schedule.py" "$cache" "$program" "$work" "$work/auto2" 2A
python3 -B "$lab/schedule.py" "$cache" "$program" "$work" "$work/auto3" 3A
python3 -B "$lab/controls.py" "$cache" "$work/controls" "$program"
python3 -B "$lab/reconcile.py" "$work" "$cache" 2A
python3 -B "$lab/reconcile.py" "$work" "$cache" 3A
python3 -B "$lab/contrasts.py" "$cache" "$work"
python3 -B "$lab/meeting.py" "$cache" "$work" "$program"
python3 -B "$lab/fold.py" "$cache" "$program" "$work" "$work/late"
python3 -B "$lab/earlier.py" "$cache" "$work"
python3 -B "$lab/priority.py" "$cache" "$work"
python3 -B "$lab/publish.py" "$work" "$work/output"
python3 -B "$lab/scope_checks.py" "$work/output"
```

未通过的批次不能纳入计时或成绩。发现执行差异时先停用该处复用，定位候选遗漏、行动、支出、人员、记录或未决状态的区别。查到严重距离或范围矛盾时按[全批量距约定](../../strength/adventure/grid.md)处理。即使最后交付一致，也不能省去这些检查。

## 资料格式

压缩的逐位置记录按开局编号和四个原始配法编号排列。每行依次保留开局、配法、数值经过摘要、个人场次摘要、个人资料与未绑定选项摘要、分项记录、实际选择与动作计数、支付摘要和终点人员状态摘要。各人自己的资料和未实现说明不会被别人的值覆盖。两种执行计时保持原有顺序和计数。压缩表不含完整战役脚本、原书正文或权限凭据。
