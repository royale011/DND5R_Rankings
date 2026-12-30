# 复核异步启动、2E 接续与缓存调度

本目录保留实验入口。角色判断、成绩、榜单和原始资料不由这些脚本改写。读者可以先看[交接](../../docs/work-notes/2026-12-29-overlap.md)、[缓冲区](../../docs/work-notes/2026-12-29-device-queue.md)和[内存](../../docs/work-notes/2026-12-29-resident.md)。脚本不查找远端凭据，也不启动另一台机器。

## 只核对记录

在项目根目录用 Python 3.12 或更新版本。以下步骤不需要显卡、历史向量或私人卡。已有时钟可重建表格，硬件不同时不假定能得到相同秒数。

```bash
set -eu
export PYTHONDONTWRITEBYTECODE=1 DND5R_SOURCE_ONLY_ROSTER=1
export PYTHONPATH="$PWD:$PWD/tests"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 UV_THREADPOOL_SIZE=1 NODE_OPTIONS=--v8-pool-size=1
t=$(mktemp -d /tmp/5r-check.XXXXXXXX)
u="$PWD/tools/adventure_overlap"
d="$PWD/docs/work-notes/overlap-20261229"
for part in outcomes check_admission trace_tables price_tables schedule_tables value; do
    python3 "$u/$part.py" "$d" "$t"
done
python3 "$u/curve.py" "$t" "$t"
for src in "$t"/*.csv "$t/cache.html"; do cmp "$src" "$d/$(basename "$src")"; done
python3 -m unittest test_adventure_overlap test_node_memory test_resident_queue
```

`timings.json.xz` 留下早期启动条件和任务回执。旧脚本有自己的摘要。当前交接与多缓冲实现核对 `pipelines.json.xz`，自动试用核对 `active.json.xz`。`observations.json.xz` 内的日志按成员编号记录展开与压缩字节、读取、解压、可选展开副本读取、验证和校准时刻，时间单位为纳秒。`price_test.events` 给出入队、消费、取消和换版时序。在线算法不能使用未来访问顺序。`scheduler.json.xz` 保存分派、实际完成、回执、设备就绪和交叉对照。每个计时只适用于记录中的范围。

## 运行前检查

`python3 -m strength.node_memory` 只读本机适用限制。Linux 使用 `$XDG_CONFIG_HOME/dnd5r/compute.json`，未设时在用户的 `.config` 下查找。Windows 使用 `%LOCALAPPDATA%\dnd5r\compute.json`。也可用 `DND5R_COMPUTE_CONFIG` 指定绝对路径。不要把节点配置提交进项目。下列任一片段是完整文件的示例。

```json
{"memory":{"expected_available":"30%","reserve":"2 GiB"}}
```

```json
{"memory":{"maximum_used":"85%"}}
```

字段可用百分比、MiB 或 GiB。整机上限替代默认两项，不与它们混用。未指定时采用文中默认公式。老的归档执行器不会自动读取新设置。实际派工前核实许可、用户停机要求、当前进程亲和性、温度、供电、任务锁和两种内存。并行运行必须由同一节点预算持有所有尚未兑现的承诺。脚本不更改功耗。大型临时目录留在同步与版本库之外。Linux 的临时回执使用新的 /tmp 子目录。持久化计时在目标盘用户缓存的独立目录进行，保留至少 300 GiB。操作不满足条件时不启动。

## 重建 CPU 对照

2E 沿用[前一轮的封存输入](../adventure_structures/README.md#核对-2a2e-和-4c)和[原分支缓存](../adventure_late/README.md)。令 `day/observed` 为那次生成的控制器和程序，`cache` 为已经核对的独立运行包。准备两个新的临时目的地。以下是实际任务，运行者负责在许可的物理核心内安排、监控和中止。每个物理核心只用一个硬件线程。

```bash
tools="$PWD/tools"
aux="$tools/adventure_late:$tools/adventure_options:$tools/adventure_weapons:$tools/adventure_dispatch:$tools/adventure_resume:$tools/adventure_branches:$tools/adventure_anchors:$tools/adventure_wait:$tools/adventure_exact:$PWD:$PWD/tests"
export PYTHONPATH="$tools/adventure_structures:$aux:$tools/adventure_panel"
python3 "$u/chambers.py" auto "$cache" "$day/observed" "$t/court"
python3 "$u/ready.py" build "$cache" "$day" "$t/material"
```

自动入口只接受本次程序、先决条件和任务清单，分段与独立计算都要满足相同的经过与输出摘要。准备好的清单另核对摘要 `26c4c0be5e2236001252ca6a7e3163fbc3dc7323703fd191a0ebea1624930a76`。后续启动时不能用现场文件的自算摘要代替原有批准值。工作者每次都校验引用的程序。2A/3A 由 [riders.py](riders.py) 读取[视线一轮的公开输入](../adventure_sight/README.md)，每一条件都对照原始经过。没有这些输入时只运行上面的离线检查。

## 两机重测

1. 沿用[原生包的构造过程](../adventure_native/README.md)，依次完成 `dice_stage.py` 和 `stage_queue.py`。从本目录执行 `python3 "$u/enroll.py" "$kit"`。隔离运行包还要带上本目录的 `buffers.cpp workers.cpp lanes.py pipeline.py device_room.py read_device.py` 与 `strength/node_memory.py strength/residency.py`。不要带本机配置、私人材料或原书。两机输入、编译参数、候选设备、原始身份和接收脚本必须能逐项核对。
2. 在目标卷上分别给每次运行划分空目录。使用 `python3 -IB "$kit/read_device.py" "$disk/device.json" --run` 检查拓扑。把条目换成 `cold.py` 测交接，`pipeline.py` 测原生多缓冲，各用新目的地。历史剖析版本的计时保留在表中，不能用新版本覆盖。驱动、程序、形状、约束或版本改变后重新验收。首次编译、启动、设备冷却、结果核验和磁盘操作分列。手动停止或触发保护的批次不加入速度比较。
3. `check_width.py KIT MATERIAL STAMP OUT [join]` 在满足条件的 16 物理核 Linux 节点重测分组。`turnover.py KIT MATERIAL STAMP DISK OUT` 比较共享、动态归还与顺序。只在已验收、已就绪的双缓冲条件下使用。`fleet_run.py KIT SIGHT CACHE DAY DISK OUT 1` 还需在上面的导入路径前加上 `adventure_sight` 和 `adventure_costs`，并使用已封存的 `lean` 与 `core1` 两套程序。实验指定 `DND5R_WORKERS=8`，每个动作引发的请求只能在当时发出，子进程退出前必须清空或撤销在途结果。
4. `retention.py ROOT FULL PAIR` 在已准备的两个运行包里产生两份公开资料清单，要求 `ROOT/sight/town`、`ROOT/sight/road`、`ROOT/day/ref/2E-fast` 均可核对。另带 `price_test.py receipt_plan.py`。在各自节点运行 `price_test.py DEST --run`。两机只比较共同的 3A 和 2E，保留全体用于 A 机的成本回放。缓存预算包含签收内容和索引开销，观察日志另记。第一次校准会在独立运行包生成部分已展开副本，再次测量要新目录。
5. `consumer.py KIT COSTS FULL DISK OUT` 通过已校准的 680 份回执和独立数值包做受控交叉实验。按本机的 Python 搜索路径提供项目根、`strength` 与测试目录。用新进程隔开启动器高水位，Linux 同看 `VmHWM` 与 `ru_maxrss`。记录里的 `source` 与 `mixed` 分别为按题和混排，`feed` 与 `last` 是 D 组只启用单项调度的对照。严禁把受控生成的请求当作玩家实际采取的行动。

在 Windows 复查交叉试验时，将已核过的共同输入与上一节的完整数值包放在新的临时目录。使用同机 `price_test.py` 和 `pipeline.py` 的记录，分别命名为 `prices.json` 和 `validation.json`。另加本目录的 `consumer.py portable_consumer.py local_plan.py`。运行 `python -IB portable_consumer.py DEST --run`，按目录内原始证明验证批量、版本和温度。没有原始输入时，只复算随项目提供的 `orders.json.xz`。两机时钟分表，图中按设备切换。

CPU 回退必须使用同一组已登记的输入、顺序和随机流。身份不明、内存读数不可用或旧代码也无法通过验收就隔离结果。复现失败保留失败记录，不以空输出、部分答案、变动阈值或缩水任务继续报时。
