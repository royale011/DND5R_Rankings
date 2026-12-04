# 来源、命名与社区校准

## 收录、译名和文件名

Use this skill for any work under root `Rankings` involving official / partner / UA / third-party published / legacy-compatible D&D class, subclass, build, rule, spell, feat, item, or balance review.

Do not use this skill for `homebrews` unless the user explicitly asks to compare a homebrew against official standards; homebrew output uses `homebrews\Rankings` and the `homebrew-dnd-ranking-review` skill.

按具体版本核实发布身份。WotC、UA 与已证合作方资源可有多处镜像。其余独立第三方按项目范围登记并检查同版是否在中英文 raw 投稿库内。个人投稿退出正式批量，默认资源刷新不建立外部作者榜单。

Never write or revise a class/subclass feature review from model memory. First verify the current feature names, levels, source tags, and wording in `5etools-src` / `5etools-cn` JSON when available, then confirm the Chinese name and local wording through `DND5e_chm` or, for missing legacy 5e-era material, `DND2014_legacy`.

If community comments mention a feature that does not match the verified 5etools / local Chinese-source version being reviewed, treat that comment as historical or mismatched and do not use it as evidence for the current review.

Example: for 2024 `奉献之誓 Oath of Devotion`, do not mention 2014 `Purity of Spirit` if `DND5e_chm\玩家手册2024\角色职业\圣武士\奉献之誓.htm` has the 5.5e feature `卫护斩 Smite of Protection`.

Every review must be completed as an individual evaluation of the latest verified source. The formal review may use only:
- the latest verified source text from `5etools-src` / `5etools-cn`, with Chinese names and local phrasing confirmed from `DND5e_chm`, `DND2014_legacy`, or the recorded effective project source for special mappings;
- this skill and any directly applicable companion skill;
- version-matched community discussion after local text verification.

Do not let the user prompt, prior assistant wording, previous review text, file-change comparison, requested direction, or surrounding discussion determine the ranking, design score, or public-facing review conclusion. Those materials may identify what to inspect, but the final judgment must be rebuilt from the latest source, project criteria, and verified community calibration. If the prompt gives a new rule, new standard, or additional factual premise that should affect future reviews, update the relevant skill or its directly linked standards reference first, then apply it as project criteria. If the prompt merely argues for a result, treat it as a hypothesis to test, not as evidence.

The target audience is Chinese. When naming any official / partner / UA / third-party published class, subclass, feature, spell, feat, item, monster, rule, action, condition, weapon mastery, or other rules object, use the Chinese translation from `DND5e_chm` whenever it can be found. You may include the English name in parentheses on first mention for searchability, but the displayed name must not be English-only unless no Chinese translation can be located locally.

Common abbreviations already understood by Chinese D&D communities do not need to be translated or expanded into forced Chinese wording. It is acceptable to write abbreviations such as `DPR`, `RAW`, `RAI`, `DM`, `PC`, `NPC`, `DDB`, `UA`, `T1`-`T4`, `ASI`, `BA`, `OA`, `AoE`, source abbreviations such as `PHB` / `DMG` / `MM` / `TCE` / `XGE` / `EGW`, and build shorthand when that abbreviation is the normal community term. If an abbreviation may be ambiguous in context, explain it once, but do not replace a familiar abbreviation with an awkward Chinese translation.

Known verified terminology note: `Origin Feat(s)` is `起源专长`, as found in `DND5e_chm\玩家手册2024\专长\起源专长.htm`. Do not translate it as `出身专长`.

Class and subclass display names, directory names, and review filenames must also match the verified Chinese name in `DND5e_chm`. If an existing ranking file uses a stale or unofficial translation, rename the file and update headings/links to the local Chinese name before continuing the review. Example: the local TCE source names `Oath of the Watchers` as `守望之誓`, so use `守望之誓.md` rather than inventing or preserving an unverified alternate translation.

Filename source markers are mandatory for non-first-party official material. If a review file is for UA, partner, or third-party content, append a full-width bracket marker after the verified Chinese class/subclass/build name:
- UA: `子职中文名（UA）.md`; for 5e-era UA content specifically, use the resource marker `5E UA`, so the filename should be `子职中文名（5E UA）.md`.
- Partner resource: `子职中文名（资源缩写）.md`, for example `回音骑士（EGW）.md` if a separate marked file is needed.
- Third-party resource: `子职中文名（资源缩写或资源中文简称）.md`, using the abbreviation/name found in `DND5e_chm` where possible.
Unmarked filenames are reserved for current official first-party published or official legacy resources. Do not let a UA replacement review occupy the unmarked official filename.

## 锁定版本与校准同版材料

   - Before writing, verify the source path, class/subclass name, feature names, feature levels, spell list, and any special action/resource wording. Keep these facts available in the current analysis; no separate notes file is required.
   - Record the Chinese translation for every official / partner name you plan to mention. If the local source only exposes an English name or garbled text prevents reliable Chinese extraction, state that the Chinese translation could not be localized and keep the English name. This does not require translating common D&D community abbreviations; keep familiar abbreviations when they are clearer for CN readers.
   - If `Get-Content`, `Select-String`, or `rg` displays mojibake for Chinese source text, do not guess the translation. Re-read the file with the correct local encoding, commonly GBK/CP936 for this repository, or inspect another local index/list page. Example PowerShell pattern: `[System.Text.Encoding]::GetEncoding(936).GetString([System.IO.File]::ReadAllBytes($path))`. Only write the Chinese name after this check.
   - Verify the class/subclass Chinese name before choosing the output directory, filename, and top-level heading. The filename must be `[verified subclass Chinese name].md` for first-party official content, or `[verified subclass Chinese name]（source marker）.md` for UA / partner / third-party content; class summaries must stay as `README.md` inside the verified class-name directory. If a previous file has the wrong Chinese name or lacks a required source marker, move/rename it rather than creating a duplicate.

4. Version-lock the review.
   - Only analyze features present in the verified source text.
   - If a previous review file contains old-version features, remove or correct them.
   - If a feature cannot be reliably found locally, explicitly say the source could not be localized and keep the analysis conservative. Do not invent feature names.

6. Use community comments only after local verification.
   - Browse when the user asks for community comments, current opinions, or calibration.
   - Treat RPGBOT, Tabletop Builds, Treantmonk, Pack Tactics, Dungeon Dudes, Reddit, Giantitp, and D&D Beyond forums as calibration sources, not rules sources.
   - Treat RPGBOT's 2024 PHB transition guide / change log as a high-value anti-hallucination checklist, not as rules authority. Use it to identify likely 2014-to-2024 drift points, then verify every rule name, Chinese translation, action, resource, spell list, concentration line, feat requirement, item wording, and class/subclass timing in `DND5e_chm` before writing or changing a review. If RPGBOT or another external guide disagrees with the local text, follow the local text and note the mismatch only when it materially affects the review.

- Keep only comments that match the local version’s actual feature set.
- If a community review is about 2014 content but the file is 2024, use it only as historical contrast.
- In final responses, cite online sources used.

- For official first-party material, check `贤者谏言` / Sage Advice only when it can realistically matter: the rule text has a known or visible RAW ambiguity, the rating depends on a contested boundary, version-matched community discussion flags a common dispute, or `开放改进问题` would propose wording/RAI changes. Do not make Sage Advice lookup mandatory for every clear, low-risk feature.
- When Sage Advice / official rulings exist, record them in a standalone `## 贤者谏言与官方裁定参考` section or a clearly named subsection inside `开放改进问题`, depending on file size. Treat them as official interpretive evidence, not as automatic proof that the original text is well designed. A ruling can clarify RAW/RAI and still indicate that the printed feature was too terse for public play.
- For partner / third-party material, look for source-matched errata, updated PDFs, publisher FAQ, official website rulings, DDB updates/comments, or pinned author/publisher clarification only when wording ambiguity or design scoring depends on it. Weight sources by formality: updated text / errata overrides older text; publisher FAQ or official ruling strongly clarifies; author social/Discord comments are supporting context; community speculation only identifies issues to verify. Do not let informal clarification fully repair a core rule-boundary problem in the printed text unless it is bundled with or clearly intended for publication.
