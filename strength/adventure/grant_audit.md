# 法术授权审计

```text
python -m strength.adventure.grant_audit --out /tmp/grant-audit.json
```

输出必须是仓库外一个尚不存在的 `.json` 文件。名单取自当前公开版的已收录身份；不读取成绩或资源索引，不生成榜单，也不改变任何法术资格。每条记录给出身份、分支、原始 JSON Pointer、整文件与节点的 SHA-256，以及共享解析器实际产出的种类、门槛和法术版本（或没有产出）。`requestedPrint` 为空表示 UID 没写版本，并不等于引用新版；`versionMismatch` 只表示具名来源与实际查找结果不同，需要核版本，不能一律按错版处理。

| 原文实例 | 可核查的差异与冒险日影响 |
| --- | --- |
| 发明学派（`UAThreeSubclasses`） | `Reckless Casting` 的 45 个具名 d10 结果被列为常备。例如 `/subclassFeature/15/entries/6/rows/3/1` 的 `Fireball` 把骰面 4 当作角色 4 级门槛。应分开核随机动作及环位支付，不应据此腾出普通准备位；10 级换备依赖已有法术书，14 级能力改变随机表，不是额外常备。 |
| `Magic Missile Mage`（`ValdaPlayerPack2`） | `/subclassFeature/36` 的具名免费入书与限次无环位施放是两条规则；后者按智力调整值计次（至少一次），短休回一次、长休全回。共享的 `known → always` 把法术移出普通准备选择。应分别核入书、准备与独立次数；这条授权不能给其他法术补入书位。 |
| `Psionics (UA)`（`UAFighterRogueWizard`） | `/subclassFeature/15` 和 `/subclassFeature/21` 各需要一次实际选择。解析器取了首项，生成 3 级 `Friends`（原文 2 级）和 10 级 `Dominate Person` 的 `always` 行。`Mental Discipline` 的选中项可入书，且另有每长休一次无环位施放；不能把首项或复数备选全算为常备。 |
| `Coven Patron`（`ObojimaTalesYatamon`） | `/subclassFeature/23` 明列 3 级 `Shared Vision` 和 7 级 `Pacify Monster` 常备；两个 `ObojimaTallGrass` 引用也出现在明确授权数据中，但均未生成共享授权行。应核对具名跨书引用与两种书目下的卡片；这不等于整册开放，也不证明所有其他施法路径都缺失。 |
| 对照 | `Life Domain`（`XPHB`）的 `Revivify` 是有明确版本的 5 级常备。`Nornbound` 没有结构化具名授权，却有正文明确支持的职业等级常备表；不是所有表格回退都错。`The Fathomless` 的扩展列表仍是列表，不等于常备。 |

`mismatch` 表示发现具体解析差异。`omitted` 表示共享程序在这个位置或等级没有给出原文所列法术。`review` 表示需要进一步核对。`adventureDay` 只定位可能受影响的卡片栏、等级和书目。实际待遇仍须核对取得、准备、付款和效果。程序只能识别部分结构和措辞，不能据此排除其他遗漏。

## 18 个指纹差异

第一次核到了 541 个身份。其余 18 个都找到了可以重复检查的原因。程序仍要求重建结果与登记时的指纹完全相同。任何其他改动会保留在 `gaps` 里。

- 17 个可从 v2.41.4 还原到 v2.41.3 登记内容。[逐处差异](grant_revisions.json)只允许恢复登记时的页码，或把特定句子里的 `feat` 改回 `Feat`。这一步只用于对照，审计仍读当前原文。
- 灵能使的旧清单收进了同一文件的 26 条职业特性。现行成长表及其引用链只指向其中 24 条。把余下两条 `Attack Mode` 和 `Defense Mode` 放回旧清单能重现当时的指纹。这两条不会自动授予角色。

另排除了 60 个专精误报和 4 个旧版等级误报。死亡骑士和恶魔猎手各自只用通用列和自己专精的一列。两个旧版德鲁伊结社的 2 级法术按项目兼容规则在 3 级取得。

## 复核后如何使用

`python -m strength.adventure.grant_terms --out /tmp/grant-terms.json` 把这批明确差异按实际取得方式分开。已有法术书、取得一个选择、始终准备、扩表和有限次施放不能混算。代码只修订这些具体来源的判据，未将结果注入旧运行包。

例如 `Decisions().terms(LEYLINE, 7, attuned='Forest')` 查询已经满足森林地脉同调条件时的附加法术。只在该条件下列出对应的常备资格，不能把它写进法术书。`chosen` 参数按取得等级指定一项真实印本，未给选择时只列备选。查询结果本身不能证明角色已同调或已选取。
