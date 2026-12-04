# 单项自制评审与修改建议

本页的玩家生态分项、综合表、DPR、公开发布建议及量尺清单用于正常玩家选项。明确只供私人 NPC、Boss、设定或实验的作品依[私人设计评审](source-and-intent.md)交付。其归档仍依[原文与归档](archive-and-paths.md)。仅在明确要求玩家生态评价时为这类作品使用下列表格。

## 必备部分与版本表

先读本作品的附注，决定适用的游戏环境、使用对象和评审维度。作为玩家选项并已核算时，用当前私有发布的未舍入综合分查同一官方同阶 P，分别说明和同条件本职相比的增量、实际取舍与限制。历史稿及可选强化按具名版本另列。作者意图以本稿附注为准，结合具体情节或规则接口写设计判断。

用户指定只评设计的作品跳过本轮强度评定。需要保留的旧强度表逐字保留，在表外注明未应用现行标准，另行审查主题、规则可执行性、作者目标与改进建议。公开榜、提交内容和公开工作记录都保持私有作品的边界。

6. Write the review.
   - Output in Simplified Chinese.
   - Include `原文`.
   - Include team/rules position, feature-level `详细评价`, per-tier `分项评分`, vertical `综合评分`, a five-row ordinary `设计相关评分` table (`设计质量`, `主题`, `能力设计质量`, `主题与能力关联度`, `结构成熟度`), official baseline comparison / uncertainty notes, the official six-aspect DPR baseline or the affected subclass deltas, and `修改建议`.
   - If the review identifies an official RAW ambiguity and has suggestions on how to fix that official wording, include `## 官方RAW修复建议` as its own section and include it in the TOC.
   - If the source has personal design-purpose sections, include `设计相关评分 - 个人期望` after normal design scoring.
   - Keep note-derived content out of `详细评价`, `分项评分`, `综合评分`, and the ordinary `设计相关评分` table. The normal design table may discuss public text, mechanics, clarity, theme expression, and ecosystem health; the personal table may discuss whether the notes' stated goals are achieved.
   - If the source is an explicit adaptation, include adaptation discussion in `详细评价`, `横向对照与不确定点`, or a dedicated `改编基准` section.
   - Do not repeat generic scoring boilerplate. Explain actual features, actions, resources, saves, concentration, interactions, official comparisons, and Tier curve.

`综合评分` must use this vertical table:

```markdown
<!-- scale_version: overall-v2.0 -->
## 综合评分
| 阶段 | 综合强度 | scale_version | 具体理由 |
|---|---|---|---|
| Tier 1（1-4） | A | overall-v2.0 | 具体说明为什么此阶段给这个综合强度。 |
| Tier 2（5-10） | B | overall-v2.0 | 具体说明此阶段队伍定位、功能面、资源和横向比较。 |
| Tier 3（11-16） | C | overall-v2.0 | 具体说明高等级变化。 |
| Tier 4（17-20） | C | overall-v2.0 | 具体说明终局表现。 |
```

New or deliberately recalibrated reviews must use the immediately adjacent marker and `overall-v2.0` in every published Tier row. A normal progression has all four rows; a formally capped progression must put `<!-- published_tier_count: N -->` immediately before the scale marker and use exactly that contiguous Tier prefix. Historical unmarked tables remain `overall-v1.0`; migrate them one by one from current source text and never mechanically translate an old rank.

私有评测定稿时核对来源、独立版本、测量及设计理由。外部作者榜与外部清单已退出当前流程。

`具体理由` must explain whether the score comes mainly from the base class, from the homebrew increment, or from their interaction. A strong base class cannot erase a weak homebrew increment, and a strong homebrew increment can raise a weaker chassis only when it solves real tier problems.

## 公开发布与个人意图建议

7. Write improvement advice in the review file.
   - Do not rely on a central `homebrews\Rankings\README.md` for improvement advice.
   - Every review file should include `## 修改建议`.
   - If the homebrew has personal design-purpose sections, split advice into:

```markdown
## 修改建议 - 公开发布

## 修改建议 - 个人意图
```

   - In advice sections, explicitly separate:
     - `必须修改`: rules, balance, wording, resource, action-economy, or bounded-accuracy problems that should be changed.
     - `可以保留`: strong or unusual choices that are acceptable.
     - `强但可接受`: features above baseline that are tolerable because of cost, timing, niche, risk, or intended role.
     - `仅公开发布时是问题`: elements that are fine for a private table or personal fantasy but likely unacceptable for public release.
     - `主观口味批评`: criticism based on tone, theme preference, elegance, or overlap taste rather than mechanical defect.
   - Do not pad `修改建议` with invented defects. It is valid for `必须修改` to be `无`, and it is useful to say that a feature needs no change when it is clear, thematic, sufficiently regulated, or strong but acceptable. Good review preserves good design instead of only removing risk.
   - For public-release advice, compare against official / UA / partner / third-party calibrated ecosystem standards.
   - For personal-intent advice, judge whether the text achieves the stated author purpose without pretending that personal intent changes normal balance ranks.
   - Homebrew reviews may also include `## 开放改进问题` when the issue is better framed as a design question than a direct fix. Use the same independent-improvement logic as the official skill, but keep formal public-purpose judgment separate from notes, prompts, blind reviews, and private author discussion. If the open question comes from note-derived material, place it in the personal/notes-related section rather than using it to justify public ranking.

## 收尾与检索

8. Finish the artifacts.
   - Update the affected review, required source archive, and any applicable existing checklist; maintain useful private task documentation under the shared record policy, then report the result and validation. A duplicate operation log or memory entry is unnecessary.
   - 将长期改动写入生效的 skill 或其直接引用的规范。共享 DPR 规则维护在官方 DPR 规范。
   - Keep private source/history under `homebrews`; the deprecated homebrew README remains unmaintained.

## Practical Search Pattern

```powershell
rg -n "Homebrew Feature|中文名|English Name" .\homebrews
rg -n "Official Spell|Feat|Item|Feature|Monster|Rule" .\5etools-src\data .\5etools-cn\data .\DND5e_chm .\DND2014_legacy
rg -n "原文|综合强度|设计质量|能力设计质量" .\homebrews\Rankings
```

Open the matched local source before writing. Search results are not enough when wording matters.
