# 分题计时和逐条复核

[读数与适用范围](../../docs/work-notes/2026-12-28-anchors.md) · [验收文件](../../docs/work-notes/anchors-20261228/) · [上一批](../adventure_wait/README.md)

本目录只做对照，保留原程序和原始来源。所有任务输入来自已经锁定的程序、项目证据或本目录列出的条件。标签 `rankEligible` 为假。不要接入发布器，也不要把某题的加速比移给其他题。

## 复核已存的读数

从项目根目录运行。使用 Python 3.12、Node.js 和递归检出的项目子模块。块压缩测试另需 Zstandard 命令行工具。检查会重新读取项目保留的 2E 记录，无需 2A 的本机运行包。

```bash
export PYTHONPATH="$PWD/tools/adventure_anchors:$PWD/tools/adventure_exact:$PWD:$PWD/tests"
export PYTHONDONTWRITEBYTECODE=1 DND5R_SOURCE_ONLY_ROSTER=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 UV_THREADPOOL_SIZE=1 NODE_OPTIONS=--v8-pool-size=1
lab="$PWD/tools/adventure_anchors"
python3 -B "$lab/checks.py"
node tests/adventure-anchors.test.mjs
```

[measure.py](measure.py) 先对照程序版本与输入，核验原程序和候选程序的行动摘要，再重算表格。单独的 `python3 -B "$lab/measure.py"` 只做复核。新机器应比较事件、结果、人数、分组和是否未决，不应要求秒数相同。发布的验收文件保留比较所需的摘要，不能用来代替恢复完整游戏现场的存档。

## 重新运行

在 Linux 上选择 16 个不同物理核心。计时使用相同的核心集合，按顺序运行。工作目录必须位于仓库和同步目录之外。建议在设备有 10 GiB 以上空闲时使用独立临时目录。目录里既有运行包也有可重建的测试输出，每段原则上只运行一次。不要覆盖旧验收或拷贝大批临时文件进项目。

```bash
set -eu
run_dir=$(mktemp -d /tmp/adventure-anchors-XXXXXXXX)
export TMPDIR="$run_dir"
python3 -B "$lab/replay.py" column "$run_dir"
python3 -B "$lab/replay.py" sites "$run_dir"
python3 -B "$lab/replay.py" six "$run_dir"
python3 -B "$lab/replay.py" doors "$run_dir"
```

- `column` 先查两份 4C 旧程序的签收结果。在同一开局核对逐条记录和终点，分别测量分块位置表与议价后的复用。完整验证按小组写入，可重启并核对输入和文件摘要。计时要使用新目录。
- `sites` 测 2B、3B、3C、4E 的十七级和十九级。3B 的早期小组有重复开局，仅用作回归。报告换用 64 个独立开局，区分原策略、起身时机和紧急施法。原策略的行动错误照录。
- `six` 让上面六个衍生程序分别通过原场景已有的 Node 检查。`doors` 使用早期 2E 的两批各 32 个种子、两个等级和两套量距。先查原始记录的完整性，再用派生程序核对每条详细结果。

第二组包含 [2A 旧记录](../../strength/adventure/triboar-duty.md)、2E 的床边干预和 4A 的前后两室。2A 需要本机已验证的 `trials.tar.zst`，其摘要在 [archive.py](archive.py) 内。无此档案时可按 2A 的方法重建，保留 `s1` 和 `s5` 在 `$run_dir/more/2A` 中，将下方的档案路径参数改成该 2A 目录的绝对路径。两条路径都需要现有项目所指定的历史输入。程序逐一检查运行包地址和原结果摘要。缺少原材料时可直接核对已保存的验收。

```bash
archive="$HOME/.cache/dnd5r-adventure/20261223-triboar/trials.tar.zst"
python3 -B "$lab/replay.py" prior "$run_dir" "$archive"
python3 -B "$lab/replay.py" pooled "$run_dir"
python3 -B "$lab/compare_walk.py" "$run_dir/records/paths.json"
python3 -B "$lab/replay.py" report "$run_dir"
python3 -B "$lab/measure.py" "$run_dir/summary"
```

`prior` 逐个任务独立计时，另有 4A 的四条一组、2E 的重复校验以及 2A 的两次逐项复查。每次都重新载入实际条件。压缩包含完整原始返回，可逆变换不合用时保留原字节。单独存储和成组存储各做一次回读。`pooled` 在同一进程内依次完成多项工作，逐条核对正反顺序。只有两个顺序均快于前一次最快记录，且按核心忙时计算也变快，才在本次估算里采用。此处不建立通用阈值。

新生成的验收在 `$run_dir/summary` 中。程序变更、输入、计时与机器状态都会改变摘要。覆盖范围见 [limits.tsv](limits.tsv)，新能力、不同的时点或无法证明等价的分支需要独立结算。

[compare_walk.py](compare_walk.py) 是独立的寻路对照。全量复现需要 g++ 和 C++17，临时库编译后只供本次进程使用。未安装编译器也可以核对归档表格。工具读取现行地图的邻接、可见性与跨格阻挡，保留原寻路顺序。超出适用范围时用原函数。回合内的斜步相位由同一个调用者保管。救援过程中跨回合时重新检查落脚点与新回合的移动费用。任一实际路线或费用不符即停止这一批次，回到原实现复查。
