# 1B 排烟后如何救人与撤离

[结论和实测](../../docs/work-notes/2026-12-18-seagrow-rescue.md) · [上一轮的追击和穿越](../../docs/work-notes/2026-12-18-seagrow-followup.md) · [出发前的复算步骤](departure/README.md) · [汇总代码](seagrow_rescue_report.py)

本组只检查二级菌洞的一个小队和两种法师准备。同一批任务分别换入普通替补。实际取得赠礼、交给 Tarak、战斗结束时是否活着、最后是否确实回去分别核算。生还对照不改总分。不能把旧计分器、额外压力对照、替补的不同武器资格同时视为主评样本。

[后续重放](adventure_followups.md)从这批记录继续处理全员失能后的火蛇行动、死亡豁免和苏醒。此页仍解释原有的撤离试验。

## 运行范围

- 依次重建[追击和直穿](seagrow_crossing.py)的两个开场包。只在校验通过的副本里添加本次处理。开场到打碎晶体这一段，保留原有选人、距离、施法和先攻。普通替补独立决定如何接手，不照搬法师动作。名册中的首位仍使用旧席位标识 `wizard`，人物身份由包中的 `pick` 核验。
- 法师、牧师、魔契师和游荡者沿用上次的远征借装和先前的物资限制。普通替补使用[既定的低级出发清单](burden_sheets.py)，鳞甲 AC 16，不取得法术书、法师护甲、法术位、偷袭或灵巧动作。持短弓或匕首时沿用常规替补武器命中的熟练加值，另测两者都不加。项目给出的普通替补没有职业，武器资格对照只适用于这一设定。箭矢和剩余法术位逐人记录。
- 每次成功擒抱均支付主动作，需要空手和五尺内确实昏迷的对象。昏迷者自动失败力量与敏捷豁免。按同体型拖行处理，每走一尺消耗两尺移动。同行者的身体、仍携带的东西和搬运者的物资分别计重，按原有体重模板，严格负重另查[搬运规则](burden_move.mjs)。伤员苏醒、死亡、双方失去接触或搬运者失能后需要重新分工。普通脱离和疾走支付动作，二级游荡者还可使用灵巧动作。主动作和附赠动作各自消费。
- 此处沿用 B6 的连续平面。到岩口的距离有 35 尺和 65 尺两个设定。旧的门外节点在房间边界外十尺，再后移十尺作为集合线。两条线都属于项目的空间设定。占位检查分别用于搬运者和伤员。若路线会招致借机攻击，先支付脱离或留在原处另寻办法。没有尝试硬吃一击强行突破。搬运的对象不会因为被拖动就自行引发借机攻击。坐标没有进入方格计距程序。
- 烟雾龙兽最远到 B6 边界。仍在吐息范围内时照常检查伤害。主条件下火蛇仍可追出，到了集合线也要处理火蛇。对照条件 `room` 将它也留在 B6。全队仍活着的人都越过集合线且没有仍能追出来的敌人，或原有战斗已清场，才有依据在这里安全等候自然恢复。所有死亡豁免照常结算，稳定后分人检查 1d4 小时恢复。队员若仍滞留在敌人身边，保留未定结果。没有接入茹娜拉代为转移或治疗。
- 这里只给已打通的来路、能通信且能观察到同伴的合作小队。没有把黑暗、房间遮挡、雇佣救援、其他入口和新法术打法都放进来。守门人不会知道后来会倒下几名同伴。没有根据得分、精确敌方生命或未来骰值选择救谁。受伤的队员可能需要再一次接应。

## 四种走法

| 程序值 | 可用策略 |
| --- | --- |
| `clear` | 重放原来的全歼路线。战斗中仍能施放治疗真言。 |
| `pull` | 能救人先救人，分配搬运者，其他人优先脱离与移动。到集合线、走不通或还有动作时可还击。 |
| `cover` | 同样分配搬运者，有伤员或火蛇时空闲队员优先还击以掩护同伴。 |
| `normal` | 本轮预先选定的常规对照。有伤员需要撤离或火蛇已经威胁队友时，根据贴身敌人、自己剩余生命和菌洞内的可见位置决定还击或先走。 |

[选择程序](fungi_retreat.mjs)在角色能够观察到的情况变化后重新分工。对每个伤员只安排一人，优先考虑接近所需回合、还能不能用附赠动作脱离及是否腾得出手。额外还击的判断使用 35 尺、伤员身边十尺、自己生命大于 6 点这几个事先给定的条件。这里的数值只表示本例采用的做法。没有依据推断其他玩家也会在这些阈值改变行动。[逐回合执行](fungi_retreat.inc)嵌入战斗程序的原有行动与付款接口。覆盖范围包括治疗真言、常规武器和本场已经实现的进攻法术，未替未实现的能力预支结果。

## 如何复算

从[出发检查](departure/README.md)的第一组命令开始，用新的外部工作目录，按顺序跑完菌洞、加长观察、武器、绕行和直穿。保留其中的 `w` 与 `workers`。下列命令在项目根目录执行。

```bash
export PYTHONPATH="$PWD" PYTHONDONTWRITEBYTECODE=1 DND5R_SOURCE_ONLY_ROSTER=1
d=docs/work-notes/seagrow-rescue-20261218
python -B -m strength.adventure.seagrow_rescue "$w/cave" "$w/primary" "$workers"
python -B -m strength.adventure.seagrow_rescue "$w/cave" "$w/replicate" "$workers" --repeat
python -B -m strength.adventure.seagrow_rescue_report "$w/primary" "$w/audit"
python -B -m strength.adventure.seagrow_rescue_report "$w/replicate" "$w/check"
cmp "$w/audit/report.json" "$d/report.json"
cmp "$w/check/report.json" "$d/repeat/report.json"
```

两组实验都建好以后，可以用实际外援对照检查神殿条件，用两组逐场记录检查未定范围。生成物放在外部空目录。

```bash
python -B -m strength.adventure.seagrow_optional "$w/primary" "$w/aid" "$workers"
python -B -m strength.adventure.seagrow_exposure "$w/exposure.csv"
cmp "$w/aid/optional.csv" "$d/optional.csv"
cmp "$w/exposure.csv" "$d/exposure.csv"
```

[重放一条路线](seagrow_trace.mjs)会核对人物、遭遇轮数、结局、位置和赠礼。每条路线输出一个 JSON 对象，时间以中午零秒起算。以下是正文两次救援及各自的对照。末尾还可以指定样本组 `primary` 或 `repeat` 和条件 `primary`、`untrained`、`limit` 或 `room`。只能选择该组实际运行过的组合。普通替补用所在开场中未施展法师护甲的魔法飞弹组编号。

```bash
node strength/adventure/seagrow_trace.mjs "$w/primary" 10 regular pull
node strength/adventure/seagrow_trace.mjs "$w/primary" 10 regular clear
node strength/adventure/seagrow_trace.mjs "$w/primary" 179 translation cover
node strength/adventure/seagrow_trace.mjs "$w/primary" 179 translation pull
```

只核对存档时可用以下检查。需要项目已有的规则子模块。

```bash
DND5R_SOURCE_ONLY_ROSTER=1 python -B -m unittest discover -s tests -p test_seagrow_rescue.py
node tests/adventure-fungi-retreat.test.mjs
```

## 数据读取

- `trials.json.gz` 保留逐场开场条件、选择与结局摘要。完整逐回合事件可用相同运行包和开场重新生成。编号沿用原始开场，新增批次保留位置对应，必须同时看文件夹和种子。原始座次为受测者、牧师、魔契师、游荡者。字母 A 表示此时有生命，D 表示死亡，S 表示已经稳定但结局待查，U 表示还不能确认。`endState` 看战斗结束，`status` 看观察结束。后者只给实际回到神殿的人标 A。
- `cohorts.csv` 是队伍原始计数和比例，`margins.csv` 是逐场匹配后的比较。角标 Party、Ref 和 Gain 分别表示被评队、替补队和两者之差。生还读数先看战斗结束时还活着的人，含稳定者。Floor 和 Ceiling 给出最终尚未确认时的差值范围，两队分别取保守端与宽松端。本人和其余三人的均值不能直接相加。四人平均按一比三合并。
- `seeds.csv` 把相同种子下的重复条件放回一起。每名法师有两种护甲条件，各对同一次普通替补开场。两位法师方案共用这一替补，不额外增加独立样本数。`switches.csv` 按同一队开场比较旧路线和新走法。`priority.csv` 固定带人先走，对照另外三条路线。只在各自确实排烟的样本内比较。不同队伍在排烟当刻倒地的人数不同，不能筛选后直接相减。
- `roles.csv` 记录分工。多名搬运者可能参与同一次撤出，各人记录不能加成获救人数。`direction.csv` 单列队伍均分与相对净增变化方向不同的情况。`conditions.csv` 只计改变单项假设的配对，严格负重和火蛇停在门内各取两批的前 16 个开场，普通替补取消武器熟练另用全批。第二组新开场不重复这些条件。
