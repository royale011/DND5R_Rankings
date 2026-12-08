# 本地数据与外部索引

## 本地、外部与中文索引

查规则关系时优先搜索 5etools 的 JSON，而不是页面 HTML 或编译后的 CHM HTML。各资料库的用途如下：

| 资料库 | 主要用途 |
| --- | --- |
| `5etools-src` | 当前英文机制、2024 与合作方更新，以及职业、子职、法术、专长、物品的结构和来源关系 |
| `5etools-cn` | cn2.0 中文镜像；有对应对象时可直接检索，并用于中英对照 |
| `5etools-homebrew` | 主库缺少的 `loadexthomebrew` 外部／合作方／第三方 JSON。除非来源元数据和收录范围另有证明，不当作第一方官方规则 |
| `5etools-unearthed-arcana` | 主库缺少的 `loadextprerelease` UA 与试测 JSON。除非后来正式再版，不当作已出版正式内容 |
| `DND5e_chm` | 核实中文译名、规则措辞和项目已有称呼；不能仅因 5etools 缺译或译法不同，就替换已核本地中文名 |
| `DND2014_legacy` | 当前 5etools／不全书缺少的旧 5E 资料，尤其旧 UA。除明确的兼容旧版评审外，不用它覆盖当前 2024／5.5E 规则 |

通常按下面的顺序查找：

1. 在 `5etools-src\data`，必要时同时在 `5etools-cn\data`，搜索对象、来源、等级、特性、法术表、物品或结构化关联。
2. 用 `DND5e_chm` 核中文名和措辞；已有稳定命名时也查 `Rankings`。
3. 缺少 UA／试测内容时，从 `5etools-unearthed-arcana\_generated` 定位并打开实际 JSON。
4. 缺少合作方／第三方内容时，从 `5etools-homebrew\_generated` 定位并打开实际 JSON。
5. 缺少旧 UA／遗留中文内容时再查 `DND2014_legacy`。
6. 英文对象较新，而 `DND5e_chm`、`DND2014_legacy`、`5etools-cn` 和已有 `Rankings` 都无可靠译名时，保留正式英文名。自行说明性的中文必须标作暂译，不得伪装成已核译名。

### 搜索索引与原文

`5etools-src\search` 和 `5etools-cn\search` 的生成索引可帮助缩小搜索范围。直接 `rg` 太杂、来源或类型不明时，按需查：`index.json`、物品的 `index-item.json`、法术的 `index-alt-spell.json`、便于 Foundry 对象定位的 `index-foundry.json`、合作内容的 `index-partnered.json`。中文 `5etools-cn\search\index-partnered.json` 也可能已有合作方译名。

索引只负责定位对象、来源、类型和候选译名。涉及实际规则时仍必须打开 `data/` 的正文，并依需要回到不全书、旧版库或中文镜像核名。

### 中文在线 UA 与合作方资料

现有规范依据 `5etools-cn\js\utils.js` 记录了这些加载入口，排查 `loadextprerelease`／`loadexthomebrew` 时使用对应地址：

- UA 仓库：`https://github.com/tjliqy/unearthed-arcana`；raw 根：`https://ua.kiwee.top/`。
- 外部／合作方仓库：`https://github.com/tjliqy/homebrew/`；raw 根：`https://homebrew.kiwee.top/`。
- 图片：`https://gh-proxy.org/https://raw.githubusercontent.com/tjliqy/homebrew-img/main/`。

即使 GitHub 页面看不到完整译文，raw 根仍可能有可用文件。已记录的定位例子包括：

- `https://ua.kiwee.top/class/%E7%A0%B4%E8%A7%A3%E5%A5%A5%E7%A7%982025%20-%20%E7%81%B5%E8%83%BD%E4%BD%BF%E6%9B%B4%E6%96%B0.json`：包含 `ENG_name` 字段的 `灵能使` 译文。
- `https://homebrew.kiwee.top/collection/Avantris%3B%20%E6%AD%AA%E6%9B%B2%E4%B9%8B%E6%9C%88.json`：`歪曲之月` 合作资料。

`https://homebrew.kiwee.top/index.json` 不是有效索引，其 404 不能证明中文合作资料不存在。应查：

- `https://ua.kiwee.top/_generated/index-sources.json`
- `https://ua.kiwee.top/_generated/index-props.json`
- `https://homebrew.kiwee.top/_generated/index-sources.json`
- `https://homebrew.kiwee.top/_generated/index-props.json`

用 `index-sources.json` 把 `XUA2025PsionUpdate`、`CrookedMoon24`、`IllriggerRevised`、`ValdaGunslinger`、`Pugilist2024` 等来源 ID 对应到精确 JSON 路径，再对路径作 URL 编码并从相应 raw 根读取。只知道对象类型时查 `index-props.json`。本地 `5etools-cn\prerelease`／`5etools-cn\homebrew` 的 `index.json` 可能只是空的开发占位文件，不能据此判缺。

英文外部 JSON 与中文在线 JSON 都存在、且措辞影响评审时，须互相核对。中文在线版优先用于中文显示名；英文版用于缺项补充，并检查来源、世代、等级映射与字段。中文文件可访问但某项缺译时，先查不全书的当前／合作方译文，再查旧版库的遗留译文。中文版无法访问或明显落后时，按英文机制评审；未被本地不全书、旧版库或已有评测确认的中文写法标作暂译。

### 外部资料的目录与加载片段

`5etools-src\search\index-partnered.json` 只有名称、hash、来源和页码等索引信息。实际合作方／第三方正文要去 `5etools-homebrew`，按 `class`、`subclass`、`spell`、`feat`、`item`、`baseitem`、`optionalfeature`、`race`、`subrace`、`background`、`charoption`、`creature`、`book`、`adventure`、`boon`、`cult`、`reward`、`vehicle`、`variantrule`、`table`、`trap`、`hazard` 等类型目录查出版方／书名。

有些书把多种对象合在 `collection` 中，例如 `5etools-homebrew\collection\Avantris; Crooked Moon.json`。类型目录找不到时须再查 `collection`，不能直接判缺。

`5etools-homebrew\_generated` 中：

- `index-sources.json` 把 `crookedmoon24`、`pugilist2024` 等来源缩写映射到文件。
- `index-props.json` 按对象类型列文件。
- `index-meta.json` 记录显示名、缩写、世代、准备状态与合作标记。文件的 `p: 1` 表示合作内容；没有标记时，除项目有更具体规定外，按非合作第三方／自制处理。
- `index-timestamps.json` 记录时间；`index-adventure-book-ids.json` 用于书籍和冒险 ID。

`loadexthomebrew:a~b~c` 表示通过索引加载若干来源 ID。逗号或 hash 链接本身不是正文，须逐个从 `5etools-homebrew\_generated\index-sources.json` 找到实际 JSON。

UA 的 `loadextprerelease:a~b~c` 同理，使用 `5etools-unearthed-arcana\_generated\index-sources.json`。该库同样有来源、类型、元数据和时间索引，类型目录包括 `class`、`subclass`、`spell`、`feat`、`item`、`race`、`subrace`、`vehicle`、`variantrule` 和 `collection`。一篇 UA 包含多类对象时查 `collection`。

UA 缺少 `_meta.sources[].dateReleased` 时，先用来源索引找到文件，再用 `5etools-unearthed-arcana\_generated\index-timestamps.json` 中该文件的 `p` 时间戳补发布日期。此备用规则仅适用于 UA／试测；未经用户另行授权，不拿合作方／第三方的生成时间戳强填 `未知` 日期。当地有来源引用却无文件时，只有完成该来源的专门核查后才可手工补日期；现有特例为 `UATheMysticClass = 2017-03-13`。

## 按实体类型和职业目录找原文

| 对象 | 位置与核对重点 |
| --- | --- |
| 职业与子职 | `5etools-src\data\class\class-*.json`、`5etools-cn\data\class\class-*.json`，内含 `class`、`classFeature`、`subclass`、`subclassFeature`。定位关联可查 `data\class\index.json` 与 `data\generated\gendata-subclass-lookup.json`。 |
| 种族 | `data\races.json`、`data\fluff-races.json`。2024 species 仍可能使用旧文件／键名 `race`，不能据文件名决定规则世代。 |
| 专长 | `data\feats.json`、`data\fluff-feats.json`。授法、前置条件、类别、重复选择与 2024 标签可能在结构化字段中。 |
| 法术 | `data\spells\index.json` 与 `data\spells\spells-*.json`，例如 `spells-xphb.json`、`spells-frhof.json`、`spells-egw.json`。归属法表可查 `data\generated\gendata-spell-source-lookup.json`，准备规则仍核职业原文。 |
| 武器与精通 | 基础武器在 `data\items-base.json` 的 `baseitem` 中，核 `type` 和可能的 `mastery` 数组。魔法／特殊物品在 `data\items.json`，风味在 `data\fluff-items.json`。精通正文查 `{@itemMastery ...}`、`5etools-src\data\book` 的 XPHB 或不全书。 |
| 可选特性、战斗风格、祈唤 | `data\optionalfeatures.json`、`data\fluff-optionalfeatures.json`。 |
| 背景及建卡选项 | `data\charcreationoptions.json`、`data\fluff-charcreationoptions.json`，普通背景也可能在 `data\backgrounds.json`。 |

实际 JSON 中须读 `source`、`page`、`edition`、`reprintedAs`、`_copy` 和嵌套的 `entries`／`entriesHigherLevel`／`additionalSpells`／`optionalfeatureProgression`。单个搜索命中不足以确认其属于 2014、2024、UA、试测、合作方、再版或兼容旧版。

全职业清点时必须读 `DND5e_chm\不全书.wcp` 的 `[TOPICS]` 对应职业段，不能假设已有 `Rankings` 已完整。该段中 `————合作内容分割线————` 之后、下一职业之前的项目，除更具体分类外按合作／第三方处理；先列清再决定范围、文件名、标记与分榜。分割线之前仍须按每项来源标签和路径判断，不能把所有非 2024 PHB 的旧书都当合作内容。

<a id="practical-search-pattern"></a>

## 检索命令

写作前先搜索本地资料：

```powershell
rg -n "English Name|Distinctive Feature|Subclass Name|Spell Name|Feat Name" .\5etools-src\data .\5etools-cn\data
rg -n "中文名|官方译名|Distinctive Feature|Subclass Name" .\DND5e_chm .\Rankings
rg -n "Old Feature Name|New Feature Name|5E UA Name" .\5etools-src\data .\5etools-cn\data .\DND5e_chm .\DND2014_legacy .\Rankings
```

命中后仍须打开实际 JSON／原文和已有评测。特性等级、来源、译名或精确措辞影响判断时，不得只读搜索摘要。
