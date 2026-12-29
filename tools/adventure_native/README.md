# 怎样复核原生执行、内存和异步写盘

此目录只做研究。入口、终点和目前未覆盖的情况见[本次实测](../../docs/work-notes/2026-12-29-native.md)。所有工作目录都用新的本地目录，避开仓库和同步盘。不要在正式评分库生成临时文件。工具不会申请远端计算资源，不会把一台机器的资格凭据移交另一台。

## 先核对现有证据

在项目根目录运行。需要 Python 3.12 或更新版本。重放原生测试另需 Node 和支持 C++17 的 g++。脚本使用 `strength.physical_workers`。手动运行的命令也请限制到获准的物理核，每个物理核只选一个硬件线程。以下 shell 示例适用于 Linux，令 `n` 为用户允许且当前可用的物理核数，最多 16。

```bash
set -eu
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$PWD/tools/adventure_anchors:$PWD/tools/adventure_panel:$PWD:$PWD/tests"
export DND5R_SOURCE_ONLY_ROSTER=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export UV_THREADPOOL_SIZE=1 NODE_OPTIONS=--v8-pool-size=1
u=tools/adventure_native
d=docs/work-notes/native-20261229
t=$(mktemp -d /tmp/5r-check.XXXXXXXX)
n=$(python3 -c 'from strength.physical_workers import physical_cpus as p;print(min(16,len(p())))')
python3 "$u/report.py" "$d" "$t/check"
python3 "$u/processor_report.py" "$d" "$t/check"
python3 "$u/extended.py" "$d" "$t/check"
python3 "$u/portions.py" "$d/stages.json" "$t/check/scope.csv"
python3 "$u/eligibility.py" "$t/check/eligibility.json"
for file in "$t/check/"*; do cmp "$file" "$d/$(basename "$file")"; done
python3 -m unittest discover -s tests -p 'test_adventure_native.py'
```

`hosts.json.xz`、`gpu.json.xz` 保存两机原始时钟和数值摘要。重新生成表格不需要 GPU，也不会重发计算。原程序、原生移植、合并输出和带确认的队列分别测过。早期批次的源码摘要各自保留。最后一组 `schedule` 锁定当前的 `column.cpp`、两份 JS 及外层计时脚本。

## 生成受控输入并核对原程序

要求源资料齐备。只从封存的 4C 程序取行动和经过，另导出两个开局的行动者数值。C++ 不加载答案。完整事件按相同字段导出后，校验按序字节，另核原程序的目标、支付和交付。用第一次尝试的 158 个条件、后来发现问题的 38 个条件、修复后留验的 36 个条件。32 个中段计时条件见 `timed.txt`，它们与压力测试的 `batch.txt` 不同。

```bash
python3 "$u/stage.py" "$t/base" "$t/day"
node "$t/day/reference.mjs" actors "$t/day/actors.txt"
mkdir "$t/log"
ORACLE=save node "$t/day/reference.mjs" "$n" "$t/day/all.txt" "$t/log"
python3 "$u/oracle.py" "$t/day" "$t/log" "$t/replay.json"
cmp "$t/replay.json" "$d/record.json"
for file in actors.txt replacement.txt all.txt digests.json timed.txt; do cmp "$t/day/$file" "$d/$file"; done
```

在目标卷上另建空目录 `disk`，本批每次操作前至少保留 300 GiB 空间。两机各自运行。另机只需要已核对的临时运行包。不要带去本地配置、私有卡或原文目录。预先检查剩余空间、占用规则和可用内存。层次对照使用同一批物理核，要求至少 8 核。

```bash
python3 "$t/day/bench.py" "$disk/original.json"
python3 "$t/day/bench.py" "$disk/compact.json" compact
python3 "$t/day/bench.py" "$disk/timed.json" timed
python3 "$t/day/spool_bench.py" "$disk/write.json"
python3 "$t/day/increment.py" "$disk/edit.json"
```

前三批的 Python 只负责编译、开钟、等待子进程、刷盘和核验。每个求解器自己读请求、排任务和事件、决定行动、结算到末尾并写出结果。第三批的编译时间独列。写盘实验按 16 场分块，故障对照在第三块前中断，校验前 32 场后用余下输入重新跑。退出和排空都计时。写入期间的性能记录不能代替验收。

`tune.py` 是 4C 专用的可选测量入口。默认同步合并。它读可用亲和性、物理核、L3 分组、内存余量和输出卷。默认使用不超过 512 MiB 且不超过当前可用内存的四分之一，预算针对运行中的写入进程，编译器和外部解释器另占内存。不清楚 L3 分组时放弃跨组判断。用 `--cores` 限制核数，`--manual` 只接受可行列表里的方式及亲和性。保留结果用 `--keep`。缓存只有最合适的执行方式，不含分数。缓存命中仍然编译和验收。校准计入真实测试成本，短作业优先沿用安全默认。

```bash
python3 "$t/day/tune.py" "$disk/first.json" --batch timed --calibrate --runs 3
python3 "$t/day/tune.py" "$disk/again.json" --batch timed --runs 3
python3 "$t/day/tune.py" "$disk/first-result.json" --batch all --metric firstVerifiedMS --calibrate
```

## 改一条特性、检查同卡新增策略

`edit` 用已编卡的魂刃和普通替补。两种灵能骰各自覆盖所有等概率点数。`strategy` 另查己方牧师已经选择神导术、当时也有条件使用时的效果。测量前固定候选、机会成本和分工。原始轨迹和逐骰记录只在临时目录保存。

```bash
g++ -O3 -std=c++17 -pthread -fno-fast-math -ffp-contract=off "$u/revision.cpp" -o "$t/change"
"$t/change" "$n" "$d/actors.txt" "$t/edit" edit
"$t/change" "$n" "$d/actors.txt" "$t/strategies" strategy
python3 "$u/reconcile.py" "$t" "$t/strategy.json"
cmp "$t/strategy.json" "$d/strategy.json"
```

## 内存和整数投骰

`account` 指向完整本地版 `v2.41.4-strength-1d3c266b34a63cca` 的对应目录。仅在完整资料处生成一次数值包。比较两台机器时用同一个 `volume.bin`，不传库。测量脚本有意限制到本次可比的八核缓存组，不满足时另订测试，不放开亲和性。

```bash
python3 "$u/resident_scores.py" "$account" "$t/scores.json"
python3 "$u/export_vectors.py" "$account" "$t/ram"
python3 "$t/ram/memory.py" "$t/range.json"
python3 "$t/ram/memory.py" "$t/repeat.json" repeat
```

历史投骰需要实际保存的 `recorded-batches.json.gz`、完整版本中带历史凭据的 `local_dice` 目录和已核对的模拟器。缺一项就只看已归档的统计。不在研究树补签凭据。`dice_stage.py` 重跑 JS，把每份结果对回原票，只向临时目录导出受测的数值任务。程序按本地 URI 计算出的模拟器指纹可能和历史环境不同，不据此继承早期授权。临时包缺原始资料时不要以自造随机数补齐。

```bash
python3 "$u/dice_stage.py" "$archive" "$receipts" "$t/pilot" "$t/engines"
python3 "$t/pilot/devices.py" "$disk/compute.json" --run
```

末行仅供已授权、可短时独占且通过本机资源保护的节点。运行前检查设备、驱动、项目占用与可用功率，不接管功耗。当前 Linux 分支要求已存在的项目锁、接电和能唯一对应的 AMD 传感器。Windows 试验使用单实例互斥、独立显卡占用与温度检查。有现用资源锁或不能辨认的设备时拒绝该项测量。识别到多个驱动入口也不会把它们当成多张卡累计。硬件复测允许报错并撤掉整批，不产生正式结果。调度试算见 `routing.py`，真实评分继续走原有程序。

可选的连续对照在 Linux 本机将 `DND5R_HEAT_CHECK=1` 仅传给这次 `devices.py` 进程。沿用全部占用和监测条件。不要把该开关设为常态。这个测试按 64 轮交替执行四种方式，每 24 包再看一次电源和温度。现场条件不符时停止本次试验并保留原评测途径。

## 借用耗时的题位

先还原公开卡。八项单进程任务按可用核心排队，`n` 至少为 1。原始计时里该批并发 8 项。另三项用 shell 的 `time` 分别记录实耗秒数为 `salvage`、`gold`、`spa`。最后两行只做登记。历史基准可直接用文首命令从已封存的时钟恢复表格。

```bash
w="$t/segments"
mkdir "$w"
python3 -m strength.adventure.opening_index "$w/cards" "$n"
python3 "$u/stages.py" "$w" "$n"
python3 "$u/sanctum.py" "$w/sanctum" "$n"
python3 tools/adventure_exact/vecna.py "$w/bell" full,Wizard,Bard,Paladin,Rogue 9 "$n"
python3 tools/adventure_exact/crown.py "$w/crown" "$n"
time python3 -m strength.adventure.salvage_watch "$w/relay"
time python3 -m strength.adventure.mine_groups
python3 -m strength.adventure.lily_people "$w/cards" "$w/people"
python3 -m strength.adventure.lily_breadth "$w/cards" "$w/people" "$w/volume"
python3 -m strength.adventure.lily_recheck "$w/cards" "$w/people" "$w/volume" "$w/doses" "$w/guidance" "$n"
time python3 -m strength.adventure.lily_convergence "$w/people" "$w/volume" "$w/doses" "$w/meeting" "$w/confirm" "$n"
python3 "$u/portions.py" "$w" "$t/stages.json" "$salvage" "$gold" "$spa"
python3 "$u/portions.py" "$t/stages.json" "$t/scope.csv"
```

## 短请求和联合分工

只恢复统计不需要 GPU。沿用文首的环境与空目录，先核对原有对照，再执行以下命令。

```bash
python3 "$u/short_report.py" "$d" "$t/check"
python3 "$u/balance_report.py" "$d" "$t/check"
for n in requests independent templates session joint recheck; do cmp "$t/check/$n.csv" "$d/$n.csv"; done
python3 -m unittest discover -s tests -p 'test_adventure_queue.py'
```

已生成上节的独立投骰包、且需要再跑硬件验证时，在原始资料所在机器先做一次 `python3 "$u/stage_queue.py" "$t/pilot" "$t/queue-source"`。重新按原 JS 生成独立种子的答案，核对分散请求的每个块起点。只在通过上节同一套资源保护的节点手动发起对应实验。每次必须指定新的本机输出文件。

```bash
python3 "$t/pilot/short_bench.py" "$disk/shortA.json" --run
python3 "$t/pilot/independent.py" "$disk/shortB.json" --run
python3 "$t/pilot/long_queue.py" "$disk/shortC.json" --run
python3 "$t/pilot/cooperate.py" "$disk/shortD.json" --run
DND5R_COALESCE=1 python3 "$t/pilot/cooperate.py" "$disk/shortE.json" --run
```

A 核对到达队列和跨包合并。B 用每项不同的种子验证只替换起点。C 测启动、第一项结果和连续 1,024 批。D、E 对照 CPU 与 GPU 的分工。D 首次测量时单独调度，用每类 20 包校准。E 加入合并与反向映射，用每类 12 个合并后的执行单元校准。现脚本不管合并与否都用后者的 12 个单元，保留首次实测记录。只允许同时就绪、不同选择之间没有依赖的请求共同执行。有效处理范围由试验输入和核验代码限定。真实未见过的输入仍交回原程序。

使用 `pack` 归档函数时，将两机的上述五份结果放入独立目录，命名如 `shortA-flow.json`、`shortA-pc.json`。两机统计分别用 `linux16`、`windows8` 标识。这些是本次实验标签。程序按可用拓扑和运行时判断，不按机器名分配。凡是程序、前提或输入改变，旧时钟只作历史对照。重新制表先核对计算内容、每个位置和输出顺序。
