---
name: official-dnd-ranking-review
description: "评审 DND5R_Rankings 根 Rankings 的职业、子职、构筑和规则资源，涵盖官方、UA、合作方、公开第三方及兼容旧版，也用于维护分阶段榜单。"
---

# 5R 出版资源评审

评审根目录 `Rankings` 收录的职业、子职、构筑及规则资源，包括官方、UA、合作方、公开出版的第三方和兼容旧版。个人创作者原始投稿归 [Homebrew 评审](../homebrew-dnd-ranking-review/SKILL.md)。全收录任务按既定范围逐项完成，每项以当版源文独立核查、评分、验证，再更新对应 checklist。

## 从源文到结论

评审、复算或验收中发现异常，按[发现问题后的核验与修正](references/strength-vectors.md#发现问题后的核验与修正)主动追查。确认错误后在任务权限内直接修正并复验。即使总分、档位或排序不变，也要修正有误的明细、证据或文字。

官方、UA、合作方、公开第三方及兼容旧版的被评正文一有更新，重评前必须触发[增量复算](references/strength-vectors.md#正文更新与重评)。单独改稿、资源刷新和跨职业映射都适用。完整检索规则、发现遗漏并安排计算，确认影响范围后增量重测，再从合并后的完整向量重新统计各项分值和最终分。调权、改变场景或生成正式强度表也先核对该规范。

读者询问特定模组、章节或逐日表现时，见[指定模组的评测与逐日读数](references/module-reviews.md)。其中区分已有标准题、模组专用权重和实际评到的等级。

1. 锁定资源、出版日期、规则世代、职业底盘、特性等级和原文。先开 `5etools-src/data`、`5etools-cn/data` 的实际对象，用 `DND5e_chm` 核实中文名和措辞，旧版缺项再查 `DND2014_legacy`。重名、外部 JSON、译名缺失、正式版与 UA 并存或全职业清点，查[来源与版本](references/sources-and-versions.md)。旧稿、对话与历史分数只能提示核查方向。
2. 核实实际规则后做同版本社区校准，只采用和当前源文相符的意见，引用采用的来源。逐级说明动作、资源及恢复、专注、射程、替代打法与同阶队伍席位。按相同规则、书目和代价比较完整人物，具体区分职业底盘、子职增量和限制。按[机制索引](references/rules-interactions.md)选取实际触发的专题。
3. 综合与功能定档前通读[现行量尺](references/ranking-scale.md)，顺序和版本以[机器可读定义](references/ranking-scale.json)为准。综合按 `score-percentile-v3` 逐阶并列综合档位、三位小数综合分与一位小数官方同阶 P。按 `tier-bands-v1.1` 用未舍入值查十二档（T1 的 C+ 从 P33.5 起，T2–T4 从 P30 起），先查各阶综合 EX，再查固定官方 P。低于官方下沿为 D，等于下沿按同分权重取中点。榜面按十二档分节，完整保留组内分数与官方 P，不列精确名次，不按两批区间的连锁交叠合并。发布前按[榜单与版本审计](references/leaderboards.md)分别核对数值、档位、评语和排版。按 `paired-position-v1` 将两批各查正式固定档，再与同批官方子职比较。在单篇“两批复核”中逐阶列两种口径的 A → B 和临界类别。复核不改分、不重标同阶 P。综合分采用线性换算，资格票只作独立证据。每篇逐阶报告不可替代性、场景敏感性和关键冒险日，其他非伤害功能用 `functional-v1.0`。保留 MIXED／SATURATED 队伍、共享资源、双环境主副行、权重与可复算证据。正式综合表按未舍入连续分查本阶固定官方参照，成文列综合档位、综合分、官方同阶 P、边界读数及原因。破界风险另记。设计评分独立依[五项细则 v2.1](references/design-rubric-v2.md)逐项判断。当资源绑定世界观、特性继承上游歧义或设计判据难分时，查[设计校准](references/design-calibration.md)。
4. 六项 DPR 用 [dpr-v2.3](references/dpr-scale.md) 与[建模及归因](references/dpr-execution.md)。底盘、构筑给对应阶段实值，子职复用同源底盘，仅重算受影响等级和分项。未舍入有效削血查普通档，EX 单独核对实名目标和加权成功率，区分零贡献与待测。沿用[逐职业实测](../../../docs/work-notes/dpr-class-matrix/official/review-evidence/README.md)。
5. 中文成文，用[评审结构与校验](references/review-output.md)核对逐项评价、四阶分项与综合、五项设计、开放改进问题、裁定与目录。版本标记紧邻综合表，出版封顶职业只评合法阶段。通过文件验证后再更新复选框与量尺版本。复杂任务依[工作记录](references/review-records.md)保存决定和验证，追查历史时按主题定位。

遇 2014→2024、旧 UA、第三方职业特例时查[兼容规则](references/srd521-compat.md)。斯翠海文跨职和法师神圣奇术另用各自的[跨职映射](../strixhaven-ua-ranking-review/SKILL.md)与[领域映射](../theurgy-ua-ranking-review/SKILL.md)。生成职业榜、总榜、目录或维护工具时查[汇总范围、例外与生成器](references/leaderboards.md)。
