# 领域范围、目录与分榜

## Domain Scope

- Map Theurgy to every existing non-homebrew Cleric domain that has a root `Rankings\牧师` review.
- Include official, 5E UA, newer UA, partner, and third-party published Cleric domains.
- Exclude all homebrew Cleric domains. Homebrew Cleric content is not mapped to Theurgy unless the user explicitly requests it later.
- When a new non-homebrew Cleric-domain review is added under root `Rankings\牧师`, create or update the corresponding Theurgy review in the same pass.
- Domain source selection follows the official skill's same-name version-precedence and publish-date audit rules. Use the latest official published domain as the primary mapped official version; if no official version exists, use the latest UA / prerelease version from `5etools-unearthed-arcana` when available. If the latest official version is 2014 / 5e and a separate 2024 / 5.5e UA update exists, create separate Theurgy mappings for both versions with their source markers instead of letting either one overwrite the other. For partner / third-party domains, if both 2014 / 5e and 2024 / 5.5e versions exist, map only the 2024 / 5.5e version by default unless the user asks for a legacy comparison.
- When Theurgy mappings are represented in a checklist, follow the official skill's release-date column and same-lineage dedupe rules. Combined-source rows should keep both the Theurgy UA source and the mapped domain source, with release dates listed in the same source order.

## Output Structure

- Base directory: `Rankings\法师\神圣奇术`.
- The base file is `Rankings\法师\神圣奇术\README.md`.
- Standalone review files live under that directory, one file per Cleric-domain mapping.
- Use the Cleric domain's verified Chinese name and source marker in the Theurgy file name, preserving UA / partner / third-party markers where applicable.

Theurgy is not a root-level class and must not be added as a base class to root `Rankings\README.md`.

## Leaderboard Rules

`Rankings\法师\神圣奇术\README.md` should behave like a class README for the Theurgy mapping set:

- Include `分阶段子职排行榜` for Theurgy mappings based on official first-party Cleric domains.
- Include `UA/合作方/第三方子职分阶段排行榜` for Theurgy mappings based on UA, partner, or third-party Cleric domains.
- Include and maintain an up-to-date `## 目录` near the top, following the official README table-of-contents rule.

`Rankings\法师\README.md` must include all Theurgy-domain combinations in the Wizard UA / partner / third-party leaderboard, because Theurgy itself is 5E UA. Use this display format:

`神圣奇术（5E UA） - [牧师领域中文名]`

The root `Rankings\README.md` must use the same display format. For root `Rankings\README.md` only, all Theurgy-domain combinations, including mappings based on official first-party Cleric domains, must be excluded from root `分阶段子职排行榜` and placed only in root `UA/合作方/第三方子职分阶段排行榜`, because Theurgy itself is a 5E UA Wizard subclass.
