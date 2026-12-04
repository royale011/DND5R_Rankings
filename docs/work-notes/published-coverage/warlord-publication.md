# Warlord Player Pack 的合作范围与作者版实测

> 本文记录当时的试评。标有“旧档”或“旧路径”的链接说明原材料的位置与留存状态，现行结果见[公开数值索引](../../../data/strength/score-tables/README.md)。

北京时间 12 月 2 日 00:02，军阀玩家包在 D&D Beyond 正式上线。作者在答疑中确认，该版本采用《Kibbles’ Compendium of Legends and Legacies》的 5e 军阀。数字包收录本职、八个 Presence、三个专长、四件魔法物品、两个新法术和两个怪物。数字包按实际目录开放，整本 KCLL 另作关联出版物对照。[上线公告](https://www.dndbeyond.com/posts/2286-kibblestastys-warlord-class-is-now-on-d-d-beyond) · [作者对版本的确认](https://www.reddit.com/r/dndnext/comments/1ya7c7v/the_kibblestasty_warlord_arrives_on_dd_beyond/) · [D&D Beyond 收录与实现说明](https://www.dndbeyond.com/forums/d-d-beyond-general/release-issues-support/246819-the-warlord-class-kibblestasty-issues-and-support)

三个专长可与 KCLL 第 197 页核对。四级选择模型用 75% 保留属性值提升，12.5% 选 Helping Hand，9.375% 选 Tactical Combatant，3.125% 选 Synchronized Combatant。这些比例是本项目的建模取值。第一项的推移需要友军离开触及，代挡需要 5 尺内真实发生的敏捷豁免。第二项须舍弃自己攻击动作的一击，并与军阀把完整一击交给队友的能力竞争。2024 通则允许队友按普通移动成本穿过军阀所占格，第三项的特例须有在其格内攻击后仍能离开的空间。普通走廊通行取得的额外进度为零。[数字版专长目录](https://www.dndbeyond.com/feats?filter-source=316&filter-partnered-content=t) · [2024 移动规则](https://www.dndbeyond.com/sources/dnd/br-2024/playing-the-game#MovingaroundOtherCreatures) · [逐级配置](warlord_pack_cards.py)

数字包列出 Frighten 与 Manipulate Earth。前者采用数字目录的幻术学派，单体作用及升环增加目标按作者公开附录复核。Dreadlord 的领导骰按实际施放环阶消耗，目标有 60 尺距离和视线限制，每个自己回合末可再作感知豁免，恐惧本身仍允许行动。数字版目录还列出需要军阀同调的 Banner of Command、Banner of Life、Dauntless Standard 和 Everlasting Banner。四条物品正文现已由使用者从数字版提供。取得、持旗、同调、消耗和触发条件可逐项回查。Militia Captain 与 Chieftain 按怪物条目收录，角色取得伙伴另需来源。[数字版法术目录](https://www.dndbeyond.com/spells?filter-source=316&filter-partnered-content=t) · [作者附录第 13 页](https://static1.squarespace.com/static/5e7eab9fcc76e2321541f8b3/t/64602444a9c1370de30f1919/1684022342204/Warlord%2Bv1.5%2B-%2Bcompressed.pdf#page=13) · [数字版物品目录](https://www.dndbeyond.com/magic-items?filter-source=316&filter-partnered-content=t) · [条目与版本](warlord-pack-assets.json)

12 月 2 日从 D&D Beyond 的军阀物品目录核对了四条入口，并按使用者提供的完整正文补齐下表。四件均为需要军阀同调、持在手中才生效的权杖。[数字玩家包](https://marketplace.dndbeyond.com/category/DBTX471FN) · [供核算读取的条件](warlord-banners.json)

| 物品原文 | 实际作用 | 核算时需要保留的条件 |
|---|---|---|
| [Banner of Command](https://www.dndbeyond.com/magic-items/12218749-banner-of-command) | 以动作、附赠动作或反应发动的军阀能力，如果原距离大于 5 尺，则距离加倍。 | 原本已够得到的目标仍用相同动作预算。射程带来的增量只在新增可及目标、节省移动或保住其他行动时体现。 |
| [Banner of Life](https://www.dndbeyond.com/magic-items/12218750-banner-of-life) | 附赠动作使用 1 次充能，花至少 1 颗领导骰，治疗 60 尺内一个生物，恢复量为 10 加上所花每颗领导骰的实掷。 | 共 4 次充能，黎明恢复 1d4 次，保留当回合领导骰支出上限、目标实际缺失 HP、其他附赠动作与同日余量。 |
| [Dauntless Standard](https://www.dndbeyond.com/magic-items/12218751-dauntless-standard) | 自己及 30 尺内所有盟友对抗恐慌状态时的豁免具有优势。 | 持旗者自身已经恐慌或失能时整项停用。按各目标已有的优势、劣势和免疫分别结算。 |
| [Everlasting Banner](https://www.dndbeyond.com/magic-items/12218752-everlasting-banner) | 自己的回合开始时，若当时一颗领导骰都没有，掷 1d4，取得相应颗数。 | 用逐回合余量判断，包括本回合稍后才耗尽、短休回满，以及 20 级原有的 Tireless Leader 对具名动作提供的 d4 替代。 |

本地作者合集中已含本职、八个数字包流派、三个专长、Manipulate Earth、Militia Captain 和 Chieftain。`B:W` 来源里还有另一作者的同名 Banner of Command，它是 11 级职业特性。[KibblesTasty 作者合集](<../../../5etools-homebrew/collection/KibblesTasty; Kibbles' Compendium of Legends and Legacies.json>) · [Badooga 版同名条目](<../../../5etools-homebrew/class/badooga; Badooga's Warlord.json>)

D&D Beyond 将军阀玩家包列为 5e 合作出版，预定发行日为 2026 年 12 月 1 日，公告列出了八个子职。12 月 1 日核查出版库并复查公开职业目录后，本批采用能逐条核验的作者印本《Kibbles’ Compendium of Legends and Legacies》军阀章。表内保留了各流派的页码与版本差异，方便日后与数字版正文比对。[D&D Beyond 发布名单](https://www.dndbeyond.com/posts/2235-q4-2026-partnered-content-release-schedule) · [公开职业目录](https://www.dndbeyond.com/classes) · [出版库](https://www.dndbeyond.com/en/library) · [作者印本及 PDF](https://www.kthomebrew.com/shop/kibbles-compendium-of-legends-and-legacies-pdf)

| D&D Beyond 公布的子职 | 作者印本首次出现页 | 旧版来源的处理 |
|---|---:|---|
| Chieftain’s Presence | 89 | 原有 `ktw`，开场队伍移动、战吼目标数和附赠攻击有变化 |
| Commander’s Presence | 87 | 原有 `ktw`，治疗骰面跟随新版底盘 |
| Dancer’s Presence | 95 | 作者正式子职，新纳入本批 |
| Dreadlord’s Presence | 96 | 作者正式子职，新纳入本批 |
| Noble’s Presence | 91 | 原有 `ktw`，先攻鼓舞、领受攻击的条件和光环写法有变化 |
| Packleader’s Presence | 93 | 原有 `ktw`，重新查自选德鲁伊法术和施法时间 |
| Paragon’s Presence | 92 | 原有 `ktw`，倒地时额外治疗改按骰子实值 |
| Tactician’s Presence | 94 | 原有 `ktw`，11 级增量能服务下一次伤害掷骰 |

本地合集镜像使用来源号 `KT-CLL`，元数据版本为 1.0.2。本职在第 84–87 页。作者的 KRD 页面链接 16 页的独立职业 PDF v1.5，Dancer 和 Dreadlord 在其第 11–13 页。作者的 Gifted’s Presence 和 Spellweaver’s Presence 出自另册 Expanded Tactics，仍可作为作者关联对照。默认合作资源架仅收军阀、公布的八个子职及其直接授予的选择。整部 KCLL 中另外三个本职和其他装备、专长、法术各有自己的来源资格。[KRD 目录](https://www.kthomebrew.com/krd) · [作者 v1.5](https://www.kthomebrew.com/s/Warlord-v15-compressed.pdf) · [作者 GM Binder 军阀](https://www.gmbinder.com/share/-LW4agTNJcbwe6kSv4H2) · [Expanded Tactics](https://www.gmbinder.com/share/-M5jFV5mDxXYWp46Mt5s) · [身份与来源键（旧档）](../damage-source-rebuild/historical-materials.md#archive-cc088fd99ee2)

## 底盘变化

| 对照项 | ktw 1.4.1 | KCLL 军阀章 |
|---|---|---|
| 领导骰的面数 | 2–10 级 d6，11–16 级 d8，17–20 级 d10 | 2–8 级 d6，9–12 级 d8，13–16 级 d10，17–20 级 d12 |
| 领导骰的供给 | 2 级起每短休等于职业等级枚 | 数量相同。贵族在 3、9、15 级各多一枚。一般每回合可花的枚数在 2、6、11、17 级依次为 1、2、3、4 |
| Prepare for Battle | 花 1 分钟准备队友，最多 5 名 | 印本明确最多 5 名且可含自己。治疗还要每名受术者支付自己的生命骰，临时 HP 按一次实掷分配 |
| 9 级 Boost Morale | 标记的攻击者获得治疗后，另花一枚领导骰，为 30 尺范围的另一生物治疗 | 现在还要军阀本人用反应。第二目标距攻击者最多 60 尺。第一目标只缺 1 HP 的条件测试中，另一个目标可复制的实际恢复为 1 HP |
| 贵族 11 级 Inspired Zeal | 维持无需专注的 Crusader’s Mantle | 直接赋予 30 尺内选中生物每次武器命中附加 1d4 光耀。在相同站位，四次普通命中两版都增加 10 点期望伤害 |
| Paragon 15 级、魅力 +4、三名友军 | 按 3 枚的“枚数”加到起身治疗，合计 7 | 新文本计入实际掷出的三枚 d10，合计期望 20.5 HP |
| Tactician 11 级 Tactical Strike | 赢调查对欺瞒后，服务下一次攻击 | 可以服务接下来的伤害掷骰。同一靶标被友军火球术命中时也可加 2d6 |

本批的 5R 兼容角色卡在 3 级开放印本的 1 级子职能力。逐项表单独保存出版取得级。军阀本职的第 1 级替换攻击仍在第 1 级取得。战场指挥只是把本人一次攻击换成友军下一次攻击动作中的一击，友军必须实际执行，且每人每轮最多领一次。[20 级完整资源对照（旧档）](../damage-source-rebuild/historical-materials.md#archive-8ddf5a41925c) · [逐特性版本核对](warlord-versions.csv) · [固定条件数据（旧档）](../damage-source-rebuild/historical-materials.md#archive-fd741fbad990)

## 两个新增子职

**Dancer。** 无甲无盾、选择闪避后，可以把一个原本消耗领导骰的指定选项当作支付一枚来使用。模型保留原来要求的附赠动作。也可付真正的领导骰，经战场指挥把攻击交给愿意执行攻击动作的队友。7 级的轻型近战附赠攻击要有实际装备；为追加攻击支付骰子时，每次须选择另一个够得着的目标。印本在第 96 页给闪避后额外的不同目标，并写 Distract 到军阀自己的下回合开始。公开 PDF 的同段写为敌人下回合开始，并少了闪避后的额外目标。两个版本分别留有来源标记。先攻后落点 5 尺的受益对象可包括敌人。

**Dreadlord。** 本人实际花费领导骰才生成同骰面的沮丧骰。用 20 级的免费 d4 替代没有这项收入，连续 1 分钟没有收入或支出会清空。11 级须先用一个能力、特性或攻击指定 60 尺内的目标，随后在每一个实际回合第一次受伤时附加 1d8；目标正恐惧军阀时改为 1d12。18 级使已经具备行动条件的敌人陷入瘫痪，需在目标刚因自己获得恐惧时另付 3 枚沮丧骰，并核对免疫。只见到任意来源的恐惧、攻击未命中、骰池不足或已错过触发窗口，结果均不同。Panicked Terror 的原文说明需要花骰但没有给出具体枚数，数值表保留这项裁定，控制分支核算有明确价格的致盲与瘫痪。[90 个操作及原文页数（旧档）](../damage-source-rebuild/historical-materials.md#archive-cd0c870dfdf0) · [180 张逐级资格快照（旧档）](../damage-source-rebuild/historical-materials.md#archive-038849912b76) · [含距离、资源与免疫的动作控制（旧档）](../damage-source-rebuild/historical-materials.md#archive-4a6a5bff004b)

惩戒印记额外伤害的类型在印本句中没有指定，模拟取触发伤害的类型，再结算该生物实际的抗性与免疫。若桌面的伤害类型裁定不同，可在沿用同一回合触发数的情况下重算该靶标。

[作者本体与八个子职的可导入记录](warlord_source.py) · [规则与消耗](warlord_rules.py) · [日内接口](warlord_runtime.mjs) · [17 个岗位的原文触发与对照（旧档）](../damage-source-rebuild/historical-materials.md#archive-360c8dd9a9fa)
