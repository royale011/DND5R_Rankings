# 来源的承继、日期与清单去重

## 同名与改名资源

已核实 5R 正式版承继同一出版选项时，同时撤下旧正式版和中间 UA 的当前评测。覆盖改名、试测机制被实质改写，以及依赖旧领域文本的神圣奇术映射。判断以源文、原版设计说明和正式书目为据。仅仅同名、主题接近、同在一份 UA 或占据同一本书中的职业位置，都不足以证明承继。无正式后继的独占 UA 沿用原收录规则。

清理时核对数值准入、正式文稿登记和实际评测目录。核对旧稿是否进入当阶官方参照或全收录样本，再决定是否需要重算百分位。既有官方参照保持版本化；如需重定义参照，应发布新版本。已确认的具体书目与路径见[逐项版本对照](../../../../docs/work-notes/2026-12-04-正式版取代的旧评.md)。数值、展示和原始资料分别维护，历史档案不作当前榜单入口。

- Version precedence for same-name classes/subclasses is mandatory. Use these three cases:
  1. If official published and UA versions are both 2014 / 5e-era, or both 2024 / 5.5e-era, use the latest official published version as the primary review. Do not let a same-era UA replace an official version unless the user explicitly asks for a UA-only or historical comparison review.
  2. If the official published version is 2014 / 5e-era and a separate UA version is 2024 / 5.5e-era, evaluate both as standalone current-relevant options. Keep the 2014 / 5e official version in the unmarked official filename, and create a separate 2024 / 5.5e UA file with the proper `（UA）` marker. Do not let the 2024 UA erase the 2014 official review, and do not let the 2014 official status suppress the 2024 UA review when the user asks for complete current coverage.
  3. If no official published version exists, use the latest available UA / prerelease version. If both old UA and newer UA exist and no official version exists, use the newest UA unless the user asks to compare historical UA versions.
- Checklist duplicate cleanup must apply the same version precedence. Remove same-era UA rows when an official counterpart exists, including obvious renamed playtest lineages such as `Love Domain` / `Unity Domain` -> `Peace Domain`, `Oath of Heroism` -> `Oath of Glory`, `Psionic Soul` / `Aberrant Mind` -> `Aberrant Sorcery`, `Clockwork Soul` -> `Clockwork Sorcery`, `The Lurker in the Deep` -> `The Fathomless`, and `The Undying Light` -> `The Celestial`. Keep UA-only options with no official successor, and keep 2024 / 5.5e UA versions beside older 2014 / 5e official versions. When the lineage is ambiguous, keep the UA row and flag it for human review rather than deleting it.
- Partner / third-party version precedence is different from the official-vs-UA exception. If a partner or third-party class/subclass has both 2014 / 5e-era and 2024 / 5.5e-era versions, use the 2024 / 5.5e version as the active review/checklist target and treat the older version as historical unless the user explicitly asks for a legacy comparison. Do not create duplicate 2014+2024 partner/third-party rows merely because both exist. If both partner/third-party versions are from the same rules era, use the newest published version.

- Prefer the newest verified source when names collide inside the same source category:
  - 2024 PHB / 5.5e / 5R official paths over 2014 official paths.
  - `DND5e_chm\其他\新UA` before older UA when a UA appears to overwrite old UA content.
  - FRHoF / current partner source over older same-name partner material when it is clearly newer.
- Do not let a 5.5e / 2024 UA update erase an older official 5e / 2014 published subclass. If an old official subclass has a newer 5.5e / 2024 UA update, evaluate both: keep the latest official published version in the unmarked filename, and put the latest UA version in a separate `（UA）` file.

## 日期核对和清单

 - Publish-date audit is mandatory for every same-name or same-role conflict across official, UA, partner, and third-party resources. First search local structured metadata before using web search:
   - 5etools source fields on the entity itself (`source`, `classSource`, `subclassSource`, `edition`, `released`, `published`, `date`, and similar fields when present).
   - `5etools-src\data\generated` / `data\class\index.json` / source metadata files, when the object is first-party.
   - `5etools-unearthed-arcana\_generated\index-meta.json`, `index-sources.json`, `index-timestamps.json`, and the referenced UA JSON file for UA / prerelease material.
   - `5etools-homebrew\_generated\index-meta.json`, `index-sources.json`, `index-timestamps.json`, and the referenced partner / third-party JSON file for external material. Treat source names ending in `24` / `2024` or metadata edition markers as strong local evidence of a 2024 / 5.5e revision, but still open the referenced JSON if the exact mechanics matter.
   - `DND5e_chm`, `DND2014_legacy`, existing `Rankings`, and source filenames / headings as translation and historical-version confirmation.
 - If local metadata cannot establish which same-name resource is latest, and the latest status affects whether an entry is reviewed, browse/search the web for the resource publication date or publisher release page before deciding. Record the date/source in the review reasoning or checklist-generation notes when it resolves a conflict. If neither local metadata nor web search can establish the date, keep the candidate entry only when it is mechanically distinct and mark the uncertainty instead of silently discarding it.
 - Checklist rows must include a `Resource release date` column. Fill it from 5etools `_meta.sources[].dateReleased` when available; otherwise use project-maintained manual metadata, source files/headings, `DND5e_chm`, `DND2014_legacy`, or web-verified release pages. Use `未知` only when no reliable date is available after that audit. When a row has combined sources, such as Theurgy mappings, list the component dates in source order.
 - Checklist dedupe must normalize same-lineage naming, not merely exact source strings. Labels such as `(UA)`, `(Revised)`, `(Revisited)`, `v2`, or similar test-version markers do not by themselves create a standalone class/subclass identity. Treat them as historical versions of the same option unless their mechanics are intentionally preserved by a project rule. Example: `Artificer`, `Artificer (Revised)`, and `Artificer (Revisited)` are the same class line for checklist selection. Use the latest effective source under the version-precedence rules instead of listing all of them as separate base classes.
- Do not hard-code "current latest source" conclusions in the skill when a checklist can record them. For each checklist rebuild, verify the latest source through release dates, same-lineage dedupe, and current 5etools metadata; record the chosen source/date in the checklist row rather than relying on an old example in this skill.
 - When both official and UA are reviewed under case 2 or by explicit user request, keep them as separate files with source markers and make the version status explicit in the filename/reasoning.
