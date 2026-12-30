# 冒险日的分段计算和复用成本

[实测范围与读数](../../docs/work-notes/2026-12-28-dispatch.md) · [原有分工与支出](../adventure_branches/README.md) · [前段接续](../adventure_resume/README.md) · [武器对照](../adventure_weapons/README.md)

本目录核对两份锁定的 2A 城镇队伍和两个版本的 2E 局部任务。不同运行可以复用计算，不能复用另一队的分数和资源。所有产物保留 `rankEligible: false`，不写入正式成绩。

## 哪一步先做

1. 按程序、可用规则、成员、可选行动、初始资源、分工和读数版本核对适用范围。不兼容就独立计算。没有足够的角色输入时保留待测。
2. [tariff.py](tariff.py) 接收本职预计算时记录的每批返回数、可能沿用的返回数和计时。传入同一批量、相同并发条件下的单位执行耗时、查一次的额外耗时和固定开销。每批预计省时小于等于查表费就不查。余下收益之和还要能抵过启动成本。没有可用的计时或声明时优先直接跑。预测只调整派工。
3. 选择查表后再验证实际条件。身份、触发、输入、决策、已付费用或状态不符时，不能用预测证明等价。已知程序或资料损坏时先隔离。仅有实测执行程序能够给出收益。
4. 不需要复用整场也可以共用地图查询、某一次行走计划或单一分歧前的过程。真实移动、受阻、反应、后续决策与验收各自执行。同一路径的主尺和对照尺各保留自己的输入、记录和结果。

[terrain.mjs](terrain.mjs) 只在原有街道的两顶帐篷仍符合登记的几何条件时缓存视线。人物倒地、体型、位置、高度和仍在场的阻挡物都会影响选择。遮蔽物本身成为观察端点等不适用情况交还原程序。行走计划另查已知占位、是否会阻挡、携带、骑乘、距离、剩余移动和斜步余额，恢复的是独立路径副本。测距次数和顺序照常记载。

[history.mjs](history.mjs) 只共享当前程序签发的不可变事件。短记录、分支和重开的场次先比较事件引用。每 64 条暂存一次摘要进度。只有版本号一致仍要比对角色全部已记录的状态。历史摘要不发给决策者。试验使用 [accelerate.py](accelerate.py) 在临时区构建另一个可核对版本。

## 在项目根目录复核

公开资料需使用项目对应的子模块版本。Python 3.12 和 Node.js，旧记录核验不需要预计算整库。

```bash
export PYTHONPATH="$PWD/tools/adventure_dispatch:$PWD/tools/adventure_resume:$PWD/tools/adventure_branches:$PWD/tools/adventure_anchors:$PWD/tools/adventure_wait:$PWD/tools/adventure_exact:$PWD:$PWD/tests"
export DND5R_SOURCE_ONLY_ROSTER=1 PYTHONDONTWRITEBYTECODE=1
export UV_THREADPOOL_SIZE=1 NODE_OPTIONS=--v8-pool-size=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
lab="$PWD/tools/adventure_dispatch"
python3 -B "$lab/checks.py"
node tests/adventure-dispatch.test.mjs
VERIFY_TERRAIN=yes node tests/adventure-dispatch.test.mjs
```

## 从已签收的开场重跑

需要 Linux、16 个独立的可用物理核心和[上一批保留的运行包](../adventure_branches/README.md)。实际耗时随负载波动，验收不锁定秒数。程序只在本机临时区构建新版本，主盘预留至少 300 GiB 及额外空间。原始资料缺失时不要把空记录当成通过。

```bash
set -eu
cache="$HOME/.cache/dnd5r-adventure/20261228-branch-pool-88c9d114"
w=$(mktemp -d /tmp/5r-dispatch-replay.XXXXXXXX)
export TMPDIR="$w"
run_day() { python3 -B "$lab/cases.py" "$cache" "$w/$1" "$2" "$3"; }
python3 -B "$lab/cases.py" "$cache" "$w/proof" setup
run_day proof 2A read
run_day proof 2E fast
run_day proof 2A single
run_day proof 2A solo
run_day proof 2E original
run_day proof 2A fast
run_day proof 2E verify
run_day proof 2A verify
run_day proof 2E map
run_day proof 2A original
run_day proof doors fast
run_day proof doors original
run_day proof doors verify
python3 -B "$lab/accelerate.py" "$w/proof" "$w/speed"
run_day speed 2E fast
run_day speed 2E reverse
run_day speed doors fast
run_day speed doors verify
python3 -B "$lab/validate.py" "$w/proof" "$w/speed" "$w/report"
python3 -B "$lab/checks.py" "$w/report"
```

每批核对任务输入、角色选择与支出记录、交付和整份返回。匿名摘要不能用来重建角色。若一个加速程序失配，先停用该程序并用原始执行复查。主尺内部出现重大距离、范围或几何矛盾时，按[全批回退条件](../../strength/adventure/grid.md)处理，不能按每条的结果挑尺。
