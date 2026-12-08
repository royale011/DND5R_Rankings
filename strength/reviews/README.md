# 正式评测与作者记录

每个公开身份有当版规则定位、逐阶独立判断和一份正式文稿。[根榜](../../Rankings/README.md)链接到这些文稿。[全收录数值表](../../docs/work-notes/overall-percentiles/清单/README.md)便于比较同阶读数。

## 目录

- [输入和归因](#输入和归因)
- [生成与验收](#生成与验收)
- [版本差异审计](#版本差异审计)
- [持续集成](#持续集成)

## 输入和归因

旧出版物或 UA 经核实已有 5R 正式承继时，逐篇验收同时核对准入身份、登记路径和实际目录。未上榜的旧文件也应退出公开评测。删前、删后的分数和参照成员分别核对。[已核版本与对应的新稿](../../docs/work-notes/2026-12-04-正式版取代的旧评.md)

1. `public-scope.csv` 和独立构筑表决定实际出版身份、本职能力及等级上限。`review-index.sqlite3` 保存原稿 SHA、标题、逐节文字和原有设计判断；可追到段落或构筑逐级来源。十五份具名构筑的原始成长约定在[构筑输入](../../data/strength/inputs/build-manuscripts/)。
2. [formal-notes](formal-notes/) 按作品保存当版规则出处、四阶段具体理由、已有原稿需要修订之处、设计判断和开放问题。读过一个身份的源文才能填写该身份的记录。正式文稿的人类可读判断来自这里。
3. `strength.formal_measures` 从同一发布读取六项 DPR、受控功能和队伍实测，计算子职相对于同环境底盘的增量。本人、部署、队友和条件突破分别归因。原始实测及固定参照决定综合分和官方同阶 P。仅有文稿疑问时不会改写数值。
4. 根榜、职业榜和单篇共用同一行的数值与具体理由。新增或变更数值前须更新实测、来源和校验。已由作者直接修改的文稿会被写入保护拦住，应复核并保留其编辑。
5. 逐日折叠表来自当前发行的职业或具名构筑成绩。各阶段沿用生涯主评的环境，只取实际出版等级。表列混合队、固定诗人队和等权平均的换人带来的提升，尚未乘各日的权重。有关联书目或独立变体时分列其结果。标准与设定的逐日均值有可见差异时另列对照环境。折叠标题提示在哪种场景或阵容下值得换人，避免由整队净增推断某个能力单独造成了分差。[原始题卡](../../docs/work-notes/tier-adventure-days/cards.md)
6. [读者速览](../reader_guides.py)把 `formal-notes` 的逐阶机制解释完整放到每篇开头，网页同步显示当前阶段。它保留已有取得时点与代价，不从分数自动推断能力贡献。职业概览分别汇总官方、UA、合作方与出版第三方子职的原成绩，列数量、中位数和极值对应成员，不产生新档位。

## 生成与验收

每篇“[两批复核](../../docs/work-notes/score-interpretation.md#固定档与同批相对位置)”比较两批固定档、对应批次的官方 P 和档位，并区分两者稳定、仅固定临界、仅相对临界与双重临界。榜单和综合表只显示 `tier-bands-v1.1` 的单一主档，分档标记与线性计分版本分开校验。复核版本 `paired-position-v1` 不修改 `score-percentile-v3` 的查分与排序。

每篇的“不可替代性与场景敏感性”逐阶列过线工作与等级覆盖、十次微调范围和关键日。验收按逐级观测独立还原五日净增，重新核对该节。计分采用方案 E，证据不加减分。

整版数值和逐篇判断已签收后，可运行 `python -m strength.reviews.refresh` 一次同步正文、分数表、目录、总榜、归档清单及逐行验收。下列命令用于单独运行各环节。

```powershell
python -m strength render-reviews --subject 'Fighter/Echo Knight/EGW' --out review-preview
python -m strength render-reviews
python tools/rebuild_class_leaderboards_from_reviews.py
python tools/update_root_summary.py
python -m strength.reviews.publication --record --checklist --boards
```

最后一条核对每篇的真实身份、出版阶段、分数、固定参照、五项设计、各阶理由、目录、正文链接和文件指纹。查看[公开验收清单](../../data/strength/formal-publication.json)。私人作者记录、原文和验收单独留在 Git 忽略目录。

`python -m strength.reviews.index <未发布目录>` 用于索引原稿，`strength.reviews.queue` 用于挑出仍需作者判断的条目。它们不会替代逐篇设计评审，也不会覆盖已封存的证据。

## 版本差异审计

每次发布先核对[版本差异工具](version_diff.py)的摘要。下面三条命令分别检查尚未提交的生成结果、最近一次提交和两个指定历史版本。只需这两个版本的公开文件和 Git 历史，使用 Python 3.12，无须展开底层模拟库。

```sh
python -m strength.reviews.version_diff HEAD WORKTREE --json tmp/review-diff.json
python -m strength.reviews.version_diff HEAD^ HEAD
python -m strength.reviews.version_diff 7c1f7935 6927a278 --json tmp/bands-diff.json
```

两个版本都应有完整的公开评测验收单、带档位的综合表、全精度双环境清单、两批记录和作者记录。只读公开目录。先核对每篇主线的分数、P 和主档是否与清单逐格一致。缺输入、重复记录、缺少对照行、文稿与分数表不符时停止并报告错误。若 Git 是浅检出，先获取所需的历史提交。

| 查看什么 | 依据 |
|---|---|
| 综合分、主档、百分位、环境 | 按身份、路线、Tier、采用或对照分别匹配。未舍入分与三位显示分分开核验。百分位项包含官方 P、公开 P 和有符号越界距离。 |
| 覆盖、分项与两批 | 区分新增或移除的身份、路线和阶段。关联资料范围和具名变体归回同一身份。两批分数、贡献和见证与两批复核分类分别比较。 |
| 评语、设计、来源 | 对照逐身份作者记录与正式文稿。JSON 保留变动字段、新旧理由和正文行差异。只有相对分数表链接中的当版目录名随签收版本替换时，才归入展示变化。链接文字、目标文件、锚点或其他版本仍逐项比较。其余未识别的正文改动单列待核。 |
| 仅展示或排版 | 已排除上述变化后，单列目录、版本标记、已核数值的展示及嵌入式分榜变动。总榜、分支、跨来源清单和调权页另列文件路径。 |

同一身份可以同时发生多类变化，不能把各列相加当成改稿总数。只有展示类与其余类别互斥。文稿分类不替代逐篇验收，特别是榜单成员、来源链接和自动生成表格仍须独立验证。新增、移除也要与本次准入变化核对。

工作流在推送时比较推送前后的提交，拉取请求比较目标分支基准与待验合并结果，手动运行默认比较上一提交。验收成功后在任务摘要查看分类计数；下载 `review-diff` 中的 `review-diff.json` 查看完整明细。无前一份验收单时会提示缺少基准，不将其算作零变化。

## 持续集成

[公开评测验收工作流](../../.github/workflows/ci.yml)在向 `main` 推送、打开或更新拉取请求、手动运行时启动。Python 3.12 先运行 `python -m unittest discover -s tests -p 'test_*.py'`。工作流先确认 Node.js 可执行，使浏览器计分和 Python 的等值性测试实际运行。

随后运行 `python -m strength.reviews.publication --boards`，从仓内精简数值块核对单篇、分榜、逐日表和来源。规则原文的网页链接固定到已签发行所用的 Git 提交。CI 只取实际引用的子模块提交及文件树，按路径核对，省去完整原文工作树与逐轮推演档案的下载。成文时，作者记录的 `sources` 可以用 `data/strength/score-tables/@current/` 指代本次数值发行的成绩表。需要引用某次旧实测或冻结的 P 参照时，仍写具体版本的路径。

再运行 `python -m strength.weight_preview --check`，核对随仓发布的页面、系数和计分脚本。通过后再生成版本差异摘要与明细。工作流只有读取仓库内容的权限，不写验收单、不提交，也不部署 Pages。

同一仓库的 `main` 最新提交验收通过后，独立的 [Pages 发布流程](../../.github/workflows/pages.yml)只取该提交的 `docs/weight-preview/index.html`，发布为[调权预览站点](https://royale011.github.io/DND5R_Rankings/)首页。提交到拉取请求不会触发部署。部署不使用个人令牌，也不上传评测目录、数据库或本机归档。
