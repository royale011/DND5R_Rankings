# 从官模的检定追到队伍的处境

[读结果](../../docs/work-notes/2026-12-12-field-roles.md) · [按角色查阅](../../docs/work-notes/adventure-policy-evidence/roles-20261212/roles.csv) · [现场规则定位](field_sources.json)

## 场景怎样选

这批题用于检验分工和失败的影响。先读过场景，再选出机制不同的片段。没有用它们估计团桌频率，也没有把它们当成盲测题。程序允许将同一问题放到更多等级作压力测试，报告只列下表等级。不同题之间没有默认的时间先后和权重。

| 等级 | 原作和目标 | 此处保留的条件 |
| --- | --- | --- |
| 3–5 | Red Wizards’ Gambit，Stolen Spirits | 追踪、向精魂讲述自己的经历、越过裂谷。队伍始终继续前进的原剧情，与队伍承伤分开记录 |
| 3–5 | Shadows of Sithicus，Grave Awakenings | 搜索两次成功前的失败数改变下一阶段轮数。继而计算在限定条件下能救回的人和下一场多出的敌群 |
| 7 | The Dragon of Najkir | 船没有沉，船长仍持有钱箱。另查小瓶和鸟的遗骸。只测一条已声明的方法，玻璃匠工具等另解没有被排除 |
| 9 | The Forbidden Vale | 看得清西墙时按被动察觉 15 发现密门，另测亲自搜索一次。没有再次协助自己或反复搜索 |
| 10 | Before the Storm | 尝试移开房梁，一次失败不直接判居民死亡 |
| 11 | Shivering Death | 尝试攀上三脚架。失败会坠落 20 尺，表中只列爬上去的概率 |
| 12 | A Copper for a Song、Dragons of the Sandstone City | 假定已交出合格的第一份礼物，设法安抚一名巨人。另一题用威吓喝止窃贼。两者都从敌意开始 |
| 17 | Arcana Unleashed: Deadfall，第 6 章 | 协助者已死，按笔记完成传送。每人分别作 DC 20 奥秘检定，按 5d8 与 10d8 的掷骰均值计算原始力场伤害 |

[来源清单](field_sources.json)给出英文数据文件、位置及 SHA-256。对影响动作还要回查场景前文。船长友善，影响她有优势。安抚巨人、喝止窃贼时有劣势。再获得优势时按相抵或不叠加处理。程序另保留态度中立的条件对照。原书没有允许无代价轮流游说，“各试一次”只作敏感性测试，不计为原作结果。

## 人物与对照

[输入](field_profiles.py)使用原发行的公开人物清单和发布证据。每个有出版资格的等级都从原生成器生成到场前的选项，采用同书、临场、无相关配发的开场。重新开放特技（Acrobatics）后核对每个原选项的地址、权重和剔除新增字段后的指纹。具名构筑按原稿逐级恢复，用同一个已选的熟练、专精和属性推导特技。没有反推其他版本、额外购买或重新优化升级选择。

[队伍](field_party.mjs)从经过校验的执行包读取角色的技能、保底、优势、生命和速度。仅运行上述检定时，不授权通用施法、自动回充、专用免检、抗性或其他战斗效果。同一份人物卡上的能力要单独查来源和付款。这里比较投入前的处境，不能把缺实现解释成职业没有这项能力。

每次保留护卫和向导。第四席分别为普通替补和吟游诗人。以同一第四席下第一席也是普通替补的结果作对照。按原生成器给定的权重合成同一身份内部的选项，不跨环境合并。等价诗人卡仅共用检定结果，保留全部权重。遇到同一份权重下有多个尚未决定的行动分支，汇总会停止。具名角色有两条路线时始终分列。

- `person` 指定本人，`best` 允许选一名能做的人。两者都只给一次机会。
- `help` 允许另一个有对应熟练、能在近旁实际协助的角色花动作帮忙。紧接着完成检定。没有因拥有魔宠默认取得优势。需单人通过的目标仍由本人掷骰。
- `any` 固定四人各试一次，假设任何一人成功就够，四次尝试互相独立。它忽略失败引发的中断，不能直接计入有反击、交涉冷却或限时的原场景。
- `altHelp`、`altTeamRaw` 单列另一种固定队友设定。护卫和向导沿用原有特长数值，按自己的属性重建未受训的普通技能，并给已明示的特长登记熟练。它与照旧使用模板的结果不混合。

## 条件如何延续

[森林](field_challenges.py)让四人从六个指定检定中选四个，必须覆盖自然、生存。逐一算完 144 套合法安排，按常规 DC 12、预计全队承伤、受伤概率和稳定的技能名顺序选择。既不预看骰面，也不因隐藏的厄运改选。厄运组沿用同一安排，以 DC 14 结算。固定对照把调查、运动、生存和自然依次交给四人。固定分工是这里设置的对照，不能当作原榜的实际打法。

原文描述了失败造成全队伤害，又按失败数列出一张伤害表。此处按总失败数查一档，整队共用一次掷骰。若每次失败都结算一笔，则需另测。每人如实讲述经历，用游说检定，不预设所有人说谎。最后按各自较好的运动或特技通过倒木。失败也能过，但要承受钝击伤害。没有给队伍自动消耗有限资源。这里测的是队伍保留资源时的表现，不能推断使用法术、飞行、瞬移或豁免费用后的最优路线。

以满血开场，按轮次保留已受的原始伤害。有人倒下即停止后续估算，`forestStop` 表示第三段前发生这种情形的概率。最后一段分别掷伤害，`forestDown` 包含最后倒下的情况。`forestRaw` 是观察到中断或结束时为止的原始伤害，不能把中断后的未知伤害当作节省，也没有扣除治疗。分配检定和查表用精确分数。另用[独立掷骰](field_replay.py)复核，批次起始数为 24787 和 41113，每个不同输入组合各 128 次，每次预分配检定骰和伤害骰。只验证这一段流程。

[墓地](field_followup.py)先按第一席、护卫、向导、第四席循环，每人按自己的最佳已列技能寻找墓穴。前两次成功之前每次失败各扣一轮，最多扣四轮。到达限制后仍会继续寻找。首轮剩余时间会影响后续救援。为单独考察能否赶到，另设两处各有一名受害者，分别由第一席和向导在独立区域搜救。每轮搜索一次，找到后当回合仍能移动，后续可疾走，抵达即可救出。其余两人另有工作。没有模拟敌人妨碍、场地障碍、几个区域间的搜索交叉或恢复照明的过程。明亮对照假定已恢复全部照明。只在其他桌没有死亡的条件下，按本桌死亡数记录下一场增加的敌群，不再给伤害或分数。

[资源对照](field_costs.py)另列回气、诗人激励、专精及 Fey Pact 的重掷。战术思维在原检定失败后才掷 d10，扳回成功才扣回气。诗人给出激励时用一次附赠动作、扣一次资源，目标可以在一小时内失败时用掉骰子。`consumed` 是受领者在该题掷出激励骰的概率。Fey Pact 的 Honeyed Words 在重掷改变结果后才锁定，`rerolled` 与 `spent` 分列。友善交涉下按重掷一枚 d20，另给出把整个有优势的检定重掷的对照。每组只改指定的一件事。

[祈唤历史](field_pacts.py)是三份新的开场计划，按 XPHB 的祈唤、戏法名额和先决条件核对。允许在升级时先换至多一项，再按声明顺序取得新项。当前支持指定的戏法和祈唤组合。书契的[实际运行](field_magic.py)用四人原生队伍，绑定本职魔契师、版本、所选戏法及祈唤。完成短休后创书，自己持书，空手能施法，预先选技能并用动作对自己施展神导术。下一回合完成一次检定，核对专注、持续时间、骰面与总值，然后把书交给队友并验证原路径失效。无干扰、没有竞争专注。主动搜索和巨人交涉另假定需要检定、允许事先施法。单次回放记录不能代替精确概率。旧名册没有声明的祈唤、替换和持有史继续留空，不能把本职的试验当成 37 个身份的既定构筑。

## 复跑

先按[上一轮重放说明](coverage.md)生成完整公开索引、`sources`、`known`、`feat` 和 `pact`。下面的 `work`、`index` 沿用该说明的路径。公开源码树之外使用新目录。选择本机可用的物理核心，下面以八个不同物理核心为例。输入和结果清单保留完整指纹，表中分数是未舍入概率或期望值。

```bash
root=$(mktemp -d)
export PYTHONHASHSEED=1 PYTHONDONTWRITEBYTECODE=1 DND5R_SOURCE_ONLY_ROSTER=1
export UV_THREADPOOL_SIZE=1 NODE_OPTIONS=--v8-pool-size=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B -m strength.adventure.field_profiles --index "$index" --census "$work/sources" --out "$root/bound" --workers 8
python -B -m strength.adventure.field_origins --cards "$root/bound" --work "$root/purchases" --workers 8
python -B -m strength.adventure.field_receipts --course "$work" --additions "$root/purchases" --census "$work/sources" --out "$root/audit.json"
python -B -m strength.adventure.field_experiments --cards "$root/bound" --out "$root/paired" --workers 8
python -B -m strength.adventure.field_replay --tests "$root/paired" --work "$root/rolls" --workers 6
python -B -m strength.adventure.field_magic --work "$root/books"
python -B -m strength.adventure.field_report --path "$root/paired" --proofs "$root/purchases" --rolls "$root/rolls" --book "$root/books/book.json" --out "$root/report"
python -B -m strength.adventure.field_reader --source "$root/report" --out "$root/report/roles.csv"
python -B -m unittest discover -s tests -p 'test_adventure_field*.py'
```

[取得记录](field_origins.py)逐一重建出版构筑选项。合并后保留每条来源证明，所有历史都满足才承认。按当版正文复核专长取得等级、真实选择、施法资格和每个法术的首次开放等级。契约位的尾端缺零列只在与当版进度完全对应时补齐比较。[去重汇总](field_receipts.py)核对原始记录、每次投入、施法进度与实际旧缺口。法术同名不重复计数，不能凭同名取得额外免费次数。
