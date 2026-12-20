# 不同冒险日从哪里开始

[评测记录](../../docs/work-notes/2026-12-20-continuity.md) · [查看两个等级的交接](../../docs/weight-preview/continuity.html) · [逐题起点与来源](../../docs/work-notes/continuity-20261220/scope.csv) · [数据清单](continuity_sources.json)

## 先找已有记录

1. 只取 `current_bank` 当期的等级与任务组合。按 `continuity_start.catalogue()` 查找同一等级下的起点建议、原文依据和需要保留的影响。起点是独立出击时的试算选择。原文定位用于核对任务或等级，不代表作者为每个起点承诺了安全长休。
2. 若同一队实际走过前段，先用 `continuity_start.begin` 核对原有记录、队员身份、量距、开场编号和交接内容。传入接收端实际读到的状态，再与出发端记录比对。不能用同职业的另一张人物卡顶上。正式测算要保留完整的实际状态。摘要只证明它覆盖到的部分。
3. 若已有记录缺了一段会影响结果的行动，局部对照可以从明确条件开始，仍列出缺口。没有前段时才考虑独立出击。独立条件必须写明每人已经成功休整。没有足够依据就保持未决。不得因缺失而套用别的路线、重置现有记录或自动淘汰参评者。
4. 任务时限、物品恢复和角色休息分别记。跨级时核对新增上限、可用次数、已用次数、现有伤势和带过来的法术选择。已知消息的受众与物品的实际持有人不能随队伍一起复制。法术位、生命骰、回气与法术效果的时钟不得在进入新房间时重置。
5. 这里接入了 4E 从 18 级抵达甲壳脊到 19 级人物卡的有限交接。接战前的阵容和资源可核验，之后原有的守军空档仍在。跨等级有承接关系的两个任务也要按各自目标分开检验，不能把上一章的行动重记为新成绩。

## 从源文件复算

使用仓库固定版本的子模块。所有执行包、明细和分段输出放在同步目录外。以下命令用一颗物理核心，可把进程数改为本机可用物理核心数和 16 中的较小值。每个阶段使用新的输出目录。历史记录可用下方的检查命令直接复核。

```bash
set -eu
export PYTHONDONTWRITEBYTECODE=1 DND5R_SOURCE_ONLY_ROSTER=1 PYTHONPATH="$PWD:$PWD/tests"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 UV_THREADPOOL_SIZE=1 NODE_OPTIONS=--v8-pool-size=1
w=$(mktemp -d /tmp/5r-continuity.XXXXXXXX)
n=1
python -B -m strength.adventure.continuity_previous "$w/cave"
cp "$w/cave/first.jsonl" "$w/first.jsonl"
python -B -m strength.adventure.continuity_trials "$w/programs" "$w/checked" "$n"
python -B -m strength.adventure.continuity_late "$w/programs" "$w/checked" "$w/instrument" "$n"
python -B -m strength.adventure.continuity_late "$w/programs" "$w/checked" "$w/mercy" "$n" --spare
python -B -m strength.adventure.continuity_late "$w/programs" "$w/checked" "$w/late" "$n" --sequential
python -B -m strength.adventure.continuity_column "$w/column-programs" "$w/column" "$n"
python -B -m strength.adventure.continuity_faces "$w/column-programs" "$w/faces" "$n"
python -B -m strength.adventure.continuity_report "$w" "$w/result"
diff -qr "$w/result" docs/work-notes/continuity-20261220
```

```bash
python -B -m unittest test_continuity test_daystart test_adventure_grid test_adventure_outlook_ridge test_adventure_reseal test_review_skill_bundles
node --v8-pool-size=1 tests/adventure-continuity.test.mjs
python -B -m strength.continuity_view
python -B -m strength.daystart_view
python -B tools/build_review_skill_bundles.py --check
```

## 逐场核对

- `scope.csv` 的 `paired` 记录检查过的两种量距。每个位置都检查了存在实际前段、独立休整、部分失败以及信息不足四种输入。`full` 只表示本次是否补齐全职业整日结果。
- `previous.csv` 是旧记录的核对。2D 的 `priorClosed` 指未完成第一段，`laterPaid` 指花了额外重试时间。税站的这两栏分别指已使用返程卷轴和本次折返已支付。两处的 `confirmed` 分别为装回宝石和已记录的会面，不能把两个任务相加。
- `incoming.csv.gz` 逐场列出 18 级进度和余量。`saves.csv.gz` 每行是一人一次受喷发影响。`route.csv` 包含各批与合并值，`hit` 是人次，`exposed` 是场次。`loss` 表示专注中断等待接战，不能当作任务失败。场次合计包含同一颗开场种子对应的多项对照。
- `handoff.csv.gz` 用开场、队形和策略定位后续记录。三列对应旧余额、保持当前生命、保留已受伤害。相同开场且实际交接内容完全一致才共用后续计算。旧余额只对照同一套独立起点。未抵达者不接后续战斗。
- `tape.csv.gz` 保存战斗证据。攻击、招架、传奇动作、回气和豁免按轮次、行动和行动者独立取骰。额外 d20 不改变同一击的 d8。旧顺序骰仅列敏感性。击昏分支核对同一伤害、施法、封印、再生、发言和听众。
- `pairs.csv` 的加减均指保留伤势相对保持当前生命多确认和少确认的次数。`kas.csv` 的 `informed` 为按行动取骰时听到地点，`before` 为按旧骰序听到地点，`spared` 为有条件的留活口对照。`phase=-1` 合并五种喷发顺序，仅用于看变化。`chime.csv` 的每名角色只计有机会的场次，不能把四人相加。每个 `extra` 栏只选原本没取得地点的记录。`clock.csv` 独立测试持有、使用和黎明。
- `column.csv` 的 `column` 是预设开场，`faces` 是完整骰面。两种出发条件分别执行，不相加。送达目标保留千人分母，先头、殿后各四人另算。
