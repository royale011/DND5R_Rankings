# 让原日程、规则修正和题目改写各自留下证据

[读结论和限制](../../docs/work-notes/2026-12-29-panel.md) · [逐阶对照](../../docs/work-notes/panel-20261229/stages.csv) · [原始决策位置](../../docs/work-notes/panel-20261229/calendar.csv.xz)

这里只在公开旧版二十个日程上做同条件重放。另有四处接入新场景的局部检查，以及两处解释异常读数的单题复核。没有用这些局部检查替换完整的任务结果。程序不更新正式发布、网站或档位基准。

## 小规模验收

在仓库根目录使用 Python 3.12 和 Node.js。只检查已提交的结果，无需大型运行库。

```bash
python3 -B -m unittest discover -s tests -p 'test_adventure_panel.py' -v
```

测试在独立 Python 进程里加载这些脚本，核对旧版逐日数值、两种配法的份额、重复或缺失的开局、两队变化的方向、旧档线、单人交涉的骰面和支付、全体接收记录、轮换人数与等待回合。所有表中的诊断数均不得直接进入排名。

## 从原输入重放

从仓库根目录运行。五版资料、旧版已核验的本机发行数据和原角色来源需要可读。用 `release` 指向已就绪的旧版发行目录。它的同级上层应保留相应发行清单，程序会核验清单及逐级分片的指纹。工作目录使用本机同步目录以外的全新临时目录。每次最多使用 16 个物理核。下面的任务串行启动。

```bash
set -eu
export PYTHONPATH="$PWD:$PWD/tests" DND5R_SOURCE_ONLY_ROSTER=1 PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 UV_THREADPOOL_SIZE=1 NODE_OPTIONS=--v8-pool-size=1
release="$PWD/data/strength/local/v2.41.4-strength-1d3c266b34a63cca"
tmp=$(mktemp -d /tmp/panel.XXXXXXXX)
export TMPDIR="$tmp"
tools="$PWD/tools/adventure_panel"
out="$tmp/summary"
s="$tmp/align"
mkdir "$out"
python3 -B "$tools/locked.py" "$s" 8
for group in base paid
do
  arm="$s/$group"
  python3 -B "$tools/fixed.py" "$arm" "$arm/data" 1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20 before,onlyRules,after
  python3 -B "$tools/milestones.py" "$arm" 8
  python3 -B "$tools/gate.py" "$arm" 8
done
python3 -B "$tools/paired.py" build "$s" "$tmp/rebuilt"
python3 -B "$tools/project.py" "$s" "$tmp/rebuilt" "$release" "$out"
python3 -B "$tools/replication.py" "$tmp" "$out" "$release"
```

后面的命令在同一终端里运行。

```bash
python3 -B "$tools/selection.py" "$out/results.json.xz" "$s" 8
python3 -B "$tools/portal.py" "$s/base" "$out/portal.json"
python3 -B "$tools/truce.py" "$s/base" "$out/truce.json"
python3 -B "$tools/maneuver.py" "$s"
python3 -B "$tools/pillar.py" "$s" "$out/pillar.json"
python3 -B "$tools/delivery.py" "$tmp/gate"
python3 -B "$tools/idle.py" "$tmp/gate" "$out/waits.json" 8
python3 -B "$tools/windows.py" "$s" "$out" "$tmp/gate/delivery.json"
python3 -B -m strength.adventure.opening_index "$tmp/openings" 16
python3 -B "$tools/entry.py" "$tmp/openings" "$s" "$out"
python3 -B "$tools/scouts.py" "$s" "$tmp/openings" "$out"
for n in 1 2 3 4
do
  python3 -B "$tools/relative.py" "$tmp/r$n" "$n"
done
python3 -B "$tools/normal.py" "$out" "$release" "$tmp/r1" "$tmp/r2" "$tmp/r3" "$tmp/r4"
```

运行时长会随硬件、操作系统和其他作业变化。`waits.json` 先看完整事件摘要、跳过的次数和开始顺序，不能要求毫秒读数与记录相等。

## 怎样核对

- `locked.py` 读取原预演已经选好的准备方案，普通替补有自己的方案。两套配法分别运行后再合并。不能把两套法术或专长池倒在一起抽签。`base` 和 `paid` 只是本次已建模的两套配法标签。
- `fixed.py` 实际运行旧程序、只改执行规则、再改队友三个版本。先对每种策略独立预演 160 次，保留原有的特殊准备决策。两次确认各 2,048 次，种子为 870251 和 1208749。角色与替补独立分工，分别验证其策略不依赖确认批次。逐次记录目标、两部分交付、休息和资源消耗。四个代表题位另跑无记录代码的程序核对。
- `paired.py` 只在每个数值均可由六万分之一表示时用整数累加，遇到新分母会中止。每条结果的 `changes` 依次比较执行规则、在此基础上变更队友和首尾两个版本。每组依次为上涨次数、下降次数、其他观察项有变化的次数。最后一项与前两项可能重叠。两种配法不增加角色份额。
- `project.py` 保留每题、每级、两种队伍与两批的权重。原版成绩须经独立发行校验和原评分程序的逐级向量投影。`stages.csv` 里的甲乙检查在同一个旧分上逐批替换冒险日差额。`paired.csv` 则连同原版对应批次的岗位结果一并保留。两种检查回答的问题不同。跨线看旧版未舍入的原分。对照结果不写回正式资格。
- `normal.py` 使用原来的 143 个官方参照子职和职业等权。五个不同来源的角色按原来的 512 次确认与 48 次预演处理，并保留匹配本职的衔接。所有 2,860 个角色等级都要核对环境份额。当前两环境的日程表完全相同，规范上环境特有部分的份额为零。只改一份会让程序选到未更新的副本。
- `selection.py` 只在实际选路变化时额外重放旧分工，禁止拿确认结果重选方案。`portal.py` 和 `truce.py` 分别核对奥秘和游说的影响。为隔离原因临时改一列的数值不能用于人物建卡。
- `entry.py` 与 `scouts.py` 比较已具备前提的单次机会。它们验证原配法的份额，完整保留 286 种同伴，分别用累计分布或分组权重和直接枚举核对。不能以静态加值替代一整条角色路线。
- `gate.py` 只让本人在满资源、无协助的情况下进行一次游说。另用 `delivery.py` 独立执行相同报价下的过境与收容。`maneuver.py` 的不同宣告次序和 `pillar.py` 的精准攻击均为有条件对照。后者另有一个刻意恢复旧错误的诊断组，只用于定位数字来源。
- `idle.py` 仅对已核验、无追击且没有额外视听期限的程序有效。没有玩家作出新声明时，调度器只跨过下次世界事件、动作完成、回合边界和忙碌结束前的空白轮询。保持原轮询相位，不提前唤醒角色，也不向决策者暴露未来事件。
