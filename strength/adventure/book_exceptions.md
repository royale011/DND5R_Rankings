# 三个法师子职为何出现书里没有的准备法术

在 [133 个构筑选项](../../docs/work-notes/adventure-policy-evidence/reassessment-20261212/book-conflicts.csv)里，角色准备了原法术书没有的法术。**这 133 项全部保留为待查。** 复核范围仅为下列三个公开身份。按公开普查默认入口（`same`、`window=0`、`stock=0`、`paid=False`），逐一重建 1–20 级；这里计的是最终备选（原生产器去重后），不是 `raw_profile` 被调用的次数。飞弹魔法使另核 3 级 `related` 反例，不加入 133。

| 身份 | 备选数 | 原始表反例与结论 |
|---|---:|---|
| `Wizard/School of Invention (UA)/UAThreeSubclasses` | 127 | 5 级混合卡的 `Counterspell` 在 `chosen`、`releasable` 中，不在原 `book`；投资版同级的 `Kinetic Jaunt` 也如此。8–11 级另见侦察卡的 `Web`；高等级见 `Haste`、`Sending`、`Suggestion` 等。源文没有把随机表变成永久授法。 |
| `Wizard/Magic Missile Mage/ValdaPlayerPack2` | 4 | 3、4 级混合卡补入 `Shatter`，但没入书；3 级投资混合卡的 `Flawed Reconstruction` 亦然，尽管它出现在 `raw.longBook`。独立、真实的魔法飞弹入书授权不能替代这两道法术的书位。 |
| `Wizard/School of Biomancy/HelianasGuidetoMonsterHunting` | 2 | 5 级投资混合卡的 `Kinetic Jaunt` 在 `chosen`、`releasable`，不在 `book` 或 `expanded`。将其他法术划入 Biomancy 并降低已符合资格的抄录成本，不是为这个书位买单。 |

## 印本、授予与实际生成路径

- **发明学派（5E UA）**：`UAThreeSubclasses` `/subclass/2` 链接的 `Reckless Casting`（`/subclassFeature/15`）要求动作；戏法随机掷表，耗槽分支按环掷两次并选结果（高环上限与 14 级 `Controlled Chaos` 一并核对）。非本职法术也仅在以此特性施放时算作本职法术。`casting_book.grant_rows` 在没有 `additionalSpells` 时误将非戏法表的 45 个具名 d10 结果当作 `always`：例如 3 环表面值 **4** 的 `Fireball` 被当作 **4 级**常备，随后 `loadout` 排除这些固定项并从候选菜单补足 `chosen`。运行时生产器同时保留另一个带 `requiresBlindDraw` 的随机动作；这个真实条件不能被误读为常备。10 级 `Prodigious Inspiration`（`/subclassFeature/18`）只能从已有书中换备；14 级 `Controlled Chaos`（`/subclassFeature/19`）改用更高的随机表。同样不为反例补书。早期、侦察、高等级缺口都保留；未宣称发明学派不能随机施放。
- **飞弹魔法使**：`ValdaPlayerPack2` `/subclassFeature/35` 链接 `/subclassFeature/36`。3 级 `Magic Missile Savant` 明文免费将同版 `Magic Missile|XPHB` 加进书，另给有限次免槽施放（智力调整值、至少一次；短休返一次、长休全返）；并未写始终准备。生成器把 `/subclass/5/additionalSpells/0/known/3/0` 读成 `always`。样本的固定底盘已经有魔法飞弹在书里，不能推论赠法退还或腾出另一个入书名额。没有投资的混合卡过滤掉魔法飞弹后，通用补位选了 `Shatter`。4 级 `evocation=True` 路线还存在 AU `Evocation Adept` 的独立常备候选（`feats.json#/feat/112/entries/3/rows/1/1`）；本接口没有该专长的购买史，不认定取得。即使上游另证实专长，专长常备也不会把一个普通 `chosen` 位变成已入书位。
- **区分可学、已学与菜单泄漏**：`ValdaPlayerPack2` `/spell/7` 的 `Flawed Reconstruction` 确实在 XPHB 法师法表。观测原生产器的 3 级投资混合卡：`loadout` 找不到可替换的新入书项（`charged=False`），随后通用补位仍选了它。`spellmetadata` 又因 XPHB 底盘 `preparedSpellsChange=restLong` 将这道出版候选加入 `custom`／`flex`；`raw_profile` 用 `flex` 与继承字段取并集形成 `longBook`。这不是实际书位。对照同版 3 级投资侦察卡，确实替换了 `Misty Step`；4 级投资混合卡确实替换了 `Knock`。后两条能在各自原 `book` 看见取得；它们不能为其他配置或早一级补证。本审计不检查这些对照的整张长休、短休或准备账本。
- **School of Biomancy**：`HelianasGuidetoMonsterHunting` `/subclassFeature/90` 链接 2 级 `/subclassFeature/88` `Biomancy Savant`。表中 `Haste` 等改为 Biomancy；抄录 Biomancy 法术时金币和时间减半。生产器将 `/subclass/8/additionalSpells/0/expanded` 读为 `list`，按槽阶开启（通用项目门槛至少 3 级，不是该印本的 2 级特性门槛）。`Kinetic Jaunt|SCC` 是法表候选，但不在印本表中，原选择也无入书凭据。`Self Improvement` 的 Firefly Skin 可给自身用 `Light` 的条件路线，`Endocrine Overload` 的 Swift 有 `Haste` 的效果；这两处均不授予该普通书位，也不是本反例的来源。
- **职业底盘与印本**：核了 `class-wizard.json` 的 PHB `/classFeature/1` 及 XPHB `/classFeature/16`：普通准备依原书；升级选择和额外抄录分别有条件。发明学派、Biomancy 印本标 PHB，项目实际固定构筑用 XPHB 底盘（`/class/1`），不能把项目夹具当成旧版印本原生备法。本模块对缺书法术记录实际 `db` 对象的印本；若同书和可用关联书架不会指向同一对象，则不给印本诊断。法表指针只表示印本成员，不倒推曾经学习；其他可用的特性、专长、卷轴、物品、祈愿或临场抄录须另有取得／使用证据。本审计既不生成那种证据，也不因本书位失败而否决其他路线。

## 新文件与接入边界

- `book_exceptions.py`：`verify(identity, level, sheet, raw, missing, modules)`。只在已见证同一次 `raw_profile` 和 `PublishedCard.sheet_data` 之后调用；`sheet` 必须是 `sheet_lineage.columns` 的原七列；`missing` 必须准确等于 `chosen − book`，且非空。`raw` 是 `fix_raw`、标注与规范化前的返回。无观测上下文时不能用它自证父项同源。核原印本的公开路径、JSON Pointer 与文件 SHA-256，并与生产器登记的子职、特性链及同印本法术对象比较；记录两个父快照指纹、源引及生产器文件指纹。`producer-gap` 是对可核对的冲突记录，`unresolved` 是证据不合或不足；两者均为 `verified=False`。`grants` 记录查到的文本／投影来源，不是可执行授予。未知身份、不同印本、错级、空集、错列、错位或下游改造都不能通行。
- `tests/test_adventure_book_exceptions.py`：使用原 `cold_cards.options` 与 joint witness，在同次运行捕获原七列和 `raw_profile`，不使用旧序列化成绩、手造补书或二次随机抽选。对飞弹魔法使额外见证 `loadout` 的费用分支与 `spellmetadata` 的投影列；另用预期拒绝的坏输入检查边界（不是正向案例）。
- `sheet_lineage` 在原位置核对失败时调用本诊断，保留原卡和缺口。身份、等级、选项位置以及原卡和依据的指纹都在逐项表中。程序不会替角色补书、退还名额或开放施法。后续纠正须从成长时的授权与代价开始，另建版本复算。

可用下列命令复核。

```text
python -B -m unittest discover -s tests -p test_adventure_book_exceptions.py -v
```
