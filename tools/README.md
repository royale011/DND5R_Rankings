# 评测维护工具

[正式榜单](../Rankings/README.md)与单篇采用同一版数值、同一套官方同阶百分位。下列命令均从仓库根目录运行。

## 目录

- [当前评测和榜单](#当前评测和榜单)
- [来源和版式](#来源和版式)

## 当前评测和榜单

整版数值和逐篇判断已签收后，可运行 `python -m strength.reviews.refresh` 一次同步正文、分数表、目录、总榜、归档清单及逐行验收。下列命令用于单独运行各环节。

| 任务 | 命令与用途 |
| --- | --- |
| 生成正文 | `python -m strength render-reviews`。从已发布数值与逐篇作者记录生成。有当前文件的手工改动时先复核。 |
| 各职业的分阶榜 | `python tools/rebuild_class_leaderboards_from_reviews.py`。已发布的职业采用相同的未舍入数值和逐阶理由。 |
| 总榜和分支入口 | `python tools/update_root_summary.py`。生成总榜、神圣奇术领域和渎魂圣约导航。 |
| 验收和清单 | `python -m strength.reviews.publication --record --checklist --boards`。逐篇核对后生成公开验收结果及本地维护清单。 |
| 全收录数表 | `python -m strength scores --facets`、`python docs/work-notes/overall-percentiles/list_scores.py`。各 Tier 用自己的参照，封顶的出版物不补算高阶。 |

## 来源和版式

`python tools/build_review_skill_bundles.py` 从现行规范同步四个评审入口的核心约束，并生成 [完整展开版](../docs/skill-bundles/README.md)。加 `--check` 只查一致性，陈旧副本会阻止 CI 通过；修改规范后应重新生成，不能手工维护另一套大 skill。

项目首页的五项设计档表从正式量尺同步。修改设计标准后可运行 `python -m strength.reviews.design_guide` 更新，或加 `--check` 单独核对。整版评测发布会同步并验证这五张表。

- `rebuild_official_review_checklist.py` 在当前发布中读取正式验收的项目。使用 `--discover` 检查来源新增项，复核正式版、兼容旧版、UA 与同名异书之后再纳入。
- `ranking_scale.py` 分辨已知综合表格式，核对综合档位、临界标记、分数、百分位、阶段及版本。现行格式为 `score-percentile-v3`。旧数值表与旧字母表保留原语义。
- `audit_design_scores.py` 独立核对五个设计项目及其理由。跨作品比较可加 `--require-single-rubric`。私人意图或旧稿不进入公开总榜。
- `audit_icecrown.py --out /tmp/icecrown-audit.json` 在独立临时快照中复核 [4A/F2限定片段](../strength/adventure/icecrown.md)的来源、原场景、永久边界与独立状态对照。需固定资源子模块和 Node；不生成正式评分，也不认证完整遭遇。
- `update_readme_toc.py` 维护活动文稿目录。正式文件的目录在渲染过程中同步生成，改动后重新验证其指纹。

[计算入口和定制](../strength/README.md) · [DPR 模型](../dpr/README.md) · [资料更新规则](../.codex/skills/update-dnd-resources/SKILL.md)。一次性重写脚本不属于可发布的维护工具。
