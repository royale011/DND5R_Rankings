# 井壁检定和一根接长的绳

[证据与取舍](../../../docs/work-notes/2026-12-30-wall.md) · [事前约定](plan.md) · [分工前的用绳规则](recipient.py)

这是 L28 的研究入口。沿用[飞行](../flight/README.md)及[取件分工](../discovery/README.md)的签收角色库、原始 `choice.tar` 与同一项目版本。原程序与正式发布保持不变。Python 3.12，单物理核、原有温控、内存和磁盘保护，输出从一开始就在同步目录外。

```bash
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 UV_THREADPOOL_SIZE=1 NODE_OPTIONS=--v8-pool-size=1
export DND5R_SOURCE_ONLY_ROSTER=1 PYTHONDONTWRITEBYTECODE=1
base="$PWD/tools/adventure_assignment"
export PYTHONPATH="$base/flight:$base/discovery:$base:$PWD"
d=$(mktemp -d)
export TMPDIR="$d"
for group in support rope flight; do
    python -B "$base/rope/run_wall.py" "$ROLES" "$ARCHIVE" "$group" "$d/$group"
done
python -B "$base/rope/check_die.py" "$ROLES" "$ARCHIVE" "$d/support" "$d/die.json"
python -B "$base/rope/report.py" "$ARCHIVE" "$d/support" "$d/rope" "$d/flight" "$d/verified"
python -B -m unittest discover -s tests -p 'test_adventure_wall.py'
```

- support 保留原来用绳顺序。rope 改初始用绳者。两者各用第一例 78 局、第二例 67 局。flight 单独复用战士携带的 7 个原抽查开局与 74 个补查开局。三个文件不合并计数。
- ordinary 先给原先难独立下降者，carrier 预留给事前指定快手，field 只看事前决定。ground 和 lift 是原战士不飞和奇械师让战士飞。none 沿用旧判定，flash 和 die 只加一种，flashFirst 与 dieFirst 表示优先级，one 表示优先激励、只用一项。team、teamBard、teamOnce 扩到其他队员，依次优先灵光、优先激励、优先激励且只用一项。extended 与 teamExtra 另含可核实的英雄激励和战术思维。后加的全队次序对照只用于检查原观察的敏感程度。
- 各组 `*.json.xz` 的 summary 按样本、量距、批次、方案、汇总排列。diff 比较前一个方案到后一个方案，每个 More 或 Less 数场次。`*-pairs.json.xz` 逐局列原下标、位置、量距、样本、选择原因与各方案的结果。`*-visits.json.xz` 为部分关键案例的原始记录。extra 下按时点、轮、line、事件列机会和支付。`use` 区分行动前、行动后、进入移动段实际读到的用绳人和用绳资格。退出名单和费用沿用飞行凭据。
- reservedFast 是取件成功且绳已备好后预订给指定快手。fastOnRope 以确实靠绳下降为准。runWithoutLine 为有绳名额却沿壁通过。cleared 是后面的人实际处理井底释放，最后一人离开后若无人再来，不补一次读数。checks、failures、turnarounds 是检定、初次失败及补救后成功次数，any 前缀按有相应事件的出发记录计。不能把同一人的多次尝试当成不同开局。
- first-die.json 仅将 238 的游侠首颗激励放开至十个骰面，保留所有其他骰流地址和后续行动。字段依次为量距、方案、骰面、第一检是否成功、交付、人员掩码、全程耗槽、付款与回执摘要。
