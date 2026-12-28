# 复算四个冒险日中的职业差异

[对照结论](../../docs/work-notes/2026-12-28-changes.md) · [离线比较页](../../docs/work-notes/changes-20261228/compare.html) · [原始核对摘要](../../docs/work-notes/changes-20261228/index.json)

这里是有限场景的试验。只验证已经登记的能力、输入、分工、可用资源和现行策略。程序不接受任意子职的直接替换，也不写入榜单。将某种新能力加入计算之前，要核对它能够影响的计划、分工、付款、时限、角色信息和队友行动。即使最后没用，也要检查它是否曾改变选择。

## 核对公开结果

从仓库根目录运行。使用项目锁定的规则数据、Python 3.12 和 Node.js。以下命令不需要本机保存的战役档案。

```bash
set -eu
lab="$PWD/tools/adventure_branches"
export PYTHONPATH="$lab:$PWD/tools/adventure_anchors:$PWD/tools/adventure_wait:$PWD/tools/adventure_exact:$PWD:$PWD/tests"
export DND5R_SOURCE_ONLY_ROSTER=1 PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NODE_OPTIONS=--v8-pool-size=1 UV_THREADPOOL_SIZE=1
python3 -B "$lab/checks.py"
node tests/adventure-early-choices.test.mjs
```

[review.py](review.py) 会核对程序、规则对象、每个条件的顺序与权重、完整回放和复用之间的摘要、时钟与统计表。验收摘要不包含可以拿来继续扮演的角色现场。已知条件不同或没有完整证据时，不能把空记录解释为没有机会。

## 从本职预计算到子职请求

- [assemble.py](assemble.py) 和 [drivers.py](drivers.py) 从已验证的原程序生成独立副本。在模拟的控制端使用 [choice.mjs](choice.mjs) 比较决定，主持端按实际情况复查并付款。每一场独立初始化。调整部署要先听到向导的消息。灵能补骰要先确认失败。用低环治疗时同时检查两项施法提议和自身余额。
- [ledger.py](ledger.py) 为两种本职打法各保存返回和作决定时检查过的条件。只有全程均能证明没有出现相关分歧时，才可以复用。若能沿用新分工下本职的结果，也保留它和原本职结果的差别。校验绑定程序、输入、环境、规则、运行时和原始档案。缺少证明或对象已经改变时拒读。未知子职要先补能力，不能只改名字。
- [resolve.py](resolve.py) 逐位置读回完整返回，给没有使用过的新资源保留其自身的余额，核对原始轨迹、付款与结果。新出现的分歧通常要从头重跑。这里没有把任意一次战斗中的摘要反序列化为活动角色。
- [settled.py](settled.py) 只对谈价后的封闭流程复用，逐人核对实际过境、守卫安全和接收记录。保留每次自己的代表、报价、骰面与资源。后续若再次掷骰或出现不同权利，重新核对整个条件。
- [gates.py](gates.py) 逐条跟踪后续条件是否被读取。任一被读取的值不同就分开跑。原始输入和回放结果分开保存。改变治疗导致警戒降低时，只在已验证的九级第 12 个开局重建较低警戒的巡逻。查证未覆盖的增援种类须停下核对。另测[一批独立开局](fresh.py)，不从中挑选成绩。
- [balance.py](balance.py) 只按本职的计算量分组。不同程序与两种量距分开调度。不得向玩家策略传递字节数、计算时长或另一组结局。等价检查失败，按原执行路径复查。若确定是几何规则冲突，执行原有的整批回退。

## 从原始材料重算

需要 Linux、16 个物理核心、Zstandard、递归检出的项目子模块和既有案例的输入档案。用仓库和同步目录之外的工作目录。整个过程保留原有版本，不要将临时产物复制进仓库。每次运行选择新目录，按以下顺序执行。计时复核对主机负载敏感，新跑的秒数与摘要可以不同。

```bash
work=$(mktemp -d /tmp/5r-branches-XXXXXXXX)
export TMPDIR="$work"
sourcefile="$HOME/.cache/dnd5r-adventure/20261223-triboar/trials.tar.zst"
python3 -B "$lab/run.py" "$work" setup "$sourcefile"
for phase in direct store call resources gates balance report; do
  python3 -B "$lab/run.py" "$work" "$phase"
done
python3 -B "$lab/review.py" "$work/summary"
```

没有对应的 2A 本地档案时，可从[守城的历史运行流程](../../strength/adventure/triboar-duty.md)重建 `s1` 和 `s5`，保留在 `$work/cases/2A`，将 `sourcefile` 变量设为该目录的绝对路径。仍需要相应的历史输入。旧程序、提交或数据变化时，先检查它们与当前任务的对应关系。

## 留存可以再用的本职记录

只保留复用必需的版本和本职两种分工。请先完成直接回放及上述核对。保存命令打印版本对应的清单摘要。读取时使用当时留存的摘要，并复查源程序及每个数据块。下例为同一台机器上的本机缓存，不能把它冒充普适的人物卡或启动跨版本重算。

```bash
cache="$HOME/.cache/dnd5r-adventure/branches-$(date +%Y%m%d-%H%M%S)"
python3 -B "$lab/library.py" save "$work" "$work/fast" "$cache"
```

`library.py run` 接受缓存位置、建表时的清单摘要、测试名称和全新的输出目录。默认使用公开验收记录。若重建了另一组已验证的材料，可在最后传入对应的 `summary` 目录。测试名称可用 `3A`、`4C`、`2A`、`2E`、`doors`，最后两项分别指床边和先前的两批黑门记录。以下命令针对这次实测留存的版本。

```bash
cache="$HOME/.cache/dnd5r-adventure/20261228-branch-pool-88c9d114"
pin="88c9d11442af37da51f9f1ac3e32b8f71285f67d4abd6b0a1cd72f752b847df1"
runroot=$(mktemp -d /tmp/5r-one-XXXXXXXX)
export TMPDIR="$runroot"
python3 -B "$lab/library.py" run "$cache" "$pin" 3A "$runroot/road"
```

这里的“单篇请求”只指已登记队伍和特定能力。2A 的计时对照不重新计算替补，读档指令还会核对替补的返回。四个案例不能相加当作同一人物的用时。
