# 复算山路上介入、倒地与急救的时序

[判断与实例](../../docs/work-notes/2026-12-19-trail.md) · [先前交锋](militia_replay.md) · [输入清单](trail_sources.json) · [结果核验](../../docs/work-notes/trail-20261219/audit.json)

在带有公开资源快照和子模块的工作树运行。临时文件从一开始就在同步目录外。按物理核心确定并发数，最多 16。前五组输入与[上次复算](militia_replay.md)相同，可以直接复用通过摘要检查的目录。

```bash
set -eu
w=$(mktemp -d /tmp/5r-trail.XXXXXXXX)
workers=8
export DND5R_SOURCE_ONLY_ROSTER=1
python -B -m strength.adventure.social_roster "$w/hands" "$workers"
python -B -m strength.adventure.inquiry_cards "$w/hands" "$w/body" "$workers"
python -B -m strength.adventure.tier_three_cards "$w/hands" "$w/casts" "$workers"
python -B -m strength.adventure.chapter_hands "$w/hands" "$w/party" "$workers"
python -B -m strength.adventure.militia_hands "$w/hands" "$w/prices" "$workers"
python -B -m strength.adventure.trail_cards "$w/hands" "$w/stock" "$workers"
run=( "$w/hands" "$w/body" "$w/casts" "$w/party" "$w/prices" "$w/stock" )
for group in all fresh; do
  python -B -m strength.adventure.trail_trials "$group" "${run[@]}" "$w/$group-round" "$workers"
  python -B -m strength.adventure.trail_after "$group" "${run[@]}" "$w/$group-aid" "$workers"
  python -B -m strength.adventure.trail_reach "$group" "${run[@]}" "$w/$group-move" "$workers"
done
python -B -m strength.adventure.trail_handoff "${run[@]}" "$w/qualify" "$workers"
python -B -m strength.adventure.trail_report "${run[@]}" \
  "$w/all-round" "$w/all-aid" "$w/all-move" \
  "$w/fresh-round" "$w/fresh-aid" "$w/fresh-move" "$w/qualify" "$w/tables"
diff -qr "$w/tables" docs/work-notes/trail-20261219
PYTHONPATH="$PWD:$PWD/tests" python -B -m unittest test_trail_round test_militia_replay test_chapter_trials test_adventure_grid
```

## 哪些条件相同

[开场卡](trail_cards.py)按原有 4,366 张卡的来源配对，保持原有职业、子职和构筑所占份额。四人中 0 号为待评席，1 号护卫，2 号向导，3 号普通同伴或诗人。替补队只把 0 号位换成普通人。两组原始记录按相同队友、事件和批号配对。种子为批号乘一万加从零开始的场次，改变一次出手不会顺带改掉其他人的骰子。

- `all` 是两队合计 1,096 组，批号 713233、713291，每批 128 场。每个量距条件各 17 种首轮做法。
- `fresh` 是 13 个本职与替补，两队合计 28 组。批号 731207、731219，每批 4,096 场。复查 11 种首轮做法。复查的是新开场，并未换题。
- [原地交锋](trail_grid.py)检查队伍、三名民兵和三只恶魔的八种位置组合。护卫作原点，队伍占左侧四格。阿布维库距护卫 45 尺，Yaris 和 Tilda 在 50、55 尺，人马占四格。战场是原书五十尺描述附近的局部开阔地，未核实地图 4.1 的全部障碍。半掩护按最短射线是否都受阻判断。每个人进场前后另算。
- [接近路线](trail_paths.py)从当前格逐步找路，穿过盟友的格子不加价，不能停在已占位置。避开敌人占格和斜向穿角，普通路线不离开已进入的十尺威胁范围。另一组须能实际撤离借机攻击的威胁。用[独立的格距程序](trail_paths.mjs)检查每步、终点、触及和威胁。斜格五尺为主，五／十尺交替为对照，按[既有规则](grid.md)判断整批回退，不能逐个角色挑选。

## 首轮的动作

[时间线](trail_round.py)让四名队员、阿布维库、两只共用先攻的迷诱魔、两名共用先攻的老兵和人马士兵按序行动。以敏捷为基础，怪物用数据块的加值，野蛮人计先攻优势。其余专长、子职调整和交换先攻的能力尚未全部接上。默认平手时敌人先，另测队员先。

[介入与代价](trail_line.py)把外在表现和实际反应分开。开场已扣老兵各 19 点，不再次补扣。未转移目标时，阿布维库先找 Yaris，两只迷诱魔先对付 Tilda。各次攻击分别检查范围、目标、反应、命中与伤害。迷诱魔对老兵以近战为主，只猛击自己抓住且仍在对抗的人。舞蹈若波及友军，已经打出的攻击照旧，尚未出手者会失去这次机会。老兵持械可招架，民兵能用近战武器反击并在合适时机借机攻击。未模拟人马冲锋或追击。未介入的两轮和三轮分别触发原文的死亡时限，不能无限等待。

一旦确认队伍已经参与，尚未行动的敌人可以转攻。阿布维库按[上次的依据](../../docs/work-notes/2026-12-19-enemy-decisions.md)选择目标。迷诱魔若要给同伴留出舞蹈空间，会在远处施法并放弃钳击。尚未看出意图时没有读心。队员公开警告、举械或出手都可能暴露意图。暴露不保证已经发生攻击转移。既有参战记录和物理后果分别保留。

[队员的应对](trail_rescue.py)优先检查急救。能合并施法时共用一次支付。普通同伴和向导能向阿布维库射一箭，有可用魔法飞弹且回合预算允许时另核对施法。预设交锋不把其他人的剩余主动作折成伤害，也没有替所有构筑安排完整输出循环。首轮结束后不推算击杀和任务胜率。

## 如何读表

下表是预先约定的条件，未根据结果为单个职业挑选表现最好的情况。

| 条件 | 本次只改哪些决定 |
| --- | --- |
| open、quiet、guide | 敌人事先已经看见公开介入。暂不暴露意图，最早能动的人马上参与。全队约好等向导在自己的回合射箭。 |
| openSaves、quietSaves、guideSaves | 上述相同场面下，对三名具名盟友使用死亡豁免。没有 Saves 的对应条件采用怪物零生命死亡。 |
| quietNoAid、troopFirst | 基于 quietSaves，关闭玩家对民兵的远程急救，或在不能一次救齐时先救民兵。 |
| knownDead、noParry | 基于 quiet，分别让队伍已能确认伤员死亡，或让老兵不用招架。 |
| risk、riskSaves | 阿布维库尚未发现队伍时，允许冒着卷入迷诱魔的危险发动催眠之舞。 |
| openPummel、pummel、noRelay | 公开或隐蔽组里，迷诱魔有合适目标时先猛击。另测两只恶魔不传递分工。 |
| noRead、tie | 不根据动作突然中断改换目标，或队员赢得与 NPC 平手时的先攻。 |

[首轮计数](../../docs/work-notes/trail-20261219/rounds.csv.gz)和[按路线汇总](../../docs/work-notes/trail-20261219/opening.csv.gz)中，`prompt` 是没有主动等过，`delayed` 为有人本可先参与而放弃机会，`blocked` 为此前因失能等被迫错过的回合数。向导本人先攻较低可以与队伍主动等他同时成立。`redirect` 要求本轮确有恶魔把目标转向小队，`anyBefore` 为暴露前已有零生命民兵。`falls` 只数曾倒下的不同民兵，`recovered` 只数玩家救醒，`helpedUp` 还要求赶上自己的回合。天然 20 起身另记。`allUp` 是三名民兵均有正生命值，`active` 还要求未麻痹。四人冒险小队的 `partyDown`、`ownDown`、`othersDown` 看本轮末零生命人数。没有把稳定或被麻痹误计为自由行动。

[后续计数](../../docs/work-notes/trail-20261219/recovery.csv.gz)和[按路线汇总](../../docs/work-notes/trail-20261219/aftermath.csv.gz)保留先前的死亡豁免。仅为检查补救价值，假设不再有新的伤害，也没有玩家继续施法。无人施救（solo）与由相邻民兵用帮助动作急救（help）相比较。每名未稳定伤员至多再过五次死亡豁免就能确定生死。稳定会停止后续豁免，苏醒和仍稳定分开。`more / less` 只在与 quietNoAid 同开场的比较中有意义。详细算法见[后续检查](trail_after.py)。

[接近计数](../../docs/work-notes/trail-20261219/paths.csv.gz)和[接近对照](../../docs/work-notes/trail-20261219/approach.csv.gz)只让待评或替补席在已看到两组敌人出手、没有先要救起的队友、没有更方便的远程治疗时，尝试移动接触。倒地未起、被钳住或需要冒着借机攻击离开时不免费走过去。检查能否付出疾走和圣疗，或腾出帮助动作做医药检定。spent 对照用尽动作如潮和武僧额外消耗的功力。touch 对照仅为具名卡核实已准备疗伤术、工具等施法条件齐备时的额外路线，若原来能远程治疗则仍优先远程施救。其余未核实的接触法术不纳入。没有支付能力的卡沿用原地结果，未重记一份样本。

[逐批生还名单](../../docs/work-notes/trail-20261219/survivors.csv.gz)与[结盟人数检查](../../docs/work-notes/trail-20261219/handoff.csv)只复核新样本。按 Yaris、Tilda、Ezkaar 的顺序用 1、2、4 表示身份，可相加，7 代表三人均生还。假定指挥官生还、敌袭已解除且双方见面，另列驻军其余人均未生还和另有一人生还两个边界。`allAlive` 和 `atLeastOne` 分别要求三人都生还、其中至少一人生还。`canWalk` 只检查至少一人在解除战斗束缚和短时控制后有正生命值，不保证已赶到税站。`onlyStable` 表示只余稳定伤员，尚未证明能随队前往。`gain / loss` 与 quiet 比较人数条件是否改变。结盟不会自动交付传讯石。

各表 `Net` 都是本队减去同一条件的普通替补队。是否发生按百分数，差值用百分点，人数、次数和消耗保留原单位。倒地、死亡、空耗等列读数越小越好。首轮、后续、移动、结盟需要分开阅读。[方向表](../../docs/work-notes/trail-20261219/directions.csv)与[反向明细](../../docs/work-notes/trail-20261219/opposite.csv.gz)均用原始计数复核本队变化和净增变化。只有两批各自出现同向反转才记 `bothBatches`。没有编造整日成绩或新增评分项目。
