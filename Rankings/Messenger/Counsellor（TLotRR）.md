# Counsellor（TLotRR）评测

<!-- strength_edition: v2.41.4-strength-602518e4ec911ddb -->

## 目录

- [定位与规则依据](#定位与规则依据)
- [概览](#概览)
- [核心机制](#核心机制)
- [本轮重评](#本轮重评)
- [DPR计算差异](#dpr计算差异)
- [分项评分](#分项评分)
  - [现场岗位相对本职的变化](#现场岗位相对本职的变化)
  - [五个冒险日的表现](#五个冒险日的表现)
- [分项理由](#分项理由)
  - [两种环境](#两种环境)
- [综合评分](#综合评分)
- [设计相关评分](#设计相关评分)
- [开放改进问题](#开放改进问题)

## 定位与规则依据

顾问能在传讯外承担谈判和战斗中的临时指挥。远距离帮助须盟友听见并理解，议会重掷则有原设定的交涉阶段。

本职底盘见[Messenger](README.md)。下文按同环境的完整角色比较。

印本按 TLotRR 识别，第 52 页，规则条目为 `/subclass/2`。[原始资料](https://github.com/TheGiddyLimit/homebrew/blob/7af8199d26e986a7ba01c13ca212c06a6fa46e04/collection/Free%20League%3B%20The%20Lord%20of%20the%20Rings%20Roleplaying.json)

本篇核对的资料见 [Free League; The Lord of the Rings Roleplaying.json](https://github.com/TheGiddyLimit/homebrew/blob/7af8199d26e986a7ba01c13ca212c06a6fa46e04/collection/Free%20League%3B%20The%20Lord%20of%20the%20Rings%20Roleplaying.json)。

## 概览

Counsellor 是《The Lord of the Rings Roleplaying》中 Messenger 的 Path 子职。本轮依据本地 `5etools-homebrew\collection\Free League; The Lord of the Rings Roleplaying.json` 中 `Counsellor|Messenger|TLotRR`、`Words of Guard and Guiding` 与 `A Dangerous Gift` 重查；`DND5e_chm`、`5etools-cn` 与既有 `Rankings` 未定位到可靠中文正式译名，因此文件保留英文名。

它把Messenger推向“顾问、调停者、会议发言人和战斗中给队友找机会的人”。3级取得两个社交/洞察技能，若已熟练则双倍熟练；同级可用附赠动作进行魅力检定或采取Help动作，并且用Help协助盟友攻击时，目标可在你30尺内而非5尺内，只要盟友能听懂你。7级 `A Dangerous Gift` 给 Riddle 与 Insight 优势，并在Council互动阶段失败一次能力检定时重骰。

## 核心机制

`Bonus Proficiencies` 很直接：从 Deception、Insight、Intimidation、Performance、Persuasion、Riddle 中选两个，并可把已有熟练转成双倍熟练。配合Messenger本体4技能、Folk-Lore和Errand Runner，Counsellor在T1就很容易成为队伍的谈判、识谎、恐吓或谜题交涉核心。

`Words of Guard and Guiding` 是实战价值来源。附赠动作Help等于每轮可以把自己的附赠动作转成队友下一次攻击优势，而且范围放宽到30尺，解决了普通Help必须贴近目标的问题。它不消耗资源，也不要求自己攻击命中；在低级单点集火、偷袭队友、重武器队友或关键控制命中前，收益很稳定。

这个特性也有边界。Help通常只强化一次攻击，不是全队光环；它要求盟友听见并理解你，面对沉默、语言不通、远距离、隐蔽或混乱战场会掉线。你自己的DPR没有显著提高，仍是Messenger慢Sneak Attack线。若队伍已有妖精火、Pack Tactics、精准攻击或其他优势来源，Counsellor的边际会下降。

7级 `A Dangerous Gift` 非常贴TLotRR的Council结构：Riddle与Insight优势提升识破、辩论和读人的可靠性；Council互动阶段失败检定可重骰，能把一次关键社交失败拉回来。放进普通5e时，若DM不用Council阶段，它就主要是两个技能优势，强度明显变窄。

## 本轮重评

本轮社区校准检索覆盖 `The Lord of the Rings Roleplaying Counsellor Messenger`、`TLotRR Counsellor Words of Guard and Guiding`、`A Dangerous Gift Messenger`、Reddit、D&D Beyond 论坛与通用网页方向；未定位到稳定同版本强度讨论或实战优化专帖。公开材料主要停留在TLotRR资料介绍层面，因此本轮按本地TLotRR文本、Messenger基础职业、低魔10级结构和当前第三方新职业横向样本独立判断。

## DPR计算差异

同出版阶段的六个分项均与本职一致，日常、本人追加与完整资源下的实值可从本职表读取。

## 分项评分

十一项受控能力的本人及对照完成率都与同阶本职相同。

### 现场岗位相对本职的变化

逐阶列出差值最大的正向与负向岗位。数值是同一环境中两队平均席位净增的变化，单位为百分点。

| 阶段 | 上升最多的岗位 | 下降最多的岗位 |
| --- | --- | --- |
| T1 | 战役级解题 +0.38 pp | 环境探索与操作 -0.18 pp |
| T2 | 侦察与情报 +0.21 pp | 环境探索与操作 -0.75 pp |

<!-- adventure_days:start -->

### 五个冒险日的表现

主评采用设定加权环境。下表是完整队伍换下普通替补后多完成的目标分，单位为百分点。同阶内已测等级等权，混合队与固定诗人队各占一半。表中未乘冒险日权重。[题卡和部分成功条件](../../docs/work-notes/tier-adventure-days/cards.md) 首列题名指标准题。设定加权的读数还包含同一位置的当地任务，不能单独解读为所列章节的成绩。

<details>
<summary>T1（1–4 级）｜「疏通菌洞、取回补给」对应的任务组受队形影响。比较各自的普通替补，混合队换入这个席位比固定诗人队更有利。</summary>

| 标准题卡 | 混合队 | 固定诗人队 | 两队平均 | 标准环境平均 |
| --- | --- | --- | --- | --- |
| 1A　官道伏击与洞中人质 | +8.23 | +2.11 | +5.17 | +4.98 |
| 1B　菌洞里的出气口 | +19.34 | +3.72 | +11.53 | +12.93 |
| 1C　博物馆闭馆之夜 | +4.55 | +2.84 | +3.70 | +1.43 |
| 1D　夜袭中的村民 | +5.10 | +2.84 | +3.97 | +4.11 |
| 1E　打开山堡的退路 | +2.54 | +1.31 | +1.93 | +0.82 |

</details>

<details>
<summary>T2（5–10 级）｜同样换入这名角色，队伍在「为居民开路、让城镇恢复控制」对应的任务组时能比替补多争取成果，到了「火场救人后赶在风暴前修好风向标」对应的任务组收益就小得多。</summary>

| 标准题卡 | 混合队 | 固定诗人队 | 两队平均 | 标准环境平均 |
| --- | --- | --- | --- | --- |
| 2A　巨人来取城下的遗物 | +17.49 | +11.71 | +14.60 | +13.48 |
| 2B　让失控城镇停机 | +26.75 | +13.03 | +19.89 | +23.14 |
| 2C　被全城遗忘的功绩 | +15.63 | +2.09 | +8.86 | +8.42 |
| 2D　火场之后还有风暴 | +4.10 | +4.40 | +4.25 | +1.51 |
| 2E　多区地城的警报 | +24.47 | +2.09 | +13.28 | +15.60 |

</details>

<!-- adventure_days:end -->

## 分项理由

同一阵容换入本角色后，混合队与固定诗人队各占一半。后四列是各组任务计入综合分前的席位净增，单位均为百分点。

| 阶段 | 混合队 | 诗人队 | 五种冒险日 | 个人伤害 | 独立岗位 | 受控题 |
| --- | --- | --- | --- | --- | --- | --- |
| T1 | +5.522 | +2.288 | +2.629 | +0.133 | +0.820 | +0.323 |
| T2 | +10.551 | +4.241 | +6.088 | +0.082 | +0.488 | +0.738 |

### 两种环境

| 阶段 | 采用环境 | 档位、分数与官方同阶 P | 对照环境 | 档位、分数与官方同阶 P |
| --- | --- | --- | --- | --- |
| T1 | 设定加权 | D · 37.638 · P0.0（低于下沿 1.914 分，公开 P10.2） | 标准 | D · 37.420 · P0.0（低于下沿 2.132 分，公开 P8.8） |
| T2 | 设定加权 | D · 41.019 · P0.0（低于下沿 3.859 分，公开 P2.9） | 标准 | D · 40.893 · P0.0（低于下沿 3.984 分，公开 P2.9） |

<!-- percentile_reference: official-subclasses-equal-class-2026-12-04-v1 -->
<!-- published_tier_count: 2 -->
<!-- scale_version: score-percentile-v2 -->
## 综合评分

| 阶段 | 综合档位 | 综合分 | 官方同阶 P | 参照外读数 | 具体理由 |
| --- | --- | --- | --- | --- | --- |
| Tier 1（1-4） | D | 37.638 | P0.0 | 低于下沿 1.914 分，公开 P10.2 | 三级取得所选社交熟练并能附赠作魅力检定或稳定伤者；用帮助指引攻击时，目标可在三十尺内。 五种冒险日对两队的计权贡献为 +2.629 个百分点，比同环境本职低 0.005。 |
| Tier 2（5-10） | D | 41.019 | P0.0 | 低于下沿 3.859 分，公开 P2.9 | 七级谜语与洞悉优势帮助识人，议会互动阶段另有一次失败检定可重掷。把这一机会放进每次市集聊天会高估通用成绩。 独立岗位对两队的计权贡献为 +0.488 个百分点，比同环境本职低 0.027。 |

## 设计相关评分

<!-- design_rubric_version: design-rubric-v2.1 -->

| 项目 | 评分 | 具体理由 |
| --- | --- | --- |
| 设计质量 | B | 方向清楚且数值克制，附赠动作Help把顾问定位转成战斗内可见贡献；扣分点是Council重骰和Riddle收益依赖TLotRR专属流程。 |
| 主题 | A | 谏言、识谎、谜题、会议互动和远程指引都准确表达Counsellor。 |
| 能力设计质量 | B | Help范围、附赠动作和技能优势都易执行；但语言/听觉条件、Help一次攻击收益和Council阶段定义会带来跨桌差异。 |
| 主题与能力关联度 | A | 角色实际玩法就是用言语、洞察和建议帮助队友行动，主题与机制高度一致。 |
| 结构成熟度 | A | 指引以可听懂的言语在交涉及战斗帮助他人，额外礼遇在议会中兑现。受中土十级封顶限制，两段能独立工作，但议会规则不会自动出现在普通遭遇。 |

[Bonus Proficiencies、Words of Guard and Guiding、A Dangerous Gift](https://github.com/TheGiddyLimit/homebrew/blob/7af8199d26e986a7ba01c13ca212c06a6fa46e04/collection/Free%20League%3B%20The%20Lord%20of%20the%20Rings%20Roleplaying.json) [原稿证据](Counsellor%EF%BC%88TLotRR%EF%BC%89.md)

## 开放改进问题

应在普通谈判与正式议会各给一个示例，让主持人能判断何时启用专属重掷。
