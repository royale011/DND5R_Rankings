---
name: homebrew-dnd-ranking-review
description: "评审 5R 自制与外部创作者作品，区分玩家选项和私人 NPC、Boss 或实验。处理正式源文、私有归档、横向评分、作者个人意图与修改建议。"
---

# 5R 自制评审

自家创作在 Git 忽略的 `homebrews/` 内独立评审。来源、历史稿、数值分片和正式 Markdown 均留在该私有体系。外部作者投稿榜已退出当前批量。先判断材料用途。明确只供私人 NPC、Boss、设定或实验时，按私人用途核对设计和可执行性。只有明确请求才另加玩家生态评分。普通作者偏好不改变正式评审依据。

<!-- review-core:start -->
## 评审必守约束

这些约束适用于本次任务实际要求的评审维度；只评设计、私人 NPC 或历史对照，仍按各自范围执行。

1. **先读源文，再作判断。** 必须打开当版规则对象和影响结论的继承条文，核对来源、特性等级、动作、资源与恢复。搜索摘要、旧评、模型记忆不能替代正文。缺少专门裁定时，先核通用规则，再查有出处的设计意图，单列仍需项目判断的部分。改用别的手段时，先查检定针对什么，保留仍会触发的后果。每次评审先读[来源与证据](../official-dnd-ranking-review/references/source-evidence.md)；实际触发的机制必须读取[对应专题](../official-dnd-ranking-review/references/rules-interactions.md)，不能把未读的链接当成已经核验。
2. **独立评价当前版本。** 用户预期、旧分、改稿方向、作者经历和社区评价只提供待核问题，不能决定分数。当前任务明确采用的新规则或环境须写清适用范围；个人意图、版本变化与正式文本的判断分开。不按期望的评级分布补高分、压低分或凑缺点，也不因第三方／UA 身份或讨论较少而直接降分。
3. **只计实际可执行的收益。** 区分可取得、已选择、已准备和本次使用；核对动作、附赠动作、反应、专注、目标、射程、共享付款和恢复。互斥打法不能同时兑现，免费收益也须查触发与覆盖。比较双方支付同样环境下的真实成本，分别说明完整人物、底盘和子职增量。踩点与休整期间的支援要分人核对行动、接收和到期时刻。追捕时分别核实接触、控制、扣押、押送和物品交接。已知退路只支持沿路搜索，重新接敌要有现场依据，保留疾走次数、力竭和本轮支出。观察段终点不强制停步，区分贴近、出手和实际脱险。冒险日和场景评测必须按[策略发现与情报流程](../official-dnd-ranking-review/references/adventure-strategies.md)查全候选、实际取得情报、合法换备并连续结算；不得按隐藏题号选对策，也不得把未实现当零分。[分段重复](../official-dnd-ranking-review/references/module-reviews.md#哪些地方可以分段重掷)可以计入正式评分。事前确定节点和次数，开局内按概率与次数逐层加权。两队同一开局只计一对，未抵达者和未决结果都保留。[敌方的决策](../official-dnd-ranking-review/references/module-reviews.md#敌人如何选择行动和目标)要符合自身能力、智力、作战经验和动机，按实际观察调整目标，顾及友军和行动成本。不要让敌人读取隐藏数值、未来结果或评分。官模入选冒险日前，按[选题与评分收敛](../official-dnd-ranking-review/references/module-reviews.md#选择官模章节)复核合理替代路线。保留原作关键条件且能稳定评分的社区或项目方案均可采用。需重写主线或大规模重做遭遇、地图的修法可以放弃。只有试过可行修法仍无法按原作预期稳定评分，且社区讨论也印证同一设计问题，才据此剔除案例。
4. **数值结论必须有数值证据。** 声称伤害、治疗、成功率或资源效率明显超出或低于同阶选项时，给出具名、同等级、同条件的对照及可复核的计算，或引用相符的已经核对的测量。核对骰数、次数、命中／豁免、启动与持续窗口，不以流畅评语代替核算。缺少原文、测量或必要裁定时明确写待核／待测／暂不评级；不得填零、F、编造数值或把旧成绩标为新版。[数值核对与判断边界](../official-dnd-ranking-review/references/review-output.md#数值核对与判断边界)
5. **强度、设计与修改建议分别取证。** 不把强能力自动当成好设计，也不把陌生、复杂或没有惯用限制自动当成坏设计。先按现行文本验证正常继承、真实代价、可执行的越界和同版对照，再建议修改；不得先假定削弱后的版本去评原作。设计分依[五项细则](../official-dnd-ranking-review/references/design-rubric-v2.md)，没有证据不能用建议中的新限制反证原作有错。
6. **只用现行量尺与相符证据。** 正式强度评分前必须读[量尺](../official-dnd-ranking-review/references/ranking-scale.md)及[数值复用与补测](../official-dnd-ranking-review/references/strength-vectors.md)。不得从旧字母反推新分、混用版本／批次／环境、用显示舍入值反查档位或给未出版等级补分。正文变化先查漏和依赖，再重测受影响部分、重新汇总；能证明无变化的实测可以复用。
7. **逐份验证后才报完成。** 每份源文、规则、必要计算、设计理由和产物验证都核准后，才更新该版本的 checklist。榜单和单篇须来自同一已经核对的数据版本，发现不一致追到源头修正；不得只改汇总掩盖矛盾。私有源文、附注、历史稿与成绩留在私有目录，不进入公开榜或校准分布。
<!-- review-core:end -->

## 阅读方式

必须先读[源文与评审用途](references/source-and-intent.md)，按本作适用范围使用共用规范；不得把公开榜单流程套到私人作品。若模型容易漏读引用，使用[自制评审完整展开版](../../../docs/skill-bundles/homebrew-dnd-ranking-review.md)。它自动包含本入口、自制专用规范和共用规范，不包含私人源文，也不替代实际核算。[兼容版的使用与维护](../../../docs/skill-bundles/README.md)

本入口明确引用的共用取证、量尺和校验要求，按相应评审维度执行。另加官方口径的比较须有用户明确要求。私有归档和发布边界仍然有效。

## 评审流程

读者文案使用共用的[三类表现与写作规范](../official-dnd-ranking-review/references/reader-language.md)。只整理获准修改的评测正文，原稿、原文、私人附注和归档保持原样；分类变化不改各子项占总分的权重。

发现遗漏或数据矛盾时，按[发现问题后的核验与修正](../official-dnd-ranking-review/references/strength-vectors.md#发现问题后的核验与修正)主动查证、修正并复验。即使未改变总分，也要校正私有明细与评语中的错误。

- **用途**　正常玩家选项以现行正式规则及公开主题为依据。附注、盲评、作者经历与旧稿另论。明确仅供私人 NPC、Boss、设定或实验时做私人设计与可执行性评审，只有明确请求时才加玩家生态评分。有实际采用的房规或扩展时，让所有有资格的对照者支付相同环境下的取得成本。详见[源文与评审用途](references/source-and-intent.md)。
- **原文与归档**　打开当前自制全文和涉及的当版规则，中文原文优先。核对原评审的 `原文`，源文变化先按时间归档旧评，纯校准更新原件。改编核原作，附注保留在原文，明确要求私密排除的细节不抄录。[目录、原文与归档](references/archive-and-paths.md)
- **重评**　私设正文一有更新，重评前必须触发[增量复算](../official-dnd-ranking-review/references/strength-vectors.md#正文更新与重评)。完整检索、查漏并安排计算，按依赖复用无变化的实测，重算受影响向量后重新汇总各项和最终分。使用私有校准、原文与评语，现稿和历史稿分开呈现。
- **资格与分档**　私有正式评测采用方案 E，资格独立于总分，按本稿两队逐日交付列不可替代性证据、微调范围和关键日。逐阶保留综合档位、综合分和官方同阶 P。分档沿用公开冻结线，私设不参与校准，同批复核只读该私有发行的配对观测，参照绑定其签收的公开版。私有作品不加入两批官方名单。
- **共用量尺**　正常强度／功能评审直接使用共用的[完整量尺与双环境](../official-dnd-ranking-review/references/ranking-scale.md)、[顺序与版本](../official-dnd-ranking-review/references/ranking-scale.json)、[六项 DPR](../official-dnd-ranking-review/references/dpr-scale.md)和[五项设计细则](../official-dnd-ranking-review/references/design-rubric-v2.md)。核实特性、动作和恢复，在同阶段比较完整人物、底盘和自制的净增。照实计入已核实的越界能力，破界风险另记。社区意见只用源文核对过的同版材料。
- **判例**　出现特定机制查[共用判例索引](../official-dnd-ranking-review/references/rules-interactions.md)。查[来源与版本](../official-dnd-ranking-review/references/sources-and-versions.md)、[设计校准](../official-dnd-ranking-review/references/design-calibration.md)和[自制横向对照](references/homebrew-calibration.md)处理译名、继承歧义、越界、专属资源或圣武士誓言等问题。
- **交付**　玩家选项按[评审、表格与建议](references/review-and-advice.md)交付原文、逐特性评价、分项、带版本的综合表、五项设计和修改建议。区分公开发布与个人期望，上游规则修复放独立小节。量尺验证通过才关闭该版本的清单项。私人 NPC、Boss 或实验按上文用途交付原文、设计与桌面可执行性，保留相应归档。私有工作记录依[记录规范](../official-dnd-ranking-review/references/review-records.md)。自制牧师领域仅在明确请求时做神圣奇术映射。
