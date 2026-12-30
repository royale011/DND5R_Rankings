# 十二级遗产交涉的一次迁移验证

[原试验](../../../docs/work-notes/2026-12-27-nightsea.md) · [跨题成本与范围](../../../docs/work-notes/2026-12-30-transfer-cost.md)

本目录只计算已经具备沟通条件、可以争取抄录的交涉。并未改动原始交涉程序。旧档的 plain 与 mean 对照均按原方式核实。十二级的 548 个输入组先整体核对，只选择提前指定的四个参评位置及其原有同伴，按人物卡原份额计算。在成功和失败分支上分别核账。负例并非普通团风的发生率。

Python 3.12，按项目约定的单物理核、温度、内存、供电与占用保护分别执行。原始 `OPENINGS` 沿用 [opening_index 的签收输入](../../../docs/work-notes/2026-12-26-opening-cards.md)，需要同一份 manifest.json、rows.xz 和 cards。中间资料保存在同步区外，最终文件不覆盖旧档。

```bash
set -eu
export PYTHONPATH="$PWD"
export DND5R_SOURCE_ONLY_ROSTER=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
d=$(mktemp -d)
export TMPDIR="$d"
lab=tools/adventure_assignment/sea
python -B "$lab/panel.py" "$OPENINGS" "$d/cases.json"
python -B "$lab/verify_court.py" "$d/cases.json" "$d/read"
python -B "$lab/usage.py" "$OPENINGS" "$d/read/checked.json" "$d/usage.json"
python -B "$lab/measure_court.py" "$d/cases.json" "$d/clock"
python -B "$lab/local_cost.py" "$d/cases.json" "$d/micro.json"
python -B -m unittest discover -s tests -p 'test_adventure_*flash.py'
```

`cells.json.gz` 每行依次为参评位置、三名同伴、条件，再按 checked.json 的 columns 列出精确值。accept 是同意副本的概率，wind 是只有战术思维改变结果才消耗回气的概率，uses 是实际花反应的概率，gain 是相对旧 mean 增加的确认概率。providers 是有实际补救机会的配法质量，self 是自己发言且自己支付的概率。conditional、offers 给出分支记录和候选数，不是发生频率。aggregate 的前六项在每个位置除以 286 后得到条件均值。

`usage.py` 只做动态到达验证和相同函数体检查，不参与性能计时。独立进程的启动、加载、汇总和写出核验记录在 timing.json。每对进程轮流先运行，核验相同的四项输出字段。local_cost 只计已有检定上下文上的候选发现和扣费，包含没有可用候选的失手机会。程序计时不包含作者决定、开发或阅读规则的时间。
