# 复算第 18 号税务站

[本次判断](../../docs/work-notes/2026-12-19-station.md) · [原文定位](station_sources.json) · [结果与个案](../../docs/work-notes/station-20261219/audit.json) · [进站前的山路](trail_trials.md)

这里有三个不同的问题。石门实际能挡几次攻击？队伍在庭院能否干预主厅？由此争取的时间能让守军多撑多久？当前没有算出整个冒险日、战斗胜率或结盟成功率。资料里的「开门」要分清楚，劈碎门扇、从旁边穿墙、获准进门和谈妥结盟各有条件。

## 复算命令

在带有项目公开数据和子模块的工作树根目录执行。只用本机物理核心，至多 16 个。可复用前六组通过[上次核验](trail_trials.md)的相同输入。临时库和运行包从一开始就放到同步区外。

```bash
set -eu
w=$(mktemp -d /tmp/5r-station.XXXXXXXX)
workers=8
export DND5R_SOURCE_ONLY_ROSTER=1
python -B -m strength.adventure.social_roster "$w/hands" "$workers"
python -B -m strength.adventure.inquiry_cards "$w/hands" "$w/body" "$workers"
python -B -m strength.adventure.tier_three_cards "$w/hands" "$w/casts" "$workers"
python -B -m strength.adventure.chapter_hands "$w/hands" "$w/party" "$workers"
python -B -m strength.adventure.militia_hands "$w/hands" "$w/prices" "$workers"
python -B -m strength.adventure.trail_cards "$w/hands" "$w/stock" "$workers"
python -B -m strength.adventure.station_cards "$w/hands" "$w/controls" "$workers"
run=( "$w/hands" "$w/body" "$w/casts" "$w/party" "$w/prices" "$w/stock" "$w/controls" )
python -B -m strength.adventure.station_trials all "${run[@]}" "$w/yard" "$workers"
python -B -m strength.adventure.station_trials fresh "${run[@]}" "$w/fresh" "$workers"
python -B -m strength.adventure.station_pressure "$w/room" "$workers"
python -B -m strength.adventure.station_link "${run[@]}" "$w/link" "$workers"
python -B -m strength.adventure.station_attention "${run[@]}" "$w/cues" "$workers"
python -B -m strength.adventure.station_report "${run[@]}" \
  "$w/yard" "$w/fresh" "$w/room" "$w/link" "$w/cues" "$w/report"
diff -qr "$w/report" docs/work-notes/station-20261219
PYTHONPATH="$PWD:$PWD/tests" python -B -m unittest test_station test_trail_round test_militia_replay test_adventure_grid
```

## 数据和队伍

- [开场卡](station_cards.py)承接 4,366 张十三等级卡的装备、能力、豁免、施法来源和选择比例。按原键反查力量豁免与控制法术。法术位资格不补准备缺口。具名构筑保留实际职业等级和法术归属。塑能专家路径沿用项目原有的专长和属性提升支出。详见[选取份额](../../docs/work-notes/station-20261219/availability.csv)。
- 待评席 0，护卫 1，向导 2，普通同伴或固定诗人 3。替补只替换 0 号位。全量每队 547 条路线加一个替补，批号 946103、946139，每批 128 次。另在 13 个本职和替补上用 435127、435133 两个批号，各 2,048 次。种子为批号乘一万加从零起算的场次。敌方威胁判断使用新批次中的六个本职和替补。室内独立压力测试采用 621253、621283 两批，各 4,096 次。
- 每种条件都使用同一批开场，骰子按动作、轮次、对象和所在的攻击顺序取值。比较时先按原始计数相减。`Net` 为本队减同条件替补。压缩计数保留两套量距和逐批结果，主表展示通过核验的主量距。角色、子职与构筑的重复测量不增加题目份额。
- [几何验证](station_grid.py)与[室内视线](station_lines.py)各自检查两种量距。位置以局部格心表示，具体站位、门宽和遮挡是控制条件。复核了占格、终点、撤离、触及、借机攻击、每次改变站位后的施法距离与门洞通视。只有同一规则内的量距或范围出现严重矛盾，才[整批回退](grid.md)至已独立核验的交替五／十尺。不能换一个结论更有利的尺子。

## 各区域的时钟

[站内状态](station_events.py)沿用原作的人员和触发条件。[救援规则](rescue_targets.py)用任务身份判定死亡豁免。测试包括同一批六名无名平民分别进入稳定、濒死和恢复状态，以及原作的死亡事件优先。只有实际受到伤害时才结算失能，没有假定敌人已找到地下室。

庭院开场是两只迷诱魔各 100 HP、六臂蛇魔 150 HP。介入后三名守军各剩 49 HP，原有更重伤势不倒退。每人在自己的回合用撤离动作、移动 30 尺，检查终点是否脱离近战范围。进站前的战斗尚未连通，本次只比较有明确初始资源的局部交锋。屋顶的 Omina、Garos 和另一只六臂蛇魔另存身份。进入屋顶、主动引战和解决了其他怪物分别记录，不重复生成敌人。指挥官要求的安全条件、其他民团成员生还与传讯石交付分别验证。

[石门精确枚举](station_breach.py)采用 AC 17，40、80、120 HP。单锤对物件命中加值 +13，伤害 4d6+7，重击加倍骰子。攻城特性把伤害加倍。完整多重攻击依次使用两锤和六环粉碎音波。音波的伤害为 7d8。单锤、只用双锤或只给锤击加倍都是独立对照。额外的伤害阈值没有依据，未添加。对穿墙术核对可见表面、材质、30 尺距离、20 尺深度、出口和剩余空间。这里只在明示墙体可贯通的对照中允许使用，不能凭法术名称猜出地板下有平民。

[主厅与指挥室](station_hall.py)按先攻给每人真实回合。门完好时先挡住效果，破门后本轮尚未用完的攻击可以重新选人。一次粉碎音波先确定范围，再对所有目标使用同一伤害骰。不能在破门后重算同一次音波的范围。敌人只能依据可观察状态选择目标和落点。测试每个局部法术中心前先检查它是否可达、是否会误伤自己。藏在遮挡后的守军不会参与选点，但可能被合法落点的范围覆盖。

- [压力表](../../docs/work-notes/station-20261219/pressure.csv)均为实际计数。fixed 让两边留在原位，noAdvance 允许守军分散。mobile 还允许伦德利斯向前移到缺口旁。entered 在通道腾空后让它继续进屋，squeeze 将通道收窄到五尺并多付移动。守军有自己的先攻，在回合内先起身、反击、再分散。站位轮换时只改变已经动过的角色。
- 在 mobile 的基础上，single 和 massive 分别改为 40、120 HP。narrow 改为五尺开口，passage 测穿墙术且只在门外投掷。hammer 仅用两锤，noCover 去除半掩护，noReply 关闭守军反击，instant 使用零生命立即死亡。原本宽度没有明示，进入缺口的实验假定破坏后已可通行。仍有路障时须另外验证。
- `norUp` 为指挥官有正生命值，`norDead` 为已确认死亡，`stillUncertain` 为仍在进行死亡豁免。稳定但未醒的人不计入有正生命值。`allDown` 是五人全部失去正生命值，`neutralized` 是守军已击败攻城者。不得用这两个指标直接代替任务失败或成功。

## 庭院与主厅共用先攻

[庭院交锋](station_party.py)处理两次钳击、震慑、六次契约魔刃、绞缠、守军撤退与角色反应。六臂蛇魔可以先绞缠再攻击。换目标时不重置攻击和移动，受束缚、震慑、被擒抱和生命归零分别记录。没有把震慑当作五尺内自动重击的麻痹。两只迷诱魔可以约定各自打谁，但不能提前知道对方的法术结果。半掩护影响对应的攻击检定和敏捷豁免，不提高对律令震慑的防御。

[施法与专注](station_controls.py)让庭院和主厅共用角色的反应、当回合法术位支出和控制状态。反制决定发生在看见施法时。未结算结果、怪物实际 HP、待攻击的法术目标和脚本得分均不参与反制选择。防护、刚发生的急救或控制施法会影响谁受到注意。未用法术位的额外特性另计，不能退回已付款的尝试。打断专注后不会让力场留到下轮。

| 条件 | 与起点的区别 |
| --- | --- |
| sight | 主厅可见，队伍知道攻门威胁。伦德利斯离护卫 55 尺，后排 60 尺。角色有机会且能支付时尝试控制。看见施法时也可以反制。 |
| blind、unwarned | 分别为看不见主厅施法者、能看见施法但没有足够情报主动预防。 |
| nearLimit、step、stepNeed、forward | 攻城者离护卫 60 尺。分别保持队形，能反制时移动五尺进入范围，尚无控制生效才移动，或从开场便站前排。需要离开威胁范围时先检查能否支付撤离动作。 |
| outside、far | 改为 65 或 95 尺。后一组也加大庭院遭遇距离，单独检查六臂蛇魔能否传送、迷诱魔能否接近。 |
| noGrantedWall、noWall | 禁用带塑能专家标记路线的力场墙，或禁用全部力场墙。前者未退还属性提升，也可能一并关掉有其他来源的同名法术。只检验依赖程度。 |
| reactOnly、noCounter、holdReaction、waitOnce | 关闭主动预防，关闭反制，把反制留给主厅，或先观察一次庭院施法再决定。护盾术和其他反应仍会占用预算。 |
| noDispel、spent、afterBlades | 迷诱魔不解控，或敌方已用去律令震慑且不能立即传送，或六臂蛇魔先挥刀再绞缠。 |
| limited、depleted | 限定进场时可用法术位为一至四环每环至多一个，或已无剩余法术位。后者同时关闭额外反制次数。 |
| staged | 第一轮只处理庭院，主厅尚未开始逐动作攻门。未触发不能当作角色成功保住石门。 |

当回合核对能否在主厅敌人行动前支付力场墙、催眠图纹或定身怪物。假定能布置完整力场或能避开友军的图纹，仅在满足视线和射程时测试。没有给力场监牢补上红宝石粉，也没有把放逐术的 30 尺范围延伸到主厅。本组不包含所有先攻加值、额外动作、玩家输出、短距离接近或预备动作。角色没有获分的空余动作仍须在整场重放里安排。

[威胁判断](station_attention.py)把相同的施法反应分成四种观察条件。spell 优先关注可见的施法者。acted 也把已经有机会公开行动的人视为威胁。formation 按近身形势和队形判断。impact 要求看见法术中断、同伴明显受到控制或倒地者恢复等后果。最后一种假定能够把后果与先前的动作联系起来。没有把这些条件拟合成玩家或 DM 的比例。

[后续重放](station_link.py)重新运行同一批首轮。用同一先攻和角色卡，把破门、守军位置、已发生的伤害和专注结果带入室内。首轮后分开检查控制失效（release）和暂未遇到新干扰（keep）。定身怪物依然每回合末重试。只对室内敌我继续逐回合结算，未凭空加入玩家的后续行动。这两个条件都不代表庭院已获胜。

## 结果表

- [原始计数](../../docs/work-notes/station-20261219/rolls.csv.gz)按量距、条件和批次区分。[全量](../../docs/work-notes/station-20261219/opening.csv.gz)与[确认组](../../docs/work-notes/station-20261219/confirmation.csv)保留同场替补。open 是本轮已破门，interrupted 是攻门回合受到控制，maintained 是回合序列走完时仍保有控制。法术反制成功不等于门一定没破。主动控制未能维持，也有可能已经阻止了一轮攻击。
- [集火对照](../../docs/work-notes/station-20261219/attention.csv)中的 stunAtHero 为被选作震慑目标的比例，priorTell 只记此前已看见施法。是否真的震慑另行结算。step 系列和 forward 的逐场差值以 nearLimit 为参照，其余以 sight 为参照。
- [跨轮结果](../../docs/work-notes/station-20261219/link.csv)中的 betterThanBlind、worseThanBlind 是指挥官仍有正生命值的开场相对 blind 的配对改善及变差次数。百分数相减为百分点，人数、人次、HP 和资源按每场均值列示。所有 Net 列均为本队减同条件替补，倒地和破门等应留意好坏方向。
- [时钟对照](../../docs/work-notes/station-20261219/clock.csv)分开设计未发现威胁就不提前计时，以及两边共同起算的情形。sharedStart 是可提前干预的一侧相对同场无干预的差，clockOnly 是无干预时提前计时造成的差。两者相加为 startOnDetection，每个值都按实际场数列出。
- [变化方向](../../docs/work-notes/station-20261219/directions.csv)从未舍入原始计数计算。[反向明细](../../docs/work-notes/station-20261219/opposite.csv.gz)中 bothBatches 表示两批分别计算也都出现了同方向的反转。多种比较会复用同一开场，不能把明细行数当作独立样本。
