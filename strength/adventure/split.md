# 2D 两人先离巢后，谁还能出手

[读结果](../../docs/work-notes/2026-12-14-split.md) · [初次交战](contest.md) · [交付条件](harbor.md) · [复算表](../../docs/work-notes/adventure-policy-evidence/split-20261214/)

## 分别判断两组人

十级法师与固定诗人队先照上轮方案行动。战斗中只要有一对成功传送到入口，[会合记录](split_rally.mjs)就记下返回者、实物、当下的法术位和时间。留在洞里的人仍受原来那场战斗的先攻、伤势和掷骰约束。队员离开后留下的坐标只供复查。判定占格、范围和伤害前要先核对人是否在场。

先到者看不到失联者的状态。法师已在确认位置后结束秘法眼。原先记录的方向和尺数仍有用，但不会实时更新。传讯术的 120 尺也不够。折返者可以依照个人亲见、原先获知的位置和事先约好的会合时间行动。没有看到守卫换位，不能预先避开它。

[送件人](split_rally.mjs)只检查本人和同伴能否行动、手上有哪些实物。两枚都到了，等一轮就可以启程。若由两人分持，两人都要走完两小时返程，在村里登上风向标，各自把宝石装好。四人已经会合、两枚都在向导手中时，仍走原有的全队返程。只有两枚都在入夜前离湾，后来确实装好，才计 35 分。其他队员的下落可以继续待判。平息海盗威胁的 100 分另算，交付成功不能推断黑龙已死。

## 事先可以约好哪些事

一轮和三轮是两种项目约定。原作没有要求队伍遵守这个时间，也没有规定玩家采用它们的比例。所有开场都按约定执行，包括原本能顺利回来的场次。不会挑出失联的场次再替他们临时改计划。

| 记录名 | 在入口做的决定 |
| --- | --- |
| `stay` | 沿用上轮的收尾流程，作为新开场的对照。 |
| `courier` | 符合条件的持有人自行回村，其他人不主动折返。 |
| `fetch` | 等了约定时间仍缺人，宝石也没齐，才考虑取物。若只缺巢内那枚，亲自确认过它位置的施法者直达宝堆。否则回原落点寻找同伴携带的宝石。 |
| `aid` | 等了约定时间仍缺人，就考虑回原落点救人，即使送件人已上路。 |
| `risk` | 按救人约定行动，但只够传送一次也允许进去。 |

- [判断条件](split_options.mjs)只使用会合处当时的信息。每场至多派第一对里的施法者折返一次。除最后一种约定，折返都要预留回程。法师与诗人的准备、位置和余额分开核对。记录里的 `warlock` 是这一队的诗人所占的位置，实际职业见 `roster` 和 `slots`。
- [实际行动](split_return.mjs)要再次检查负重、施法条件、动作与付款。普通落点离开入口 380 尺，交替斜步为 485 尺。诗人到宝堆分别是 360 和 470 尺。施放[任意门](https://www.dndbeyond.com/sources/dnd/br-2024/spell-descriptions#DimensionDoor)后才结算落点是否被占用。落点受阻会消耗法术位并结算伤害。取物、治疗、稳定、交接和再次离开都要有实际行动记录。不得在[自己同一回合](https://www.dndbeyond.com/sources/dnd/br-2024/spells#OneSpellwithaSpellSlotperTurn)重复支付法术位。
- 项目假设队员预先同意在自己倒地时让人接手任务物品，仍要能看见、够得着、有手和负重，并且每次花一个动作。搭乘回程另要求清醒的乘客现场表态，模型保守地为此占用他的动作。启程时再次检查五尺、状态与同行条件。表态本身不算救回。两项都是本次对照的裁定。
- [完整性检查](split_audit.py)复核到场顺序、每次传送、治疗、物品保管和交付。量距规则按[整批判定](grid.md)。两种量法都发生同一个空间错误时，停止出数，修复后把两边从头再跑。合法的差异照实保留。

## 一小时后是否还有办法

[短休对照](split_rest.py)从只送件的开场中取出法师与护卫在入口、另外两人仍在巢内的记录。原组 37 场，新组 15 场，分别按两套量距重放，共 104 条。[检查程序](split_rest.mjs)在原停表点核对法术书的实际持有人、法术是否准备、角色等级、生命值、法术位、已经短休几次、是否用过奥术回想，以及入口能否发起短休。程序不替角色选择未来的行动。

[法师的奥术回想](https://www.dndbeyond.com/sources/dnd/br-2024/character-classes#Level1ArcaneRecovery)在满足读书和完成短休的条件时恢复法术位。十级法师能恢复的环阶合计上限是五，所以四环和五环的空位至多补一个。这里保留原来的任意门准备。用角色自身的短休程序验证一次完整休息后的余额，只取法术位读数，随后丢弃这份副本。未假设换备或恢复多少生命。[短休被打断](https://www.dndbeyond.com/sources/dnd/br-2024/rules-glossary#ShortRest)时没有恢复收益。原记录的时间、余额和得分均不变。

[逐场余量](../../docs/work-notes/adventure-policy-evidence/split-rest-20261214.csv)中的 `checkedAt` 是观察者复核时刻，不会向入口传递战况。`now` 和 `ifFullHour` 分别是原本和假定完整休息后，能付给任意门的法术位数。`liveRestOffered` 只回答当前程序在此处是否提供短休动作。原作没有承诺这里一定安全，也没有据此禁止小队寻找其他休息机会。

## 无人能行动时

在假定守军暂时停止攻击的对照中，继续死亡豁免，恢复意识就恢复战斗。满十二轮尚不能确定的结果仍待判。对于四人都留在巢内且稳定或死亡的记录，[另一张表](split_boundary.py)只问一个问题。假设没有继续受伤或被移动，能出声，原来的目的地也空着，谁还有机会自行传送？

以确认稳定的时刻为起点，按[自然恢复](https://www.dndbeyond.com/sources/dnd/br-2024/playing-the-game#DeathSavingThrows)最迟四小时后醒来，再给施法留一轮。只认本人当天已经使用过任意门、没有死亡、剩余至少一个四环或以上法术位，并能从当前位置够到入口的情形。若不能出声，这一条需要言语成分的路径就用不了。没有假定获得短休、取回被收走的物品或劝服敌人。该表不证明会获准醒来、能抢到行动、能带人走，或能完成交付。

## 如何复算

`cases.csv` 每行配对被评队和普通替补队，`watch` 区分巢内无人站立时立即停表和继续死亡豁免。空白的分数要同时读上下界。两组人都能做到的事不再给被评者多记一份。`cohorts.csv` 中 `all` 是全组，`split` 是旧方案已分离的开场，`oneGemReserve` 是第一次回到入口时只有一枚且还够传送两次的开场。后两组可重叠，不能加总。`added`、`lost`、洞外人数和死亡人数变化都与相同条件下的 `courier` 比较。洞外人数统计结算时活着、生命值大于零、在入口或已回村的队员。`stable.csv` 只列上一轮全员失去行动能力后已稳定的场次。两种打法、两套量距各自读取。

```bash
python -B -m strength.adventure.contest_report
python -B -m strength.adventure.split_report
python -B -m unittest discover -s tests -p test_adventure_split.py
node --test-reporter=tap tests/adventure-split.test.mjs
```

完整重跑先按[初次交战的说明](contest.md#样本与复算)准备 `days`。下列工作目录全部留在同步目录外。并行数上限是本机物理核心数。

```bash
work=$(mktemp -d)
python -B -m strength.adventure.contest_trials "$days" "$work/base/release" --workers 8
python -B -m strength.adventure.contest_recovery "$days" "$work/base/extra" --workers 8
python -B -m strength.adventure.contest_reference "$days" "$work/base/reference" --workers 8
python -B -m strength.adventure.split_trials "$work/base" "$work/run" --workers 8
python -B -m strength.adventure.split_report --generate "$work/run" "$work/out"
python -B -m strength.adventure.split_rest "$work/run" --workers 8
for f in "$work/out"/*
do
    cmp "$f" "docs/work-notes/adventure-policy-evidence/split-20261214/${f##*/}"
done
```
