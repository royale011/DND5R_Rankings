# 复算失能后的接应和候选任务

[火蛇与苏醒](../../docs/work-notes/2026-12-18-seagrow-aftercare.md) · [冰原与沉船](../../docs/work-notes/2026-12-18-journey-and-salvage.md) · [证据与交涉](../../docs/work-notes/2026-12-18-chain-windows.md)

这些程序不写公开评分。使用项目当前的 Python、Node、已固定的规则子模块和外部空目录。每个命令新建自己的产物，重测时另开新目录。小样、运行包和大量中间文件始终留在同步区外。

## 核对已保存的结果

```bash
export PYTHONDONTWRITEBYTECODE=1 DND5R_SOURCE_ONLY_ROSTER=1 PYTHONPATH="$PWD:$PWD/tests"
python -B -m unittest test_seagrow_blackout test_frozen_journey test_salvage_watch test_chain_windows
node tests/adventure-fungi-aftercare.test.mjs
```

[1B 验收](../../tests/test_seagrow_blackout.py)重建表格，对四名原队员分别核对净增和归属，检查错配、回溯改写、失效计时与独立掷骰。[旅行](../../tests/test_frozen_journey.py)、[交箱](../../tests/test_salvage_watch.py)和[剧情条件](../../tests/test_chain_windows.py)另用规则推算、临界点和原生角色包重算。

## 从二级队伍重新跑 1B

先按[上一版流程](fungi_retreat.md)重建外部工作目录里的 `$w/primary`。两批额外开场使用同一套已核验的角色和敌人程序。以下保留前一次的 `w` 和物理核心数 `workers`。

```bash
set -eu
d=docs/work-notes/seagrow-aftercare-20261218
python -B -m strength.adventure.seagrow_blackout "$w/primary" "$w/aftercare" "$workers"
python -B -m strength.adventure.seagrow_blackout_report "$w/aftercare" "$w/tables"
cmp "$w/tables/report.json" "$d/report.json"
python -B -m strength.adventure.seagrow_fire_dice "$w/aftercare" "$w/tables/events.json.gz" "$w/isolated" "$workers"
cmp "$w/isolated/fire-dice.csv" "$d/fire-dice.csv"
```

只复算表格可以把第二行 Python 命令的输入换成存档 `"$d/events.json.gz"`。每一行都有自己的开场编号，`cases.csv` 的 `id` 是本轮顺序，`panel`、`original` 和 `role` 一起定位上一轮记录。普通替补只运行一次，再与法师的两种护甲条件配对。

`archive` 复现上回的战斗终点。`wait` 和 `fuel` 分别代表没有抵抗者时火蛇停止和继续攻击。只有真正走到分歧的开场才重新执行，其他开场复用已经核验的相同结果。`Fresh` 表示在安静等待至少一轮后重新接敌时重掷先攻。等待时仍接续原时钟。每个人的第几次稳定决定该次独立恢复骰，先后醒来不互换时钟。新接敌没有给角色补发资源或告诉他们未来结果。战斗开始后保留施法、装备与威胁区域的原有限制。

`A` 为确认返回，`D` 为死亡。只有旧记录可能含有未定的 `S`。最终验收仍要检查到时截断、在安全区域但没回去等其他状态，此批四种结果中都没有这些情况。收礼需要核对物品易手。不能拿活着返回的队员数代替收礼，不能拿收礼次数代替全员返回。

## 重算新任务的条件分支

```bash
set -eu
out=$(mktemp -d /tmp/5r-window.XXXXXXXX)
python -B -m strength.adventure.frozen_journey "$out/ice"
python -B -m strength.adventure.salvage_watch "$out/deck"
python -B -m strength.adventure.chain_windows "$out/plot"
cmp "$out/ice/audit.json" docs/work-notes/frozen-journey-20261218/audit.json
cmp "$out/deck/audit.json" docs/work-notes/salvage-20261218/audit.json
cmp "$out/plot/audit.json" docs/work-notes/chain-windows-20261218/audit.json
```

- 冰原的 `journey.csv` 先按原书任务和每日行军推进，再核对最慢一人、寻路和拿药时间。`before30` 严格早于第 30 天，`by30` 包含第 30 天。`meanBy60` 只对第 60 天末前已完成的分支取平均。`noResult` 与 `lostToDisease` 分开。其他疾病造成的后果、没有取到药、随机遭遇花掉的时间和后续资源尚未接入。口粮表 `stock.csv` 中 `empty` 只有营地物资，`intact` 保留原起装，`self-catered-voyage` 另减去四人九天船程。出现 `missingAtSea` 时，后面还须先解决船上缺口。
- 沉船的 `relay.csv` 单列起箱、交接、翻船后待救与中断。`guide-first` 表示向导的先攻在前、护卫负责最后的起箱检定。表中的 `protected` 是一次确实触发掩护时的结果，`withCast` 才计入施法者倒地和伤害不足的可能性。`clocks.csv` 的 `arrive` 从抵达时开始承伤，`waiting` 从第 10 轮开始承伤。四人队里的其余成员不自动帮忙。这里只研究指定人手的交接机会，余下的法术位是开场条件，需要前段实际付款来确认。
- `windows.csv` 是 15 个候选在当前试排中的有效范围，仍须检查完整的任务链。若同一章先做另一件事，调用 `chain_windows.plan(..., first="censer")`，完整替换该位置，不能增添题量。`speech.csv` 的 `personal` 只看本人，`team` 允许同伴按已知熟练接手。第四位是普通同伴或固定诗人。表中分开列出不同能力模板，尚未给模板、NPC 处境或扮演路线估算出现频率。

本次在 NERO-FLOW 上复现，`5etools-src` 为 `59e39df`。程序与上次对照的差别有实际回归用例。先修了最后一名活人已经稳定、晶体尚未破坏时的提前结束，重放全部 3,200 个开场。重新校验短暂中断不触发新先攻。冰原的快慢行军优势在开发时曾写反，现用独立的累积概率交叉核对。施法检查另外区分了手持长棍与未持、有无材料、姿势和休息。
