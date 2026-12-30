# 评测程序的计时与复核

[双机与数据结构](../../docs/work-notes/2026-12-29-structures.md) · [四项再版演练](../../docs/work-notes/2026-12-29-reprints.md) · [同一原文下的策略扩展](../../docs/work-notes/2026-12-29-replay-evidence.md)

所有产物均为诊断。旧日程只供复核。历史榜、正式计分、资格和权重不在这里写入。使用 Python 3.12、Node、支持 128 位整数的 g++ 和小端机器。本轮 Node 26.15.1。两机均按实际物理核心限制亲和性。保留所有同伴与原配法权重。工具在齐备的运行包之外生成派生版本，原始副本不覆盖。

## 不依赖旧运行缓存的检查

在仓库根目录执行。源资料未初始化时先按项目说明取得所需的现行子模块。无需改动归档。临时目录和测试副本置于同步目录之外。使用个人机器时按本机的物理核数分派，不要照搬另一台机器的处理器编号。

```bash
set -eu
tool="$PWD/tools/adventure_structures"
panel="$PWD/tools/adventure_panel"
work=$(mktemp -d /tmp/structure.XXXXXXXX)
export TMPDIR="$work" PYTHONDONTWRITEBYTECODE=1 DND5R_SOURCE_ONLY_ROSTER=1
export PYTHONPATH="$panel:$PWD:$PWD/tests"
export UV_THREADPOOL_SIZE=1 NODE_OPTIONS=--v8-pool-size=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python3 -m unittest discover -s tests -p test_adventure_structures.py -v
python3 -m unittest discover -s tests -p test_adventure_impact.py -v
node tests/adventure-underdark.test.mjs
node tests/adventure-structure-cache.test.mjs
python3 -IB "$tool/audit_mine.py" "$PWD"
python3 "$tool/strategy.py" "$work/strategy.json"
```

`audit_mine.py` 保留另一种求值方式。它先按现场角色选择的充分条件合并队友，再按每组三人各自的配法还原统计。它与 C++ 分别核对原有证据。`strategy.py` 只扩展策略。出现新选项时，即使书目差异为空也可直接调用 [impact.plan](../../strength/adventure/impact.py)。它需要登记潜在持有人、替补、竞争者、读写项目和最早时点。缺项时退回开局。对已知共享条件的改动联合重放。返回值不能授予复用资格。

## 单独复现矿洞两机对照

两边各使用下列一份相同的输入包。仅传数据和程序源码，在目标机本地编译。用各自的独立新目录运行，不并行跑其他基准。在 Windows 也要能找到 Node、g++ 和 Python，使用本地原生程序运行，不在子系统里代替主机。Python 只负责时钟和验证。工作目录在内存盘时不能把写盘结果当成 SSD 计时。

```bash
mkdir "$work/pair"
python3 "$tool/mine_input.py" "$work/pair/mine.txt" prepare
cp strength/physical_workers.py "$work/pair/"
cp "$tool"/{mine.cpp,mine.mjs,compare.cpp,compare.mjs,factor.cpp,delta.cpp,blocks.py,updates.py,host_compare.py,rolling.py} "$work/pair/"
python3 -IB "$work/pair/host_compare.py" "$work/a.json" mine
python3 -IB "$work/pair/blocks.py" "$work/b.json"
python3 -IB "$work/pair/rolling.py" "$work/c.json"
```

`mine.cpp` 和 `mine.mjs` 参数依次为工人数、批数、输入和输出路径。`factor.cpp` 再接 `full` 或 `packed`，最后可选 `plain`、`fold`、`auto`。首次请用 `full`，再运行 `python3 "$tool/mine_input.py" "$work/full.bin" verify` 核对原有分数。用全表的每一行独立构造预期紧凑文件，核验全部索引和数值。它们是测试用块，历史版本、角色排序、场景和分母要由配套输入保证。文件格式没有承诺跨版本兼容。`delta.cpp` 在同一进程先建立旧状态，再对比失效范围和全算。它的更新耗时不含生成角色卡或第一次建立旧状态。

[两机原始回执](../../docs/work-notes/structures-20261229/runs.json.xz)包含运行时版本、输入摘要、每轮时钟、变更对照和原始组合次数。用 `json.loads(lzma.decompress(path.read_bytes()))` 读取。每次先核结果再看时间。随机读取与顺序扫描在 `vector_time.py` 中分开比较。它的三个参数是已核准的旧发布目录、尚不存在的外部工作路径和空结果目录。

`mirror.Mirror` 默认只保存本机。若使用者已经有可写的独立对象仓库，可显式传 `Endpoint("https://example.invalid:8443/objects")`，将地址换成自己的主机、端口和前缀。客户端只接受 HTTPS 或本机回环通道，每个对象以内容摘要为键，服务需支持 PUT 和 GET。未提供身份配置或服务端，未在两台电脑安装服务。不要把内部服务直接公开。仅手动交给客户端的公开块才进入传输队列。默认块上限 64 MiB，本机保留 300 GiB，每次最多两项在途。上传阻塞或中断后查询 `pending()`，再用 `retry(key)`。预取 `prefetch(key)` 与计算分开，`None` 表示没有提交新的工作，读取必须再用 `local(key)` 核实。不同私密范围使用不同的独立库。先前的跨机计时走已有文件中继，未给此客户端假设相同的网络速度。

## 核对 2A、2E 和 4C

- 2A 按 [地图实验](../adventure_sight/README.md)建到 `core1`，保留 `profile-2A` 的独立对照。相同工作路径下用 `streets.py` 以 `core1`、新目录、`js` 或 `array` 或 `native` 建三份库，命名为 `new-js`、`new-array`、`new-native`。本地原生模块需要匹配 Node 的开发头文件。然后用 `flight.py` 的 `2A standard mixed fast` 跑，另跑 `check` 并以 `flight.compare` 解压逐份比对。保留 JS 输出目录 `move-0-js`。`costs.py` 接工作根和原输入缓存。用 `stage_town.py` 加第三个参数生成本次两机包。在包内以 `python3 -IB town.py 输出路径` 本地重建原生模块，分别执行两个方案并逐个复核。
- 4C 按[旧日程对照](../adventure_panel/README.md)执行 `delivery.py` 和 `idle.py`。用 `column.py` 指定该工作根、全新输出目录、模式、逗号分隔的开局编号 0 至 19。模式包括 `base`、`snapshot`、`sparse`、`tiny` 和只作诊断的 `direct`。最后加 `profile` 才采样。两机对照可用 `stage.py` 传入工作根和独立目标目录，再在目标内执行 `python3 -IB pair.py 输出路径 mine convoy`。
- 2E 按[连续行动实验](../adventure_late/README.md)建到 `status9`，在该文的模块搜索路径上附加 `tools/adventure_panel`。下例中 `cache` 是原开局库，`w` 含 `status9`，`edition` 是下面单独更新 UA 的检验目录。镜像版本和行动脚本有固定摘要，输入有新变化先复核，不要直接改摘要绕过检查。

```bash
python3 "$tool/actor_views.py" "$w/status9" "$cache" "$w/observed" views fast
python3 "$tool/resident.py" "$cache" "$w/observed" "$w/held" fast 16
python3 "$tool/vault_run.py" build "$w/observed" "$w/ua" "$edition"
for arm in none old new
do
  python3 "$tool/vault_run.py" "$w/ua" "$cache" "$arm" fast 52
done
for arm in old new
do
  python3 "$tool/vault_run.py" "$w/ua" "$cache" "$arm" map 52
done
python3 "$tool/vault_check.py" "$w/ua" "$w/observed/2E-fast" "$work/probe.json"
python3 "$tool/seeds.py" "$w/ua" "$cache" "$w/unresolved" "$work/strict.json"
python3 "$tool/seeds.py" "$w/ua" "$cache" "$w/conditional" "$work/conditional.json" follow
```

`flames.py` 默认用已归档的调用栈重建火焰图。把 `stacks.json.xz` 复制到外部目录，传入该目录。重新采集时可加第二个参数，目录下各组为 `gate/second-base`、`gate/second-sparse`、`prof/2E`、`field/samples-viewpro`、`field/profile-2A`、`field/profile-3A`。前两组开局号为 1、5、9。

## 四项 UA 的独立演练

在固定旧来源的项目根执行，使用正式发布 `v2.41.4-strength-1d3c266b34a63cca` 的已验收本机数据。新建第二个独立检验目录，含本工具与同一版其他程序。五个现行子模块只有 UA 切到 [版本清单](../../docs/work-notes/structures-20261229/resources.json)的候选提交，两个目录在使用前均核清本地编辑。候选目录位于 `/tmp`，名称设为 `edition`。仅为核对出版批次，不运行正式发布器。另可在独立副本把五个来源都切到清单中的候选提交，运行 `footprint.py` 传入该副本和临时结果文件。

```bash
export PYTHONPATH="$panel:$PWD:$PWD/tests"
python3 "$tool/ua_replay.py" "$work/baseline" "$release"
python3 "$tool/drill.py" correct "$work/repair"
(
  cd "$edition"
  export PYTHONPATH="$PWD:$PWD/tools/adventure_panel"
  python3 "$tool/drill.py" clean "$work/full"
)
python3 "$tool/cycle.py" "$release" "$edition" "$work/baseline" "$work/repair" "$work/full" "$work/cycle"
```

`ua_replay.py` 检查早期本职准备方式。历史差异保存在 `old.json.xz`，运行当前程序应对应修正后的一组。计时程序不改变正式清单与子模块指针。更换资源、角色或模型后，先检查可用于决策的动作、备用资源以及还不能执行的部分。分数相同不足以证明路径等价。
