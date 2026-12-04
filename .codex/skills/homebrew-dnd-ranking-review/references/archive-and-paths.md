# 私有目录、原文与归档

## 归属与命名

本规范用于自家创作、历史稿与私有评测。

Do not write homebrew evaluations into root `Rankings` unless the user explicitly asks to convert or compare against official / partner content. Root official ranking work uses the separate `official-dnd-ranking-review` skill.

自家正式评测在 `homebrews/Rankings`，数值与来源凭证在 `homebrews/.strength` 或项目明确的私有工作目录。

1. Identify scope and output path.
   - Homebrew outputs go under `homebrews\Rankings`.
   - 外部作者投稿榜已退出批量。单独的未来授权由当次任务界定。
   - Use subdirectories by class/type, such as `牧师`, `圣武士`, `法师`, `游荡者`, etc.
   - Keep root `Rankings` as calibration/reference only, not as a homebrew output target.
   - `homebrews\Rankings\README.md` is deprecated. Do not create or update it.
   - Do not create 神圣奇术 / Theurgy mappings for homebrew Cleric domains unless the user explicitly asks for that mapping. If explicitly requested, put the mapped review files under `homebrews\Rankings\法师\神圣奇术`, but do not create `homebrews\Rankings\法师\神圣奇术\README.md`; homebrew Theurgy mappings remain ordinary standalone subclass review files, not a class-like Theurgy hub.
   - Every active homebrew review Markdown file, including standalone subclass files, must include an up-to-date `## 目录` near the top and maintain it when headings change. Skip frozen history and files under `Archive`.
   - If a future user explicitly asks to create any homebrew `README.md`, include the same up-to-date `## 目录` near the top and maintain it when headings change. Do not create homebrew README files by default.

## 归档的触发条件与位置

4. Compare current source against existing review.
   - If no ranking exists, create a new file and include `原文`.
   - If ranking exists, compare the current source Chinese text to its `## 原文` section.
   - If source changed, first archive the current ranking file to:
     `homebrews\Rankings\[class]\Archive\[subclass name] - [YYYYMMDD HHMMSS].md`
   - If source changed for an explicitly requested homebrew Theurgy mapping under `homebrews\Rankings\法师\神圣奇术`, archive the old mapped review under `homebrews\Rankings\法师\神圣奇术\Archive`, not directly under the Wizard directory.
   - If only standards, wording, or calibration changed and source text did not change, update in place without archive.

自家归档按作品和原文版本保存，公开发布清单仅含公开资料。

数值先于正式正文更新时，保留前一数值版和原文指纹。现行查询同时关联新源文、真正可选的准备卡、派生数值与当版资格。旧评可加版本提示并链接本次复测，归档副本保持原字节。以同一校准核对变动级和全部继承级，再更新私有总表。

源文把常规特性移入可选强化时，按取得等级分别列出默认能力与已解锁的可选能力。用同一批人物、队友和遭遇分别复核各条路线，保留开启选项后仍可沿用的原行动。发现旧评写到某项能力而实际测算漏掉触发时，先按旧原文补测，再与新版常规比较。把修正旧模型带来的分差、作者改稿带来的分差和选用强化的收益分别记录。
