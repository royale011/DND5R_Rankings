# 第 18 号税务站的连续交锋

[本轮判断](../../docs/work-notes/2026-12-19-fort.md) · [原文定位](fort_sources.json) · [各段结果](../../docs/work-notes/fort-20261219/stages.csv) · [同场个案](../../docs/work-notes/fort-20261219/audit.json) · [此前的攻门计算](station_trials.md)

测量从队伍在税站介入开始，直到交锋停止、战后救治、见到 Nor 和交付传讯石。山路与税站之间仍缺少连续余量。这里给角色各自登记过的开场资源，不能与山路结果相乘，也没有给未测分支补分。

## 怎样复算

使用有公开数据和子模块的工作树。在仓库根目录运行。下列目录全部在同步区外。前七项可复用[上一轮通过核验的输入](station_trials.md)。只分配本机物理核心，每个批次至多用 16 核。

```bash
set -eu
w=$(mktemp -d /tmp/5r-fort.XXXXXXXX)
workers=8
export DND5R_SOURCE_ONLY_ROSTER=1
python -B -m strength.adventure.social_roster "$w/hands" "$workers"
python -B -m strength.adventure.inquiry_cards "$w/hands" "$w/body" "$workers"
python -B -m strength.adventure.tier_three_cards "$w/hands" "$w/casts" "$workers"
python -B -m strength.adventure.chapter_hands "$w/hands" "$w/party" "$workers"
python -B -m strength.adventure.militia_hands "$w/hands" "$w/prices" "$workers"
python -B -m strength.adventure.trail_cards "$w/hands" "$w/stock" "$workers"
python -B -m strength.adventure.station_cards "$w/hands" "$w/controls" "$workers"
python -B -m strength.adventure.fort_cards "$w/hands" "$w/arms" "$workers"
run=( "$w/hands" "$w/body" "$w/casts" "$w/party" "$w/prices" "$w/stock" "$w/controls" "$w/arms" )
for label in screen verify roster
do
  python -B -m strength.adventure.fort_trials "$label" "${run[@]}" "$w/$label" "$workers"
done
python -B -m strength.adventure.fort_company "${run[@]}" "$w/company" "$workers"
for label in roster company
do
  python -B -m strength.adventure.fort_access "$label" "${run[@]}" "$w/$label" "$w/$label-door" "$workers"
done
python -B -m strength.adventure.fort_follow "${run[@]}" "$w/follow" "$workers"
python -B -m strength.adventure.fort_report "${run[@]}" \
  "$w/screen" "$w/verify" "$w/roster" "$w/company" "$w/roster-door" "$w/company-door" "$w/follow" "$w/report"
diff -qr "$w/report" docs/work-notes/fort-20261219
PYTHONPATH="$PWD:$PWD/tests" python -B -m unittest test_fort test_station test_trail_round test_militia_replay test_adventure_grid
```

[开场卡](fort_cards.py)复核 4,366 张十三等级卡。新增武器和法术后按原来的职业、子职、具名构筑路线逐一反查，合并任意两张卡都必须保留原有选择份额。按职业预选一种攻击戏法补足未记录的普通卡。具名构筑只接已知的魔能爆强化路线。职业基础攻击、施法和部分职业能力有执行路径，完整子职特性、武器精通、魔法物品与准备方案尚未穷尽。

## 读懂每一批

| 批次 | 待评席 | 队伍 | 每条路线的开场 | 每把尺子的条件数 |
| --- | --- | --- | ---: | ---: |
| screen | 全部 547 条路线加替补 | 两支基准队 | 2 × 64 | 1 |
| verify | 十三个本职加替补 | 两支基准队 | 2 × 128 | 22 |
| roster | 十三个本职加替补 | 另加两支完整职业队 | 2 × 128 | 12 |
| company | 十三个本职加替补 | 四种底队，再变动人数 | 2 × 64 | 14 |

- [批次、开场、队伍和条件](fort_trials.py)在取骰前确定。批号乘一万加从零开始的场次，得到每场种子。开场卡按席位抽取。骰序按交锋轮次、行动者、事件、分段与重复次数分开。每组的普通替补只换第一个人，队友独立行动。批次内路线共用开场，不按独立抽样计算置信度。
- Ref 组的三名同伴为护卫、向导、普通同伴。Bard 组换掉第三名同伴，固定带一名诗人。adventurers 为战士、牧师、法师，mobile 为圣武士、武僧、诗人。两支完整职业队只做诊断。队友取本职卡，允许职业重复。两组都没有针对待评席再选队友。
- standard 采用近门布阵，从实际介入税站或进入主厅两者先发生时开打。late 推迟主厅行动到清完庭院或进入主厅。uninformed 去掉庭院开始时认出攻门的情报。cast 优先盯施法者，effect 只认观察到的后果，formation 只看现场形势。主口径先认实际后果，目击施法只打破相近选项间的平手。
- prepared 在交战前按固定次序尝试援助术、防死结界和祝福术，必须实际具备和扣费。alert 还令三组起始敌人先攻劣势。empty、one 分别只让零只、一只迷诱魔保有律令震慑。hall 将反制留给主厅，always 不先观察第一次迷诱魔施法。divide 优先尝试分割敌人，yard 优先庭院，stairs 限制屋顶援军经塔楼下行。noMove 仅复查旧式震慑处理。
- front、west 改站位。distance、threshold、long 将最近距离从 15 尺改成 60、100、105 尺。longPrepared 再加付费准备。图外视线是附加假设。不能按职业挑距离，也没有给远射者免费回合。
- [人数与奖励](fort_company.py)的 four、five、six 依次加入战士和法师。sixty、hundred、long 是六人远距对照。ready 和 longReady 允许提前准备，ring、wand、both 和 longBoth 另要求前章任务成功、选奖、寄达、有同调位且完成同调。fourReady、fourBoth 保留四人。储法戒指需要五环空间，施法者准备力场墙并交出一个五环位，另一人施放后维持专注。麻痹魔杖只在主要手段未执行时使用，按持有者、视野、距离、豁免、充能与损毁逐次结算。此项假定持有者能腾出手。两种物品未获证实的初始内容、未取得的奖励、下一项任务的报酬都没有计入。

## 逐段追查

1. [战斗时钟与观察](fort_orders.py)分开侦察、惊动、实际介入与进入主厅。提前知情不能多算敌方回合，主动延误仍可能触发 100 轮无人援助的后果。进入主厅的直接起点是单独的条件测试，不能用它替代潜入过程。
2. [地图 4.2 的局部格点](fort_map.py)以南门西侧格心为原点，向东、向北为正。每格五尺，门洞宽两格。碎石、岩块、转角、体型和其他人的占格影响行走。通视按格心射线近似。第二份[独立核对程序](fort_map.mjs)复算南侧 378 个位置到攻城恶魔四格的距离和门洞通视。室内沿用[上一轮的站位校验](station_lines.py)。只在同一套几何规则出现严重矛盾时整批改用通过独立核验的交替五／十尺。两把尺子结果不同无须切换。
3. [连续交锋](fort_encounter.py)沿同一次先攻逐人行动。[玩家决策](fort_heroes.py)、[救援](fort_aid.py)、[敌方选人](fort_hostiles.py)、[反应与伤害](fort_attack.py)共用[位置与资源](fort_field.py)。S3 保留室内守军的站位组合，S2 与 S3 在门口接续。未将房间内外拼成一张支持任意射线的全景图。
4. [屋顶和战后](fort_finish.py)默认其余怪物均被解决后才激活屋顶组。六臂蛇魔可用传送到塌顶下的空位，Omina 与 Garos 按已无飞行效果的条件走塔楼。若还能飞行、提前上屋顶、从 S3 反向上楼、使用其他跨区法术，需要另核路线。连续战斗最多观察 40 轮，超出记为待续。全员失能、实际死亡、指挥官死亡和清场分开记录。失能或其他停止条件下的状态不能当最终生还。
5. [战后进门](fort_access.py)只重放已清场却未会面的开场。逐项核对同场战斗结果，再在原状态检验能否接手。先喊话撤路障，原开锁组按简单优质锁 DC 20，每次一个动作，上限十次。原组未开门时，另测较大石门的力量（运动）DC 25，取仍能行动且有可能达到 DC 的人。允许按已知失败继续，每次一个动作，首次成功即止。比较首次、十次和最多百次，百次是观察上限。另测屋内守军有钥匙、消耗六环以上法术位解离门扇、允许用已有钝器敲击 AC 17 的剩余门体。没有默认营地愿意拆门。各次额外尝试的耗时含行动者接近和通过，和原战斗、开锁耗时分列。各方案彼此独立，不能把几个成功数直接相加。

## 保存了哪些结果

[复算程序](fort_report.py)先核对[上一批原文与输入](station_sources.json)和本轮新增依据。缺批、缺替补、战后复查前的战斗结果改变、人员账不平或来源变动都停止出表。所有表仅用于比较。

- [阶段表](../../docs/work-notes/fort-20261219/stages.csv)逐队展示主量距。n 是待评路线行数，refN 是同队的替补行数。allied 为只按原进门路径确认的结盟，forceAllied 再纳入确实能强开的场次，forceOrRay 加测解离术。NetPP 为本队比例减去替补比例，单位是百分点。
- [队伍对照](../../docs/work-notes/fort-20261219/teams.csv)和 [per-party](../../docs/work-notes/fort-20261219/per-party.csv.gz)给出原始次数和同队净增。teamUp 和 teamAliveOrStable 统计其余成员人次，分别除以 n 乘以其余人数。ownAliveOrStable 只认有正生命值或已经稳定的人。pending 仍需结算死亡豁免。
- [总数](../../docs/work-notes/fort-20261219/totals.csv.gz)保留两批及合计，区分受测、替补和量距。按批保留 screen、verify、roster、company 四张压缩计数表。access_ 为战后另测的数量。loaded 只表示装填，spentRing 才表示实际施放，wandWorked 为造成麻痹的次数。
- [方向检查](../../docs/work-notes/fort-20261219/directions.csv.gz)和[反向明细](../../docs/work-notes/fort-20261219/opposite.csv.gz)先做同条件替补差，再对比两种条件。跨人数时统一其余队员的分母。bothBatches 要求两批各自出现同方向反转。[历史核查](../../docs/work-notes/fort-20261219/history.csv)保留此前检查，各行有重复开场。不能把不同观察项的次数相加当作样本量。
- [游荡者另批确认](fort_follow.py)在[同一张表](../../docs/work-notes/fort-20261219/confirmation.csv)列出四个配对结果。固定六人、100 尺、未额外准备，每批 2,048 个新开场，批号 784907、784931。A 配战士、牧师、法师，B 配圣武士、武僧、诗人，两边另有相同的额外战士和法师。每个种子单独计算「B 的游荡者队减替补队」再减「A 的游荡者队减替补队」。average 为这个差的平均值，pairedSE 为配对差的样本标准差除以开场数平方根。换算结盟率的百分点时两列都乘 100。这个误差只描述当前程序的抽样波动。[四队逐项组合](../../docs/work-notes/fort-20261219/matches.csv)用四位数字依次记游荡者 A、替补 A、游荡者 B、替补 B 的成败。
