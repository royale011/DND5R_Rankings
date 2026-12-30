# 强度评测的数值库

角色在第几级能选一个法术、今天是否准备了它、用什么动作施放，以及同一队伍在目标任务上多交付了多少，分别有自己的记录。技能熟练、AC、伤害骰和换人带来的提升有不同的单位，只有某道题定义的最终交付才进入该题的分数。设计分沿用独立的人工设计评审。

新版评测的[未决区间与两队复核](adventure/interval-review.md)有独立验收程序。现行签收的点值表继续按下文读取。

## 目录

- [读取结果](#读取结果)
- [独立批次复核](#独立批次复核)
- [离线调权预览](#离线调权预览)
- [调整规则或团风](#调整规则或团风)
- [重加权、重放和全新计算各需要什么](#重加权重放和全新计算各需要什么)
- [构建与验证](#构建与验证)
  - [从零生成底层模拟](#从零生成底层模拟)
  - [重建正式评测和榜单](#重建正式评测和榜单)
  - [核对已发布的结果](#核对已发布的结果)

## 读取结果

正式评测按 [score-percentile-v3](../docs/work-notes/score-interpretation.md) 同时给出综合档位、三位小数综合分和一位小数的官方同阶 P。四阶使用已冻结的 143 个官方子职参照。私设只查分，不参与分布。最高分及以上均取 P100，其余同分取半。用未舍入分数查百分位；超出参照时显示与边界的分差和固定公开名单中的位置。[公开全量预览](../docs/work-notes/overall-percentiles/清单/README.md) · [映射规则和单分查询](../docs/work-notes/score-interpretation.md)

运行 `py -3.12 docs/work-notes/overall-percentiles/list_scores.py` 可从当前公开数值发布重新生成预览。参考分布独立版本化，补测某项或增添一个候选时仍可查同一参照。

当前数值发布由 [current.json](../data/strength/current.json) 指定。559 个公开职业与子职共有 2,192 个已出版阶段。查询[正式评测与分阶榜](../Rankings/README.md)或[本职与四阶明细](../docs/work-notes/overall-percentiles/清单/README.md)，可定位具体作品的分数与官方同阶百分位。提前结束的出版范围单列。具名构筑另存逐级固定路线。

```powershell
py -3.12 -m strength rank --out results.md
py -3.12 -m strength review --subject 'Fighter/Echo Knight/EGW' --out echo-knight.md
py -3.12 -m strength rank --format json --out scores.json
```

默认读取 `data/strength/current.json` 指向的发布。`--data` 可选择一个已有的本地 SQLite 目录。默认展示综合档位、综合分和固定官方同阶 P，`--bands none` 可只看分数。综合档位使用[独立分档规则](bands.py)，同一套规则也适用于具名构筑。私设不参与公开校准。JSON 结果保留净增、历史资格字段、线性换算值、连续分和两种环境。标准版和设定加权版按实际出版等级比较整个生涯，只选一次主版本。

`--edition migration-2026-12-01` 可独立查阅重算前的公开数值。这个版本封存了 4,888 个环境分的复现结果，适合复核调权所产生的差异。正式更新另有发布指针。

`python -m strength scores` 按当前数值发布导出 CSV。本职总表按英文名排列，四张子职表以综合档位为第一列，移除顺序列。各阶按档位分组，组内按未舍入分降序排列，仍保留综合分和官方同阶 P。读取程序请按列名取数。阶段明细包括两种队伍、两套环境、关联资料范围、连续分和对应综合档位。默认采用环境分别给出固定档线和同批参照的复核结论。主档采用 `tier-bands-v1.1` 十二档，临界分类另列，单篇列出 A 到 B 的两列读数，未实测的对照环境不套用主环境的临界标记。综合档位分布和每五分直方图分别导出。只出版到十级的角色只进入 T1、T2 子职表。私有作品运行 `python -m strength private scores`，现行稿与历史稿分别保存。

从全体职业的已经核对的数值库运行 `python -m strength scores --facets` 可另存六项 DPR 及十一项受控能力的分数和现行档。伤害表保留普通档、整阶 EX 和条件见证数。功能表一并列本人、普通替补和固定诗人的完成率，区分零增量、无法交付和对照已满。

公开榜按每个出版版本的来源清单过滤。`--historical` 可查本次迁移见证的原有全样本。自家作品用 `python -m strength private rank` 和 `python -m strength private scores`，数据、原文和详细稿均在忽略的私有目录中。公共发布与私有发布各有自己的来源、权限和清单。

私有发行可附 `private-repeatability.json`，记录同版两批冒险日／现场确认所得到的阶段分数。读取时核对所选发行、基表、资格表、原始证据指纹和正式阶段值；正文、CSV 和默认 CLI 使用所绑定公开发行的同批参照。只用公开参照名单构造分布，私有成绩不写回公开数据。没有匹配证据时保留待复核口径，改变权重或场景的查询不借用默认批次。两批复算保持当版环境、资格及其他分项固定，不表示统计置信区间。

## 独立批次复核

[四阶结果与逐项表](../data/strength/repeatability/v2.41.4-strength-602518e4ec911ddb/holdout-v1/README.md)固定数值版 `v2.41.4-strength-602518e4ec911ddb`。在仓库根目录执行以下命令。第一条从公开绝对观测重算四批结果、校验每项 A/B 与旧版并核对统计，不需要本机完整库。第二条检查当前发行的权重影响力。

```sh
python -m strength.holdout_report --check
python -m strength.influence --check
```

要重新测量，按[从零生成底层模拟](#从零生成底层模拟)准备规则子模块和运行环境。两台机器使用同一提交，分别执行对应的测量命令。每组按身份与阶段的哈希分配，可以更换并行度。中断时用同一份计划、源码及参数续跑。将两个结果目录中的 `plan.json` 和 `rows/` 分别放回下列位置，最后一条命令将结果写入独立目录。

```sh
python -m strength.holdout tmp/confirm-a --parts 16 --partitions 0 --workers 2
python -m strength.holdout tmp/confirm-b --parts 16 --partitions 1,2,3,4,5,6,7,8,9,10,11,12,13,14,15 --workers 16
python -m strength.holdout_report tmp/confirm-a tmp/confirm-b --output tmp/confirm-report
```

单机可省略 `--parts` 与 `--partitions`，合并时只给一个工作目录。对照时解压读取 JSON，压缩头和压缩器可能不同。计划固定原始观测、策略选择、种子和覆盖范围。先逐项重放 A/B，逐级核对两队贡献，再核对最终阶段分，任何一项绝对差超过 10⁻⁸ 都拒绝合并。只有同一计划下恰好一份的完整任务可入表。独立复核与之后的正式勘误分开发行。

## 离线调权预览

[固定路线与条件试算](adventure/portfolios.md)说明九篇、十条具名兼职如何进入正式名单，怎样按纯职打法、法术选择和物资条件分别试算。原始观测仍保留全部成长原稿。调权页的[构筑试算](../docs/weight-preview/index.html#career)独立于已发布分数。

[哪些失败可以再试](adventure/retry.md)把当事人的反馈、时限、代价和程序停止点分开，补充海湾与工坊的离线比较。

[宝石位置和护送](adventure/placement.md)按格心和可见边角分开展示，混合队从入洞到交付沿用同一批开场。

[提前停步和回避](adventure/threshold.md)在海湾混合队中另列。等候和敌方行动照常计时。两种掷骰对照均不改变榜单。

[辨认、取物和受伤后的选择](adventure/recognition.md)在离线页按开场对比。固定队可以比较向导与法师之手。混合队可以比较爪取和恢复人形取物，保留同条件的替补记录。

[海湾接应与亲自取物](adventure/rendezvous.md)在同一页面分开看。旧版六种岗哨比较未核厨房遮挡，只保留在历史记录里。

10 级海湾用同一批开场分别看[洞内受伤后的选择](adventure/cavern.md)和[六种岗哨接应方式](adventure/tabletop.md)。前者比较两套量距，后者目前只展示固定五尺。页面从独立验收的汇总取数，不改变已有评分输入。整体测量尚未完成，不能把局部结果直接换算成全榜档位。

「带子职的职业概览」按来源列出各职业的子职数量、中位数、最低与最高分及对应成员，随阶段和权重更新。统计采用完整人物的现有成绩，关联配法、构筑和本职不重复混入；未出版阶段不填零。默认保留原精度，定制采用页面已有的九位复算精度，显示才取三位。中位数不一定对应真实角色，不另给档位或 P。下方榜单的来源、搜索、档位和复核筛选不改变概览样本。

每行角色可展开「本阶关键能力」，读取与单篇开头相同的机制说明并进入完整评测。说明来自该身份的作者记录，保留取得时点和限制；调整权重不会自动重选人物的法术或装备。

页面按冒险日、战斗能力、非战斗能力三类展示，默认占比为 50%、30%、20%。DPR 保留独立查看入口，默认仍占总分 10%。子分类使用“机动与投送”“战略能力”等名称，并附上简短说明；单项与场景测试放在对应能力下。所有原始权重和数据编号保持不变。[分类定义](reader_dimensions.py)

展开“三类表现各自拉开了多少差距？”，可看每一类对角色分差的贡献，以及去掉这一类后有多少对角色交换先后或变成同分。先按当前配比确定完整生涯使用的环境，之后保持该环境。名单筛选不改变计算样本。下方记录仍保留原来的四种数据来源，以便复核已有文件。

[在线预览](https://royale011.github.io/DND5R_Rankings/)与[离线下载](https://github.com/royale011/DND5R_Rankings/raw/refs/heads/main/docs/weight-preview/index.html)采用同一份 [index.html](../docs/weight-preview/index.html)。每次重新发布评测时，生成器从签收分片导出主路线各阶的四组贡献、两种队伍、两套环境、每阶 45 个可调子项与固定官方参照。数据和程序都内嵌在一个文件中，无需上传配置。

未调权时各阶沿用签收比重。首次调整大项、队伍或组内滑块后，四阶共享当前的三类细分，五个整日按 A–E 对位。切换阶段只换题名和结果。按本阶默认重设本组会把本阶这一组的默认比重应用到四阶，恢复项目默认则还原各阶原始比重和两队各半。把一个子项调高时，其他子项按原比例分摊余额。大项为零时保留子项设置，不计入净增。五日、六类伤害、十七个岗位和十七组受控／专项分别覆盖 5、20、34、70 个底层坐标，合计 129 个。伤害六类同时缩放常规、本人追加和对应的八个阶段窗口，避免去掉范围伤害时漏掉地区窗口。受控题含十一类能力、守闸、先攻、两种豁免与两种公务。[任务归组与 Python 复算](weight_items.py)

「仅战斗相关」沿用战斗示例的任务范围，按每组当前权重乘以组内保留比例计算总评份额。保留六类伤害、现场岗位的前十二项、受控题中的前六项和第十二至十五项。每组内部按保留比例归一，大项按最大余数法分摊至整数百分比。按默认值，这三种旧测量来源原有 10、12、8 个百分点，取整后得到 33%、40%、27%；在新界面中全部归入战斗能力，合计 100%。这些是旧按钮内部保留的配比，不是三个新大类的默认权重。若原配比所有战斗项均为零，回到默认的战斗部分。队伍比例与冒险日组内配比保留。「偏重伤害的战斗示例」仍将这三种旧测量来源按 40%、40%、20% 分配，全部计入战斗能力。

定制榜分十二档展示，按筛选后的人数提供整档入口，同一档不拆页。默认分可展开两批分数与同批 P，也可按复核结论筛选。只在默认列展示复核，筛选不改变参照。变更组权重、细分或两队比例时，页面重新比较整段生涯的两种环境，按同一 143 个官方子职的定制分重建同阶 P 及分数段。定制比较取九位小数，EX 另按全体同书子职点估计，详见[动态分界](../docs/work-notes/score-interpretation.md#网页如何匹配定制分数段)。只筛榜单会保留角色原有的书目。关联书目、逐题改权、换怪或禁书的影响仍用下节的数值流程计算。运行 `python -m strength.weight_preview --check` 可校验页面与当前发行逐值一致。单测另以 JavaScript 和 Python 对照默认、单组满权、单队及混合权重下的所有阶段。

## 调整规则或团风

`--scenario` 接受 UTF-8 JSON。程序接口仍保留原有四种测量来源，便于复用已有配置；它们与网页三类表现的对应见[分类定义](reader_dimensions.py)，不能把下面四个键当作四个能力大类。`policy.groups` 的 `days`、`damage`、`field`、`control` 是占全评的绝对份额，默认依次为 0.50、0.10、0.22、0.18。只改一项时，其余保留原值。`policy.terms` 和 `policy.tiers` 可以改具体任务或阶段。两支实测队伍的混合份额须合计为 1。

```json
{"policy":{"groups":{"days":0.55,"damage":0.05}},"resources":[],"scenes":[]}
```

对已经测完且各自独立的整日，可以直接调整其出现频率。下例把 T4 第一天的机会调成其他每一天的两倍，再按该阶段的冒险日总权重折算。

```json
{"scenes":[{"op":"mix","id":"adventure-days","parameters":{"shares":{"T4":[2,1,1,1,1]}}}]}
```

改变同一天内的事件顺序、休息或资源，则提交完整的 `resources` 与 `scenes` 变更。每条资源操作使用精确到出版版次的资源 ID。针对新增选项可提供 `definition`，针对既有选项的房规可提供 `parameters`。一次调用中的变更共同作用于同一份菜单、费用和空间条件。计划给出能直接复用的观察、需要重放的角色和场次，以及新规则是否还缺可执行的判定。

```powershell
py -3.12 -m strength plan --scenario table.json --out affected.json
py -3.12 -m strength apply --scenario table.json --out changed.sqlite3
py -3.12 -m strength rank --scenario table.json --variant changed.sqlite3 --out table-ranks.md
```

## 重加权、重放和全新计算各需要什么

| 变化 | 复用内容 | 实际重算 |
| --- | --- | --- |
| 改队伍比例、关掉一项任务、调整独立冒险日频率 | 已签逐级分项、两队成绩、固定官方参照 | 数值投影、环境选择、同阶排序与 P |
| Ban 资源、房规改变已知机制、改休息或事件顺序 | 合法书架、已有付费卡、未受影响的动作与实测 | 重查直接持有者及潜在替代者，同一资源竞争链合并重放，再重算受影响阶段 |
| 新来源、底盘、机制或尚未测过的场景 | 经核准的既有身份、源程序、兼容分片及冻结参照 | 先解释新机制的合法选项与代价，再补新输入和受影响对照。只有新规则文字时不能自动猜出新效果 |

运行 `python -m strength.source_update 旧资源目录 新资源目录 --out changes.json` 可区分来源指纹、规则、资格、机会和书架变更。加 `--access` 可查两版实际持有者及合法竞争者。必须解释的条目会留在计划中。只有受影响的规则都有可执行说明时才导出场景。仅做最终排序时，Git 中的[分发清单](../data/strength/review-distribution.json)已包括所需分片；重新选择行动需完整本机库或重新生成对应动作。

## 构建与验证

### 从零生成底层模拟

准备 Python 3.12、Node.js、Git 和足够的本地空间。新检出使用项目锁定的六套原书。以下命令只需项目程序、规则、原稿和已提交的建模输入，无须另一台计算机或以前的成绩库。

```sh
git submodule update --init -- 5etools-src 5etools-cn 5etools-homebrew 5etools-unearthed-arcana DND5e_chm DND2014_legacy
python -B -X utf8 -m strength.source_build run ../5r-trial --trial --workers 2
python -B -X utf8 -m strength.source_build verify ../5r-trial --trial
```

样例从空目录生成完整资源目录，再实算 2 级武僧、6 级远程武器专家。省去 `--trial` 前另选工作目录。下面用已从原书生成并经过核验的资源目录规划全部任务，`plan` 不投掷全榜。确认磁盘和时间后，使用相同参数把 `plan` 换成 `run`，运行结束后换成 `verify`。

```sh
python -B -X utf8 -m strength.source_build plan ../5r-full --resources ../5r-trial/resources --workers 4
```

[从零复算记录](../docs/work-notes/source-rebuild/README.md)说明每层输入、实测覆盖和历史记录的边界。新目录产出逐项行动、任务与确认结果，不会覆盖正式发布。只需已有成绩或更换权重的读者不用执行这些大规模任务。

### 重建正式评测和榜单

[完整复现指南](../docs/work-notes/from-observations/README.md)列出每一步的输入、产物和验证范围。初始化上面的规则子模块后，选择以下一种起点即可。第一条会启动全量模拟，第二条需要已经跑完并验收的全量目录，第三条从随 Git 提供的逐级观测开始。

```sh
python -B -X utf8 -m strength.reproduce run ../5r-rebuilt --workers 4 --compare
python -B -X utf8 -m strength.reproduce run ../5r-from-jobs --jobs ../5r-full --resources ../5r-trial/resources --workers 4 --compare
python -B -X utf8 -m strength.reproduce run ../5r-check --checkpoint --compare
```

打开对应工作目录下的 `site/Rankings/README.md` 查看结果。以第三条为例，`python -B -X utf8 -m strength.reproduce verify ../5r-check --compare` 可再次验收。生成和比较分开进行。原检出的正式版和私设目录保持不变。

### 核对已发布的结果

发布前用 `python -m strength.reviews.version_diff HEAD WORKTREE --json tmp/review-diff.json` 做[版本差异审计](reviews/README.md#版本差异审计)，单独检查测量、分数、档位、文字和展示变化。

从干净的 Git 检出核对本轮结果，使用 Python 3.12 和 Node.js。以下三项只需要仓库内的精简数据。依次重建两种公务的独立资格、检查[惧恶之手机动题更正](../docs/work-notes/independent-confirmation.md#惧恶之手的单独勘误)的全部逐级坐标与资格、核对两批冒险日与岗位数据及相邻顺序。

```sh
python -m strength.function.civil_revision --verify-public
python -m strength.function.dread_revision --verify-public
python -m strength.repeatability --check
```

要重新生成正式稿、清单、分榜与调权页，还需取出三套被引用的规则 JSON。以下命令适用于新检出，按仓库记录的提交取原文。CI 的 `ci_sources` 只获取引用验证所需的 Git 树，不能代替这些正文。完整重跑原始模拟另需下述输入。

```sh
git submodule update --init -- 5etools-src 5etools-homebrew 5etools-unearthed-arcana
python -m strength.reviews.refresh
python -m strength.reviews.publication --boards
git diff --exit-code --ignore-submodules=all HEAD --
```

1. [资源域](resources/README.md)可在空目录按原出版规则、准入清单和人工选项约定生成合法人物卡。实际选择与属性、AC、伤害等派生量分别记录。
2. [伤害域](damage/README.md)处理实际人物行动、配置与备选。按身份、书架、等级和六项之一恢复或重新计算，保留本人、队友和部署归因。具名构筑从[原始成长约定](../data/strength/inputs/build-manuscripts/)取材。
3. [功能域](function/README.md)记录同一人物和替补队友对各项任务、场景及跨场资源的实际结果。评定门槛与两种队伍、两套环境的观察一起保留。
4. 在已有领域观测上运行 `python -m strength.compile_vectors --domain-data <领域目录> --out <空目录>`，可以从逐级各题重新编成综合向量，无需读取先前的综合分。加 `--compare-edition <版本>` 会逐格比对已有发布。正式增量发行保留原清单、原数据块和全部未变的路径，仅引入经过复核的替换文件。
5. [成文与验收](reviews/README.md)从同一版的分项、总分和独立设计判断生成正式稿、职业榜和总榜。同一版本内固定官方参照。方案 E 用当前的 143 个官方身份和线性分重标，旧参照只供回读。

完整库的内容寻址清单同时标出每块未压缩内容的 SHA-256。两台计算机可以使用不同压缩率；只要解压内容和逐文件摘要相同，便可使用相同的行动记录。历史过程日志和远程机器配置不是常规调权的输入。跨库版本、缺少联动来源或资源资格不明时，报告未完成的依赖，不补零。
