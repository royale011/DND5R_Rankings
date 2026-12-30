# 固定同伴时的执行成本

[测量结果和适用条件](../../docs/work-notes/2026-12-28-costs.md) · [逐项计时](../../docs/work-notes/costs-20261228/timing.csv) · [两项戏法修正](../../docs/work-notes/costs-20261228/weights.csv)

这里是两道冒险日的计算验证。每场仍按实际选择、支付、消耗的时间与行动顺序推进。只比较已经接入的行动。另加队友、法术、装备、抗性、预留决策或情报来源，都需要重审最早受影响的步骤。所有表格均不得用于发布分数。

## 离线复核

在仓库根目录运行。使用 Python 3.12 和 Node.js，持久结果无需重建临时运行包。

```bash
set -eu
lab="$PWD/tools/adventure_costs"
old="$PWD/tools/adventure_scope"
export PYTHONPATH="$lab:$old:$PWD/tools/adventure_options:$PWD/tools/adventure_weapons:$PWD/tools/adventure_dispatch:$PWD/tools/adventure_resume:$PWD/tools/adventure_branches:$PWD/tools/adventure_anchors:$PWD/tools/adventure_wait:$PWD/tools/adventure_exact:$PWD:$PWD/tests"
export DND5R_SOURCE_ONLY_ROSTER=1 PYTHONDONTWRITEBYTECODE=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 UV_THREADPOOL_SIZE=1 NODE_OPTIONS=--v8-pool-size=1
python3 -B "$lab/checks.py"
```

- [evidence.py](evidence.py) 用先前的独立回执、这次修正的 3,840 条回执、固定配法记录、两套量距与分段计时重建表格。压缩记录保留观察值、签名和摘要。保存时已经逐一比较解压后的输出。离线复核能重建统计，查阅原始事件需要重新执行。
- [bench.py](bench.py) 只接收已核对的起点和程序，在新运行包里使用人物卡上的感知或魅力调整值。[change.py](change.py) 和 [assess.py](assess.py) 单独检查受影响的其他组合，保留此前已核实且未受影响的组合。更换人物卡后要重新求受影响范围。
- [boost.py](boost.py) 对两题分别处理。同一条连续行动中，世界推进、交接物品或退出时清除临时现场。只有程序自身递归锁定、仍与上次记录相同的对象可以命中。3A 每份事件在 `session.mjs` 的 `#emit` 内经 `data` 递归规范化和冻结。[digest.inc](digest.inc) 只在同一场内、共同前段的每个事件仍是同一对象时接续摘要。不会用外部的浅冻结对象作授权。
- 法术描述按角色和施法途径暂存。仅普通法术位的固定施法要求可以复读。实际能否施法、付款、触发、空手与材料、持有者、剩余法术位每次另查。核对模式重取现场、描述与库存，按值断言。不允许绕过授权。
- [continuation.py](continuation.py) 只给已验证的固定队伍合并 3A 当前用到的动作。先核对可用选项，独立开出六套准备清单。核实营地分工、旧情报、支援承诺及两套请求的其他条件，再保留每位当事人的计划、未覆盖清单和实际余量。供比较的是规定观察终点的返回值。不能把它当成另一人的授权或任意中途存档。
- [challenge.py](challenge.py) 一次分别运行两条敌军路线，另一次接续营地以后的经过，逐项核对。2A 则在具有明确来源的两套配法中加入火球术。失败、输入变化或缺失时停止采用相关试验数据，回到独立执行。既有两条路径如果都没有接入能力，不能相互证明这项能力无效。
- [profile_run.py](profile_run.py) 另开八个采样任务，按 300 微秒的请求间隔记录调用栈。[hotspots.py](hotspots.py) 按从栈顶向下首次能识别的工作归类。保留每组样本数，未识别、空闲与回收归在运行环境。不从不同运行的百分比相减推算省了多少秒。
- 计时列 `wallSeconds` 是并行作业经过的时间，`setupSeconds` 是该次派工前的核对和编排。四列 `Worker` 在进程内分别累加开场、执行、整理返回、压缩与写入秒数，包含进程内等待。不能把累加值当成墙钟时间。两套规则先独立查量距，按[项目约定](../../strength/adventure/grid.md)整批处理。

## 完整重放

在上面的环境中，另需对应版本的原始子模块、[已核实的起点缓存](../adventure_branches/README.md)和 16 个物理核心。用同步盘以外的新目录，保留 300 GiB 磁盘及额外余量。以下顺序逐项运行，不与其他密集任务叠加。脚本核对原始来源及运行包，禁止复用混合版本。

```bash
work=$(mktemp -d /tmp/5r-costs-XXXXXXXX)
export TMPDIR="$work"
cache="$HOME/.cache/dnd5r-adventure/20261228-branch-pool-88c9d114"
python3 -B "$old/prepare_scope.py" "$work/five" 5
python3 -B "$old/prepare_scope.py" "$work/eleven" 11
python3 -B "$old/exercise.py" setup "$cache" "$work" "$work/runtime"
python3 -B "$lab/bench.py" setup "$cache" "$work/runtime" "$work/clean"
python3 -B "$lab/boost.py" "$cache" "$work/runtime" "$work/b3"
for day in 2A 3A
do
  python3 -B "$lab/bench.py" run "$cache" "$work/clean" "$work/ref-$day" "$day" Cleric
  python3 -B "$lab/bench.py" run "$cache" "$work/b3" "$work/quick-$day" "$day" Cleric
  OBSERVE_COSTS=check python3 -B "$lab/bench.py" reverse "$cache" "$work/b3" "$work/check-$day" "$day" Cleric
done
python3 -B "$lab/change.py" "$cache" "$work/clean" "$work/revised"
python3 -B "$lab/assess.py" "$work" "$cache"
python3 -B "$lab/profile_run.py" "$cache" "$work/clean" "$work/proper"
python3 -B "$lab/profile_run.py" "$cache" "$work/b3" "$work/sampled"
python3 -B "$lab/challenge.py" stress "$work" "$cache"
python3 -B "$lab/challenge.py" cross "$work" "$cache"
python3 -B "$lab/evidence.py" collect "$work" "$cache" "$work/receipt"
python3 -B "$lab/checks.py" "$work/receipt"
```

完整重放要求相同条件下的事件、个人收支和结果可核对。秒数与运行时采样会随当时的系统而变。请让新证据与旧证据分别存放。
