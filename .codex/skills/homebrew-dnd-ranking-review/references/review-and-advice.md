# 单项自制评审与修改建议

本页的玩家生态分项、综合表、DPR、公开发布建议及量尺清单用于正常玩家选项。明确只供私人 NPC、Boss、设定或实验的作品依[私人设计评审](source-and-intent.md)交付。其归档仍依[原文与归档](archive-and-paths.md)。仅在明确要求玩家生态评价时为这类作品使用下列表格。

## 必备部分与版本表

先读本作品的附注，决定适用的游戏环境、使用对象和评审维度。作为玩家选项并已核算时，用当前私有发布的未舍入综合分查同一官方同阶 P，分别说明和同条件本职相比的增量、实际取舍与限制。历史稿及可选强化按具名版本另列。作者意图以本稿附注为准，结合具体情节或规则接口写设计判断。

用户指定只评设计的作品跳过本轮强度评定。需要保留的旧强度表逐字保留，在表外注明未应用现行标准，另行审查主题、规则可执行性、作者目标与改进建议。公开榜、提交内容和公开工作记录都保持私有作品的边界。

### 评审正文

- 用简体中文列出原文、规则和队伍定位、逐特性详细评价、分阶分项、综合表、五项设计评分、横向对照与不确定点、DPR 基线或子职差量及修改建议。写清动作、资源、豁免、专注、连动和实际成长时点。
- 正文和普通设计评分只按可公开文本、规则和实际表现判断。附注中的个人目标另列「设计相关评分 - 个人期望」，排在普通设计表之后。明确改编的作品须说明改编基准。
- 发现官方原文歧义并有修订建议时，另设「官方 RAW 修复建议」并列入目录。

综合评分使用[现行表格与版本](../../official-dnd-ranking-review/references/review-output.md)。按 `tier-bands-v1.1` 对照同阶公开参照，主档不加临界后缀。本地逐阶混排沿用十二档分组，每档保留分数和 P，不列精确名次。公开版本审计不读取私设。私设及其历史稿、可选路线只查官方同阶 P，禁止加入正式、两批、调权或其他参照分布及 EX 定线。达到官方最高分记 P100，超过时另写分差。按实际出版等级逐阶报告综合档位、综合分、官方同阶 P、参照外读数与具体理由。按同一线性尺计分，单列本稿各阶的难替代证据、微调范围和关键日。用私有当版实际交付和等级覆盖，不借用公开同职数据。同批相对位置按绑定的公开母版取两组官方参照，复核表逐阶列出固定档和同批 P、档位的变化。必须核对私有发行、原始证据、基表、资格表、P 参照与公开母版指纹。缺少本版两批复算时不标临界，达到 EX 线则标“EX（待复核）”。历史稿保留原标记，不能按字母反推数值。

私有评测定稿时核对来源、独立版本、测量及设计理由。外部作者榜与外部清单已退出当前流程。

`具体理由` must explain whether the score comes mainly from the base class, from the homebrew increment, or from their interaction. A strong base class cannot erase a weak homebrew increment, and a strong homebrew increment can raise a weaker chassis only when it solves real tier problems.

涉及超模、亏模或资源效率的判断，执行共用的[数值核对与判断边界](../../official-dnd-ranking-review/references/review-output.md#数值核对与判断边界)。每份自制中承担这些结论的特性应有同阶具名对照和必要计算；没有完整模拟时，区分局部数值诊断与正式综合评分。

## 公开发布与个人意图建议

### 分开写两类建议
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

### 验证与交付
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
