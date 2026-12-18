# 复算民团山路的第一轮

[读结果](../../docs/work-notes/2026-12-19-enemy-decisions.md) · [先攻对照](../../docs/work-notes/militia-20261219/order.csv) · [核验清单](../../docs/work-notes/militia-20261219/audit.json) · [原文定位](militia_sources.json)

在《皮亚拉多斯的危机》第 67 页的山路上，先把三个问题分开。

- 阿布维库出手时，能否看见护卫身边有人突然僵住？用 [abveku.py](abveku.py) 逐爪重放。
- 若队伍连续遭受三只恶魔的攻击，各人接下来的回合有没有机会行动？用 [militia_replay.py](militia_replay.py) 和 [militia_confirm.py](militia_confirm.py) 改变遭遇条件。
- 若敌人已经看到队伍要参战，按先攻排队时谁先能用主动作？用 [militia_order.py](militia_order.py) 推进到第一个有效的玩家回合，最迟到第四人用完本轮机会。不能把这个结果加到前两项上。

## 在同步目录外复算

使用含公开资源快照和子模块的工作树。在仓库根目录执行。并发数按本机物理核心设置，至多 16。与[前次两章复算](chapter_replay.md)使用完全相同的四组输入时，可以复用前四步产物。

```bash
set -eu
w=$(mktemp -d /tmp/5r-militia.XXXXXXXX)
workers=8
export DND5R_SOURCE_ONLY_ROSTER=1
python -B -m strength.adventure.social_roster "$w/hands" "$workers"
python -B -m strength.adventure.inquiry_cards "$w/hands" "$w/body" "$workers"
python -B -m strength.adventure.tier_three_cards "$w/hands" "$w/casts" "$workers"
python -B -m strength.adventure.chapter_hands "$w/hands" "$w/party" "$workers"
python -B -m strength.adventure.militia_hands "$w/hands" "$w/prices" "$workers"
run=( "$w/hands" "$w/body" "$w/casts" "$w/party" "$w/prices" )
python -B -m strength.adventure.militia_replay "${run[@]}" "$w/contact" "$workers"
python -B -m strength.adventure.militia_confirm "${run[@]}" "$w/confirm" "$workers"
python -B -m strength.adventure.militia_order "${run[@]}" "$w/turn" "$workers"
python -B -m strength.adventure.militia_report "${run[@]}" "$w/contact" "$w/confirm" "$w/turn" "$w/tables"
diff -qr "$w/tables" docs/work-notes/militia-20261219
PYTHONPATH="$PWD:$PWD/tests" python -B -m unittest test_militia_replay test_chapter_trials test_adventure_grid
```

[输入](militia_hands.py)与 4,366 张开场卡的摘要一一对应。合并行为和数值都相同的卡时仍保留原权重。具名构筑按原稿的职业等级、法术来源和可用次数处理。每支队伍待评席编号 0，护卫 1，向导 2。第四位 3 是普通同伴（Ref）或诗人（Bard）。比较对象为同样三名队友、第四位不变、0 号位换成普通替补的队伍。

## 时间和信息

[敌方选择](enemy_decisions.py)只接收视野内的站位、动作是否明显中断、倒地和可见威胁。每次攻击后重新检查。第一目标先考虑持盾护卫，贴身僵住的敌人优先。相同时沿用当前目标，再看距离、掩护、威胁和几何位置。移动前排除会离开已知威胁触及的路线。看不清豁免结果仍然可能在规则结算时得到攻击优势。倒地者现阶段让位于仍在战斗的对手。

[位置表](militia_positions.mjs)以护卫为原点。四人紧靠、交换前后和分散三种队形，恶魔远离、单侧靠近、双侧靠近或已进入近战。叠加后保留十种局部布置。移动按具体路径计价。大型生物检查四格，短线穿过他人按半掩护处理。没有另加墙壁或完全掩护。接近前后不可把同一生物留在两个位置。用 [Python](militia_positions.py) 另算占格、掩护、范围、斜步余数和速度上限。两套量距共用起点。只有[严重距离矛盾](grid.md)才整批切换到通过复核的五／十尺交替。正常的触及差异保留。

四爪与可用的舞蹈属于同一多重攻击。舞蹈默认先用，标注的次数按同一时点的保护灵光结算。处于范围的友军和倒地者也要豁免。未带魔法标识的舞蹈，默认不触发迷诱魔的魔法抗性。迷诱魔自己被麻痹时，要到它的回合末才重试。当它先出手时，不撤回已经造成的伤害。

[迷诱魔](militia_pressure.py)先各出两钳，再对自己抓到的目标猛击，或施法。它们会将能继续战斗的对手作为震慑目标，在 120 尺内能建立心灵感应时可声明目标。不得传递尚未得知的成功与否。若可选目标都已分配，优先保留次数或猛击。反制术在确定结果前尝试，核查距离、反应和施法来源。迷诱魔对反制术的体质豁免有优势。每只的律令震慑每日一次，不按玩家法术位退费。

[补救](militia_saves.py)对初次和回合末的失能豁免生效。不屈按战士等级和剩余次数重掷。灵光一闪在知道失败时尝试，不给玩家看隐藏 DC。初次同时豁免按自己、护卫、向导、第四位的顺序处理，对首次可见失败用反应。失能时不能反应，轮到自己时反应刷新。未单独为猛击的敏捷豁免或死亡豁免安排这两项资源。

[下一次回合](militia_aid.py)先处理零生命的死亡豁免，天然 20 恢复 1 HP。能够行动才可用附赠动作急救。在场先扶起倒地者，能同时救多人时优先群体治疗真言。否则检查接触范围内的圣疗、治疗真言。无须扶人或没有可执行的治疗时，尝试为身边清醒的麻痹队友施放次等复原术。优先仍有回合的队友。回合末的恢复不能补回本次行动。没有借一次附赠动作同时治疗和解控，也不把未使用的主动作换成额外分数。

## 读表

[全量计数](../../docs/work-notes/militia-20261219/counts.csv.gz)按两批各 128 次记录。种子是批号乘 10,000 加从零开始的场次编号。随机数由动作、出手顺序、骰子编号或豁免对象定位。不同开场独立，替补和对照组复用相同事件。敌人先后顺序在这张表中是条件。四位队员的响应顺序默认 0、1、2、3，作为独立的反应窗口，未假定向导本轮已先射过一箭。

| 对照名 | 改动 |
| --- | --- |
| old、continue、react | 盯护卫直到倒地。允许倒地后把剩余爪击转向旁人。再允许根据刚看到的僵住换人。 |
| guideOnly、noSigns、last | 仅护卫和向导有明显动作，没人有明显动作，或把舞蹈放到四爪之后。 |
| staged、noStep、exposed、spread | 先留五尺移动供后续爪击，禁止使用这一步，换人到前排，或全队分开。 |
| left、leftRisk、crowd、crowdRisk、resist | 一侧或两侧有友军，绕开或接受误伤。实在绕不开时比较单爪和完整多重攻击。最后一组让友军对舞蹈按魔法抗性豁免。 |
| wave、waveFixed、waveNoSigns、waveLast | 舞后接两只迷诱魔。能猛击则猛击，没有合适擒抱对象才考虑震慑。后三项分别限制爪击换人、取消可见僵住信号、改为最后跳舞。 |
| waveLate、waveNoAid、waveCrowd、waveRisk | 0 号位最后行动，取消附赠动作急救，友军都在范围时选择单爪或冒险跳舞。 |
| waveConserve、waveOne、waveSpell、waveSilent | 不用震慑，优先震慑但合计最多一次，每只各可用一次，或不交流目标。次数是上限。 |
| waveSpellBlind、noCounter、waveSpellLast、waveSpellRisk | 在优先震慑下，取消动作中断线索、关闭反制、改成先爪击、允许舞蹈波及友军。 |
| waveSpent、waveSelf、waveSpellSpent、waveSpellSelf | 在猛击和震慑优先两组里，分别耗尽不屈与灵光一闪，或只为本人使用灵光一闪。 |
| earlyClaws、earlyRisk、warned、warnedNoCounter | 迷诱魔先行动。先冲入近战后，阿布维库避免或接受误伤。若事先沟通，则迷诱魔留在远处施法，放弃当轮钳击。最后一组关掉反制。 |

[汇总](../../docs/work-notes/militia-20261219/contact.csv.gz)中的 `Net` 均为本队减同条件替补，方向沿用列名。本人倒地、本人可行动、全队失能、无人行动、回应后无人恢复和护卫倒地均为百分数，差为百分点。其他项目以人数、人次或资源实际用量的均值列出。`dancerDown` 只看四爪新增倒地。`down` 记录急救前人数，`pending` 是急救后仍倒地的人数。`acted` 表示有机会使用主动作，不表示实际已经攻击。`readyAfter` 记录各人过完一个回合后清醒、未麻痹且未震慑的人数。仍被擒抱并不妨碍使用主动作。次数、花费和生还须各自解读。

[确认表](../../docs/work-notes/militia-20261219/confirm.csv)另取两批各 4,096 次，抽取 9 个本职和替补。设向导先前已用短弓介入，不要求命中，按[先前的首箭](pyarados.py)余 19 支箭。敌方行动之后，0、1、3 各过一次回合，最后才轮到向导的新回合。比较项 `Higher / Lower` 与 `newLock / avoidLock` 都以 wave 的同一开场为参照。首箭不会击倒满血恶魔，不进入本次防守读数。不能用该组判定敌人最后还剩多少生命。

[先攻结果](../../docs/work-notes/militia-20261219/order.csv)与[计数](../../docs/work-notes/militia-20261219/rolls.csv)在同一批新种子另起一个问题。默认队员只加敏捷调整值，未计全部先攻特性。怪物同类共骰，同值敌人先、阿布维库先，队员平手按席位编号。以下都是对照，未给选择频率。

- coordinate 在阿布维库先动时用 waveSpell。迷诱魔先动时则在远处施法，保留舞蹈范围。one、pummel、conserve **只改舞蹈在前时**的震慑倾向。charge、accept **只改迷诱魔在前时**的接近与误伤选择。
- separate 不交流目标。front 只有护卫和向导的动作能用来判断僵住。noRead 没有明显中断信号。spent 耗尽不屈与灵光一闪。allyTies 给队员平手优先。guideAdv 给向导先攻优势。surprised 给全队先攻劣势。
- `withTurn` 为至少一人能用主动作。`noneOne / noneBoth` 把全员错过行动按最早的队员前有一组还是两组敌人分开。`regained / still` 则区分同一批人过完各自回合后已有队员恢复，还是仍然无人能行动。均以全部开场作分母。计数在队员第一次有机会行动或四个回合都错过时截断，不推测后续死伤。
- [方向](../../docs/work-notes/militia-20261219/directions.csv)与[反向记录](../../docs/work-notes/militia-20261219/opposite.csv.gz)从原始整数判断。contact 每条 256 场，confirmation 与 initiative 每条 8,192 场。`bothBatches` 表示分批也出现相同方向。相同角色与种子重复用于多种比较，不能按记录条数估计实际桌面出现率。
