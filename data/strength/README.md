# 公开数值与完整归档

[当前分数与分项](score-tables/README.md) · [正式榜单与单篇](../../Rankings/README.md) · [计算、调权和更新](../../strength/README.md)

[当前数值版](current.json)由 `release` 指定。查现行分档时，先核对[逐篇验收清单](formal-publication.json)的 `edition` 与它一致，再看 `band_policy` 和 `reference`。前者对应[综合档位表](../../docs/work-notes/score-interpretation.md#综合档位与临界)，后者指向单独冻结的[同阶参照](percentiles/official-subclasses-equal-class-2026-12-05-linear-v3.json)。同一数值版可以只修订档线。

每版的 `release.json` 列出文件长度、SHA-256 和构成文件的数据块。复查旧版时，按对应目录和提交读取。

- [精简分发清单](review-distribution.json)列出随 Git 公开的对象，可以恢复同版正式评测、排行榜、数值调权和来源索引。Markdown 仅用于阅读，综合向量可按实测的逐级分项重新编译。
- [逐篇验收清单](formal-publication.json)列出所有纳入的文稿及其身份。早期版本和具名构筑独立保留；[固定构筑输入](inputs/build-manuscripts/)保存原始的逐级选择。
- 当需要检验某种禁用资源或重选后备行动时，使用完整计算档案或按相同输入重算。两台计算机都保留完整档案。私人成绩、作品、评语和部署配置不在该目录。

日常使用无须展开所有动作分片。缺少完整档案时仍可按[从源文重建的步骤](../../strength/README.md#构建与验证)补需要的部分。

## 历史清单与冻结参照

- 机动题勘误前的[分数清单](score-tables/v2.41.4-strength-602518e4ec911ddb/scores-manifest.json)和[两批统计](repeatability/v2.41.4-strength-602518e4ec911ddb/summary.json)采用 `tier-bands-v1`，T1 的 C+ 从 P31.5 起。[四批复核](repeatability/v2.41.4-strength-602518e4ec911ddb/holdout-v1/README.md)沿用这套档线。后续调整见[T1 修订记录](../../docs/work-notes/band-sensitivity/README.md#t1-低分段修订)。
- [初版百分位参照](percentiles/official-subclasses-equal-class-2026-12-04-v1.json)和[线性版 v2](percentiles/official-subclasses-equal-class-2026-12-05-linear-v2.json)保留旧稿读数。重建现行 `linear-v3` 时仍需初版的身份名单和[勘误前的数值版](releases/v2.41.4-strength-602518e4ec911ddb/release.json)。参照文件中的 `release` 指标定时的输入版本，当前成绩由 [current.json](current.json) 指定。
- 更早的职业和构筑分数清单标有 `overall-v2.0`，没有 `band_policy` 字段。分项清单 `facets-manifest.json` 只校验伤害和功能分项。
