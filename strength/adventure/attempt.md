# 一次尝试怎样结算

[读结果](../../docs/work-notes/2026-12-15-attempt.md) · [逐场数据](../../docs/work-notes/adventure-policy-evidence/attempt-20261215/) · [冰冠的新增开场](../../docs/work-notes/adventure-policy-evidence/attempt-panels-20261215/) · [上一轮的两种口径](joined.md)

## 先判断还有谁能把事情办完

角色只根据当时能知道的事选行动。任务裁判在行动结束后使用[分项结算](attempt_score.py)。沿用[现有分值](passage_targets.json)，不改变职业权重。两队从同一开场各自行动。以下四个问题按原任务逐项核对。

1. **什么已经做成了？** 确认任务时限、物品、收件人和队员的实际位置。救出三名村民后，即使队伍在别处倒下，海湾的 65 分仍然保留。
2. **谁还在行动？** 对照原队名册。全员失能前交出的物品、出去接应的队员、救出来的盟友、先前施法带来的效果和原文里的后续事件都要继续查。有人只剩 1 HP 仍可能交付。队伍全部死亡后，正在撤离的居民也可能抵达。
3. **为什么停下？** 未决的死亡豁免、继续结算的窒息、已确认的安全等候、仍有人能介入和程序停表，都不能据此取消后续可能。敌人仍控制目标，原队已无人能继续行动，既有接应和后续作用也已查清，才按失去控制结束。某个房间有守军，不能推出另一个房间的伤员也被俘。
4. **余下的分要靠谁？** 只有还需原队再出手的部分才会在这次尝试结束时失去上限。若已经执行的行动结果不明，继续留空。原队全部死亡也要先排查已启动的后续。未得证实的俘虏待遇、救援、长休和日后重试不进这次尝试。生还另报。

逐场表的 `main` 只在本次结果唯一时有值。`low` 和 `high` 保留全部未决范围。`longHigh` 放回因敌方控制而收起的可能上限。两列都不承诺额外的安全时间。分组表 `groups` 记总数和分值总和。净增表 `net` 从同一开场、同一约定的两队各自结果出发，用本队下界减替补上界、本队上界减替补下界，再除以包括未决在内的全部配对数。分数用分数形式精确存储。交付、生还、平息海盗威胁分别报告。

## 冰冠

[连过两室](attempt_hall.py)复用已有行动记录。证实获救的绿龙能继续行动时，继续走原先攻。清场后仍得有人收下四枚晶体。另见[有条件的延后交付](joined_tail_report.py)。`4A-cases.csv` 的 `quiet` 是额外假定两室安全等候的结果。`splitStable` 是守敌尚在时，活着但在其他房间的人数，不能据此确认能安全等到苏醒。

[新开场](attempt_blocks.py)只取 `plain` 和 `swift`。双方都有 18 秒出发窗口。前者沿用正常紧追，空出的时间不再拿来施法。原批次核对过它去掉这 18 秒后与 `follow` 的行动一致。后者允许提前防护和迷踪步赶路。普通替补队的法师也会准备防护，队伍中没有牧师就没有牧师的施法。每组分别重验原始行动和资源。`blocks.csv` 只汇总新增开场，不掺入此前用于商定规则的记录。

## 海湾

[路线选择](attempt_trials.py)沿用[两队的进入条件](contest.md)和[会合约定](split.md)。向导开场经过筛选，原组 128 个，复核组 64 个。各跑两队和两套量距。所有路线使用修正过的[同一动作掷骰记录](draw_strike.mjs)。同一开场的多种做法不重复计作多个独立样本。

- [继续观察](attempt_follow.py)只要一边或一种量距需要，就把同一开场和策略的四次运行一起重放。旧观察到第十二轮，复核延至第三十轮。逐项核对此前的先攻、原始骰点、行动、费用和在途记录。原条件仍然是巢内无人站立后，守卫不再主动追击昏迷者。已附着遮蔽的暗幕魔兽继续作用，按伤员自己回合结束时的[窒息](https://www.dndbeyond.com/sources/dnd/br-2024/rules-glossary#SuffocationHazard)处理。恢复呼吸后清除这部分力竭。死亡后不保留稳定标记。证据见[规则指纹](attempt_rules.json)。
- [战后救援](attempt_coast.py)复核急救时患者仍活着、尚未稳定，施救者有行动能力、距离足够、检定有效。先失败后死亡不能倒推为对遗体急救。送件人在途的两小时继续计时。确认两枚原物都在入夜前离开海湾并实际装回，才给 35 分。
- [幸存者返程](attempt_delivery.py)仍由带着第一枚宝石的向导取物。原来的诗人死亡时，活着的向导花六秒与法师重新约定同行。护卫死亡时，法师可以单独传送。重新检查[实际付款与保管](attempt_receipts.py)，保留留在龙巢的队员。生还下界只计在海湾入口或已经返回村里的原队员。没有给尸体分配乘客位置。
- [多留一个动作](attempt_choice.py)仅在已经可以付费撤离、同时也能操控法师之手时改变行动。队员当时不知道下次先攻位置前会发生什么。复核两条路线从同一行动前状态分开，控制手的那个主动作不能再用来施放任意门。[选择对照](attempt_compare.py)同时记录有没有人接手、带齐离湾、安装、额外死亡和实际法术位支出。
- `2D-cases.csv` 中 `crew` 按原席位保留地点与生命。队员依次为法师或普通替补、护卫、诗人、向导。`wizard` 等键是席位名。`enRoute` 是停战时已出发但未到村的行程数。`coveGems` 只认此时在入口而且能行动的人手里的宝石。`coveDoors` 查入口处实际施放过任意门的人中，单人剩余最多的四环及以上法术位数。−1 表示没有找到这样的人。它只回答能否支付，不保证落点、回程或安全短休。
- `decisions.csv` 中 `decisions` 是真正出现二选一的开场数。`directAtDecision` 与 `handedIn` 分别记录这些开场中按旧决策与先拉回宝石时确认交付的次数。`earlierDelivery` 与 `laterDelivery` 则保留全组，包含未触发选择的开场。`payment` 和 `Costs` 数的是实际消耗法术位的次数，不按环阶估价。

[旧记录筛查](attempt_coverage.py)覆盖 20 日、23 个等级条件，另查 1E、2A、4D。只用来定位需重放的情形。不能从旧记录的生命统计反推谁控制任务地点。固定 5 尺为主，另跑斜步 5、10 尺交替。发生空间冲突时按[全批处理](grid.md)，不能按得分逐场挑选量法。

## 复算

在有项目规则数据的仓库根目录可直接重建并逐字节核对公开表。

```bash
python -B -m strength.adventure.attempt_report
python -B -m strength.adventure.attempt_stability
python -B -m unittest discover -s tests -p 'test_adventure_attempt*.py'
```

从源头重跑海湾，先按[分队说明](split.md#如何复算)生成含 `release`、`extra`、`reference` 的父目录，将其路径赋给 `base`。以下工作目录留在同步目录外。并行数不得超过本机可用物理核心数。

```bash
lab=$(mktemp -d)
day() { module=$1; shift; python -B -m "strength.adventure.$module" "$@"; }
day attempt_trials "$base" "$lab/coast" --workers 8
day attempt_follow "$lab/coast" "$lab/extend" --workers 8
day attempt_delivery "$lab/coast" "$lab/village" --workers 8
day attempt_choice "$lab/coast" "$lab/choice" --workers 8
day attempt_report --generate "$lab/coast" "$lab/extend" "$lab/village" "$lab/choice" "$lab/report"
day attempt_blocks "$lab/blocks" --workers 8
day attempt_stability --generate "$lab/blocks" "$lab/panels"
diff -qr "$lab/report" docs/work-notes/adventure-policy-evidence/attempt-20261215
diff -qr "$lab/panels" docs/work-notes/adventure-policy-evidence/attempt-panels-20261215
```

## 镇长额外提供落点的对照

[复核脚本](attempt_briefing.py)从同一批只送件的开场生成两组新请求。`same` 只改 `survey`，两边的镇长都在受助后提供已测量的落点。`pair` 还将进巢人选固定为诗人和向导，不给护卫变形，不派第二对。都使用原来的物品、守敌、三十轮观察窗口与真实施法授权。两组分别查每个参与者、实际支付、返程同意、落点、战斗记录与安装。人数不同时，不能把巢内人员的状态扩写成全队的状态。因此这里只列实际交付与未决边界。队员当时没有使用的手段仍可另行检查。

[队伍检查](attempt_reserve.py)另从没有镇长坐标的原组读取替补队已准备的法术、法术位与实际行动。对约定三轮后折返取物、未确认交付且入口仍有施法者的开场，在副本中复核完整短休能恢复多少。中断时不恢复。没有从副本拿走资源或把下一轮的敌我位置送给队伍。

以下命令接续上面的 `lab` 目录。`bounds.csv` 的上下界保留双方未知的部分，不能将其中一个端点当作平均成绩。

```bash
python -B -m strength.adventure.attempt_briefing
python -B -m strength.adventure.attempt_briefing --generate "$lab/extend" "$lab/survey" "$lab/extra" --workers 8
diff -qr "$lab/extra" docs/work-notes/adventure-policy-evidence/attempt-briefing-20261215
```
