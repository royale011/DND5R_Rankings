# 剩余法术位与后续计算

[实测范围](../../docs/work-notes/2026-12-28-slot-tail.md) · [逐条查看](../../docs/work-notes/slot-tail-20261228/compare.html) · [两份余额](../../docs/work-notes/slot-tail-20261228/payments.csv)

同一个角色已经为同一效果付出不同环级的普通法术位。先核实施法、目标、成分、时间、触发和收益都一样。把两次实付分别保留，从这里开始检查下一次决策、反应或付款是否还会读到差异。一次检定或得分相同不足以证明可以共用。

[balances.py](balances.py) 比较两边各自能选的环级。一处决策可能只检查还有没有法术位，另一处要读具体环级或为后续行动留位。限定程序以外的读取不能擅自降为只问有无。入口核对同一队伍、可用手段、实际资源上限、时钟、控制策略、情报、已生效的效果和骰序。独立恢复、契约位、物品充能或更换持有人不在这里处理。该模块不接受任意旧角色直接作为新开场。

## 从仓库根目录核对公开文件

使用 Python 3.12 及 Node.js，准备项目指定的公开规则数据。以下核对不需要本机存档。

```bash
set -eu
lab="$PWD/tools/adventure_tail"
export PYTHONPATH="$lab:$PWD/tools/adventure_resume:$PWD/tools/adventure_branches:$PWD/tools/adventure_anchors:$PWD/tools/adventure_wait:$PWD/tools/adventure_exact:$PWD:$PWD/tests"
export DND5R_SOURCE_ONLY_ROSTER=1 PYTHONDONTWRITEBYTECODE=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 NODE_OPTIONS=--v8-pool-size=1 UV_THREADPOOL_SIZE=1
python3 -B "$lab/checks.py"
node tests/adventure-slot-tail.test.mjs
```

[门前的两个选择](gates_compare.py)只对原有 2E 黑门组的第一个节点生效。先在当前牧师的真实菜单中找到同一个目标、同一授予来源和除环级外完全相同的两个可选声明，再比较真实的后续。另一路径只读本来能获得的信息。所有历史版本、行动与收据另列。两边都要有合法的三环、四环选择，测不到另一边时照常保留原结果。没有把这种位置计为一次成功复用。

[twin.mjs](twin.mjs) 保留付款前的状态，单独生成另一份结算记录和之后的各次余额。读到改变的可选行动或具体余量、无法证明实际付费、缺少对应记录时，另一边回到独立执行。对照程序从头执行两种策略，再交换哪边先算，逐条比较回放、支出和终点。两把尺保留各自记录。

## 重做模拟

沿用上文环境和[已核对的本职程序包](../adventure_branches/README.md)。使用生成该版本的 Python 3.12、Node.js 和历史资料。入口只接受原有指纹，不接受不同法术表、控制程序或选择条件。执行器会在主盘预留 300 GiB 和 16 GiB 波动余量，另查临时空间。原版工作树和榜单不写入。每次用新目录，计时以本次实际测量为准。

```bash
base="$HOME/.cache/dnd5r-adventure/20261228-branch-pool-88c9d114"
work=$(mktemp -d /tmp/5r-slots-XXXXXXXX)
export TMPDIR="$work"
taskset -c 0-15 python3 -B "$lab/reproduce.py" "$base" "$work/gates"
python3 -B "$lab/checks.py" "$work/gates/report"
```

上例的核心编号限已核实的运行机。两次独立执行、两次交换先后后的返回都必须一致，检查时间不要求相同。公开记录不包含整套角色存档。
