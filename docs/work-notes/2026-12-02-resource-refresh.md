# 12 月 2 日规则资源更新

> 本文记录当时的试评。标有“旧档”或“旧路径”的链接说明原材料的位置与留存状态，现行结果见[公开数值索引](../../data/strength/score-tables/README.md)。

| 子模块 | 操作前提交 | 当前提交 |
|---|---|---|
| 5etools-src | `2512db75` | `59e39dfb`，v2.41.4 |
| 5etools-cn | `5cc0bbe2`，cn2.0 | `d7893712`，本地 `main` 跟踪 `origin/main`，父库也已指定这一分支 |
| 5etools-homebrew | `7d87b003` | `7af8199d` |
| 5etools-unearthed-arcana | `7c93aee1` | `7c93aee1` |
| DND5e_chm | `aa85d168` | `aa85d168` |
| DND2014_legacy | `3a119510` | `3a119510`，沿用归档版本 |

英文和中文新版本收录了《Dungeon Master’s Screen: World of Warcraft》及奥妮克希亚（Onyxia）。合作资源镜像加入 Kobold Press 的《Cat and Mouse》，含 Grimalkin Eye 和该冒险的生物。第三方作者的种族或专用资源继续依所评出版物的书架条件取得。[英文屏风](../../5etools-src/data/book/book-xscreenwow.json) · [中文奥妮克希亚](../../5etools-cn/data/bestiary/bestiary-wow.json) · [合作冒险](<../../5etools-homebrew/adventure/Kobold Press; Cat and Mouse.json>) · [逐对象差异（旧档）](damage-source-rebuild/historical-materials.md#archive-fedcc5497c23)

本地 KibblesTasty 作者合集已有军阀本职、八个玩家包流派、三个专长、Manipulate Earth 和两种怪物。四面军旗的数字版物品正文来自用户提供的 D&D Beyond 页面。Badooga 的同名 Banner of Command 属于另一作品的职业特性。用户提供的四条正文现已按物品编号、收费、手位、回合时点和距离保存。[四旗核算条件](published-coverage/warlord-publication.md) · [新旧版本中的逐名搜索](resource-refresh-20261202/four-banners.csv)

新版中文工作流明确使用不全书的本地目录校对译名，并有独立的翻译数据库同步流程。两处资料仍须核对具体版本及已收录范围。中文库的 WoW 法表有 69 条，包含「神圣新星」和「圣盾术」。[本地 WoW 中文法表](../../5etools-cn/data/spells/spells-wow.json) · [译者的语料校对说明](../../5etools-cn/codex-skills/sync-cn-to-db/SKILL.md)

资源刷新时原有两个清单分别有 608 和 620 个唯一条目，逐键核对勾选与量尺，另验 15 个构筑行。26 个公开条目采用新索引中的中文名称，16 条旧的缺译说明得到同步修正。五个当前子模块内原有的 88 个未跟踪文件逐一对过 SHA-256。清单专项测试的 13 项均通过。

随后按用户明确的范围移除了外部作者投稿榜的 554 份 Markdown 评测（含一份旧评）及其清单，并清理了校验用的外部清单副本。默认资源刷新只维护公开出版与 UA 清单，已实际重跑并验证外部目录未重建。自家创作在被忽略的私有目录独立处理。

新旧英文源的 120 个 XMM 基准目标、300 组职业等级法术位和 1,800 个原生伤害分项的 64,268 条候选路线已做成对核查。心灵之楔的持续时间现在标为一轮。规则正文的初次伤害照常发生，持续到下一轮的是后续豁免惩罚。通用行动提取已按初始智力豁免保留 60 尺的 1/2/3/4d6，旧新版的动作记录相同。[行动提取](published-coverage/spell_actions.py) · [字段级变化（旧档）](damage-source-rebuild/historical-materials.md#archive-4fb69929f508)
