# 复核 3A 的等待和其他场景的分支

[结果和限制](../../docs/work-notes/2026-12-28-wait.md) · [实测数据](../../docs/work-notes/wait-20261228/summary.json)

本目录是独立核验工具，依赖[上一版的实际执行包和核验器](../adventure_exact/README.md)。程序不输入榜单，也不修改历史材料。测试环境为 Linux、16 个物理核心、Python 3.12、Node.js 26.15.1 和 Zstandard。以下命令在仓库根目录运行。只希望查表和做拒绝测试时，执行第一组即可。

```bash
set -eu
lab="$PWD/tools/adventure_wait"
base="$PWD/tools/adventure_exact"
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$lab:$base:$PWD:$PWD/tests"
export DND5R_SOURCE_ONLY_ROSTER=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 RAYON_NUM_THREADS=1 UV_THREADPOOL_SIZE=1
export NODE_OPTIONS=--v8-pool-size=1
node "$lab/bound.mjs"
python3 -B "$lab/checks_wait.py"
```

## 从原始输入重跑

需要本机的配套规则和模组资料。先在同步和仓库目录外创建临时目录。各步顺序执行。线程和时间由本机情况决定，脚本没有下载依赖或写入评测库的步骤。若已经完成同一版本的上一轮复核，可以复用那里的 guided 和 road 两个目录。输入必须匹配约定的内容地址。

```bash
labwork=$(mktemp -d /tmp/adventure-wait-XXXXXXXX)
export TMPDIR="$labwork"
python3 -B -m strength.adventure.giant_posts "$labwork/posts" "$labwork/guided" 16
python3 -B "$base/compare.py" "$labwork/guided" "$labwork/road"
pack="$labwork/road/6bf267880e486bfa39b986bec1dadecad8b1b36d00f29a31371a170612587040"
python3 -B "$lab/sweep.py" "$pack" "$labwork/fast6" "$labwork/guided"
python3 -B "$lab/stress.py" "$pack" "$labwork/stress6" "$labwork/guided"
python3 -B "$lab/hold.py" "$pack" "$labwork/hold6" "$labwork/guided"
python3 -B "$lab/trace_bytes.py" "$pack" "$labwork/trace_bytes6" "$labwork/guided"
python3 -B "$lab/columns.py" "$labwork/guided" "$labwork/pack6"
python3 -B "$lab/windows.py" "$labwork/forest6"
mkdir "$labwork/cove"
python3 -B -c 'from pathlib import Path
import sys
from strength.adventure.storm_cove_edition import build
print(build(Path(sys.argv[1])))' "$labwork/cove"
python3 -B "$lab/cove.py" "$labwork/cove" "$labwork/sea6"
python3 -B "$lab/entire.py" "$labwork/cove" "$labwork/bayfull6" trial
python3 -B "$lab/entire.py" "$labwork/cove" "$labwork/bayfull6" direct
python3 -B "$lab/report_wait.py" "$labwork" 6 "$labwork/summary"
python3 -B "$lab/checks_wait.py" "$labwork/summary"
```

同一台机器上不要同时运行两组计时任务。需要把前两行参数交给独立进程管理时，保留变量所指的实际工作目录。2D 全部重放的最后两步可以在中断后对同一目录重新执行。每组不超过 128 条，只有完成校验才会写入。重读时核对输入、程序、摘要和逐条历史返回。两套执行器都完成并比对以后才有 `review.json`。其他计时项使用新的外部结果目录。二次复核应比较具体记录，耗时和内存随负载变化。

## 验收范围

- [条件和到期时间](watch.inc)、[时钟与审计](clock.inc)和[恢复巡逻](idle.mjs)只适用于由 [quiet.py](quiet.py) 生成、通过 [sweep.py](sweep.py) 的 3A 程序。两轮巡逻的长度、行动边界和狼群移动数量都取自这个版本。每个进程只接一对出征。干预时点由调用方事先登记，不能交给角色决策。
- `shadow` 逐轮行走，额外复核来自缓存的遮挡、施法选择和院外视线。两种出征顺序的事件和完整结果分别对照旧程序。遇到不支持的等待状态按原速度行走。出现不一致时整组结果失效，回到对应版本的独立运行，不能挑选对参评角色有利的一条。
- [海湾](cove.py)与[猎人](windows.py)没有照搬狼群的周期。海湾每一次消息访问仍按接收人和有效期过滤。猎人按触发条件复用同一开场下的分支。使用事件骰面时以种子、事件地址、面数共同确定，绝不把角色的知识或资源交给替补。
- [汇总脚本](report_wait.py)检查两套原始验收表、每组的时间与份数、每段跳转和存储回读记录。若资料、程序或支持的状态有改动，先独立执行并重新核验。仍按[原量距约定](../../strength/adventure/grid.md)整批回退。
