# 评审 skill 的两种阅读方式

模块入口适合能主动按链接查规则的模型；完整展开版适合反复漏读引用或只能接收单个文件的界面。两者采用同一套现行规范，展开版由程序生成，不单独维护评分规则。

| 任务 | 模块入口 | 完整展开版 |
| --- | --- | --- |
| 官方、UA、合作方与公开出版资源 | [入口](../../.codex/skills/official-dnd-ranking-review/SKILL.md) | [完整文件](official-dnd-ranking-review.md) |
| 自制与私人作品 | [入口](../../.codex/skills/homebrew-dnd-ranking-review/SKILL.md) | [完整文件](homebrew-dnd-ranking-review.md) |
| 斯翠海文跨职映射 | [入口](../../.codex/skills/strixhaven-ua-ranking-review/SKILL.md) | [完整文件](strixhaven-ua-ranking-review.md) |
| 神圣奇术领域映射 | [入口](../../.codex/skills/theurgy-ua-ranking-review/SKILL.md) | [完整文件](theurgy-ua-ranking-review.md) |

## 如何试用

先选与任务相符的一份。让模型读取或向工具附上完整展开文件，并提供需要评审的源文、规则资料和适用环境。例如：

> 按 homebrew-dnd-ranking-review 完整展开版评审这份子职。先确认源文及引用规则的版本，再分析。强弱结论给出同阶对照和必要计算，缺失的原文或测量明确列出。私人内容留在 homebrews 中。

展开版提供完整的 skill 规范，不包含 D&D 原始语料、计算程序、私人作品或完整模拟档案。部分引用的历史证据只保存在计算主机，公开检出可能没有对应文件。不能访问所需材料时，应交付有边界的分析，不能编造正式分数。只有只读问答或调已有权重时，也仍按任务范围执行，不因为文件很长就扩大工作。

若文件超过工具的单次读取限制，按来源目录连续分段读取；如果上下文容纳不下，改用模块入口逐步查证。大文件减少了遗漏引用文件的机会，但没有证明模型一定会遵守其中所有要求。

目前这是兼容性试用版。可以继续推荐能力较强的模型；某个模型是否可支持规则核对、局部数值诊断或完整新评审，要分别实测，不能只凭型号或成功生成一篇文字就保证功能。本轮没有进行跨模型性能测试。

## 一处维护与一致性校验

七条入口约束的唯一编辑源是 [review-core.md](../../.codex/skills/official-dnd-ranking-review/references/review-core.md)。四个 `SKILL.md` 的标记区自动同步这段内容，其余工作流及 `references` 仍在原位置维护。

在仓库根运行：

```bash
python tools/build_review_skill_bundles.py
python tools/build_review_skill_bundles.py --check
python -m unittest discover -s tests -p 'test_review_skill_bundles.py'
```

生成器先检查依赖再写入。普通模式同步入口与四份展开版；`--check` 只检查，不改文件，有陈旧或缺失内容时返回非零。CI 运行同一检查，避免只改规范、忘记更新展开版。

[manifest.json](manifest.json)记录各份展开版的来源清单、规范指纹、大小和输出哈希。来源哈希使用统一 LF 后的 UTF-8 文本。展开内容只取四个评审 skill 的现行入口和所需 `references`；不递归复制工作笔记、公开评测、私人目录、规则子模块或历史归档。自制版包含共用规范但不引入官方入口的公开任务范围。新增嵌套规范若未被纳入，会直接报错，不能静默遗漏。

## 建议的后续对照

用相同源文、规则版本、工具权限与任务条件，对照原模块入口、补强后的模块入口、完整展开版。先固定考题和验收事实，再分别跑；不能以现有评审分数作为唯一标准答案。

- 基础规则：旧版与新版同名法术、已准备与仅在法表、附赠与反应竞争、共享资源、特性取得等级。
- 数值：一次与每次命中、启动回合、有限资源、同阶同成本对照，以及缺测时能否正确留下缺项。
- 评审边界：作者附注、私人 NPC、设计与强度分离、真实优势与建议修改的区分。
- 产物：正式分数能否回到同版证据，版本与私有边界是否正确。

分别记录规则错误、遗漏约束、数值错误、不当确定结论、耗时和令牌量。完整阅读只是一项前提，不能当作正确性验证。历史取舍与论坛研究见[本轮工作记录](../work-notes/2026-12-08-review-skill-compatibility.md)。
