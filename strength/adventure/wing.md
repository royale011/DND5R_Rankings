# 看见入口、测出位移和实际交付

本页是此前的复算依据。[实测方位与守卫反应](bearing.md)已把测距、失能和岗哨接触后的实际结果接回来。

[问题与结果](../../docs/work-notes/2026-12-16-wing.md) · [原始记录](../../docs/work-notes/adventure-policy-evidence/wing-20261216/) · [B12 的位置和量距](dens.md) · [2D 题卡](respite-card.md)

## 人物从哪里来

[资格清单](wing_catalog.py)按公开发行名册逐一对账。取本职业 10 级、同书架、开场和初始装备，保留所有配置。现有 15 个具名构筑按各自的逐级原稿重建 16 条路线。等级不足的四个身份不补齐。清单里的法术是进一步核查的线索。`known` 是旧运行器的开场词表，`ritual`、`shortBook`、`longBook` 分别记录仪式、短休和长休备选。具名构筑另列普通准备、始终准备与书目。即使没有命中也可能另有物品和特性。没有用配置行数估计玩家选择率。

[实际参试人物](wing_staff.py)由[同一队伍](wing_team.py)接入。从上一版的四人行动包继承向导、护卫和诗人。比较席、护卫、诗人、向导在程序里依次为 `wizard`、`cleric`、`warlock` 和 `rogue`。每队从火场开始。先检查人物身份、属性、准备与授法依据，再接入本次用到的特性。两名子职的普通法术只接入经过核对的共同部分，单独登记本次使用的专属特性，没有开放整张子职法表。未验证角色能施展其他专属法术。

- 诗人原有 15 道准备法术，包括变形术、隐形术、任意门、治愈真言和力场墙。没有秘法眼，不在海湾临时改选魔法奥秘。变形前对向导的隐形术会中断，重施另付。拿回第一颗后先交给护卫，诗人实际比对它的样子。
- 普通法师与[变化师](https://www.dndbeyond.com/posts/2209-harness-magical-might-with-these-8-arcana)都按实际法术书和短休窗口，以隐形术换入秘法眼。另查[变化师的 12 份开场配置](../../docs/work-notes/adventure-policy-evidence/wing-20261216/sources.json)。它们当级都已备任意门，秘法眼在书中但没有预先准备。实跑取第一个速度分支。`Arcana Unleashed` 第 20 页的变形生物允许本人在变形时保留记忆、沟通、心智属性、熟练、职业特性和专长。免槽与特殊调整分别检查，均按实际长休后未用开始，每项一次。猫头鹰形态不从融入形态的变化师之石获得收益，恢复后再按本人的体质豁免结算。任意门属于咒法，先恢复原形才施放。
- 德鲁伊与月亮结社各复查六份开场配置，实跑各选第一份。两者的形态清单都按项目假设预先固定。2 级选鼠、骑用马、蜘蛛、狼，4 级增加猫和獾，8 级增加猫头鹰和渡鸦。没有使用已经变成天界生物的巨猫头鹰和巨鹰。假定长休后有三次荒野形态，之前没有消耗，逐次查实际余量。月亮结社另查临时生命与体质豁免。行动无踪来自本人准备，先消耗一个二环位，损失专注后不能再给下一次躲藏加值。

## 怎么接续

1. [个人记忆](wing_memory.mjs)只给实际观察者。飞到第 17 格仅能从格角瞥见入口，第 16 格能看到格心。承认后者能想起入口是项目裁定。恢复后[自己再去](wing_trip.mjs)要重新检查队友、剩余法术位、位置和同意，不能读出地图。换人支付回程时，先查施法者知道自己的返程地点。已经分掉去程和回程的两人不能再算作两套保险。
2. [实际飞行](wing_flight.mjs)把方向与移动费用分开。使用猫头鹰 60 尺飞速和 120 尺黑暗视觉，保留借机攻击例外。行动顺序与孢子由[守卫](wing_watch.mjs)分别检查。入洞时过岗，回程须重新藏好。普通变形术临时生命耗尽时失去形态。荒野形态仍然可以继续，直到实际失能等终止条件成立。落在酸池上方的失能者只记倒地时刻，后续坠落、死亡豁免和救援不作假定。
3. [实体测距](wing_mark.mjs)要求从岸边出发，逐步飞到入口上方，再以实际移动落地、到达施法者目标格、回到邻格并起飞。入口处这四步共 20 尺。逐段计入有正负方向的位移。在这组条件下，能准确记录的侦察者当面报告，诗人花时间复核，才可以按新起点调整方位。缺一段、仅看过入口或没有报到，都不能凭裁判图补齐。黑翼当下站位与握宝位置另外检查，没有从这份路线推得。
4. 沿用门口遮挡、B13 宝石在表层、守卫守住房间的条件。鹦鹉可能听到时单列。`transfer` 和诗人常规组保留 B2 守岗的对照，秘法眼沿用前次听到即停的规则。只有交替量距下部分组之间有此差异。远端查看、自己进入和沿途岗哨没有完全相同的风险。不能把跨条件差异都归给法术。
5. [补救](wing_reserve.py)限于已经安全回岸且尚未获得情报，或未能藏好而仍在岸上的变化师。未发生第二次侦察的，保留原路线，不能把原有成功再计一次。[治疗](wing_mend.mjs)另按同开场、同时间和同一组治疗骰比较。两人沿路退到离岸 65 尺处，再一起走回来，共用 48 秒。只等候与治疗彼此独立。指定治疗环阶在出发前已决定，没有根据后来的攻击挑选。
6. [岗哨对照](wing_posts.py)只从原测距组去程的首次接触开始核对。海盗不干预的条件不改变先前掷骰和视线。另试 B2 听到却不追查、B6 仍会拦截。原先被发现后不再沿用隐藏收益。B12 的伏击照常进行。这里没有假定受到攻击或无人理睬的频率。

## 看哪些文件

| 试验 | 记录数 | 比较 |
| --- | ---: | --- |
| [bard](wing_trials.py) | 624 | 上一轮 25 和 27 次正常先攻的两队回岸。实际看见入口的开场另比格角、无记忆、等待、治疗、起点、重新隐形和风险选择。 |
| [muster](wing_muster.py) | 1,928 | 两种量距，两批各 32 个开场。每个开场有两名德鲁伊各六种策略与变化师三种策略，另有八条缺少形态或特性次数的反例。 |
| [transfer](wing_transfer.py) | 646 | 走到实物参照点后回报，继续交付。两套量距各 320 条，另加三条漏记对照。 |
| [sensor](wing_sensor.py) | 256 | 法师和变化师均走秘法眼路线，按同一出发规则。 |
| [reserve](wing_reserve.py) | 128 | 每个开场只允许一次符合条件的补救。 |
| [care](wing_care.py) | 128 | 15 和 17 个受伤回岸的开场，各测等候和三档治疗。 |
| [posts](wing_posts.py) | 66 | 每套量距各 27 条去程接触，另有 6 条只放宽 B2 的对照。 |

[汇总](wing_report.py)按方案、人物和量距分别列计数。`cases.csv` 每行带完整回执摘要。`summary.csv` 中 `contact` 是实际接上龙巢行动的场次，`safe`、`dead`、`left` 三列只计这部分的队员。侦察途中倒地另列 `down`。`awokeRisk` 表示出发声响可能传到鹦鹉，不能直接当作阵亡或失败。`reserve` 的交付列只含补救新增的交付。

- `recovery.csv` 逐场核对先用秘法眼、先变形、失败后补救、加入治疗的真实结果。未触发的单项留空。`pairs.csv` 关联前次 64 个相同开场与普通替补，只有两队都进入对应阶段才报告人数差。
- `measurement.csv` 比较看清即折返与继续测距。`circle.csv` 是短途两队的同开场对照。`contacts.csv` 保留谁先察觉、何种反应及后来能否交付。`errors.csv` 只列偏移一格后的射程与地形，不预测误差率或碰撞后的结果。
- [回执还原](wing_ledger.py)从同版父记录恢复初态，分块核对完整请求和回复。两套量距均以实际承载该次行动的版本验证。[个人施法与交接](wing_audit.py)、[飞行和观察](wing_count.py)分别按真实行动核对。材料不全直接报错，固定量距内部矛盾才隔离整批固定量距。交替量距也不一致时两种都停用。

## 复算

2026 年 12 月 25 日复查[旧提交的验收失败](https://github.com/royale011/DND5R_Rankings/actions/runs/51606795314)。原先按文件名前缀收集程序，把 1C 新增的三个博物馆脚本也算进了 2D 的旧清单。逐文件比对后，差异仅在这三项。现按原始清单的 16 个程序逐个验签，博物馆脚本仍由[博物馆巡逻记录](roving_report.py)核对。3,776 条回放、原始清单和结果文件均未更改。[回归测试](../../tests/test_adventure_wing.py)同时检查串入其他脚本、程序指纹不符和结果被改三种情况。

在仓库根目录，使用已初始化的规则资料和项目公开发行的源索引。检查公开证据不需要本机缓存。

```sh
python -B -m strength.adventure.wing_report
python -B -m unittest discover -s tests -p test_adventure_wing.py -v
node --test-reporter=tap tests/adventure-wing.test.mjs
```

从头运行时按[上次的复算说明](dens.md#读表和复算)准备含 `return` 和 `news` 的工作区 `$dens`。另建同步目录外的临时目录。以下示例使用八个物理核心。

```sh
set -eu
run=$(mktemp -d /tmp/dnd5r-wing.XXXXXXXX)
export DND5R_SOURCE_ONLY_ROSTER=1 PYTHONHASHSEED=1
python -B -m strength.adventure.wing_trials "$dens/return" "$run/bard" --workers 8
python -B -m strength.adventure.wing_muster "$dens/return" "$run/muster" --workers 8
python -B -m strength.adventure.wing_transfer "$run/muster" "$run/transfer" --workers 8
python -B -m strength.adventure.wing_sensor "$dens/news" "$run/muster" "$run/sensor" --workers 8
python -B -m strength.adventure.wing_reserve "$run/sensor" "$run/transfer" "$run/reserve" --workers 8
python -B -m strength.adventure.wing_care "$run/reserve" "$run/care" --workers 8
python -B -m strength.adventure.wing_posts "$run/transfer" "$run/posts" --workers 8
python -B -m strength.adventure.wing_report --generate "$run" "$run/result"
diff -qr "$run/result" docs/work-notes/adventure-policy-evidence/wing-20261216
```
