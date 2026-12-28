# 复核地图、角色交接与性能

[实验说明](../../docs/work-notes/2026-12-28-sight.md) · [调用栈火焰图](../../docs/work-notes/sight-20261228/flame.html) · [两场之间的分歧](../../docs/work-notes/sight-20261228/conditions.csv)

仅用于已锁定的 2A、3A 与 4A 输入。不会把局部行动的等价结论移到未接入的同伴、能力或题位。程序计时、对照组和下文提到的支援选择都不进入正式评分。

## 直接检查现有证据

在仓库根目录使用 Python 3.12 和 Node.js。这个检查不需要原始开局缓存，也不需要把临时文件放在仓库里。

```bash
set -eu
lab="$PWD/tools/adventure_sight"
costs="$PWD/tools/adventure_costs"
old="$PWD/tools/adventure_scope"
export PYTHONPATH="$lab:$costs:$old:$PWD/tools/adventure_options:$PWD/tools/adventure_weapons:$PWD/tools/adventure_dispatch:$PWD/tools/adventure_resume:$PWD/tools/adventure_branches:$PWD/tools/adventure_anchors:$PWD/tools/adventure_wait:$PWD/tools/adventure_exact:$PWD:$PWD/tests"
export DND5R_SOURCE_ONLY_ROSTER=1 PYTHONDONTWRITEBYTECODE=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 UV_THREADPOOL_SIZE=1 NODE_OPTIONS=--v8-pool-size=1
python3 -B tests/sight_replay_checks.py
for wave in no yes
do
  for check in no yes
  do
    SIGHT_WAVE="$wave" SIGHT_CHECK="$check" node tests/adventure-sight.test.mjs
  done
done
```

- [streets.mjs](streets.mjs) 按实际可见的身体、大小、敌我、行动能力、相连乘员和建筑确定本次能走的范围。进入、穿过、停留和斜向拐弯分别判断。默认保留提出路线所用的每次量距。独立寻路按原顺序重算，核对所有报价及每一步。只在原本允许的半尺坐标和预算范围内启用，其他情况回原程序。真正执行的步骤仍在原现场触发拦截、借机和移动结算。
- [optics.mjs](optics.mjs) 共用固定图上的无条件通路和单个物体的遮挡。查到的通路只返回本场图上的边。有通行条件的路线仍按当前请求搜索。一个遮挡物必须独自盖住某个起点指向目标的全部采样线，才能封住这个起点。观察者获得的信息还受本人状态、法术、光线和目标可见性约束。[perception.inc](perception.inc) 在当前时刻和已见事实不变时减少重复更新，恢复分支后重新核实。
- [decisions.mjs](decisions.mjs) 把 4A 的量距、坐标、尺寸和斜步状态分开。首次搜索按顺序记录问过哪些格子和条件。下次仍向当前场景询问这些问题。答复分歧时从头重建队列，已经问过的前段不重复扣费。没有用它替代 4A 的默认执行。
- [invalidate.py](invalidate.py) 只接收已核验卡组与闭合的行动清单。读过新增能力、开局或队友不匹配、记录缺失，均改为独立执行。决定派工后才打开参照结果。[handoff.py](handoff.py) 与 [backup.inc](backup.inc) 引入可触发分歧的新指令，保留角色本人能施放、没有准备和无法支付三种可能。[last_slot.py](last_slot.py) 另验最后一次资源的去向和按轮次、行动者、骰池及序号对齐的掷骰。
- [tune.py](tune.py) 保留淘汰顺序及容量，减少缓存维护、重复复制状态和只读装备核验。[meter.py](meter.py) 仅复核另一种付款前比较的成本。
- [review_map.py](review_map.py) 对未压缩的观察返回逐字节比较，再与上一轮分别签收的结果比对。保留可复查的指标与摘要。重建完整事件先运行下方全流程。

## 在隔离目录重跑

在上面的环境中使用 16 个物理核心。需要已核实的起点和角色来源。按[上一轮说明](../adventure_costs/README.md)建立临时目录、角色与运行包，执行到生成 `$work/b3` 即可。旧回放根目录是本机保留的 4A 完整开局、回执与签名版本，重建方式见 `strength/adventure/frontier_crown.py` 和 [frontier_crown_report.py](../../strength/adventure/frontier_crown_report.py)。保留 300 GiB 主盘空间和额外余量，不在同步目录生成临时运行包。不要同时运行两组用于计时的密集工作。

```bash
chamber="$HOME/.cache/dnd5r-adventure/20261215-frontier/chamber"
python3 -B "$lab/adapt.py" "$work/b3" "$work/common" observe
python3 -B "$lab/tune.py" "$work/common" "$work/core1"
python3 -B "$lab/meter.py" "$work/core1" "$work/meter"
for d in 2A 3A
do
  python3 -B "$lab/flight.py" "$work" "$cache" b3 "cold-$d-standard" "$d" standard mixed ref
  python3 -B "$lab/flight.py" "$work" "$cache" common "pooled-$d" "$d" standard mixed table reverse
  python3 -B "$lab/flight.py" "$work" "$cache" core1 "opt-$d" "$d" standard mixed fast
  OBSERVE_COSTS=check python3 -B "$lab/flight.py" "$work" "$cache" core1 "proof-$d" "$d" standard mixed check reverse
  python3 -B "$lab/flight.py" "$work" "$cache" meter "meter-$d" "$d" standard mixed fast
done
for tag in profile faster
do
  src=common
  if test "$tag" = faster
  then
    src=core1
  fi
  for d in 2A 3A
  do
    python3 -B -m cProfile -o "$work/$tag-parent-$d.prof" "$lab/flight.py" "$work" "$cache" "$src" "$tag-$d" "$d" standard mixed profile
  done
  python3 -B "$lab/flame.py" "$work" "$tag"
done
for kind in direct reuse check
do
  python3 -B "$lab/crown.py" "$chamber" "$work/c4-$kind" "$kind" 128
done
python3 -B "$lab/handoff.py" "$work" "$cache" setup h4
python3 -B "$lab/handoff.py" "$work" "$cache" mage h4 t4
python3 -B "$lab/handoff.py" "$work" "$cache" scout h4 sentry
python3 -B "$lab/invalidate.py" "$work" "$cache" "$work/h4" "$work/conditional"
python3 -B "$lab/last_slot.py" "$work" "$cache"
python3 -B "$lab/review_map.py" "$work" "$cache" "$work/proof"
python3 -B tests/sight_replay_checks.py "$work/proof"
```

计时表的 `wallSeconds` 是从启动工作到收齐返回的实际秒数，`setupSeconds` 另列派工前核对。四列 `Worker` 是每个执行进程内测量的阶段秒数之和。开启分析器和重复校验的时间不计入速度改善。Node.js 按请求间隔 750 微秒采样，保留每个栈的出现次数。Python 的 `cProfile` 另计协调工作，主进程等待和子进程工作不能叠加。火焰图可下载到本地直接打开，图表没有网络请求。
