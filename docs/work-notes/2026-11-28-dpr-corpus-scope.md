# 2026-11-28 官方子职测算范围与专长取得时点

11 月 29 日，TCE 剑咏者退出活动样本，由 FRHoF 版承接。以下 140 行是 28 日批次的历史口径，现行样本有 136 个第一方子职和 3 个 EGW 对照。[目前版本与发布核验](2026-11-29-t2-seat-trial.md#采用范围与核验)

本轮以项目现行版本清单为母集，共 140 个子职版本。第一方出版物 137 个用于确定官方上界，另 3 个 EGW 子职参加同口径对照。13 个无子职底盘与勇气诗人 CME 炮台是参照案例。奥法骑士已经包含在战士的清单中。本地维护清单（[当前公开验收清单](../../data/strength/formal-publication.json)） · [可复算的身份与规则索引](../../dpr/resource_matrix/subclasses/catalog.py)

## 从规则源反查清单

逐个读取 13 个基础职业的 5etools 英文规则文件，另外读取《魔兽世界》把英雄职业单独储存的死亡骑士与恶魔猎手文件。原始 `subclass` 有 347 行。同一本书同一子职在旧底盘、新底盘或 WoW 底盘上的兼容副本合并后，以“映射后的基础职业、英文子职名、出版物”辨认出 220 个身份。下表第二列包括这些不同出版版本。[职业规则文件](../../5etools-src/data/class) · [英雄职业原文之一](../../5etools-src/data/class/class-demonhunter.json) · [英雄职业原文之二](../../5etools-src/data/class/class-deathknight.json)

| 底盘 | 源中不同身份 | 本轮第一方 | EGW对照 |
|---|---:|---:|---:|
| 奇械师 | 10 | 6 | 0 |
| 野蛮人 | 15 | 11 | 0 |
| 吟游诗人 | 14 | 10 | 0 |
| 牧师 | 28 | 16 | 0 |
| 德鲁伊 | 14 | 8 | 0 |
| 战士 | 16 | 10 | 1 |
| 武僧 | 18 | 11 | 0 |
| 圣武士 | 18 | 12 | 0 |
| 游侠 | 15 | 11 | 0 |
| 游荡者 | 18 | 10 | 0 |
| 术士 | 15 | 9 | 0 |
| 魔契师 | 17 | 11 | 0 |
| 法师 | 22 | 12 | 2 |
| **合计** | **220** | **137** | **3** |

其中 6 个身份出自威世智发布的 Plane Shift 网络补充。PSA 有野心、知识、团结、力量、热忱五个牧师领域，PSK 有术士烈焰士。这两份原始文件都说明其机制缺少正式出版物的完整测试与设计迭代。项目总 checklist 保留了它们供单独评审，第一方出版物筛选在本轮排除了这六行。[阿芒凯原始 PDF](https://media.wizards.com/2017/downloads/magic/plane-shift_amonkhet.pdf) · [卡拉德许原始 PDF](https://media.wizards.com/2017/downloads/magic/Plane-Shift_Kaladesh.pdf)

余下 214 个来源身份可逐项追溯到本轮 140 行。49 个来自另一版本的同名收录，25 个来自项目按谱系合并的旧名，包括原本八大学派的旧名称、四象宗及醉拳宗、先祖守卫及旧宗主名。WoW 的九个新增或重制子职中，黑锋之誓归圣武士，恶魔猎手归游侠。已有同名职业的 WoW 跨底盘副本按其实际源文定位。AU 指正式出版的《启封奥秘》。[项目版本映射](../../tools/rebuild_official_review_checklist.py) · [本次资源更新](2026-11-27-resource-refresh.md)

项目清单还保留三对可分别核算的版本条目。战士的 SCAG 紫龙骑士（旗将）与 FRHoF 旗将在治疗、团队优势及如潮发令上有不同原文。魔契师保留 XGE 的 The Celestial 与 XPHB 的 Celestial Patron。法师保留 TCE 的 Bladesinging 与 FRHoF 的 Bladesinger。因此 140 表示具体规则版本数。EGW 三个对照是回音骑士、时间魔法及重力魔法。[战士源文](../../5etools-src/data/class/class-fighter.json) · [魔契师源文](../../5etools-src/data/class/class-warlock.json) · [法师源文](../../5etools-src/data/class/class-wizard.json)

## 塑能专家何时有用

人物须先有施法或契约魔法特性、达到 4 级并真正花费一个通用专长机会。表中是单职业实际达到各环法术位的**职业等级**，若角色更晚取得专长，到那时才开始准备所有已解锁的表列法术。表列后两环尤其影响推算采用意愿。[塑能专家中文原文](../../DND5e_chm/启封奥秘/第一章/专长/通用专长.htm) · [法术位与专长权重的实现](../../dpr/resource_matrix/subclasses/adoption.py)

| 进度 | 一环·繁彩球 | 二环·粉碎音波 | 三环·火球术 | 四环·浓酸球 | 五环·力场墙 |
|---|---:|---:|---:|---:|---:|
| 全施法底盘、魔契师 | 1 | 3 | 5 | 7 | 9 |
| 圣武士、游侠、奇械师 | 1 | 5 | **9** | 13 | **17** |
| 奥法骑士、诡术师、秘术武者 | 3 | 7 | **13** | **19** | 单职业至20级均无五环位 |

奥法骑士和诡术师用法师法表，秘术武者用术士法表。三者到 20 级的法术位数都是 4／3／3／1，火球术在 13 级已可从原生法表准备。因此塑能专家对此三者的理由主要来自额外准备、塑能助燃与其他表列法术。战士额外的 6、14 级 ASI 与游荡者的 10 级 ASI 能减少取得专长的挤压，仍须与提高攻击属性、职业施法属性和武器专长比较。[奥法骑士职业表](../../5etools-src/data/class/class-fighter.json) · [诡术师职业表](../../5etools-src/data/class/class-rogue.json) · [秘术武者职业表](../../5etools-src/data/class/class-monk.json)

圣武士、游侠、奇械师通常在 4／8／12／16 级取得四次 ASI，19 级另有传奇恩惠选择。圣武士可把专长给的 +1 投在魅力，同时改善守护灵光与施法。以力量作武器攻击的路线仍可能推迟力量提升或主武器专长。游侠能提升感知，但常见敏捷攻击进度要支付相同的机会成本。奇械师的施法与部分子职攻击本来就依赖智力，+1 更容易兼顾主职。四环浓酸球及五环力场墙，在一场止于 12 级的单职业半施法战役里只产生未来选项价值。当轮施放力场墙使用动作、法术位和专注，直接伤害为零。[圣武士原文](../../5etools-src/data/class/class-paladin.json) · [游侠原文](../../5etools-src/data/class/class-ranger.json) · [奇械师原文](../../5etools-src/data/class/class-artificer.json) · [力场墙原文](../../5etools-src/data/spells/spells-xphb.json)

力场墙已有便宜来源的例外可以逐项查出。时械术法术士本来在 9 级获得，救赎之誓、装甲师和魔炮师本来在 17 级获得。魔炮师还在 9 级得到火球术。吟游诗人 10 级起可以将法师等法表的法术纳入魔法奥秘，届时要花费准备名额。魔契师能用五环契约位短休恢复，这一资源节奏使取得力场墙的价值有别于每天一枚五环位的 17 级半施法者。同版玩家讨论也举出德鲁伊已有其他隔断选项、队内已有力场墙、保专注专长等竞争情形。采用率依然是模型估计，帖子能解释取舍，缺少所有合资格角色的统计分母。[术士规则](../../5etools-src/data/class/class-sorcerer.json) · [吟游诗人规则](../../5etools-src/data/class/class-bard.json) · [同版实战取舍讨论](https://www.reddit.com/r/onednd/comments/1vy5q9l/on_evocation_adept_dont_hit_the_panic_button/)

## 魔兽世界选项的适用范围

2026 年 11 月的官方组织游玩公告将五项 WoW 通用专长、五个子职、五个战斗大师战技和地精列入多个环境。怒雷破（Fists of Fury）及 Heroic Leap 均在名单中，AL 适用被遗忘的国度、艾伯伦、鸦阁魔域与龙枪。Legends of Greyhawk 也列出这两项。四个 WoW 子职（包括两个英雄职业）没有出现在这份 AL 子职名单里。本轮的正式出版子职测算照书纳入九个 WoW 子职，解释某个团能否组合其他设定资源时另依该团许可。公告能证明有真实跨设定通路，并不能提供桌面选取率。[组织游玩公告](https://www.dndbeyond.com/posts/2279-organized-play-update-dungeons-dragons-world-of)

怒雷破须 4 级、敏捷与感知均至少 13，可提升其中一项。每次符合条件的轻型武器或徒手攻击可把伤害骰 1 视为 2。只有徒手造成伤害时，才加上本回合先前对**同一目标**的近战命中数。投匕可获骰底，长弓和换目标不能把连打带过去。基础武僧与秘酿武者以疾风增加同一回合的徒手次数。秘酿在 11 级可喝蹒跚酒，让坚强防御紧随疾风，再消耗 1 功力取得醉拳步法的一拳。17 级醉拳连击能对同一敌人额外攻击一次。剑圣若走长弓路线，既缺少前序近战命中，也没有后续徒手，选择该专长的收益会更集中在其近战分支。[中文专长原文](../../DND5e_chm/魔兽世界/第一章/专长/武僧专长.htm) · [测算中的真实专长进度](../../dpr/resource_matrix/subclasses/martial_fury.py) · [秘酿玩家的专长竞争](https://www.reddit.com/r/3d6/comments/1xvhnf0/feat_advice_for_mystic_brews_monk/) · [剑圣武器选择讨论](https://www.reddit.com/r/DnD/comments/1xqke5m/kensei_monk_and_fists_of_fury/)

战斗大师的 Heroic Leap 消耗附赠与一枚卓越骰。起跳距离可至力量值尺，但伤害只发生在本人**落点的 5 尺内**。本轮将其计入近距，对照去掉附赠攻击后实际保留的攻击动作伤害。组合路线另付一枚卓越骰触发横扫，伤到第二名敌人。官方新增的其他四项战技分别提供友方增伤、削弱敌方伤害、扼制治疗及反应防护，其中 Mortal Strike 的自身伤害骰已有普通命中附伤路线覆盖。[5etools 战技原文](../../5etools-src/data/optionalfeatures.json) · [Heroic Leap 数值实现](../../dpr/resource_matrix/subclasses/martial_leap.py)
