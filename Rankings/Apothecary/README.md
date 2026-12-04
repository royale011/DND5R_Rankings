# Apothecary（GuideDrakkenheim）总评

此页是早期书稿的历史评测。该来源未进入本次数值发布，其旧档位不参与现行排序。可查[本版收录清单与分数](../../docs/work-notes/overall-percentiles/清单/README.md)。

## 目录

- [队伍定位摘要](#队伍定位摘要)
- [详细评价](#详细评价)
- [本轮重评](#本轮重评)
- [分项评分](#分项评分)
- [综合评分](#综合评分)
- [分阶段子职排行榜](#分阶段子职排行榜)
  - [Tier 1（1-4）](#tier-11-4)
  - [Tier 2（5-10）](#tier-25-10)
  - [Tier 3（11-16）](#tier-311-16)
  - [Tier 4（17-20）](#tier-417-20)
- [设计相关评分](#设计相关评分)
- [校准说明](#校准说明)

## 队伍定位摘要

Apothecary 是《Sebastian Crowe's Guide to Drakkenheim》的智力施法新基础职业。本轮依据本地 `5etools-homebrew\collection\Ghostfire Gaming; Sebastian Crowe's Guide to Drakkenheim.json` 中 `Apothecary|GuideDrakkenheim` 重查；同目录下还存在 `Dungeon Dudes; Sebastian Crowe's Guide to Drakkenheim.json` 的 `SCGtD` 平行对象，本轮采用清单对应的 `GuideDrakkenheim` 源标记。`DND5e_chm` 与 `5etools-cn` 未定位到可靠中文正式译名，因此本职业文件暂保留英文名。

在队伍中，Apothecary 是介于魔契师、奇械师、牧师和法师之间的“实验医学/毒素/禁忌研究”施法者。它有 d8 生命骰、智力/感知豁免、轻甲/中甲、简单武器、短剑、手弩、工具熟练、智力施法、长休准备法术，以及类似 pact magic 的短休高环槽。它的法术表非常宽，低环有 `Healing Word`、`Cure Wounds`、`Sleep`、`Grease`、`Web`、`Blindness/Deafness`、`Lesser Restoration`、`Silence`；中环有 `Dispel Magic`、`Fear`、`Haste`、`Hypnotic Pattern`、`Revivify`、`Slow`、`Polymorph`、`Death Ward`、`Greater Restoration`、`Hold Monster`、`Raise Dead`；高阶 `Greater Formula` 还能接触 `Forcecage`、`Plane Shift`、`Antimagic Field`、`Foresight`、`Mass Heal`、`Time Stop`、`True Polymorph`、`True Resurrection` 等终局法术。

这个底盘的强度不是来自某个单一爆点，而是来自“短休高环槽 + 长休准备宽表 + 治疗/复活/控制/污染法术 + Esoteric Theories”的堆叠。它比普通半施法者和多数第三方武职宽很多，也比魔契师默认更像可每日重配工具箱；但它仍受短休资源结构、准备数、具体法表、理论选择、子职路线和第三方法术稳定性的共同约束，不能简单等同于法师的法术书生态或牧师/德鲁伊的全表准备。

## 详细评价

1级 `Apothecary Magic` 是核心底盘。职业使用智力施法，准备数为 Apothecary 等级加智力调整值，并按长休重配；法术位采用 pact 进度，低级槽少但每个槽会随等级升高，短休恢复的节奏让每个遭遇都能投入更高环资源。与魔契师相比，Apothecary 的优势是准备制与治疗/复原/控制混合法表；劣势是没有默认 `Eldritch Blast` + 祈唤那种无资源远程伤害框架，职业输出更依赖法术、毒素/酸蚀法术和子职。

同为1级的 `Occult Practice` 让子职从开局就定义玩法。Alienist 偏心灵与力场，Chemist 偏酸毒爆破与瓶装法术，Exorcist 偏反邪/保护/治疗，Mutagenist 偏肉体变形近战，Pathogenist 偏疾病传播与毒素减益，Reanimator 偏尸造伙伴。基础职业评分只评价共同底盘；各实践会在后续文件独立重评。

2级起 `Esoteric Theories` 是 Apothecary 的第二成长轴。它类似一套职业理论/祈唤菜单，随着等级从2个增长到20级的11个。这个系统让 Apothecary 可以补侦察、工具、法术增强、毒素、污染或资源功能；强度取决于理论选择和桌面对 Drakkenheim 法术/污染规则的接受度。它提高了职业宽度，但也增加了构建复杂度和第三方法术校准压力。

11级后 `Greater Formula` 让 Apothecary 获得6环到9环法术入口，19-20级再追加额外6环与7环公式。这个设计非常关键：Apothecary 不是停在5环的半施法者，而是以魔契师式高阶秘法结构取得终局法术。由于高阶公式数量有限，它没有法师那种“抄录后按日换一整套高环答案”的上限；但只要选到 `Forcecage`、`Plane Shift`、`Antimagic Field`、`Foresight`、`Mass Heal`、`Time Stop`、`True Polymorph` 或 `True Resurrection` 这类法术，就足以把T3/T4表现推入强施法者区间。

20级 `Miraculous Recovery` 进一步强化续航。即使不把它写成无限循环，它也在终局给短休槽与高阶公式之外再补一层容错，使 Apothecary 在长冒险日里比普通高阶短休施法者更不容易被资源榨干。它不是 `Wish` 级规则所有权，但对治疗、复活、控制和实验法术混合职业很实用。

## 本轮重评

本轮社区校准检索覆盖 `Apothecary class Sebastian Crowe's Guide to Drakkenheim review balance 5e`、`Apothecary Drakkenheim 5e balance`、`Dungeon Dudes Apothecary class 5e`、Reddit、D&D Beyond 论坛与通用网页方向；未定位到稳定、同版本、可直接引用的强度共识。可见讨论多停留在职业概念、资源包或资料介绍层面，缺少像官方职业那样的大规模实战共识。因此本轮按本地 `GuideDrakkenheim` v1.1 文本、现有第三方新职业样本、魔契师/奇械师/灵能使/秘术师横向基准独立判断。

横向上，Apothecary 的底盘明显高于普通 A 级专家或半施法职业：它有中甲、治疗、复活、控制、短休高环槽、准备制和高阶公式，低中等级就很难被当作“窄职业”。但它也不像法师那样拥有法术书、仪式抄录、正式出版生态和 `Wish`；其许多强点要经过 Drakkenheim 自定义法术、Esoteric Theory 菜单和子职特性共同实现。综合定为 `A+ / S- / S / S`：低级强但资源槽少，中级进入强短休施法者线，高级因高阶公式与宽表进入 S，但不到 S+ 或 EX。

## 分项评分

| 项目 | Tier 1（1-4） | Tier 2（5-10） | Tier 3（11-16） | Tier 4（17-20） |
|---|---|---|---|---|
| 近战伤害者 | D | C | C | C |
| 远程伤害者 | C | C | C | C |
| 法术伤害者 | A | A+ | S- | S |
| 防御和生存 | B+ | A- | A | A |
| 治疗和临时生命 | A | A+ | S- | S |
| 团队增益 | B+ | A | A+ | S- |
| 反制施法者 | D | B | A | A+ |
| 减益 | A | S- | S | S |
| 战场分隔 | B+ | A+ | S | S |
| 召唤 / 伙伴 | E | B | B+ | A |
| 技能使用 | B+ | A- | A- | A |
| 制造 | A | A | A+ | A+ |

## 综合评分

| 阶段 | 综合强度 | 具体理由 |
|---|---|---|
| Tier 1（1-4） | A+ | d8、中甲、智力/感知豁免、准备制、短休槽、`Healing Word`、`Sleep`、`Grease`、`Web`和1级子职入口让低级底盘非常完整；限制是槽数少、理论数量少，且没有魔契师式稳定无资源炮台。 |
| Tier 2（5-10） | S- | 3-5环短休槽、长休准备宽表、`Hypnotic Pattern`、`Fear`、`Haste`、`Slow`、`Revivify`、`Polymorph`、`Greater Restoration`和逐步增长的理论菜单把它推入强施法者线；但没有法术书/全表准备，强度仍受具体准备与短休节奏影响。 |
| Tier 3（11-16） | S | `Greater Formula` 打开6-8环法术，配合短休5环槽、复活/复原/控制宽表和理论菜单，能承担治疗、控制、反制和解题多职责；限制是高阶公式数量有限，不能像法师那样每天重组完整高环生态。 |
| Tier 4（17-20） | S | 9环公式、额外6/7环公式和20级续航让 Apothecary 拥有终局法术与长日资源质量，`Mass Heal`、`Foresight`、`Time Stop`、`True Polymorph`、`True Resurrection`等选择足以进入S；缺少`Wish`和正式法师生态，默认不升S+。 |

## 分阶段子职排行榜

### Tier 1（1-4）

| 阶段 | 评级 | scale_version | 子职 | 具体理由 |
|---|---|---|---|---|
| T1 | A+ | overall-v1.0 | Alienist（GuideDrakkenheim） | 低级主要是Apothecary强底盘、始终准备心灵/力场扩表、心理学训练、3级Psychic Points和隐蔽非伤害施法；资源池还小，飞行与豁免改写尚未上线。 |
| T1 | A+ | overall-v1.0 | Chemist（GuideDrakkenheim） | Apothecary强底盘加始终准备爆破/毒气扩表、`Fire Bolt`入口和3级`Precise Application`友伤管理，让低级AoE投放明显舒服；但资源槽仍少，主要强度还没脱离基础职业。 |
| T1 | A+ | overall-v1.0 | Exorcist（GuideDrakkenheim） | Apothecary强底盘叠加重甲、宗教、牧师戏法、驱魔扩表和3级`Exorcism`，低级防线与状态处理很扎实；但`Negation`、治疗极效和高阶公式尚未上线。 |
| T1 | A+ | overall-v1.0 | Mutagenist（GuideDrakkenheim） | Apothecary强底盘加3级附赠动作变形，获得大型体型、大肉拳、5倍等级临时生命、AC/速度/回血随槽位提升；但低级槽位少，且变形期间不能施法或专注。 |
| T1 | A+ | overall-v1.0 | Pathogenist（GuideDrakkenheim） | Apothecary强底盘加始终准备疾病/死灵扩表、`Infect`、`Pernicious Pathogens`和初始`Mutant Strain`，低级减益质量很高；但疾病多吃体质豁免、专注和有限短休槽，尚未形成稳定连锁。 |
| T1 | A+ | overall-v1.0 | Reanimator（GuideDrakkenheim） | Apothecary强底盘加复生/死灵扩表、两个额外戏法和3级`Corpsewrought Creature`，低级即有额外身体、占位、吸伤和附赠动作攻击；但伙伴命令吃附赠动作，且复活战斗内较慢。 |

### Tier 2（5-10）

| 阶段 | 评级 | scale_version | 子职 | 具体理由 |
|---|---|---|---|---|
| T2 | S | overall-v1.0 | Alienist（GuideDrakkenheim） | 6级短休点数换悬停飞行，3级反应减伤和无姿势/语言非伤害施法继续有效，10级又取得敌方智/感/魅豁免成功重骰取低、己方精神豁免补正和附赠动作传送，已明显高于普通S-施法子职。 |
| T2 | S | overall-v1.0 | Chemist（GuideDrakkenheim） | `Fireball`、`Stinking Cloud`、`Ice Storm`、`Wall of Fire`等扩表配合友伤管理、双目标伤害戏法、1小时抗性和10级`Bottled Spells`，让Chemist同时提升伤害、位置、专注归属和队友行动分配。 |
| T2 | S | overall-v1.0 | Exorcist（GuideDrakkenheim） | `Counterspell`、`Spirit Guardians`、`Banishment`、恐慌免疫/防附身防诅咒和10级`Negation`共同把Exorcist推入强保护施法者线；限制是关键否决消耗法术位、反应和敌方魅力豁免失败。 |
| T2 | S | overall-v1.0 | Pathogenist（GuideDrakkenheim） | 免疫穿透、疾病死亡传播、9级高价值菌株和10级短休一次无专注`Infect`让Pathogenist能同时铺疾病与维持普通控制，进入强控制子职线；但仍依赖疾病先命中。 |
| T2 | S- | overall-v1.0 | Mutagenist（GuideDrakkenheim） | 额外攻击、魔法大肉拳、命中花槽追加力场伤害和10级双形态濒死保险让Mutagenist成为很硬的前排施法者变体；限制是近战路线持续消耗短休槽，并和Apothecary控制/治疗法术争资源。 |
| T2 | S- | overall-v1.0 | Reanimator（GuideDrakkenheim） | 6级护卫反击、魔法猛击、一次`Animate Dead`、智力检定保底10、短休`Speak with Dead`和10级大型擒抱伙伴，让Reanimator同时有战斗实体与调查宽度；但控制仍要命中/擒抱成立。 |

### Tier 3（11-16）

| 阶段 | 评级 | scale_version | 子职 | 具体理由 |
|---|---|---|---|---|
| T3 | S+ | overall-v1.0 | Alienist（GuideDrakkenheim） | `Prescribed Effects`叠加6-8环`Greater Formula`、短休5环槽和14级点数回收，让Alienist能持续提高关键控制命中率；30尺、可见、智/感/魅限定、点数和传奇抗力是限制，但仍足以进入S+。 |
| T3 | S+ | overall-v1.0 | Exorcist（GuideDrakkenheim） | 6-8环`Greater Formula`、短休5环槽、`Negation`动作否决和14级治疗极效+临时生命叠加，能同时处理队伍防线、救急治疗、反制与高阶解题；触发边界和槽位代价阻止它进入EX。 |
| T3 | S+ | overall-v1.0 | Pathogenist（GuideDrakkenheim） | 14级`Immunocompromised`让感染目标对你的Apothecary法术豁免劣势，再叠加6-8环`Greater Formula`、短休5环槽和15级失能/易伤菌株，形成高阶控制引擎；体质入口和传奇抗力阻止它进入EX。 |
| T3 | S | overall-v1.0 | Chemist（GuideDrakkenheim） | 6-8环`Greater Formula`、14级伤害类型转换和`Bottled Spells`继续保持高阶价值，尤其能把强DC扩表法术交给队友动作/位置释放；限制是缺少Alienist式豁免成功重骰，遇到传奇抗力或免疫仍要靠普通高阶法术解题。 |
| T3 | S | overall-v1.0 | Mutagenist（GuideDrakkenheim） | 高阶公式与14级基因组显著抬高上限，尤其小脑基因组能在变形中维持专注且不因受伤断专注；但18级前仍不能在变形中正常施法，队伍级控制可靠性低于Alienist/Exorcist。 |
| T3 | S | overall-v1.0 | Reanimator（GuideDrakkenheim） | 6-8环`Greater Formula`、短休5环槽与14级伙伴双击叠加，伙伴可更稳定触发擒抱并承担前线；强度进入S，但缺少Alienist/Pathogenist级豁免可靠性和Exorcist级动作否决。 |

### Tier 4（17-20）

| 阶段 | 评级 | scale_version | 子职 | 具体理由 |
|---|---|---|---|---|
| T4 | S+ | overall-v1.0 | Alienist（GuideDrakkenheim） | 9环公式、额外高阶公式、18级心灵抗性与魅惑/恐慌免疫、点数按法术环级回收，使它在终局保持高可靠控制/防御/续航；缺少`Wish`、法术书生态和无条件全局结果改写，因此不进EX。 |
| T4 | S+ | overall-v1.0 | Exorcist（GuideDrakkenheim） | 9环公式、额外高阶公式、`Mass Heal`/`True Resurrection`等终局资源与持续`Negation`防线并存，18级再强化驱魔伤害和净化临时生命；仍受反应、可见、盟友目标、魅力豁免和传奇抗力约束。 |
| T4 | S+ | overall-v1.0 | Mutagenist（GuideDrakkenheim） | `The New Flesh`让变形时可施法、失败豁免可花槽改为成功、附赠动作花槽大量回血，再叠加9环公式和Apothecary宽表，终局耐久与自保进入S+；仍以自身形态和槽位资源为核心，不是EX级全局规则所有权。 |
| T4 | S+ | overall-v1.0 | Pathogenist（GuideDrakkenheim） | 9环公式、额外高阶公式与18级`Rapid Evolution`双菌株叠加，使感染目标可同时承受失能、禁疗、易伤、去抗性或禁反应等压力；仍受疾病成立、免疫目标优势、解病检定和条件免疫约束。 |
| T4 | S | overall-v1.0 | Chemist（GuideDrakkenheim） | 9环公式、额外高阶公式和18级`Chemical Cataclysm`把合格伤害法术视为7环槽，终局爆破效率很高；但顶级遭遇更看重控制可靠性、反制和规则所有权，缺少`Wish`与无条件失败制造，所以保持S而非S+。 |
| T4 | S | overall-v1.0 | Reanimator（GuideDrakkenheim） | 9环公式、额外高阶公式与18级巨型10尺触及伙伴让站位、擒抱和伤害继续增长；终局仍主要是战术身体和Apothecary底盘，不是S+级规则改写或全队防线。 |

## 设计相关评分

| 设计项 | 评分 | 具体理由 |
|---|---|---|
| 设计质量 | B | 职业目标清楚，短休高环槽、准备制、理论菜单和高阶公式把“禁忌医学施法者”做成了可玩的完整底盘；扣分点是系统复杂度高，并且自定义法术、理论菜单、污染语境和子职从1级介入会给跨桌校准带来负担。 |
| 主题 | A | 实验医学、毒素、病原、肉体改造、驱魔、心灵研究和尸体复苏都强烈贴合 Drakkenheim 的污染/学术/禁忌科学语境。 |
| 能力设计质量 | B | 大框架有辨识度，且“短休实验法术 + 长休配方准备 + 高阶公式”节奏鲜明；问题是职业同时借用魔契师、准备施法者、奇械师工具箱和自定义法术，部分强度很依赖玩家选项质量与DM执行。 |
| 主题与能力关联度 | A- | 治疗、毒素、酸蚀、疾病、污染、复原、变形和死灵法术都服务于 Apothecary 主题；少数高阶公式如 `Time Stop`、`Forcecage` 或 `Foresight` 更像通用奥术强法术，略稀释“医学实验”主题。 |

## 校准说明

Apothecary 按第三方/合作方新基础职业口径评分，不因来源自动降权，也不因拥有9环公式自动等同法师。它的合理比较对象是魔契师、奇械师、灵能使、秘术师与已重评的 Drakkenheim 子职生态：低级比多数专家底盘更强，中级靠短休高环槽与准备宽表进入 S-，高阶凭 `Greater Formula` 进入 S；缺少 `Wish`、法术书、正式扩展生态和低成本结果重写，所以不进入 S+。

六个实践横向校准后，Alienist、Exorcist、Pathogenist 是T3起的S+可靠性/防线组，分别靠关键豁免重骰取低、`Negation`动作否决和感染后Apothecary法术豁免劣势上探；Mutagenist 到18级解除变形施法/失败豁免限制后进入T4 S+；Chemist 与 Reanimator 高阶仍强，但前者偏爆破/类型/瓶装法术，后者偏伙伴占位/擒抱/信息与战术身体，因此停在S线。
