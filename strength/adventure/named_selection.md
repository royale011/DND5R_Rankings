# 具名构筑的逐级来源

本页描述已发行的逐级输入。新评测先查[成长复核](../../docs/work-notes/2026-12-26-progression.md)，用 [career_continuity.current](career_continuity.py) 取得修正候选，并核对真实前段和印本。旧输出仍按原方法复现。

`selection(identity, level)` 接受完整的 `build:` 身份和 1–20 级，返回该级的所有已出版路线（含炮台的 `Fighter2_turret`）。不接受本职、简称或未收录身份。整批清单只列逐级增长、原稿行号与卡片指纹；程序从本版已签收的分片恢复实际资源索引，在临时目录独立重建，逐项核对原稿和卡片指纹。它不读取旧人物卡。下面的输出文件须在仓库外且尚未创建。

```sh
python -B -m strength.adventure.named_selection --out /tmp/named-selection.json
```

- **构筑（`typed_build`）**：按[固定原稿](../../data/strength/inputs/build-manuscripts/sources.json)与[原生构筑器](../damage/named_cards.py)重建原稿后，默认只给出九篇已锁定子职的兼职构筑，共十条路线、200 个等级点。传入 `--archive` 可复核旧实验的 15 篇、16 条路线与 320 个等级点；已发布的起始卡指纹仅用于核对。区分按本职选备、总兼职环位、契约位、书中法术、固定赠予与未补选容量。`source_spell_mentions` 是原稿提及，不表示已选或已备。`locked_equipment` 是生成器锁定的装备，不是全物品清单。原稿只给备选或没写明选择时，保留生成器固定的代表卡、购置时点假定或空缺，不把它们归作作者已选。法术指针指向生成器采用的印本；没有核定指针则留空，不以同名替换授权。
- **开场（`opening_runtime`）**：读取[原生开场资料](../function/named_profiles.py)并初始化[具名运行计数器](../function/named_runtime.mjs)（单卡查询需 Node.js）。`known` 是开场法术词表，不是免槽清单；备法、有限次数与动作仍要分别判定。[既有开场对照](../resources/named_entry.mjs)与[炮台施法次序](../damage/named_rotations.py)也把持有和实际支出分开。例如，咒唤微元素自施需要四环以上环位、一个动作和专注，逐次命中还要满足 15 尺；炮台的契约位不可支付。武器平台的连发手弩占一个同调位；储法装置只有一个预选法术，并非同时携带所有列举方案。没有选定的储法内容不补填。
- **执行范围**仅限构筑资料和开场计数。另见[共同送件对照](coverage.md)，那里核实走路、疾走、研究和交件。覆盖全部出版等级只说明构筑卡可复建，不代表每项能力、资源恢复、换备和交易都已实现或验证，也不改变任何已发行的分数。
