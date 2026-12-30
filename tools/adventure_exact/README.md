# 冒险日的等价计算和本地存储试验

[实测范围与限制](../../docs/work-notes/2026-12-28-exact.md) · [检查依据](../../docs/work-notes/exact-20261228/checks.json)

本目录仅供核验。没有接管正式发行入口。使用 Python 3.12、Node.js、Linux 和 Zstandard 命令行工具。计时用 16 个物理核心。复查现有表格不需要重建角色总库。

```bash
export PYTHONPATH="$PWD:$PWD/tests" PYTHONDONTWRITEBYTECODE=1 DND5R_SOURCE_ONLY_ROSTER=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 UV_THREADPOOL_SIZE=1 NODE_OPTIONS=--v8-pool-size=1
lab="$PWD/tools/adventure_exact"
python3 -B "$lab/checks.py"
```

## 重新计时

下面各步需要项目锁定的子模块与材料。选择仓库和同步目录之外的本机临时空间。工作目录必须是新目录。上次执行约占 8 GiB 临时空间，机器负载与数据版本会影响时间。只有复现已签收的旧版全量数值需要完整的本机档案，公开分发包缺少其中的独立分项。

```bash
set -eu
run_dir=$(mktemp -d /tmp/adventure-exact-XXXXXXXX)
export TMPDIR="$run_dir"
workers=16
python3 -B -m strength.adventure.giant_posts "$run_dir/posts" "$run_dir/guided" "$workers"
python3 -B -m strength.adventure.capacity_shelves "$run_dir/books" "$workers"
cmp "$run_dir/books/shelves.csv" docs/work-notes/capacity-20261227/shelves.csv
python3 -B "$lab/jobs.py" "$run_dir/books" "$run_dir/schedule"
python3 -B "$lab/compare.py" "$run_dir/guided" "$run_dir/road"
python3 -B "$lab/vecna.py" "$run_dir/vecna" full,Wizard,Bard,Paladin,Rogue 4,9 "$workers"
python3 -B "$lab/crown.py" "$run_dir/crown" "$workers"
python3 -B "$lab/traffic.py" "$run_dir/guided" "$run_dir/native"
python3 -B "$lab/slabs.py" "$run_dir/native" "$run_dir/frames"
```

- 索引中的第 0 位留给替补，余项依次对应配法序号。它只给出出发位置和可追溯的输入指纹。必须另行取得同版本的合法人物和真实前段状态，按配法原份额汇总。两路同组领取，不能在第一条结束后删去第二条。
- 3A 的检查仅适用于锁定脚本和十六个已验证的案例。由原始运行包派生，不修改历史执行器。恢复位置在第 9,509 秒和下一轮之间。如果某条敌方策略会提前得知警报、这个时点已经进入下一轮、结果或动作摘要不同，停用该组派生结果，回到独立重放。脚本会中止出表。不能在同一张成绩表里挑选有利分支。
- 维克那沿用同一批已核实的出发，比较每个进程一次领取 4 场和 9 场。检查每条到达记录与决战摘要，也检查未能到达的前段。后续改进须重新验证。
- 王冠条件限定在安全区的固定近战阵型。输出包括实付与剩余状态、逐事件摘要和未决标签。对两种反制选择分别检查原始输出。任一地图检查不通过时，先停用这份计时。主评回退依 [方格量距](../../strength/adventure/grid.md)执行。此处没有资格把未决结果折作失败。
- 3D 和 4B 保留原程序的所有返回字段。每批有独立的状态字典，相同版本号仍要核对整个状态。解码后的事件只能作为回放凭据读取，不能把一条记录的可变对象拿去更新另一条。

## 独立复核向量

把 `source` 指向同版的本机完整公开资料目录。脚本先检查发行清单，从原分项重建，再与原始综合向量比较。用旧版归档构筑只为复查数值一致性。不得因此恢复已退出的构筑。

```bash
source="$PWD/data/strength"
python3 -B "$lab/rebuild.py" "$source" "$run_dir/basis"
python3 -B "$lab/size_check.py" "$run_dir" "$run_dir/sizes"
python3 -B "$lab/sizing.py" "$run_dir" "$run_dir/estimate" "$HOME"
python3 -B "$lab/evidence.py" "$run_dir" "$run_dir/summary"
```

`sizing.py` 只读取指定设备的可用空间，输出包含本机余量。公开摘要只收录规模、运行时间、覆盖与校验凭据。再次计时时核对事件和结果，运行秒数、压缩字节数和 SQLite 页布局可能发生变化。与角色评分相关的 `float64` 坐标不量化。新评分版本仍需完成各题实际重放后才能交付。

## 另存本地副本

以下是可选操作。选用本机用户目录的文件系统，缓存父目录须已存在。目录外其他任务仍能消耗磁盘，因此设备剩余空间必须在每次写入时重新检查。预估时可以另留临时工作余量。已有档案不会自动清除。

```bash
cache="$HOME/.cache/adventure-vector-review"
python3 -B "$lab/retain.py" pack "$run_dir/basis" "$cache"
```

回读时令 `tag` 为上一步实际打印的归档摘要，使用新的临时目录。

```bash
python3 -B "$lab/retain.py" read "$cache" "$tag" "$run_dir/recovered"
cmp "$run_dir/recovered/score-basis.sqlite3" "$run_dir/basis/rebuilt/score-basis.sqlite3"
cmp "$run_dir/recovered/build-score-basis.sqlite3" "$run_dir/basis/named/build-score-basis.sqlite3"
```

只有获得最终清单、所有分块和解压后的完整校验才算成功。写入途中暂停，可以用相同输入再次执行打包。已核实的同内容块不再写入。并发写、调换环境、截断、磁盘不足和索引不一致均拒绝发布成功记录。实际取出时，只有最终出现 `verified.json` 的目录才能使用。
