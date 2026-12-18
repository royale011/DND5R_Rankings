# 公开冒险日名册对账（不重评）

`roster_review.py` 读取 `source_census` 原计划或结果，输出源码树外的新 JSON，不改原运行包、正式分数、权重、岗位或场景条件。`test_adventure_roster_review.py` 独立重新生成公开收录表验证集合，并用原投影入口及真实原生队伍验证证据边界。

```sh
# 只核计划；不会读取同目录中的回执。
python -B -m strength.adventure.roster_review --census /tmp/census/plan.json --out /tmp/roster-plan.json
# 核结果、并查实际固定资源索引；输入目录不得被覆写。
python -B -m strength.adventure.roster_review --census /tmp/census --index /path/to/fixed-index --out /tmp/roster.json
# 可选：另执行一个项目自设的联合路线对照，不给分。
python -B -m strength.adventure.roster_review --census /tmp/census --native-probe --out /tmp/roster-probe.json
python -B -m unittest discover -s tests -p test_adventure_roster_review.py -v
```

## 怎样读结果

索引可以是从规则直接生成的版本。若它另外叠加了生涯表，核对器只接受当前正式发行对应的 `strength.resources.cold_cards` 版本，同时核对发行指针、清单以及三份索引文件的指纹。任何一项不符都会停止。

1. **发布、来源、书架。** `formal-publication.json:verified_files` 是正式身份表。用当版收录表及发行包具名构筑见证独立核对身份、文件与类型；不是拿总数相减。调整前的完整实验保留 15 篇原稿对应的记录。按[现行参评范围](portfolios.md)核查，实际重合 **559**，正式表独有 **9** 条 `build:`（具名构筑的分支不多算身份），冷准入表独有 **0**。冷表另有 **33** 历史、**3** 未证实的明确排除，并非缺失成绩。`--index` 核验计划的索引指纹（如有）、当前 DB 生涯及书架行，并单列索引与发布范围差集；不传索引时 `published-scope-only` 仅指发行公开收录表，不宣称已读取 DB。引用、衍生对象、准用书目、历史行和内部对照生涯都不自动取得准入。保留 `base:`、同名不同版、UA、合作方、出版封顶、映射及实际分支；例如 `Wizard/Theurgy/Life Domain/XPHB` 保留 UA 来源及独立映射到的 `Cleric/Life Domain/XPHB`，两者不归并。
2. **入口明确登记。** `party_edition` 默认登记并核到原始印本的有 **13** 本职（12 XPHB、1 EFA）和 **4** 个精确 XPHB 子职；`--subclass-registry` 另登记 **12** 个精确 XPHB 子职。`registered-print-checked` 不是任意等级、构筑、书架都可跑；还要通过原选择、继承、职业特性和场景条件各自的核验。例如 `Cleric/Light Domain/XPHB` 是可选登记，特性到 3 级才开启；`Cleric/Nature Domain/PHB` 不是同一印本。`Artificer/Maverick/ExploringEberron24` 不在此通用队伍准入，另有 `maverick_rest` 的专项换备入口；本审计没有把该入口当成通用组队或战斗权限，也不以此表否定其他专项实现。
3. **实际执行。** 默认不观察执行。`--native-probe` 构建并冻结现成 `combined_edition` 的三层父子运行包、以有限 Node 池执行固定配对，复核真实收件和支付后的材料失败，而非只比较名字、种子或哈希。四个 13 级基础身份共同经历的是项目自设的调包／交付路线，不是书中情节、不是通用完整冒险日，也不是子职实测。相同初始种子下，普通条件收件；收件人缺席时仍送达地点但未收件；铁材质条件实际付费后穿墙失败。归因只及当前路线及既定控制器，不是假定收益、额外奖励或正式完成。`observed_full_run: not-assessed` 不意味着实测失败或执行覆盖为零。

目录模式逐个核对计划键、职业封顶、真实文件哈希和原始 JSON 指针，校验已有报告与回执的工作单和汇总。计划可不执行；报告缺失、未产出回执、投影错误、主动范围排除分别呈现。仅有计划时不凭空补默认人物、能力或成绩。重复身份／等级、错误印本、错配指纹或不一致回执拒绝出具报告。非 JSON 正文／生成器位置只作带文件指纹的引用，不因此推断全部语义。审计不从简化投影摘要重建原始构筑或重放每个投影；全索引时使用与普查同一固定版。可用 `census_report --independent` 做另起进程的逐例重放查验。

**暂不能用于计分：** 具名构筑不能套同名底盘；未接入的 UA／合作方／旧版／映射等需先核当版及继承并接入事务；已准入的部分仍缺真实习得、换备、使用史、付款与效果证据。需另用原题的队伍、期限、共享资源、岗位、阶段及对照条件验证完整连续运行与目标交付，不能用源码投影、入选或专项夹具替代。缺口不是 RAW 禁止，更不是零分。
