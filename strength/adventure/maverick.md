# 鬼才（Maverick）的准备数

适用身份仅为 `Artificer/Maverick/ExploringEberron24`，本职为 `Artificer|EFA`。这里只核对简报前已经选好的法术，不改变旧人物，也不推算冒险成绩。[来源清单](maverick_sources.json)的 `path`、文件 SHA-256 与 JSON 指针锁定了以下正文。

- `Keith Baker; Exploring Eberron - 2024.json#/subclass/3` 经 `/subclassFeature/10` 引用 3 级 **Maverick Spells**（`/subclassFeature/11`）。准备奇械师法术时，可多准备等于熟练加值的法术；**只有这些额外位置**可从奇械师、牧师、法师三张表选。另有一道自选戏法，不占有环位置。不是整表始终准备，也不增加法术位。
- `class-artificer.json#/class/1` 的 `preparedSpellsProgression` 是普通准备数，`/classFeature/0` 限制所选法术环阶并规定长休换备。熟练加值取 XPHB 的 `Character Advancement` 表；此处是单职业人物。1–2 级没有子职加成。
- **Arcane Prototype**（`/subclassFeature/9`）须在完成长休时手持工具、支付对应环阶的 Arcane Charges，并遵守原型件数和最高环阶。只有制作者持有原型时，才可不准备该法术而通过原型施放。**Work in Progress**（9 级，`/subclassFeature/14`）是短休后一换一。**Final Breakthrough**（15 级，`/subclassFeature/15`）换的是原型中同环法术。三者都不增加日常准备数。
- 旧书 `Keith Baker; Exploring Eberron.json#/subclassFeature/9` 的 **Arcane Breakthroughs** 才有选择突破法表及分环名额的规则。旧项目 `barbs_legal.py` 中的 `Breakthrough Spells` 不是 2024 原文。`casting_book.grant_rows` 对本身份返回 `()`：没有按等级列名的赠法表，不表示正文没有额外准备。

**错误在来源投影，不在这批有环选择。** 项目生成器 `PublishedCard.sheet_data` 调用 `source_actions_delta.maverick_prepared`，在已有选择后追加至多 PB 道不重复的合格法术。`prepare.raw_profile` 用合计数填 `prepCapacity`。旧投影只认 EFA 上限和本职法表，漏了跨表选择；反而会把碰巧也在本职表上的子职选择计进普通名额。

例如项目的 10 级输入（不是书中推荐配置）为 **9 + 4 = 13**。四个额外选择是 `Healing Word`、`Shield`、`Counterspell`、`Revivify`。`Revivify` 虽也在 EFA 表上，这张人物卡确实用第 4 个额外位置选了它；因此旧投影认出 10 个本职表成员，对上限 9 报错。9 级的 6 项与 10 级的 9 项同因。换到 11 级，`Revivify` 已由本职选，子职第四项变为 `Spirit Guardians`。

新版把同一张卡追加前后的选择，与实际汇总返回的备法逐项核对。`maverickPreparations` 保存两种名额、具体选择及对应规则、生成函数、法表成员的出处。多选、越环、错表或不能追到该选项的来源时，不给准备方案；没有因为少显示名字就开放空位。只投影已证实的额外选择，不把三张表并进普通换备菜单。`known`、专长、原型与尚未单独记录的额外戏法都不能垫付有环名额。

复核：`python -m unittest discover -s tests -p test_adventure_maverick.py`。测试从实际公开生成器核对 1–20 级及 10 级规划器输入。反例是项目测试数据，不是改写历史构筑。未指定目录索引的 `source_census.one` 对该身份共得 153 项 `partial`、0 项 `unsupported`；不是全名册复跑。未经核实的其他印本、额外戏法选择、换备事件、原型消耗与施法效果均不因这次修复而视为已实现。
