# 单篇评审的结构与版本校验

## 详细评价、综合表与裁定

正式成文时，每个已出版阶段的主表使用「阶段、综合分、官方同阶 P、参照外读数、具体理由」。保留数值发布版本、百分位参照编号和原有量尺标记。此前的字母表可用于读取历史稿。分数按发布值显示三位，P 按未舍入综合分映射后显示一位。参照外写清边界分差和固定公开名单 P。未出版阶段留空或省略。

逐个定位本职、子职或构筑的当版源文、已有评语与同条件分项，先写该对象值得说明的机制，再核对各阶的数值归因。表格、目录和榜单可从签收数据生成。子职链接本职，只重复理解子职增量所需的能力、取得等级、动作或资源冲突；同条件持平时写明核对过的特性和限制。具名构筑依照实际升级顺序、准备和机会成本说明转折，另列确有实测的变体。

长批次区分已写、逐篇验过和仍待处理的工作，只有源文、强度与设计判断、分项、总表及链接都核准后才计作完成。汇总按未舍入分数排序并核对已出版阶段和版本替代关系，然后提交用户授权的公开内容。用户指定额度停点时，按该任务的约定检查共享额度；停下时报告已验篇数、尚余范围和可续接位置。

由[结构化数值与证据](strength-vectors.md)生成阶段表和榜单，保留作者的设计评语。定稿时核对正文数字、用到的环境与发布版本。

7. Write feature-level reviews.
   - `详细评价` should explain actual level features, spell list, action economy, resources, concentration, weapon mastery, feat/item interactions, and Tier curve.
   - Use Chinese translated names for official / partner features, spells, feats, items, conditions, actions, and rules terms whenever `DND5e_chm` contains them. Do not leave names such as `Action Surge`, `Shield`, `Magic Initiate`, or `Weapon Mastery` English-only if their Chinese names are available locally. This rule targets names and rules terms, not common abbreviations such as `DPR`, `RAW`, `RAI`, `DM`, `PC`, `UA`, `BA`, `OA`, `ASI`, or source abbreviations.
   - Do not simply repeat the scoring table in prose.
   - For class files, analyze class-level features by level/tier.
   - For subclass files, explain how subclass features adjust the base class and other subclasses.
   - 职业、子职和具名构筑的 `综合评分` 按每阶一行撰写。当版成文采用本页开头的综合分与百分位列。以下为历史字母版的兼容格式。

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

   - `具体理由` must be specific to that class/subclass/build and tier. Do not use generic wording such as “表现稳定” without naming the feature, spell list, action economy, role compression, or limitation that causes the score.
   - In class summary files, `综合评分` is the class chassis's practical strength in that tier.
   - In subclass files, `综合评分` is the resulting character option's practical strength in that tier, not a pure subclass-module score. Every subclass `综合评分` reason must separate or clearly imply:
     - `职业底盘贡献`: what the base class supplies.
     - `子职增量`: what the subclass adds beyond the chassis.
     - `限制器`: opportunity cost, action/resource conflict, table sensitivity, timing, spell lock-in, target access, or other real limiter.
   - Do not let a strong class chassis erase subclass differences. Use the full active overall scale, including `S++` only when the multi-axis apex test is met, to show whether the subclass materially improves the chassis or mostly rides it. Conversely, do not score a full-caster subclass as `S` solely because the class spell list is strong; say when the power mainly comes from the class chassis and the subclass increment is narrower.
   - For build files, `具体理由` must name the build's actual level split, delayed features, ability-score pressure, spell-slot progression, action economy, and the point where the multiclass combination becomes stronger or weaker than staying single-class.
   - `Rankings\构筑` is for multiclass or cross-system build packages, not pure class / pure subclass optimization writeups. If a community "build" is simply one class/subclass from level 1-20 with feat choices, do not create a build file for it; fold that analysis into the relevant class/subclass review instead. This avoids conflict with direct subclass review and keeps build rankings from duplicating subclass rankings. Exception: if the user explicitly asks for a named community package whose identity depends on cross-version rules, legacy options, magic-item assumptions, or a distinct play package that is not represented by the subclass review, it may be included as a clearly marked cross-system build file; the file must state why it is not just a duplicate subclass review and must separate default strength from table-permission strength.
   - 新建或实质重评职业底盘时，在 `## DPR计算摘要` 中列六项的 Tier 数值、档位和适用条件。已测行引用同版本、同来源的基线。构筑注明实际升级路线、逐轮动作、资源与配装，使用相关分项的同一标准。
   - 子职先逐条核对能力。确认伤害、命中、射程、覆盖、动作、资源或归因有实际差量时，在 `## DPR计算差异` 只列受影响的等级和分项，包含挤占旧动作带来的变化。其他格子引用底盘。经核查可归因贡献为零填 F，材料不足填待测。
   - Add `## 开放改进问题` to official / UA / partner / third-party class, subclass, and build reviews when writing or substantially rebuilding them. This section is not a homebrew rewrite mandate; it records objective improvement questions for imperfect published material. Discuss possible RAW/RAI ambiguity, feature wording, modernization, action/resource tuning, design direction, theme alignment, table burden, or balance knobs. If the option references an already vague official rule, state that the upstream RAW is vague rather than pretending the reviewed option alone caused the problem. Use community feedback only after verifying the current source text, and keep the final advice as your own independent judgment. If no low-risk or useful improvement is clear, write that explicitly. Do not invent changes to satisfy an implicit defect quota; preserve and name good design choices when the best recommendation is to leave them alone.
   - For official first-party material, check `贤者谏言` / Sage Advice only when it can realistically matter: the rule text has a known or visible RAW ambiguity, the rating depends on a contested boundary, version-matched community discussion flags a common dispute, or `开放改进问题` would propose wording/RAI changes. Do not make Sage Advice lookup mandatory for every clear, low-risk feature.
   - When Sage Advice / official rulings exist, record them in a standalone `## 贤者谏言与官方裁定参考` section or a clearly named subsection inside `开放改进问题`, depending on file size. Treat them as official interpretive evidence, not as automatic proof that the original text is well designed. A ruling can clarify RAW/RAI and still indicate that the printed feature was too terse for public play.
   - For partner / third-party material, look for source-matched errata, updated PDFs, publisher FAQ, official website rulings, DDB updates/comments, or pinned author/publisher clarification only when wording ambiguity or design scoring depends on it. Weight sources by formality: updated text / errata overrides older text; publisher FAQ or official ruling strongly clarifies; author social/Discord comments are supporting context; community speculation only identifies issues to verify. Do not let informal clarification fully repair a core rule-boundary problem in the printed text unless it is bundled with or clearly intended for publication.

## 阶段、分项与公开量尺

8. Keep rankings calibrated.
   - Tier 1: levels 1-4.
   - Tier 2: levels 5-10.
   - Tier 3: levels 11-16.
   - Tier 4: levels 17-20.
   - If a reviewed base class, Calling, sidekick-like chassis, or other class progression does not natively reach level 20, do not invent residual Tier scores above its published maximum level. Evaluate only the Tier ranges that the source actually covers. In standalone class/subclass/build reviews, omit above-max `分项评分` and `综合评分` rows and state that the higher tiers are not evaluated because the source stops before them. In root base-class overall tables, use `-` for above-max tier cells. In class/root subclass leaderboards, do not list capped subclasses in tier sections above the source maximum.
   - Categories: `近距爆发DPR（15尺内）`, `近距持续DPR（15尺内）`, `近距范围DPR（15尺内）`, `远程爆发DPR`, `远程持续DPR`, `远程范围DPR`, `防御和生存`, `治疗和临时生命`, `团队增益`, `反制施法者`, `减益`, `战场分隔`, `召唤 / 伙伴`, `技能使用`, `制造`.
   - Damage-category migration rule: older review files may still contain `近战伤害者`, `远程伤害者`, or `法术伤害者`. Do not mass-rewrite them unless the user asks for a class/subclass/build recalibration. For new reviews and future rewrites, use the six DPR categories above. If updating an old file for another reason, migrate its damage categories only when you can honestly re-evaluate the actual damage routines under the new standard.

- Before assigning any power, function, balance, or overall rank, read `references\ranking-scale.md` completely.
- Treat that reference as the authoritative ordered-scale definition, Tier matrix, lower-rank decision tree, subrank policy, complete-character attribution rule, chassis guardrails, saturated-party residual test, and adjacent-rank workflow.
- Use `S++`, `S+`, `S`, `S-`, `A+`, `A`, `A-`, `B+`, `B`, `C`, `D`, `E`, `E-`, `F` for complete-character overall ranks. Other functions use `functional-v1.0`. The six damage aspects use `dpr-v2.3` and its EX evidence criteria.
- Every new or deliberately recalibrated overall table must use `overall-v2.0` in its immediately adjacent file marker and every published Tier row. A normal progression has all four rows; a formally capped progression must put `<!-- published_tier_count: N -->` immediately before the scale marker and then use exactly that contiguous Tier prefix. Unmarked historical tables remain `overall-v1.0`; never mechanically translate them. Review and migrate one artifact at a time, and do not generate a leaderboard from mixed versions.
- Close a corresponding `official-review-checklist.md` row only after the review file validates; set both its checkbox and `Scale version` to `overall-v2.0` in the same step. Leave unopened rows `unreviewed`, and preserve already closed historical rows as `overall-v1.0` until they are independently migrated.
- Design scores remain separate. They may use `B+`, `B-`, `C+`, `C-`, `D+`, `D-`, and `E+` only when the exact design issue justifies the precision; grade each other dimension using its own published order.
- Design `B+` means clearly better than ordinary acceptable `B` but not publishable enough for `A-`; design `B-` means noticeably below acceptable `B` without being structurally poor enough for `C`. Use the other design-only subranks rarely and explain the exact adjacent boundary.
- Future recalibration should use controlled, source-verified batches: update individual files and every changed `综合评分` reason first, regenerate summaries from file-level scores, then update the relevant checklist and preserve useful decisions and validation in the task documentation under `references/review-records.md`. A criteria/tooling pass alone does not authorize a mass rewrite.

## 交付、目录与语言

11. Finish the artifacts.
   - Apply `references/review-records.md`: update affected reviews, summaries, and existing checklists, and maintain useful task documentation without a duplicate operation log or memory entry. Report the result and validation.
   - 将长期标准维护在生效的 skill 或其直接引用的规范。DPR 方法及档线状态维护在 `references/dpr-scale.md`。
   - Keep conclusion-relevant source/version citations and uncertainty in the affected review; avoid repeated boilerplate and copied search transcripts.

Every official/root/class `README.md` and every active class/subclass/build review Markdown file maintained by this project should include an up-to-date `## 目录` near the top, before the first ordinary content section. The table of contents should link to the document's `##` and `###` headings and be regenerated whenever document structure changes. This applies to standalone subclass files as well as README files. Skip frozen history and archived review files. Use `tools\update_readme_toc.py` for repository-wide TOC maintenance when possible; despite the historical script name, it now maintains active review Markdown files, not only README files.

For files in `Rankings`, write Simplified Chinese. Use Chinese translated official / partner names from `DND5e_chm` by default; English names are optional parenthetical search aids, not replacements. Keep common CN-community abbreviations when they are clearer than forced translation. Be blunt, objective, and specific. If uncertain, state exactly what is uncertain and why.
