# 法师入书与通常准备：联合候选首版

v2 保留冻结 v1，窄修信息事件与占用区间、XPHB 已知早期权限，以及特殊单张多法术卷轴的缺口分类；没有新增原生执行或目标效果。

本包用于**生成合法候选并做条件对照**，不把玩家偏好当成能力强弱，不拟合预期排名。基线为 `0539b1681c4078d4252c5339da0f7bb367a1755c`；没有改原人物、共享引擎、DPR、权重或正式成绩。

所有运行结果保持 `execution_bound=false`。通过检查不产生 Actor/IO 许可，不证明实际取得情报、休息、抄录、工具／书本保管或施法完成。已有 `wizard_growth.py` 的真实初始人物分支仍独立；不能把本包的学派额外条目直接塞进它的普通 `6+2` 输入。

## 证据与缺失字段

[`community-evidence.json`](community-evidence.json) 保存 11 条已读资料的链接、日期、用途与缺失项；[`web-excerpts.json`](web-excerpts.json) 只保存少量核对过的短摘录。另有 [`early-access.json`](early-access.json) 的两项官方访问窗口说明。没有复制整页。实际玩家采样期、独立人物分母、各桌允许书目大多未知，保留 `null`；帖子时间、文章更新时间、规则出版时间与访问时间分别记录。

- [2025 年十级法师讨论](https://www.reddit.com/r/onednd/comments/1ijwxnp/what_are_staple_wizard_spells_that_i_should/)提供防护、控制、仪式与队伍缺口的建议，也有 Slow／Hypnotic Pattern、Lightning Bolt／Fireball 的不同意见。原角色含旧书、剑咏与桌规，不照搬为纯 XPHB 样本。
- [2026 年七级工具箱讨论](https://www.reddit.com/r/onednd/comments/1vqzdju/wizards_lvl_7_whats_the_stables_in_your_spelltool/)有成套准备建议，也混有跨等级愿望、专长、物品与抄录。不能将全部回复合并为同一七级书目。“8／4／4／2”只是把新增名额分配给当时最高环的一种路径，新增名额也能选择低环。
- [关于名额取舍的讨论](https://www.reddit.com/r/3d6/comments/1v71gp0/which_spells_to_prepare/)直接呈现分歧：少重复升级同类输出／控制、多拿仪式，与保留多环阶控制的方案并存；队伍是否已有控制者会改变取舍。[一级新手帖](https://www.reddit.com/r/DnD/comments/1qfcyj2/first_time_playing_a_wizard_dnd_2024_any_tips/)也提出准备与仪式分工、主题和提前情报。帖内“每级准备都加 1”及旧 Savant 抄录折扣不进入硬规则。
- [RPGBOT 的 2024 指南](https://rpgbot.net/2024-dnd/classes/wizard/wizard-spells/)强调覆盖不同挑战与书内仪式；本包只借其原则，不从文本抽取中丢失的图标／名称重建评级，也不把指南书目当作每桌授权。
- [D&D Beyond 的编辑推荐](https://www.dndbeyond.com/posts/1969-wizard-201-best-spells-for-wizards)说明入选也可出于乐趣或创意，并非“人人必带”。其中 Find Familiar 的十分钟仪式表述不能替代源规则：本地 XPHB 是原一小时再加十分钟，且仍需消耗 10+ GP 材料。本包没有执行熟悉生物。
- [Spellbook Builder 作者的统计说明](https://www.reddit.com/r/DnD/comments/1sp4cjb/ranking_every_2024_5e_spell_by_popularity/)记录的是添加事件，未跟踪独立人物；Divine Smite 等自动授予也会受界面行为影响。这与项目已读该产品博客属于同一数据流，不是新增独立样本，不能换算成准备率。

因此，本包所有方案的 `weight`、人口携带率与总分都是 `null`。例子之间的交集也不是“100% 必带”。使用者若另做方案混合，只能先明确标成敏感性参数；本包没有缺省等权或独立 Bernoulli 抽样。

## 硬规则范围

[`source-pins.json`](source-pins.json) 固定 `5etools-src` gitlink `59e39dfbedd660ddaa044eed05972fe52c1b1f0c` 下 26 个对象／文档根与 6 个文件指纹。`SourceReader` 只读公开路径，实际按文件和对象 SHA 校验；规则正文仍由原始资料提供，没有另存一套全文。

验证范围为 XPHB Wizard **1–17 级**，不只示例的 1–10 级。它区分：

| 记录 | 本次规则 |
|---|---|
| 普通免费入书 | 起始六道一环；此后每个法师等级两道，按取得当级的法师槽阶核验；可选低环，不能按当前准备总数重建历史 |
| Savant 入书 | 独立学校、等级与事件额度，不能并入／替代普通两道；后续新槽阶的一道可选较低环，可明确放弃可选机会 |
| 普通准备 | 必须来自当前书目，使用当版固定数量表；初始快照只记录一次，之后按升级新增、长休改表或五级后的短休换一道 |
| 额外始终准备 | Abjurer 的 Spell Breaker、Illusionist 的 Phantasmal Creatures 另列来源，不占普通位置，也不追溯退还曾付的入书选择 |
| 书内仪式 | 仅标出书内 Ritual 标签；不是已经施法、免全部材料或免费取得效果 |
| 外部文本与抄录 | 找到／可访问、入书、准备分开；默认新抄录每环两小时／50 GP；卷轴抄录用奥秘 DC10＋环、成败毁卷；他人书的可读性须另声明具体依据 |

所有 UID 统一为源文的 `Name|Source` 后再去重。事件 ID、时间与类级连续核验；失败回滚声明状态。未知金币是 `null`，不是零或无限。完整诊断日志保存原输入、来源与结果；`policy_view()` 只给决策函数本人已收信息、当前书目和已授予来源，不给别人的消息或未获得的未来物品。

`selected_on` 是现实中的规则选择／采样日期，用于书目准入；`at` 是声明世界的相对秒，用于信息先后与抄录／休息耗时。两种日期不互换。收到传闻、实际取得可访问文本、成功抄录分别保存在信息、文本实例和书目来源中，任何一步都不会自动补成下一步。

`now` 仍保持记录顺序，但收到消息本身不是独占工作：一段已声明合格的长休可以包含轻度活动中的短谈话，持续抄录也可以记录无需施作者行动的被动听闻。`occupied` 单独核已记录的专用抄录与休息区间，二者不能重叠或重放；抄录开始时必须已经取得文本且具备相应法师环阶，不能用中途取得或升级倒填开始资格。信息接口不代替主动访谈、侦察或取物的真实动作；完整活动／中断资格仍由明确的上游声明提供。

### 早期权限不是一般发行日，也不是桌面授权

本地 `published=2024-09-17` 是 XPHB 一般发行日，不是所有合法取得路径的最早时刻。[官方 Gen Con 说明](https://www.dndbeyond.com/posts/1778-how-to-get-the-2024-players-handbook-six-weeks)给出首日 2024-08-01 15:00 EDT 开始的实体书销售；门票只是购买机会。另据[官方数字预购说明](https://www.dndbeyond.com/posts/1760-preorder-bonuses-for-the-2024-players-handbook-and)，实际预购数字书并具备相应订阅权限的 Master／Hero 分别可自 9 月 3 日／9 月 10 日提前访问。

早期样本必须在 `policy.early_access.XPHB` 明列已核路线、实际访问日期和证据引用。已取得实体副本、数字书预购与对应订阅分别核，不把参加活动或订阅本身当作取得书。Gen Con 首日还需带 UTC 偏移的真实访问／选择时刻；日内时序未知留 Gap，不默认午夜已取得。其他尚未审读的早期渠道也留 Gap。`allowed_books` 始终另核，提前拿到书不会推翻桌面禁用；日期检查也不认证历史初印与当前勘误正文完全相同。以上都是样本声明验证，不读取真实账户或购买记录。

### Savant 的两个解释

已亲读四个 XPHB Savant 正文及[官方法师介绍](https://www.dndbeyond.com/posts/1753-2024-wizard-vs-2014-wizard-whats-new)。[同版讨论](https://www.dndbeyond.com/forums/dungeons-dragons-discussion/rules-game-mechanics/234437-how-many-spells-from-illusion-savant-at-3rd-level)对三级初获子职与二环槽的顺序有两种主张。所查当前 Sage Advice 与 PHB 勘误未找到消除这一顺序分歧的条目；论坛不是官方裁定。

模型要求显式选择 `initial-two` 或 `initial-two-plus-new-slot`，均另算普通升级的两道。没有将较少者默认成确定 RAW。后一解释的可选额外一道也可明确放弃。初始“不高于二环”的戏法／入书措辞仍留 Gap，不自动产生已知或准备戏法。

## 已保存的联合候选与条件对照

`examples.py` 提供三个十级用途不同的初始构筑候选，每个分别运行两种 Savant 解释。顺序是研究者根据资料编写的**条件参数**，不是测得的人口分布或优化评分。

| 条件方案 | 子职 | 普通已付入书 | Savant 已付 | 书目去重后 | 普通准备 | 独立始终准备 | 书内仪式 |
|---|---|---:|---:|---:|---:|---:|---:|
| 武器队伍的控制与通用 | Diviner | 24 | 5／6 | 29／30 | 15 | 0 | 9 |
| 已有部分控制时补输出 | Evoker | 24 | 5／6 | 29／30 | 15 | 0 | 4 |
| 防护与通用支援 | Abjurer | 24 | 5／6 | 29／30 | 15 | 2 | 7 |

三者不含相同的全部“必带”：例如 Evoker 的初始六道沿 XPHB 推荐，Shield 延至二级；控制方案没有直接取 Fireball。它们是可供搜索的起点，不是职业上限。物种、背景／起源、专长、属性和其他授予未重新抽样，未记录来源也不会补成免费菜单。

`comparisons.py` 保存三类声明对照：

1. **可靠且已收到的低环供应条件。** 在一份明确的候选顺序下，无供应证据可先选 Alarm／Identify；看见可访问文本目录及条款后，可以优先把未来免费名额给 Fly／Hypnotic Pattern。这个偏好来自供应与抄录代价的条件推理，不是所有法师必须遵循的算法。知道有书仍没有入书；声明成功抄录 Alarm 后才可跳过它，原已付名额不退款。
2. **有情报仍未入书。** 得到水下路线的报告，并不会让长休学会 Water Breathing。另加明确的已取得卷轴／抄录结果条件后，示例先支付声明的六小时／150 GP，再经过一小时 Memorize Spell 换入普通准备，总计七小时。这只演示普通准备路线，不是唯一或最快的水下对策：Water Breathing 本身有 Ritual 标签，已实际入书且读书、成分和时间成立时，可另考虑 Ritual Adept（Action 基础时长另加十分钟）。本包只标识这种书内可能性，没有真实抄录、休息、仪式或目标效果回执，也没有自动证明传闻为真。
3. **已有独立来源。** Abjurer 十级已有 Spell Breaker 时，可以显式降低重复入书 Counterspell 的优先级，但这不是资格禁令；此前已经付过的 Dispel Magic 普通入书位置仍留在历史中。没有补一个免费起源／专长，也没有把固定授予挤进普通十五格。

## 验证与运行

```bash
taskset -c 13 env OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 UV_THREADPOOL_SIZE=1 PYTHONDONTWRITEBYTECODE=1 python -m unittest discover -s tests -p 'test_wizard_selection*.py' -v
taskset -c 13 env OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 python -m strength.adventure.wizard_selection.examples --root . --out /tmp/wizard-joint-examples.json
taskset -c 13 env OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 python -m strength.adventure.wizard_selection.comparisons --root . --out /tmp/wizard-conditional-comparisons.json
```

36 项检查保留原 21 项，并加入消息期间的合格休息／抄录、占用区间冲突、不得倒填文本／等级、Master／Hero／Gen Con 明确权限、首日 15:00 EDT 与未知时区、未知权限、桌面书目仍独立，以及特殊单张多法术卷轴 Gap。它们是声明校验，不是冒险成功率或 native 冷源付款测试。

开发候选与确认评测必须分开。当前例子尚未在未参与其开发的确认环境上测试；不能把通过这些边界测试或玩家推荐的频率当成能力成绩。后续可用多种合法候选进行真实策略搜索，再用独立环境确认准备限制的影响。

## 明确未覆盖

十八级以上 Spell Mastery／Signature Spells、其他出版物和多职、未知子职／起源／专长／物种的赠予与替换、戏法完整选择、物件保管、市场、真实状态与效果都未接入。Phantasmal Creatures 的始终准备会记录，但将仅由额外来源视为 Wizard 的非基础法表法术抄入书中，仍需独立门禁；返回 Gap，不称 RAW 禁止。

普通物理短／长休的时间只是本切片下界，完整资格／中断由外部声明提供；其他魔法休息收益留 Gap，不判为非法。外国书一次 Identify 的可读范围／持续仍需明确条件，不能自动生成永久解码权，也不额外强制重复施法。所有无实现／缺资料处保留未知，不填零，不用旧成绩替代。

外部单张卷轴若明确承载多道法术，本版转入特殊来源 Gap，不强行拆成数张物件，也不把通用 XDMG Spell Scroll 的单法术形状宣称为所有模组特例的禁令。


整合复核另区分了时间冲突的类型：同一人的两段专用抄录不能重复占时；抄录与休息能否相容则尚未绑定。长休允许一定轻度活动，抄录条文没有将它一概列为必然中断，故混合区间继续不放行但返回Gap；不把这个实现缺口当作RAW禁止。声明人物ID也须为非空字符串，缺失ID不能与缺失收件人相等而获得消息。
