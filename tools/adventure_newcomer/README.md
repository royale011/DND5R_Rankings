# 隔离试跑一个新增子职

[本次记录](../../docs/work-notes/2026-12-29-newcomer.md) · [读者试读](../../docs/work-notes/newcomer-20261229/champion.md)

目标是检查新版能走到哪一步、等了多久。只验证已经核对的 2024 勇士，不是通用评测或发布入口。已有基准保留战士、普通替补和同伴输入。旧成绩、英雄旧回执和旧评测不得参与生成。按正式数据覆盖范围判断是否可发布。当前仅为诊断，强度、设计、榜单和参评名单都不改。

## 离线复核

在项目根使用 Python 3.12。回读已提交的数字、各个开局的观测、源文展开版本、工作者摘要和交付时间，不启动 GPU 或模型。

```bash
set -eu
export PYTHONPATH="$PWD:$PWD/tests" PYTHONDONTWRITEBYTECODE=1 DND5R_SOURCE_ONLY_ROSTER=1
t=$(mktemp -d /tmp/5r-newcomer.XXXXXXXX)
u="$PWD/tools/adventure_newcomer"
d="$PWD/docs/work-notes/newcomer-20261229"
python3 "$u/report.py" "$d/records.json.xz" "$t/champion.md"
python3 "$u/elapsed.py" "$d" "$t"
for k in champion.md copy.csv elapsed.csv;do cmp "$d/$k" "$t/$k";done
python3 -m unittest test_newcomer
```

`records.json.xz` 含 572 个开局和对应的 12 项观测，另附每个开局的 4 项风格对照。前两套程序产生的完整记录相同，保留一套内容和双方每个工作者的签收摘要。每项记录含身份、量距、任务、经过与能力事件。解码见 [audit.py](audit.py)。原始时钟单位是纳秒。目录内也有匿名的相对时刻、每阶段温度和暂停窗口。新机器重算后必须另存，不能把本次数字当成它的硬件预测。

## 从头复跑的条件

- 使用已核对的 5etools 数据、当版职业、专长和装备资料。需要同版的[伤害资源输入](../../strength/damage/README.md#从原始输入开始)与[连续交锋的输入包](../../strength/adventure/relay_trials.md#复算)。只取角色同伴输入，不用旧场景的成败数据。物理核、现有功耗与占用限制、可用内存、运行余量和目的卷余量都要先核对。启动点与环境改变后不得把两次运行的时钟拼接。
- 工作目录是新的本地临时目录，位于项目和同步盘外。按 [adventure_overlap](../adventure_overlap/README.md) 的要求核对本机配置。场景命令的 `kit` 是先前的资源保护包，提供 `devices.guarded` 与依赖，负责锁、接电和温度检查。只在已经允许的 Linux 节点运行。下述大任务按顺序执行，调用前为每一步限制实际亲和性。不要在一组等待降温时启动另一组未纳入同一预算的工作。
- 这里的 `roles` 目录要有 `hands body casts party prices stock controls arms health`。从源头替掉两行开局及其关联输入，再通过原队伍装载器的全套指纹。检查失败应先查版本和输入，不得重新签发旧证书。交锋的职业选择、同伴和两批原始种子由程序确定。按题保留队友、替补和子职本人的不同决策。

```bash
export TMPDIR="$t" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 UV_THREADPOOL_SIZE=1 NODE_OPTIONS=--v8-pool-size=1
mkdir "$t/work" "$t/readback"
w="$t/work"
python3 "$u/sheets.py" "$w/seat1"
python3 "$u/roster.py" "$roles" "$w/seat1" "$w/insert1"
python3 "$u/boundary.py" "$w/seat1" "$w/gate"
python3 "$u/execute.py" "$kit" "$w/insert1" "$w/kept13" regular lean
python3 "$u/execute.py" "$kit" "$w/insert1" "$w/style13" defense
python3 "$u/audit.py" "$w" "$t/readback"
```

`execute.py` 按可用的物理核心数分组。对照本次归档时选四个核，每个物理核心只用一个硬件线程。主机的实际编号由运行前探测决定。原程序与共享地图必须逐场完全一致，比较时不靠档位或均分相同放行。防御风格是独立试验。单独跑它不代表可在任务中途变更风格。

伤害部分在空目录准备本职和子职的候选位置，仅执行十三级目标。指定的 `shared` 只放同版的 `public-scope.csv`、`resource-index.sqlite3` 和 `resource-manifest.json`。先核摘要，再对当前执行版本调用 `strength.damage.rebuild.verify`，把 `expected` 限定为本级本人的六栏。避免在旧发行库中启动。

```bash
python3 -m strength.damage.rebuild prepare --shared "$shared" --output "$w/damage" --identity Fighter Fighter/Champion/XPHB
python3 -m strength.damage.rebuild run --shared "$shared" --output "$w/damage" --identity Fighter/Champion/XPHB --source-revision v2.41.4 --levels 13 --max-cases 1
```

`measure.py` 和 `elapsed.py capture` 是本次带时间记录的归档步骤。前者还需本轮单独采集的 `guard.ndjson`，每行依次为单调时刻、温度、伤害工作者是否已经暂停、是否正在为其他工作让路。后者读取本次试跑里程碑、两组原始 2E 日志和额外剖析记录。没有新采集的时钟就不生成新的等待占比。试读时钟截止到第一版可读文件，之后的剖析和排版不进入首次用时。

`costs.py KIT INPUTS RECORDS OUT` 针对已有全量记录，固定每 26 个开局取一个，连续检查原先的税站代码和只读地图，另列复制调用与 cProfile 诊断。只有前四轮进入速度对照。这个抽取只用于定位耗时，不能把它当成换用少量同伴的评分许可。
