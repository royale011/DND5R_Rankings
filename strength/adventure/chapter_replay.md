# 复算皮亚拉多斯山路和兰德罗的撤离

[选题与结果](../../docs/work-notes/2026-12-19-ironrot.md) · [现行试排](../../docs/work-notes/ironrot-bank-20261219/levels.csv) · [撤离明细](../../docs/work-notes/ironrot-20261219/counts.csv.gz) · [输入依据](chapter_sources.json)

从具备公开资源快照和子模块的工作树执行。工作目录必须在同步区外。按物理核心数设置并发数，不超过 16。表中没有综合分，不能将未决分支当成零分。

```bash
set -eu
w=$(mktemp -d /tmp/5r-ironrot.XXXXXXXX)
workers=8
export DND5R_SOURCE_ONLY_ROSTER=1
python -B -m strength.adventure.current_bank "$w/bank"
python -B -m strength.adventure.social_roster "$w/hands" "$workers"
python -B -m strength.adventure.inquiry_cards "$w/hands" "$w/body" "$workers"
python -B -m strength.adventure.tier_three_cards "$w/hands" "$w/casts" "$workers"
python -B -m strength.adventure.chapter_hands "$w/hands" "$w/party" "$workers"
run=( "$w/hands" "$w/body" "$w/casts" "$w/party" )
python -B -m strength.adventure.chapter_replay "${run[@]}" "$w/trials" "$workers"
python -B -m strength.adventure.rod_reserve "${run[@]}" "$w/fresh" "$workers"
python -B -m strength.adventure.chapter_trials "${run[@]}" "$w/trials" "$w/fresh" "$w/tables"
diff -qr "$w/bank" docs/work-notes/ironrot-bank-20261219
diff -qr "$w/tables" docs/work-notes/ironrot-20261219
PYTHONPATH="$PWD:$PWD/tests" python -B -m unittest test_chapter_trials test_tier_three_bank test_adventure_grid
```

## 共同条件

- [开场卡](chapter_hands.py)重读 13 级的实际法术、法术位、生命值、护甲、速度和装备，与原始摘要一一配对，按原卡份额抽取。保留兼职业的原稿路线。向导、护卫用项目明示的属性、熟练与装备。表中第四位 `Ref` 是普通同伴，`Bard` 是同级固定诗人。另有一行 `replacement` 代表同条件普通替补队。
- `Net` 为两队差值。概率用百分数，差为百分点。小时、人数、行动、生命值及法术位数保留原单位。倒地、伤害、额外消耗等列要注意方向。每条路线只比较在同一条件下确能执行的动作。同样的脚本也必须给替补队。
- [路程和山路](chapter_trials.py)按离散概率精确计算。[撤离](chapter_replay.py)使用两批各 128 个配对开场，事件按开场、人物和动作定位随机数。交换队员、少花一次反应或多过一道检定，都不会把不相干的骰子向前挪。确认批次使用[独立种子](rod_reserve.py)。表的行数不等于独立样本数。
- [山路](ironrot_grid.mjs)和[竖井](ironrot_paths.mjs)各有独立的 Python 复核。按[现行量距规则](grid.md)执行。斜向五尺优先，交替五／十尺对照。只有确定格距或范围产生严重矛盾，才整批回退到已核验的另一套。井道控制路线每条至多一步斜走，逐格价格、占格和所有路段完全相同时才共用执行结果。

## 读表

- `approach.csv` 的 `hours` 是三次转场的平均旅行时间，`oneDay / twoDays / threeDays` 分别为旅行时间不超过 8、16、24 小时的概率。`days` 是按八小时折算后向上取整的行军日数。`helpHours / helpTwoDays` 另给有熟练的同伴能够协助领路的条件。`workshopHours / ruinsHours` 分别加上寻找 L11 或 L16 的原文用时，`extraLegHours` 加一段行程和一处废墟的首次搜索。以上没有加入战斗、睡眠、强行军力竭或觅食时间。`ringOffer` 只有在调解条件已具备时才有意义。
- `militia.csv` 的 `actions` 是四人在紧接着各自的一个回合里有机会使用主动作的人数期望。次等复原术另付附赠动作和法术位。`guardTurn / down / remainingHP` 是护卫能行动的概率、降到 0 HP 的概率和剩余生命期望。`allFrozen / frozen / stillFrozen` 记录全队初次检定都失败、初次失败人数和一轮结束仍被麻痹的清醒人数。`first` 表示先跳舞，`FromReach` 表示十尺触及，`flank / back` 改变站位。`lateActions` 把该名队员放在最后行动，`noCureActions` 不用次等复原术，`ownerFirstActions` 先结算光环持有人的豁免。角色没有获得主动更改先攻数值的权利。
- `evacuation.csv` 列出固定留绳和转交绳索两种条件。`collected` 为曾实际持有碎片，`rodOut` 要在时限内由持件人越过 L16，`allOut` 还要四人均过界。`recovered` 是指定取件者倒下后另一人实际拾取。`ownOut / ownDown` 看待评者本人，`othersOut / othersDown` 看另外三人合计。`down` 是这段重放末尾生命归零人数，不代表死亡。尚在巨像内的人仍须结算爆炸与后续救援。

## 二十一个独立控制条件

[计数表](../../docs/work-notes/ironrot-20261219/counts.csv.gz)按每个条件和批次保存实际次数。没有把替代做法取最高值或按团风混合。重新计算时可按 [chapter_replay.py](chapter_replay.py) 的 `play` 入口与种子复查每个开场。

| 条件 | 变更范围 |
| --- | --- |
| shared、handoff | 已预警，两条各五十尺的绳子接成长绳并扣掉十尺余量，固定给一人，或让仍在井口的人接手。其他人可以走井壁。 |
| fixedCarrier | 拿取者倒地后不开邻人拾取补救。 |
| unwarned、onlyWall、queue | 无预警，无锚点，或者只排队使用一根长绳。具备独立飞行或沿壁奔跑条件的人仍可自己走。 |
| longShaft、lastTurn | 改用一百尺竖井，绳索长度不足，或允许多一个完整回合。 |
| noVolley、fragile、noSlots | 分别取消守卫首轮压力，将入场生命从一半改为四分之一，或令法术位已耗尽。 |
| crystal | 先到 L6 搜查。找到后确实带到 L28 并获同意才走转移路线。 |
| flight、feather、ring、reserve | 尝试六环飞行术，分批羽落，另有机会取得并同调戒指，或优先预留撤离法术位。 |
| spentLives、jump | 猫廷的九命已用完，或测试直接下跳的代价。 |
| jetFirst、jetLine、jetFall | 只有先行向导在喷射线中，全队都在，或多人跌回 L18 时另计六十尺坠落。水柱造成同一次群体坠落。 |

[复核十条时钟边界](../../docs/work-notes/ironrot-20261219/edge.csv)可在生成各表后执行下列命令。固定原队伍、物品和骰序，只把九个完整回合改为十个。

```bash
python -B -m strength.adventure.ironrot_boundary "${run[@]}" "$w/tables" "$w/edge.csv"
cmp "$w/edge.csv" docs/work-notes/ironrot-20261219/edge.csv
```

`reserve.csv` 只在新的确认开场比较两种提前付款决定。每批 2,048 次。两组都允许交接绳索及重新分工，且有条件向 Mercy 争取戒指。列名以 `reserve_` 起头的方案先保留独立施放羽落术所需的槽。没有足够人手时，两组都可以改用常规下井。两边都达到的记在 `both`，只有一边达到的记在 `saveOnly` 或 `directOnly`。这三列比较全员带件越界。`longTail` 的最后十尺要另付落地伤害和倒地的代价。`longExtra` 假定已另行取得第三条绳，未凭空加入其他控制组。

`directions.csv` 按手段和测量项目列出队伍得失与净增的方向。`opposite.csv.gz` 中每条记录都有本队变化、替补变化和两者差额，均按两批合计 256 个开场计数。`bothBatches` 表示两批各自也观察到同方向的反向变化。不能将不同对照重复用到同批卡的记录当作独立样本。
