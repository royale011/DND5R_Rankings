# 怎样核对冒险日的任务和分工

1E 的新目标和行动重放见[守备区入场](mountain_entry.md)。本页保留当时的西厅集合点作为历史对照。

[读本轮结果](../../docs/work-notes/2026-12-13-mission-checks.md) · [查同级候选](../../docs/work-notes/adventure-policy-evidence/missions-20261213/chapters.csv) · [原有冒险日题卡](../../docs/work-notes/tier-adventure-days/cards.md)

从两类问题入手。第一类是这支队伍做成了什么。用现场执行记录，沿途保留同一组人物、体力、法术位、物品和时钟。第二类是换一名队员会有什么不同。只有同等级、同一题、相同初始条件下的角色队和替补队都跑过，才谈得上差值。本轮五道日程只做第一类检查。7、8 级另有可以逐名比较的局部检定。

## 五张题卡

在项目根目录使用已固定版本的公开子模块，按本机可用物理核数设置并发。输出目录要在仓库外且尚未建立。复核一题可以单独执行对应的命令。

```bash
run=$(mktemp -d)
for day in 1E 3A 3D 4B
do
  python -B -m strength.adventure.mission_replay --day "$day" --work "$run/$day" --workers 4
done
python -B -m strength.adventure.cove_trials --work "$run/2D" --workers 4
```

[输入和条件](mission_plan.py)列出四题的人物版本、对照和种子。每种条件各跑两批，1E 每批 64 场，3A 每批 4 场，3D、4B 各 32 场。2D 使用[另一份日程](cove_trials.py)，每种条件各两批，每批 32 场。不同条件共用种子，分路后使用的骰数可能不同。重复运行同一条件同一种子，只算复核。

- 每题的 `plan.json` 记录执行版本。`verdicts.jsonl` 保存逐场结论。`report.json` 的 `observations` 是将这些结论按原顺序组成数组后，用 [validation.digest](validation.py) 计算的摘要。公开目录把后两份改用题号命名。
- 1E、3A、3D、4B 的原始记录保存在批号对应的 `.jsonl.gz`。用 [mission_replay.batch](mission_replay.py) 从题号和批号查条件及种子。3A 另留逐事件摘要。2D 的 `observations.jsonl` 包含个人换备、付款、行程、两枚宝石和截止中断。事件号只在同一场内有效。
- `yes`、`no`、`unknown` 分别表示证实达成、证实未达成和暂时无法判断。保留原分母。`lower` 是已经挣到的份额，`upper` 再加待定部分可能挣到的份额。两者的差距表示还没判定的范围。不要把它当成抽样误差，也不要用中点代替实测。2D 的 `vane` 在逐场文件里用布尔值或 `null`，分组表的 `None` 指待定。
- 时间、人员或状态出现矛盾时停止复算并查原始记录。若新的实现改变了内容地址，先核新旧文件的差异，再决定哪些对照要重跑。旧日程的题号优先列表和粗略交付字段不进入这里。

| 题号 | 怎样核对 | 有哪些限制 |
| --- | --- | --- |
| [1E](mission_mountain.mjs) | 按同一场的事件顺序核对过门、西厅、折返、搬运和最终生命状态。两次读数之间继续推进同一个时钟 | 第 110 秒是早期观察点。程序上限为 80 轮。撤离后仍留在外侧，且活着并有生命值或已经稳定，才确认安全 |
| [3A](steading_reassessment.py) | 每支出征队单独查成员、通过末截点与截停记录。接应者须在同一事件读到同一份可信定位线索 | 本地只有一张获准定位的原图。接应者看到并读懂图就已取得定位信息，不额外要求接收物品所有权 |
| [3D](day_evidence.py) | 核对吊床交接、窗口内开门、每人出入和后续轮折布，另列护持、伤害、中断和开门耗时。失去意识造成的掉落要追到伤害来源 | 按主目标关闭通路。归还沉睡之石是另一项任务 |
| [4B](parley.mjs) | 授权、命令、两道关卡、两名人质分别抵达、停战令、两处巡查各留记录。受命的看守完成其他差事后，按当时的位置和人员继续护送 | 同意和执行可以分离。有人抢先救走一名人质时，不再给同一个人安排第二次护送 |
| [2D](cove_scout.mjs) | 先救人和处理余火。长休结束时只按出发配置选法术，之后用实际到手的情报、随身法术书和短休机会决定是否换一道。两把锁、两个取物地点、两次传送、返程和两次安装分别检查 | [海湾模型](storm_cove.md)的地形与安全坐标都要明示。施法声响不能直接当作战斗失败。守卫发现人物后，尚未接入的交锋留待判定 |

## 7、8 级的条件检定

按[队友复算说明](companion_roles.md#运行)生成同一版 `$run/sectors/native`。需要其中的 `7.jsonl` 和 `8.jsonl`。两个文件分别与已提交的 [proof.json](../../docs/work-notes/adventure-policy-evidence/teams-20261213/proof.json) 核对。使用生成的角色记录，无需回读旧分数。

```bash
python -B -m strength.adventure.chain_checks --native "$run/sectors/native" --out "$run/chains"
python -B -m strength.adventure.mission_reader --tables "$run/chains" --out "$run/chains/people.csv"
python -B -m strength.adventure.mission_reader --tables docs/work-notes/adventure-policy-evidence/missions-20261213
```

[章节登记](chain_candidates.json)逐项保留等级出处、候选目标和限制。[来源检查](chain_catalog.py)检查出版方、章节、等级原文、情节位置与哈希。[检定依据](chain_sources.json)另列行动、地形、怪物继承关系和关键段落。候选、优先、待定、反例都没有分配权重。同一本书可以提供不同任务，仍需查清它们的资源与后果是否相连。

表中 `key` 是角色，`variant` 是成长路线，`team` 的 `mixed` 和 `bard` 分别是混合队和固定诗人队。每种队伍都按同一规则选择经手人和有相应熟练的协助者。能协助时假定双方相邻且各自能花相应的行动，另列无人协助的对照。每次使用原角色表上的加值、优势与保底。不额外发动法术、临时加骰、重掷或其他消耗能力。失明等情况只在明确能自行尝试的检定中处理。

- `actual` 和 `reference` 分别列角色队和替补队。`primary` 在团队任务里是前者减后者，在个人任务里是本人结果。`alone` 单列本人独立尝试。各列用精确分数。看警报、未脱困等损失时，负差表示损失减少。
- 主做法选预期检定总值最高的人，同分时尽量少花协助动作。另一种先看固定加值，再看预期总值，结果列在 `byModifier` 等列。两种分工在决定谁动手时都看不到隐藏难度。禁用协助的对照列在 `withoutHelp` 等列。
- 同一成长路线内沿用原有配置比重。具名构筑的不同路线各自保留，两种队伍各自列出。没有将四种警报结果、不同场合的检定或两套分工加在一起。

| 表中名称 | 在指定条件下量的是什么 |
| --- | --- |
| `guardLayout`、`guardExtra` | 7 级说服一名前守卫。同一次检定达到 12 得基本布局，达到 17 另有一条消息。对方离开就结束本次交谈 |
| `paidLayout`、`paidExtra` | 另给一份可支配的 10 金币预算，全部用于这次交涉。门槛变为 7 和 12。没有把额外消息当作所有线索 |
| `outerSeen`、`bothSeen` | 已经进入内库，用一次察觉检定看出展柜上的符文，或连物品上的第二道也看出来。分别需要 15 和 20 |
| `bothDisabled`、`outerAlarm`、`innerAlarm`、`stopped` | 计划取出王冠。对发现的符文各尝试一次奥秘检定。先解除外层才能降低后续难度。四种互斥结果是两道都解除、触发外层警报、触发内层警报、未触发警报就停手。未察觉的符文在开启或带出时触发。没有模拟巧手绕过和解除魔法 |
| `watchers`、`carving` | 8 级与灰烬守望者交涉取得回应，或花至少五分钟检查雕刻。两条消息不同，不把其中任何一条当作唯一的指路办法 |
| `selfEscape`、`first`、`second`、`third`、`stillBuried` | 只看已经被埋且能够自行行动的人。后四项按首次脱困发生在第几次尝试或三次都没成功划分。总脱困率等于前三项之和，不能重复计分 |

这些表不代表整本冒险的成功率。尤其不能从发现符文推出已带走王冠，或从自主脱困推出已救出屋顶的人。
