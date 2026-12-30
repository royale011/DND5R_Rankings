# 重放地精巢穴的交易与护送

[结论、依据和边界](../../docs/work-notes/2026-12-20-crag.md) · [切换条件](../../docs/weight-preview/crag.html) · [核验清单](../../docs/work-notes/crag-20261220/audit.json)

## 复查已存的结果

在根目录按锁定的子模块版本运行。试算不能写回正式评测。若只核对已存的证据和页面，无需重建整日。

```bash
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD:$PWD/tests" DND5R_SOURCE_ONLY_ROSTER=1
python -B -m unittest test_crag test_bell test_adventure_grid test_adventure_ambush test_adventure_ambush_transport
node --v8-pool-size=1 tests/adventure-crag.test.mjs
python -B -m strength.crag_view
python -B -m strength.bell_view
python -B tools/build_review_skill_bundles.py --check
```

## 从源码复算

使用项目锁定的 Python、Node 和规则资料。工作副本、临时运行包与事件明细均留在同步目录外。示例只用一核。本批并行上限为 16 和可用物理核心数中的较小值。并行时给每个物理核心只选一个逻辑处理器。

```bash
set -eu
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD:$PWD/tests" DND5R_SOURCE_ONLY_ROSTER=1
export NODE_OPTIONS=--v8-pool-size=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 UV_THREADPOOL_SIZE=1
w=$(mktemp -d /tmp/5r-crag.XXXXXXXX)
n=1
python -B -m strength.adventure.field_window "$w/sites" "$n" 1A
python -B -m strength.adventure.den_check "$w/sites" "$n"
python -B -m strength.adventure.crag_runs "$w/live" "$n"
python -B -m strength.adventure.crag_results "$w/sites" "$w/live" "$w/report"
for f in "$w"/report/*; do
  cmp "$f" "docs/work-notes/crag-20261220/${f##*/}"
done
```

可复用[上次核实过的 1A 原始目录](bell.md)，必须有原始运行包、1A 事件和两种答复的逐场记录。程序会核对上轮每一行的摘要，重建派生程序并比较内容。只想重放几个条件时，在 `crag_runs` 命令末尾加 `line line-retry` 等名称。汇总仍要求全部条件完整，不能用已跑完的一小部分生成公开结果。用新的外部目录重试，不覆盖已核验的记录。

## 读数据

- [路线表](../../docs/work-notes/crag-20261220/summary.csv)里的 `part` 有两批各 48 个开场，`all` 是两批合计。每个等级各 96 个开场。量距、路线和价格都复用这些开场。两批是同一题的新骰序，不能当作新的模组样本。
- [逐场记录](../../docs/work-notes/crag-20261220/runs.csv.gz)按 `group, level, seed, grid` 区分。逐次记录的摘要为 `witness`。答复时点、重谈时点和实际抵达用同一观察窗起点后的秒数。早期选择看 `answered` 和 `activeAtReply`。战败后看 `eligible`、`accepted` 和 `repeat`。前者是三方仍有活口，后两者分别是同意重谈及其中先前明确拒绝的场次。
- `delivered` 只数本次交易实际救回的人质。`overall` 在战败对照里还包括原先直接救回的场次。`previous` 是原先拒绝时已确认送回的场次。`onlyEarly` 中的 `unknownEarly` 在拒绝时仍未决。`onlyOld` 是只有拒绝一侧确认送回。只有明确的相反结局才能判定哪边改善。不能相加两路成功数或按结果逐场择优。
- `dead` 为全批在观察窗末记录的队员死亡人次。`deathInDelivery` 为送回人质但有队员死亡的场数。`deadAfterOffer` 只查走到交易的队伍，从这一分支的起点至观察结束增加的死亡人次。`slots` 只数后续原生交锋支付的法术位，`arrows` 为续程消耗的箭。存活到窗口结束也可能仍在危险区。
- [接战前的等待](../../docs/work-notes/crag-20261220/approach.csv)按第一人完成预备攀爬后，是否有人慢爬或跌落分组。[实送时间线](../../docs/work-notes/crag-20261220/late.csv)保留排队进场且重新交易后确认送回的场次。`liveOpen` 只数人质和原队仍有活口的未决记录。`savedFromStop` 是交易确认送回，而旧路线未决且人质已死亡或原队全灭。`stoppedInstead` 记录相反方向。
- [赎金记录](../../docs/work-notes/crag-20261220/receipts.csv.gz)中 `paid` 以铜币等值表示。保留既有动作、付款与物品交接记录，核对带回凭证前的所有动作。不生成没带回凭证时的假想报价。对每条路线都独立核实两种量距下的移动、地形和射程，一旦有严重冲突先隔离问题批次，另一套完整核验通过后才允许整批切换。

`crag_records.py` 绑定资料和地图。`crag_edition.py` 从已核实的 1A 程序生成独立副本。三个 `crag_*.js.inc` 片段分别处理原生遭遇、物品与行动、后续决策。各组的差异见 `crag_runs.py`，独立检查见 `crag_audit.py`。公开目录只留必要源码、来源定位、摘要、验证结果和脱离网络可用的对照页。
