# 复核策略变化和计算成本

[四项对照的解读](../../docs/work-notes/2026-12-28-options.md) · [统计表和验收记录](../../docs/work-notes/options-20261228/)

只处理已核实的指定行动。3A 先检查移动前后的治疗、实际移动和付款，4C 检查主谈人、帮助的时机和灵能消耗。2D 按旧条件比较程序执行。巨像保留每个同伴组合、各自的开局、两种量距、两种取件方案和逐人撤离。这里不改排名。

## 离线核验

从仓库根目录使用 Python 3.12。第一组检查只读公开记录，无须私有数据或运行包。

```bash
set -eu
X="$PWD/tools/adventure_options"
H="$PWD/tools/adventure_wait"
export PYTHONPATH="$X:$PWD/tools/adventure_weapons:$PWD/tools/adventure_dispatch:$PWD/tools/adventure_resume:$PWD/tools/adventure_branches:$PWD/tools/adventure_anchors:$H:$PWD/tools/adventure_exact:$PWD:$PWD/tests"
export DND5R_SOURCE_ONLY_ROSTER=1 PYTHONDONTWRITEBYTECODE=1
export UV_THREADPOOL_SIZE=1 NODE_OPTIONS=--v8-pool-size=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python3 -B "$X/tests_options.py"
```

[receipts.py](receipts.py) 检查各条件的分母、骰面、资源支付和实际交付，回读[此前巨像的记录](../../docs/work-notes/ability-review-20261226/openings.jsonl.xz)，逐人核对脱险与死亡。文件清单中的哈希用于发现意外变化。摘要和统计表不能还原现场。

## 新增或更新一个子职

先审阅新能力。标明它能在哪一步改变决策。规则更新还需要核对本职、其他资源和队友是否一起受影响。不能认定无关时，重算受影响的部分。即使沿用旧地图，也要重查当前门、站位、视线、反应、剩余移动和斜步费用。

[policy_costs.py](policy_costs.py) 只接收适用范围、可能节省的位置数和耗时。它不读分数，不提供复用许可。调用者先检查版本、输入和全部可能受影响的行为，再在每处真正复用时检查所依赖的值。比如新能力改变了选武器的时机，只有命中后效果的证据不能覆盖出手前的选择。

- 缺少可信输入或存在未覆盖的触发点时，取消整段跳过。缺失的行动另列待接入。不能拿旧执行器独立跑两次代替补上该行动。
- 已有可靠计时时可沿用[分题估价](../adventure_dispatch/tariff.py)。首次遇到某类变化时，可用本来就要执行的开局校准。当前试验只接受两批各 286 组、每组 16 个位置的布局。其他任务须按其独立开局重新确定分组。
- `pilot` 从两批各取 64 组。按本职可省工作量就近配对，交错安排直接执行与检查复用。四轮各有 16 组直接执行和 16 组检查复用，结果一律保留。余下 444 组只执行选定方法。没有可省的位置便直接跑，无需校准。
- `choose` 比较四轮每个开局的平均进程 CPU 时间。用两组时间与配对差各自的中位绝对偏差取最大值，扣除这部分波动和尚未支付的固定成本。试验默认四轮都快才选查表。允许三轮支持的旧试验可用 `unanimous=False` 重放。这个门槛尚需在不同任务上核实，不能当成固定的玩家倾向或通用统计置信标准。
- 计时不能决定结果是否相同。受控测试把首次选路与事后独立结果核对分开。新能力没有对应的实现时不签发正式结论。

## 从现场重放

另需 Linux、16 个物理核心、Node.js、g++、相应子模块及[已核验的本职运行包](../adventure_branches/README.md)。在同一终端接上前面的环境。修改成自己的外部缓存路径。所有可重建的大文件放在独立临时目录，计时按顺序执行。若输入版本不符，先恢复对应输入。重跑时用新目录，避免把旧表当新结果。

```bash
export F="$HOME/.cache/dnd5r-adventure/20261228-branch-pool-88c9d114"
export J=$(mktemp -d /tmp/5r-options-XXXXXXXX)
export TMPDIR="$J"
crew="$HOME/.cache/dnd5r-adventure/20261227-cleric-7dcd4f70/crew13"
cp -R "$crew" "$J/roles"
python3 -B - <<'PY'
import os,library,branch,play,ledger,matrix,review
from pathlib import Path
j=Path(os.environ["J"]);f=Path(os.environ["F"])
ledger.check_space(j,1<<30)
refs,gold=review.index(review.load(review.DEST))
for day in ("3A","4C"):
 table,slots=library.validate(f,day,branch.CACHE)
 for mode in ('parent','team','fixed','orders'):
    target=j/'direct'/day/mode
    jobs=list(matrix.tests(table,day,mode))
    play.exercise(f,target,jobs)
    for i,m,k in jobs:
        z=play.data(ledger.file(target,i,m,k)); t=gold[i,m,k]
        assert ledger.identify(z)==t[0] and z['journal']==t[1]
 print("verified",day,flush=True)
PY
python3 -B "$X/junction.py" "$F" "$J/jct" setup
for k in reach early end original;do
for mode in team fixed parent orders;do python3 -B "$X/junction.py" "$F" "$J/jct" cold "$k" "$mode"; done
for mode in team fixed;do python3 -B "$X/junction.py" "$F" "$J/jct" checked "$k" "$mode"; done
for stage in mapped reverse;do python3 -B "$X/junction.py" "$F" "$J/jct" "$stage" "$k" team;done
done
for k in original reach; do python3 -B "$X/junction.py" "$F" "$J/jct" plain "$k" team;done

python3 -B "$X/bridgecheck.py" "$F" "$J/bridge" setup
for mode in parent orders fixed team; do
  python3 -B "$X/bridgecheck.py" "$F" "$J/bridge" "$mode" support share
done
for mode in parent orders team; do
  python3 -B "$X/bridgecheck.py" "$F" "$J/bridge" "$mode" support direct
done
python3 -B "$X/bridgecheck.py" "$F" "$J/bridge" team support reverse
for part in share reverse; do
  python3 -B "$X/bridgecheck.py" "$F" "$J/bridge" team alone "$part"
done

mkdir "$J/bay"
python3 -B -c 'import sys; from pathlib import Path; from strength.adventure.storm_cove_edition import build; build(Path(sys.argv[1]))' "$J/bay"
python3 -B "$H/entire.py" "$J/bay" "$J/sea" trial
for mode in build fast check prior back pool pool-back pool-prior; do
  python3 -B "$X/tide.py" "$J/bay" "$J/tide" "$J/sea" "$mode"
done

python3 -B "$X/halls.py" "$J/roles" "$J/hall" cold,fast,audit,hold,hold-cold,full
python3 -B "$X/receipts.py" "$J" "$J/report"
python3 -B "$X/tests_options.py" "$J/report"
```

3A 既有对照和 4C 未协助组先同原始记录比较。3A 的 `checked` 逐次核对地图答案，`plain` 连等待回合也独立执行。4C 的 `direct` 完整重跑谈价和过境。`tide.py` 的 `check` 在简略观察时再次查询完整状态，`pool-prior` 只改每个进程处理的数量。巨像另逐次核对寻路与两条出口的现场隔离。量距问题依[整批回退约定](../../strength/adventure/grid.md)处理，普通执行差异先停用加速路径。
